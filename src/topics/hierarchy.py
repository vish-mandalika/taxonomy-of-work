"""Sprint 4: topic hierarchy (leaves -> L2 parents -> L3 parents) for topics.hierarchy.run.

  python -m src.topics.hierarchy --dry-run   # sweep + evidence checks + reports; no DB writes (read-only)
  python -m src.topics.hierarchy             # also write topic_nodes / topic_hierarchy for topics.hierarchy.chosen

Leaves: the run's persistent topics, plus provisional leaves = non-persistent topics with
>= provisional_min_size statements and <= provisional_max_fallback_pct % of them assigned by the
fallback. Provisional topics keep all their primary members; fallback rows for those members
are excluded (hierarchy_leaf_membership). Leaf centroids are the stored ones.

Agglomerative clustering on leaf centroids: average linkage on cosine distance (primary) and
Ward on the unit centroids (comparison). L2 and L3 are cuts of the same tree, so they nest.
Parent centroid = size-weighted mean of child centroids, re-normalized; parent size = leaf
statements under it; parent name = c-TF-IDF top 5 over the parent's unique texts (ranked
against the other parents of its level) with the agency stoplist applied.
merge_distance of an edge = dendrogram height of the parent's subtree (0 for a one-child parent).
"""
import argparse
import json
from collections import Counter
from datetime import datetime, timezone

import duckdb
import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import cophenet, dendrogram, fcluster, linkage
from scipy.spatial.distance import pdist, squareform

from src.config import load_config
from src.db import (connect, ensure_hierarchy_tables, ensure_topic_fallback_table, ensure_topic_persistence_table,
                    ensure_topic_tables)
from src.topics.common import ROOT, ctfidf_keywords, load_units

METHOD_SHORT = {"average": "avg", "ward": "ward"}


def md_table(df):
    """Markdown table without the optional tabulate dependency."""
    cells = [[str(c) for c in df.columns]] + [[str(v) for v in row] for row in df.itertuples(index=False)]
    cells = [[c.replace("|", "\\|") for c in row] for row in cells]
    return "\n".join(["| " + " | ".join(cells[0]) + " |", "|" + "---|" * len(df.columns)]
                     + ["| " + " | ".join(r) + " |" for r in cells[1:]])


def fit(method, C):
    if method == "average":
        Z = linkage(C, "average", metric="cosine")
        native = pdist(C, "cosine")
    elif method == "ward":
        Z = linkage(C, "ward")
        native = pdist(C, "euclidean")
    else:
        raise SystemExit(f"unknown method {method}")
    return Z, cophenet(Z, native)[0], cophenet(Z, pdist(C, "cosine"))[0]


def cut(Z, k, order):
    """fcluster maxclust labels, renumbered 0..k-1 by first appearance in dendrogram order."""
    raw = fcluster(Z, k, "maxclust")
    if len(set(raw)) != k:
        raise SystemExit(f"cut gave {len(set(raw))} clusters, wanted {k} (tied merge heights)")
    first = {}
    for i in order:
        first.setdefault(raw[i], len(first))
    return np.array([first[r] for r in raw])


def cut_height(Z, k):
    z = np.sort(Z[:, 2])
    n = len(Z) + 1
    return (z[n - k - 1] + z[n - k]) / 2


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="sweep and reports; no DB writes")
    args = ap.parse_args()
    cfg = load_config()
    t = cfg["topics"]
    h = t["hierarchy"]
    run = h["run"]
    MM = t["fallback"]["min_margin"]
    stop = list((t.get("agency_stoplist") or {}).get("terms") or [])
    num = lambda x: x.rsplit(":", 1)[1]

    con = duckdb.connect(cfg["db_path"], read_only=True) if args.dry_run else connect(cfg)
    units = load_units(con, cfg)
    sid2u = {s: i for i, cs in enumerate(units.copies) for s in cs}

    # ---------- leaves
    topics = con.execute("""SELECT t.topic_id, t.name, t.size, t.centroid, p.persistent FROM topics t
                            JOIN topic_persistence p USING (topic_id) WHERE t.run_id = ? ORDER BY t.topic_id""",
                         [run]).df()
    fb_assigned = dict(con.execute("""SELECT original_topic_id, sum(assigned::INT) FROM topic_fallback
                                      WHERE run_id = ? AND source = 'non_persistent' GROUP BY 1""", [run]).fetchall())
    topics["fallback_assigned"] = topics["topic_id"].map(fb_assigned).fillna(0).astype(int)
    topics["fallback_pct"] = 100 * topics["fallback_assigned"] / topics["size"]
    prov_mask = (~topics["persistent"]) & (topics["size"] >= h["provisional_min_size"]) & \
                (topics["fallback_pct"] <= h["provisional_max_fallback_pct"])
    print(f"provisional leaf rule: non-persistent, >= {h['provisional_min_size']} statements, "
          f"<= {h['provisional_max_fallback_pct']}% assigned by the fallback")
    for r in topics[prov_mask].itertuples():
        print(f"  {num(r.topic_id)}: {r.size} statements, {r.fallback_assigned} fallback-assigned "
              f"({r.fallback_pct:.1f}%)  {r.name}")
    leaves = topics[topics["persistent"] | prov_mask].reset_index(drop=True)
    leaves["provisional"] = ~leaves["persistent"]
    L = len(leaves)
    lid = list(leaves["topic_id"])
    lidx = {x: i for i, x in enumerate(lid)}
    n_pers, n_prov = int(leaves["persistent"].sum()), int(leaves["provisional"].sum())
    print(f"leaves: {L} ({n_pers} persistent + {n_prov} provisional)")

    # ---------- leaf membership (same logic as the hierarchy_leaf_membership view)
    pm = con.execute("SELECT statement_id, topic_id, membership FROM persistent_membership WHERE run_id = ?", [run]).df()
    prov_ids = list(leaves.loc[leaves["provisional"], "topic_id"])
    prov_m = con.execute("""SELECT statement_id, topic_id FROM topic_membership
                            WHERE run_id = ? AND is_primary AND list_contains(?, topic_id)""", [run, prov_ids]).df()
    excl = pm["membership"].eq("fallback") & pm["statement_id"].isin(prov_m["statement_id"])
    print(f"fallback rows excluded (members of provisional leaves): {int(excl.sum())}")
    mem = pd.concat([pm[~excl], prov_m.assign(membership="provisional")], ignore_index=True)
    if mem["statement_id"].duplicated().any():
        raise SystemExit("a statement is in two leaves")
    mem["u"] = mem["statement_id"].map(sid2u)
    unit_leaf = mem.groupby("u")["topic_id"].agg(set)
    if (unit_leaf.map(len) > 1).any():
        raise SystemExit("copies of one text are in different leaves")
    unit_leaf = unit_leaf.map(lambda s: lidx[next(iter(s))])
    leaf_size = mem["topic_id"].map(lidx).value_counts().reindex(range(L), fill_value=0).to_numpy()
    total = int(leaf_size.sum())
    print(f"leaf statements: {total:,} (persistent core + fallback {int((mem['membership'] != 'provisional').sum()):,}, "
          f"provisional {len(prov_m):,})")

    C = np.asarray(leaves["centroid"].tolist(), dtype=np.float64)
    C /= np.linalg.norm(C, axis=1, keepdims=True)

    # ---------- evidence inputs
    lm = con.execute("""SELECT top1_topic_id a, top2_topic_id b, count(*) s, count(DISTINCT statement_id) n
                        FROM topic_fallback WHERE run_id = ? AND margin < ? GROUP BY 1, 2""", [run, MM]).df()
    lm["pair"] = [tuple(sorted(p)) for p in zip(lm["a"], lm["b"])]
    lm = lm.groupby("pair", as_index=False)["s"].sum().sort_values(["s", "pair"], ascending=[False, True])
    top_pairs = [p for p in lm["pair"] if p[0] in lidx and p[1] in lidx][:h["lowmargin_top"]]
    pfx = run + ":"
    review = [tuple(p.split("-")) for p in h["review_pairs"]]

    def level_shared(lab2, lab3, a, b):
        if pfx + a not in lidx or pfx + b not in lidx:
            return "n/a"
        i, j = lidx[pfx + a], lidx[pfx + b]
        return "L2" if lab2[i] == lab2[j] else "L3" if lab3[i] == lab3[j] else "root"

    def chance(lab):
        c = np.bincount(lab)
        return float((c * (c - 1)).sum() / (L * (L - 1)))

    # ---------- sweep
    fits, rows = {}, []
    for method in h["methods"]:
        Z, coph_native, coph_cos = fit(method, C)
        order = dendrogram(Z, no_plot=True)["leaves"]
        fits[method] = (Z, order)
        for k2 in h["l2_sizes"]:
            lab2 = cut(Z, k2, order)
            for k3 in h["l3_sizes"]:
                lab3 = cut(Z, k3, order)
                if any(len(set(lab3[lab2 == c])) != 1 for c in range(k2)):
                    raise SystemExit(f"{method} L3={k3} does not nest in L2={k2}")
                s2 = np.bincount(lab2, weights=leaf_size)
                s3 = np.bincount(lab3, weights=leaf_size)
                kids2 = np.bincount(lab2)
                same = lambda lab: float(np.mean([lab[lidx[a]] == lab[lidx[b]] for a, b in top_pairs]))
                row = {"method": method, "l2": k2, "l3": k3,
                       "coph_native": round(coph_native, 4), "coph_cosine": round(coph_cos, 4),
                       "lowmargin_L2_pct": round(100 * same(lab2), 1), "chance_L2_pct": round(100 * chance(lab2), 1),
                       "lowmargin_L3_pct": round(100 * same(lab3), 1), "chance_L3_pct": round(100 * chance(lab3), 1),
                       "max_L2_share_pct": round(100 * s2.max() / total, 1),
                       f"L2_over_{h['max_parent_share']}pct": int((100 * s2 / total > h["max_parent_share"]).sum()),
                       "L2_single_child": int((kids2 == 1).sum()),
                       "max_L3_share_pct": round(100 * s3.max() / total, 1)}
                row.update({f"{a}-{b}": level_shared(lab2, lab3, a, b) for a, b in review})
                rows.append(row)
    sweep = pd.DataFrame(rows)
    ch = h["chosen"]
    sweep["chosen"] = (sweep["method"] == ch["method"]) & (sweep["l2"] == ch["l2"]) & (sweep["l3"] == ch["l3"])
    metric_cols = ["method", "l2", "l3", "coph_native", "coph_cosine", "lowmargin_L2_pct", "chance_L2_pct",
                   "lowmargin_L3_pct", "chance_L3_pct", "max_L2_share_pct", f"L2_over_{h['max_parent_share']}pct",
                   "L2_single_child", "max_L3_share_pct", "chosen"]
    pair_cols = [f"{a}-{b}" for a, b in review]
    print(f"\nlow-margin pairs: top {len(top_pairs)} unordered pairs from topic_fallback (margin < {MM}); "
          "chance = share of random leaf pairs sharing a parent")
    print(sweep[metric_cols].to_string(index=False))
    print("\nreview pairs: lowest level at which they share a parent (n/a = not a leaf)")
    print(sweep[["method", "l2", "l3"] + pair_cols].to_string(index=False))

    # ---------- chosen configuration
    Z, order = fits[ch["method"]]
    lab2, lab3 = cut(Z, ch["l2"], order), cut(Z, ch["l3"], order)
    hid = f"{run}_{METHOD_SHORT[ch['method']]}_L2-{ch['l2']}_L3-{ch['l3']}"
    coph = squareform(cophenet(Z))

    def node_stats(groups, k):
        """groups: leaf index -> parent index. Returns sizes, centroids, merge heights, names."""
        size = np.bincount(groups, weights=leaf_size, minlength=k)
        cen = np.vstack([(C[groups == c] * leaf_size[groups == c, None]).sum(axis=0) for c in range(k)])
        cen /= np.linalg.norm(cen, axis=1, keepdims=True)
        height = np.array([coph[np.ix_(groups == c, groups == c)].max() for c in range(k)])
        ulab = np.full(len(units.copies), -1)
        for u, li in unit_leaf.items():
            ulab[u] = groups[li]
        names = [", ".join(w) for w in ctfidf_keywords(units.texts, ulab, 5, exclude=stop)]
        return size.astype(int), cen, height, names

    s2, c2, h2, n2 = node_stats(lab2, ch["l2"])
    s3, c3, h3, n3 = node_stats(lab3, ch["l3"])
    id2 = [f"L2-{c + 1:02d}" for c in range(ch["l2"])]
    id3 = [f"L3-{c + 1}" for c in range(ch["l3"])]
    l2_parent = {c: lab3[np.where(lab2 == c)[0][0]] for c in range(ch["l2"])}

    tree = [f"Topic hierarchy for {run}",
            f"hierarchy_id {hid}: {ch['method']} linkage, {ch['l3']} L3 / {ch['l2']} L2 parents, "
            f"{L} leaves ({n_pers} persistent + {n_prov} provisional), {total:,} leaf statements",
            "Each line: id  (statements)  name. Parent names are c-TF-IDF placeholders with the agency stoplist; "
            "leaf names are the stored topic names. [provisional] = non-persistent leaf.", ""]
    for c3_ in range(ch["l3"]):
        kids = [c for c in range(ch["l2"]) if l2_parent[c] == c3_]
        tree.append(f"{id3[c3_]}  ({s3[c3_]})  {n3[c3_]}")
        for c in kids:
            tree.append(f"    {id2[c]}  ({s2[c]})  {n2[c]}")
            for i in [i for i in order if lab2[i] == c]:
                tag = "  [provisional]" if leaves.loc[i, "provisional"] else ""
                tree.append(f"        {num(lid[i])}  ({leaf_size[i]})  {leaves.loc[i, 'name']}{tag}")
        tree.append("")
    (ROOT / h["tree_report"]).parent.mkdir(parents=True, exist_ok=True)
    (ROOT / h["tree_report"]).write_text("\n".join(tree), encoding="utf-8")
    print("\n" + "\n".join(tree))

    # ---------- balance (chosen) + eval report
    bal = pd.DataFrame({"L2": id2, "L3": [id3[l2_parent[c]] for c in range(ch["l2"])],
                        "children": np.bincount(lab2), "statements": s2,
                        "share_pct": (100 * s2 / total).round(1), "merge_distance": h2.round(4), "name": n2})
    bal["flag"] = np.where(bal["share_pct"] > h["max_parent_share"], f"> {h['max_parent_share']}%", "")
    print("\nL2 balance (chosen)")
    print(bal.to_string(index=False))

    md = ["# Sprint 4 hierarchy evaluation", "",
          f"- Run `{run}`. **Leaves: {L} ({n_pers} persistent + {n_prov} provisional: "
          f"{', '.join(num(x) for x in prov_ids)})**, {total:,} leaf statements "
          f"({int(excl.sum())} fallback rows excluded because those statements belong to provisional leaves).",
          f"- Provisional rule: non-persistent, ≥ {h['provisional_min_size']} statements, "
          f"≤ {h['provisional_max_fallback_pct']}% assigned by the fallback.",
          "- Methods: average linkage on cosine distance (primary); Ward on unit centroids (comparison). "
          "L2 and L3 are cuts of the same tree. Cophenetic correlation is against each method's own distance "
          "(cosine / Euclidean) and against cosine.",
          f"- Low-margin pairs: top {len(top_pairs)} unordered (top1, top2) pairs from `topic_fallback` with "
          f"margin < {MM}, by statements. Chance = share of random leaf pairs that share a parent.",
          f"- Configured choice: **{ch['method']}, L2 = {ch['l2']}, L3 = {ch['l3']}** (`{hid}`).", "",
          "## Summary across methods × cut sizes", "", md_table(sweep[metric_cols]), "",
          "## Review pairs: lowest level at which they share a parent", "",
          md_table(sweep[["method", "l2", "l3"] + pair_cols]), "",
          f"## L2 balance for the configured choice", "", md_table(bal), "",
          f"Tree: `{h['tree_report']}`. Dendrogram: `{h['figure']}` "
          f"(average-linkage comparison: `reports/figures/hierarchy_dendrogram_average.png`).", ""]
    eval_path = ROOT / h["eval_report"]
    manual = ""   # a hand-written "## Manual review" section survives regeneration
    if eval_path.exists():
        old = eval_path.read_text(encoding="utf-8")
        if "\n## Manual review" in old:
            manual = old[old.index("\n## Manual review"):]
    eval_path.write_text("\n".join(md) + manual, encoding="utf-8")
    sweep.insert(0, "run_id", run)
    sweep.to_csv(ROOT / h["sweep_report"], index=False)
    plot(Z, order, lab2, ch, leaves, lid, num, id2, h, run)
    print(f"\nreports -> {h['tree_report']}, {h['eval_report']}, {h['sweep_report']}, {h['figure']}")

    if args.dry_run:
        print("--dry-run: no DB writes")
        return

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    params = json.dumps({"method": ch["method"], "l2": ch["l2"], "l3": ch["l3"],
                         "provisional_min_size": h["provisional_min_size"],
                         "provisional_max_fallback_pct": h["provisional_max_fallback_pct"],
                         "parent_names": "c-TF-IDF top 5 with agency stoplist", "stoplist": stop})
    nodes, edges = [], []
    for i in range(L):
        nodes.append((lid[i], hid, run, ch["method"], 1, lid[i], bool(leaves.loc[i, "provisional"]),
                      leaves.loc[i, "name"], int(leaf_size[i]), 0, C[i].tolist(), params, now))
        edges.append((f"{hid}:{id2[lab2[i]]}", lid[i], 2, ch["method"], float(h2[lab2[i]]), run, hid))
    for c in range(ch["l2"]):
        nodes.append((f"{hid}:{id2[c]}", hid, run, ch["method"], 2, None, False, n2[c], int(s2[c]),
                      int((lab2 == c).sum()), c2[c].tolist(), params, now))
        edges.append((f"{hid}:{id3[l2_parent[c]]}", f"{hid}:{id2[c]}", 3, ch["method"], float(h3[l2_parent[c]]), run, hid))
    for c in range(ch["l3"]):
        nodes.append((f"{hid}:{id3[c]}", hid, run, ch["method"], 3, None, False, n3[c], int(s3[c]),
                      sum(1 for k in l2_parent.values() if k == c), c3[c].tolist(), params, now))
    ncols = ["node_id", "hierarchy_id", "run_id", "method", "level", "topic_id", "provisional", "name", "size",
             "n_children", "centroid", "params", "created_at"]
    ecols = ["parent_id", "child_id", "level", "method", "merge_distance", "run_id", "hierarchy_id"]
    nd, ed = pd.DataFrame(nodes, columns=ncols), pd.DataFrame(edges, columns=ecols)
    con.execute("BEGIN")
    ensure_topic_tables(con)
    ensure_topic_persistence_table(con)
    ensure_topic_fallback_table(con)
    ensure_hierarchy_tables(con)
    con.execute("DELETE FROM topic_hierarchy WHERE run_id = ?", [run])   # one hierarchy per run
    con.execute("DELETE FROM topic_nodes WHERE run_id = ?", [run])
    con.register("_n", nd)
    con.register("_e", ed)
    con.execute(f"""INSERT INTO topic_nodes ({', '.join(ncols)})
                    SELECT {', '.join(c if c not in ('centroid', 'params') else
                                      ('centroid::FLOAT[]' if c == 'centroid' else 'params::JSON') for c in ncols)}
                    FROM _n""")
    con.execute(f"INSERT INTO topic_hierarchy ({', '.join(ecols)}) SELECT {', '.join(ecols)} FROM _e")
    con.unregister("_n")
    con.unregister("_e")
    con.execute("COMMIT")
    print(f"wrote {hid}: {len(nd)} nodes, {len(ed)} edges; view hierarchy_leaf_membership refreshed")


def plot(Z, order, lab2, ch, leaves, lid, num, id2, h, run):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    ink, ink2, grid, band = "#0b0b0b", "#52514e", "#e6e5e1", "#f0efea"
    labels = [f"{id2[lab2[i]]}  {num(x)} {leaves.loc[i, 'name'][:34]}" + (" *" if leaves.loc[i, "provisional"] else "")
              for i, x in enumerate(lid)]
    fig, ax = plt.subplots(figsize=(10, 13))
    fig.patch.set_facecolor("#fcfcfb"); ax.set_facecolor("#fcfcfb")
    d = dendrogram(Z, orientation="left", labels=labels, ax=ax, color_threshold=0,
                   above_threshold_color="#2a78d6", leaf_font_size=8)
    for c in range(ch["l2"]):   # shade alternate L2 groups (contiguous in dendrogram order)
        pos = [k for k, i in enumerate(d["leaves"]) if lab2[i] == c]
        lo, hi = 10 * min(pos), 10 * (max(pos) + 1)
        if c % 2 == 0:
            ax.axhspan(lo, hi, color=band, zorder=0)
    for k, lvl in ((ch["l2"], "L2"), (ch["l3"], "L3")):
        x = cut_height(Z, k)
        ax.axvline(x, color=ink2, linewidth=1, zorder=1)
        ax.text(x, 1.002, f"{lvl} cut ({k})", transform=ax.get_xaxis_transform(), ha="center", va="bottom",
                fontsize=8, color=ink2)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(grid)
    ax.tick_params(colors=ink2, length=0)
    ax.set_xlabel("merge distance (cosine)" if ch["method"] == "average" else "merge distance (Ward)", color=ink2)
    ax.set_title(f"Leaf topics -> {ch['l2']} L2 / {ch['l3']} L3 parents ({ch['method']} linkage)", loc="left",
                 color=ink, fontsize=12, pad=26)
    fig.text(0.01, 0.005, f"{run}  ·  * = provisional leaf  ·  shaded bands = L2 groups", fontsize=8, color=ink2)
    fig.tight_layout(rect=(0, 0.01, 0.97, 1))
    fig.savefig(ROOT / h["figure"], dpi=150, facecolor=fig.get_facecolor())
    plt.close(fig)


if __name__ == "__main__":
    main()
