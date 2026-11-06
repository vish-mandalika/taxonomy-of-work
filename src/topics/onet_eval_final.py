"""Sprint 4: O*NET evaluation of the FINAL taxonomy (46 leaves + L2 / L3 parents).

    python -m src.topics.onet_eval_final

Reuses src.topics.onet_eval (same O*NET loading, GWA assignment, nearest-task matching and
metrics) but evaluates the final leaves from hierarchy_leaf_membership instead of the Sprint 3
runs. Read-only on the database. Reports:
  * leaves, core-only (core + provisional members) vs core+fallback, to show whether the
    noise fallback adds noise;
  * L2 and L3 parents (core+fallback), to show how the field-based hierarchy lines up with
    O*NET's activity-based GWAs;
  * a chance baseline: weighted purity with leaf labels shuffled (same leaf sizes);
  * per-leaf rows with names, parents, purity both ways and source diversity.

Writes reports/sprint4_onet_final_summary.csv, reports/sprint4_onet_final_leaves.csv and
reports/figures/onet_final_purity.png.
"""
import argparse
from pathlib import Path

import duckdb
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from ..config import load_config
from .onet_eval import embed_onet, evaluate, load_onet, nearest
from .plots import load_embeddings

OUT = Path("reports")
FIG = OUT / "figures"


def load_final(con):
    """Leaf membership plus each leaf's name and L2 / L3 parents."""
    mem = con.execute("SELECT statement_id, topic_id, membership FROM hierarchy_leaf_membership").df()
    tree = con.execute("""
        SELECT lf.topic_id, lf.name AS leaf_name, lf.provisional,
               split_part(l2.node_id, ':', -1) AS l2_id, l2.name AS l2_name,
               split_part(l3.node_id, ':', -1) AS l3_id, l3.name AS l3_name, lf.hierarchy_id
        FROM topic_nodes lf
        JOIN topic_hierarchy e2 ON e2.child_id = lf.node_id AND e2.level = 2
        JOIN topic_nodes l2 ON l2.node_id = e2.parent_id
        JOIN topic_hierarchy e3 ON e3.child_id = l2.node_id AND e3.level = 3
        JOIN topic_nodes l3 ON l3.node_id = e3.parent_id
        WHERE lf.level = 1""").df()
    return mem, tree


def chance_purity(gwa_of_stmt, labels, n_perm=50, seed=42):
    """Weighted purity when labels are shuffled across the same statements (sizes kept)."""
    rng = np.random.default_rng(seed)
    keep = ~pd.isna(labels)
    g, lab = np.asarray(gwa_of_stmt)[keep], np.asarray(labels)[keep]
    vals = []
    for _ in range(n_perm):
        df = pd.DataFrame({"t": rng.permutation(lab), "g": g})
        top = df.groupby("t")["g"].agg(lambda s: s.value_counts().iloc[0])
        vals.append(top.sum() / len(df))
    return float(np.mean(vals))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--min-sim", type=float, default=0.5)
    args = ap.parse_args()
    cfg = load_config(args.config)
    model_name = cfg["topics"]["model"]

    print("Loading O*NET ...")
    tasks, gwa_names = load_onet()
    T = embed_onet(tasks, model_name)
    task_gwa = tasks["gwa_id"].to_numpy(dtype=object)

    con = duckdb.connect(cfg["db_path"], read_only=True)
    sids, X = load_embeddings(con)
    X = X / np.linalg.norm(X, axis=1, keepdims=True)
    mem, tree = load_final(con)
    con.close()
    hier_id = tree.hierarchy_id.iloc[0]

    # statement -> GWA of its nearest O*NET task (for the chance baseline)
    has = ~pd.isna(task_gwa)
    j, _ = nearest(X, T[has])
    stmt_gwa = np.asarray(task_gwa)[has][j]

    leaf_of = dict(zip(mem.statement_id, mem.topic_id))
    kind_of = dict(zip(mem.statement_id, mem.membership))
    l2_of = dict(zip(tree.topic_id, tree.l2_id))
    l3_of = dict(zip(tree.topic_id, tree.l3_id))

    def labels_for(kinds, level="leaf"):
        out = []
        for s in sids:
            t = leaf_of.get(s)
            if t is None or kind_of.get(s) not in kinds:
                out.append(np.nan)
            else:
                out.append(t if level == "leaf" else (l2_of if level == "l2" else l3_of)[t])
        return np.array(out, dtype=object)

    variants = {
        "leaves_core": labels_for({"core", "provisional"}),
        "leaves_core_fallback": labels_for({"core", "provisional", "fallback"}),
        "l2_parents": labels_for({"core", "provisional", "fallback"}, "l2"),
        "l3_parents": labels_for({"core", "provisional", "fallback"}, "l3"),
    }
    summaries, per = [], {}
    for name, lab in variants.items():
        pt, sm = evaluate(X, lab, T, task_gwa, gwa_names, tasks["task"].to_numpy(), args.min_sim)
        sm["chance_purity"] = chance_purity(stmt_gwa, lab)
        sm["lift_over_chance"] = sm["purity_weighted"] / sm["chance_purity"]
        summaries.append({"variant": name, "hierarchy_id": hier_id, **sm})
        per[name] = pt
        print(f"  {name:22s} units={sm['topics']:2d}  stmts={sm['statements_evaluated']:5d}  "
              f"coverage={sm['gwas_covered']}/{sm['gwas_total']}  purity={sm['purity_weighted']:.3f} "
              f"(chance {sm['chance_purity']:.3f}, x{sm['lift_over_chance']:.1f})  nn={sm['nn_agreement']:.2f}")
    summary = pd.DataFrame(summaries)
    summary.to_csv(OUT / "sprint4_onet_final_summary.csv", index=False)

    # per-leaf table: core vs core+fallback, names, parents, diversity
    core = per["leaves_core"].set_index("topic_id")
    full = per["leaves_core_fallback"].set_index("topic_id")
    leaves = tree.set_index("topic_id")[["leaf_name", "provisional", "l2_id", "l2_name", "l3_id", "l3_name"]].copy()
    leaves = leaves.join(core[["size", "topic_gwa", "purity"]].rename(
        columns={"size": "core_statements", "topic_gwa": "topic_gwa_core", "purity": "purity_core"}))
    leaves = leaves.join(full[["size", "topic_gwa", "second_gwa", "purity", "nn_agrees", "centroid_nn_task",
                               "centroid_nn_sim", "mean_match_sim"]].rename(
        columns={"size": "statements", "topic_gwa": "topic_gwa_all", "purity": "purity_all"}))
    leaves["purity_change"] = leaves.purity_all - leaves.purity_core
    div = OUT / "sprint4_topic_diversity.csv"
    if div.exists():
        d = pd.read_csv(div).set_index("topic_id")[["n_postings", "n_agencies", "top_posting_share", "low_diversity"]]
        leaves = leaves.join(d)
    leaves = leaves.reset_index().sort_values("purity_all")
    leaves.insert(0, "leaf", leaves.topic_id.str.split(":").str[-1])
    leaves.to_csv(OUT / "sprint4_onet_final_leaves.csv", index=False)

    # figure: leaf purity, core vs core+fallback
    FIG.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.hist([leaves.purity_core.dropna(), leaves.purity_all.dropna()], bins=15, range=(0, 1),
            label=["core only", "core + fallback"])
    ch = summary.set_index("variant").loc["leaves_core_fallback", "chance_purity"]
    ax.axvline(ch, color="grey", ls=":", label=f"chance ({ch:.2f})")
    ax.set_xlabel("Leaf purity vs O*NET GWAs"); ax.set_ylabel("Leaves"); ax.legend(frameon=False)
    ax.set_title("Final taxonomy: leaf purity against O*NET")
    fig.tight_layout(); fig.savefig(FIG / "onet_final_purity.png", dpi=150); plt.close(fig)

    spot = leaves[leaves.leaf.isin(["043", "034", "044", "000", "004"])]
    print("\nSpotlight (purity core -> core+fallback):")
    for r in spot.itertuples():
        print(f"  {r.leaf} {r.leaf_name[:50]:50s} {r.purity_core:.2f} -> {r.purity_all:.2f}  "
              f"GWA: {r.topic_gwa_all}  postings={getattr(r, 'n_postings', '')}")
    print(f"\nSaved: {OUT}/sprint4_onet_final_summary.csv, sprint4_onet_final_leaves.csv, "
          f"figures/onet_final_purity.png")


if __name__ == "__main__":
    main()
