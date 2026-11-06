"""Sprint 4: noise fallback onto persistent topics.

  python -m src.topics.fallback --dry-run   # decide + reports, no DB writes (DB opened read-only)
  python -m src.topics.fallback             # also write topic_fallback (+ persistent_membership view)

Pool = statements of topics.fallback.run that are HDBSCAN noise in the reference seed or belong
to a non-persistent topic. Targets = that run's topics in persistent_topics. Each pool text goes
to the persistent topic whose stored centroid (core members only; never recomputed) is most
cosine-similar, when
    top1 >= threshold  (global: core_percentile-th percentile of core members' cosine to their
                        own centroid, unique texts)
    top1 - top2 >= min_margin
Otherwise it stays unassigned. Seed-reference HDBSCAN soft membership (cached by
seed_stability) is the comparison. Per-topic and hybrid thresholds appear in the sensitivity
table for comparison only. topics, topic_membership and topic_persistence are never modified.
"""
import argparse
import json
from collections import defaultdict
from datetime import datetime, timezone

import duckdb
import numpy as np
import pandas as pd

from src.config import load_config
from src.db import connect, ensure_topic_fallback_table, ensure_topic_persistence_table, ensure_topic_tables
from src.topics.common import ROOT, load_units
from src.topics.finalize import chosen_runs
from src.topics.seed_stability import cache_key

NEAR = 0.02          # "near threshold" examples: threshold <= top1 < threshold + NEAR
N_EXAMPLES = 3
SOFT_EPS = 1e-9      # soft argmax is undefined when every persistent topic has ~0 soft membership


def short(tid, names):
    return f"{tid.rsplit(':', 1)[1]} {names[tid]}"


def pct(a, b):
    return round(100 * a / b, 1) if b else float("nan")


def decide(rule, p, m, s1, margin, j1, own, own_by_topic):
    """Per-unit (assigned, threshold used) for one rule / percentile / margin."""
    g = float(np.percentile(own, p))
    if rule == "global":
        thr = np.full(len(s1), g)
    else:
        per = np.array([np.percentile(v, p) for v in own_by_topic])[j1]
        thr = per if rule == "per_topic" else np.maximum(per, g)
    return (s1 >= thr) & (margin >= m), thr, g


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="decide and write reports; no DB writes")
    args = ap.parse_args()
    cfg = load_config()
    t = cfg["topics"]
    fb = t["fallback"]
    run = fb["run"]
    P, MM = fb.get("core_percentile", 10), fb.get("min_margin", 0.02)

    con = duckdb.connect(cfg["db_path"], read_only=True) if args.dry_run else connect(cfg)
    units = load_units(con, cfg)
    X, w, n = units.X, units.weights, len(units.X)
    sid2u = {s: i for i, cs in enumerate(units.copies) for s in cs}

    # ---- targets, labels, pool
    pt = con.execute("SELECT topic_id, centroid FROM persistent_topics WHERE run_id = ? ORDER BY topic_id",
                     [run]).fetchall()
    if not pt:
        raise SystemExit(f"no persistent_topics rows for {run}; run python -m src.topics.seed_stability first")
    tids = [r[0] for r in pt]
    C = np.asarray([r[1] for r in pt], dtype=np.float32)
    col = {tid: j for j, tid in enumerate(tids)}
    names = dict(con.execute("SELECT topic_id, name FROM topics WHERE run_id = ?", [run]).fetchall())
    core_size = dict(con.execute("SELECT topic_id, size FROM topics WHERE run_id = ?", [run]).fetchall())
    params = json.loads(con.execute("SELECT any_value(params) FROM topics WHERE run_id = ?", [run]).fetchone()[0])

    unit_topic = np.full(n, None, dtype=object)
    for sid, tid in con.execute("SELECT statement_id, topic_id FROM topic_membership WHERE run_id = ? AND is_primary",
                                [run]).fetchall():
        unit_topic[sid2u[sid]] = tid
    is_core = np.array([u in col for u in unit_topic])
    source = np.where(is_core, "core", np.where(unit_topic == None, "noise", "non_persistent"))  # noqa: E711
    pool = ~is_core
    covered = sum(core_size[tid] for tid in tids)
    if int(w[is_core].sum()) != covered:
        raise SystemExit("core statements do not match persistent_topics sizes; inputs changed since seed_stability")
    print(f"{run}: {len(tids)} persistent topics; core {int(is_core.sum()):,} texts / {covered:,} statements; "
          f"pool {int(pool.sum()):,} texts / {int(w[pool].sum()):,} statements")

    # ---- cached soft membership of the reference seed (comparison)
    spec = chosen_runs(cfg, [f"hdbscan={params['base_run_id']}"])["hdbscan"]
    cache = ROOT / t["cache_dir"] / "seed_stability" / cache_key(units, cfg, spec)
    meta = json.loads((cache / "meta.json").read_text(encoding="utf-8"))
    if meta["run_id"] != run or json.loads((cache / "units.json").read_text(encoding="utf-8")) != units.hashes:
        raise SystemExit(f"seed_stability cache {cache} does not match {run} / current units; rerun seed_stability")
    M = np.load(cache / meta["membership"])[:, [int(tid.rsplit(":", 1)[1]) for tid in tids]]
    soft_j, soft_p = M.argmax(axis=1), M.max(axis=1)
    # Members of non-persistent topics often have ALL their soft mass on their own (excluded) topic:
    # zero on every persistent column, where argmax would silently return column 0. Undefined there.
    soft_ok = soft_p > SOFT_EPS

    # ---- cosine to core centroids
    S = X @ C.T
    core_idx = np.where(is_core)[0]
    core_j = np.array([col[unit_topic[i]] for i in core_idx])
    own = S[core_idx, core_j]
    own_by_topic = [own[core_j == j] for j in range(len(tids))]
    order = np.argsort(-S, axis=1)
    j1, j2 = order[:, 0], order[:, 1]
    s1, s2 = S[np.arange(n), j1], S[np.arange(n), j2]
    margin = s1 - s2
    agree = soft_ok & (soft_j == j1)

    assigned, thr_vec, thr = decide("global", P, MM, s1, margin, j1, own, own_by_topic)
    assigned &= pool
    below, lowm = s1 < thr, margin < MM
    reason = np.where(assigned, "assigned", np.where(below & lowm, "below_threshold+low_margin",
                                                     np.where(below, "below_threshold", "low_margin")))
    rationale = " ".join(str(fb.get("min_margin_rationale") or "").split())
    print(f"threshold: p{P} of core own-centroid cosine = {thr:.4f}; min_margin = {MM}")
    if rationale:
        print(f"min_margin rationale: {rationale}")

    # ---- counts
    print("\nCounts (statements; unique texts in parentheses)")
    rows = []
    for label, m in (("all pool", pool), ("noise", source == "noise"), ("non_persistent", source == "non_persistent")):
        a, u = m & assigned, m & ~assigned
        rows.append({"pool": label, "statements": int(w[m].sum()),
                     "assigned": f"{int(w[a].sum())} ({int(a.sum())})", "assigned_pct": pct(w[a].sum(), w[m].sum()),
                     "unassigned": f"{int(w[u].sum())} ({int(u.sum())})", "unassigned_pct": pct(w[u].sum(), w[m].sum()),
                     "soft_defined_pct": pct(w[m & soft_ok].sum(), w[m].sum()),
                     "soft_agree_assigned_pct": pct(w[a & agree].sum(), w[a & soft_ok].sum()),
                     "soft_agree_pool_pct": pct(w[m & agree].sum(), w[m & soft_ok].sum())})
    print(pd.DataFrame(rows).to_string(index=False))
    print("soft agreement = share of statements whose soft argmax (over persistent topics) equals the cosine top1, "
          "among statements where the soft argmax is defined")
    print("unassigned by reason (statements): " + ", ".join(
        f"{r} {int(w[pool & (reason == r)].sum())}" for r in ("below_threshold", "low_margin", "below_threshold+low_margin")))

    # ---- sensitivity
    sens = []
    for rule in ("global", "per_topic", "hybrid"):
        for p in fb.get("sensitivity_percentiles", [5, 10, 25]):
            for m in fb.get("sensitivity_margins", [0.0, 0.02, 0.05]):
                a, tv, g = decide(rule, p, m, s1, margin, j1, own, own_by_topic)
                a &= pool
                sens.append({
                    "rule": rule, "comparison_only": rule != "global", "core_percentile": p, "min_margin": m,
                    "threshold_global": round(g, 4),
                    "topic_thr_median": round(float(np.median([np.percentile(v, p) for v in own_by_topic])), 4),
                    "assigned_stmts": int(w[a].sum()), "assigned_pct": pct(w[a].sum(), w[pool].sum()),
                    "noise_assigned_pct": pct(w[a & (source == "noise")].sum(), w[source == "noise"].sum()),
                    "nonpers_assigned_pct": pct(w[a & (source == "non_persistent")].sum(),
                                                w[source == "non_persistent"].sum()),
                    "soft_agree_pct": pct(w[a & agree].sum(), w[a & soft_ok].sum()),
                    "configured": rule == "global" and p == P and abs(m - MM) < 1e-12})
    sens = pd.DataFrame(sens)
    print("\nSensitivity (pool statements; per_topic and hybrid are comparison only)")
    print(sens.to_string(index=False))

    # ---- per-topic growth
    fb_stmts = np.bincount(j1[assigned], weights=w[assigned], minlength=len(tids))
    per_topic = pd.DataFrame({
        "topic_id": tids, "name": [names[x] for x in tids],
        "core_size": [core_size[x] for x in tids], "core_texts": [len(v) for v in own_by_topic],
        "fallback_stmts": fb_stmts.astype(int)})
    per_topic["after_size"] = per_topic["core_size"] + per_topic["fallback_stmts"]
    per_topic["growth_pct"] = (100 * per_topic["fallback_stmts"] / per_topic["core_size"]).round(1)
    per_topic[f"own_cos_p{P}"] = [round(float(np.percentile(v, P)), 4) for v in own_by_topic]
    per_topic = per_topic.sort_values(["growth_pct", "fallback_stmts"], ascending=False)
    print(f"\nPer-topic growth (top 10 of {len(tids)}; topic sizes and centroids are not changed in the DB)")
    top = per_topic.head(10).copy()
    top["name"] = top["name"].str.slice(0, 55)
    top["topic_id"] = top["topic_id"].str.rsplit(":", n=1).str[1]
    print(top.to_string(index=False))
    print(f"topics receiving no fallback: {int((per_topic['fallback_stmts'] == 0).sum())}; "
          f"median growth {per_topic['growth_pct'].median():.1f}%")

    # ---- where non-persistent topics went
    print("\nWhere non-persistent topics went (statements; top target = most common persistent topic)")
    went = []
    for ot in sorted({x for x in unit_topic[source == "non_persistent"]}):
        m = unit_topic == ot
        a = m & assigned
        tgt = defaultdict(float)
        for i in np.where(a)[0]:
            tgt[tids[j1[i]]] += w[i]
        best = max(tgt, key=tgt.get) if tgt else None
        went.append({"topic": ot.rsplit(":", 1)[1], "name": names[ot][:40], "stmts": int(w[m].sum()),
                     "assigned": int(w[a].sum()), "assigned_pct": pct(w[a].sum(), w[m].sum()),
                     "n_targets": len(tgt), "top_target": short(best, names)[:45] if best else "",
                     "top_share_pct": pct(tgt[best], w[a].sum()) if best else float("nan")})
    print(pd.DataFrame(went).sort_values("stmts", ascending=False).to_string(index=False))

    # ---- low-margin pairs
    lm = pool & (margin < MM)
    pairs = defaultdict(lambda: [0, 0])
    for i in np.where(lm)[0]:
        key = tuple(sorted((tids[j1[i]], tids[j2[i]])))
        pairs[key][0] += int(w[i])
        pairs[key][1] += 1
    lmp = pd.DataFrame([{"topic_a": a, "name_a": names[a], "topic_b": b, "name_b": names[b],
                         "statements": s, "texts": u} for (a, b), (s, u) in pairs.items()])
    lmp = lmp.sort_values(["statements", "texts"], ascending=False).head(fb.get("lowmargin_top", 15))
    print(f"\nLow-margin pairs (margin < {MM}; {int(w[lm].sum())} pool statements, {len(pairs)} distinct pairs; "
          f"top {len(lmp)})")
    for r in lmp.itertuples():
        print(f"  {r.statements:>4} stmts ({r.texts:>3} texts)  {short(r.topic_a, names)[:50]:<50} <-> "
              f"{short(r.topic_b, names)[:50]}")

    # ---- examples
    rng = np.random.default_rng(42)
    q75 = np.percentile(s1[assigned], 75)

    def pick(mask, k=N_EXAMPLES):
        idx = np.where(mask)[0]
        return list(rng.choice(idx, min(k, len(idx)), replace=False)) if len(idx) else []

    un_by_reason = [pick(pool & (reason == r), 1) for r in ("low_margin", "below_threshold", "below_threshold+low_margin")]
    unassigned_ex = [i for g in un_by_reason for i in g]
    unassigned_ex += pick(pool & ~assigned & ~np.isin(np.arange(n), unassigned_ex), N_EXAMPLES - len(unassigned_ex))
    groups = [("ASSIGNED, CONFIDENT (top1 in top quartile of assigned)", pick(assigned & (s1 >= q75))),
              (f"ASSIGNED, NEAR THRESHOLD (top1 < {thr:.3f} + {NEAR})", pick(assigned & (s1 < thr + NEAR))),
              ("UNASSIGNED (one per reason where possible)", unassigned_ex[:N_EXAMPLES])]
    print("\nExamples")
    for title, idx in groups:
        print(f"\n  == {title}")
        for i in idx:
            src = "noise" if source[i] == "noise" else f"non_persistent: {short(unit_topic[i], names)[:50]}"
            soft = ("undefined (0 on all persistent topics)" if not soft_ok[i] else "same as top1"
                    if agree[i] else f"differs: {short(tids[soft_j[i]], names)[:45]}")
            print(f"   - {units.texts[i][:180]}\n       [{src}] {reason[i]}\n"
                  f"       top1 {s1[i]:.3f} {short(tids[j1[i]], names)[:55]}\n"
                  f"       top2 {s2[i]:.3f} {short(tids[j2[i]], names)[:55]}\n"
                  f"       margin {margin[i]:.3f}; soft argmax {soft} (p={soft_p[i]:.3f})")

    # ---- reports
    pi = np.where(pool)[0]
    pool_df = pd.DataFrame({
        "text_hash": [units.hashes[i] for i in pi], "text": [units.texts[i] for i in pi],
        "n_statements": w[pi], "source": source[pi], "original_topic_id": unit_topic[pi],
        "top1_topic_id": [tids[j] for j in j1[pi]], "top1_cosine": s1[pi].round(4),
        "top2_topic_id": [tids[j] for j in j2[pi]], "top2_cosine": s2[pi].round(4),
        "margin": margin[pi].round(4), "assigned": assigned[pi], "reason": reason[pi],
        "soft_topic_id": [tids[soft_j[i]] if soft_ok[i] else None for i in pi], "soft_prob": soft_p[pi].round(4)})
    outs = {"topics_report": per_topic, "sensitivity_report": sens, "pool_report": pool_df, "lowmargin_report": lmp}
    for key, df in outs.items():
        path = ROOT / fb[key]
        path.parent.mkdir(parents=True, exist_ok=True)
        df.insert(0, "run_id", run)
        df.to_csv(path, index=False)
    print("\nreports -> " + ", ".join(fb[k] for k in outs))

    if args.dry_run:
        print("--dry-run: no DB writes")
        return

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    wparams = json.dumps({
        "method": "cosine to stored core-only centroids of persistent topics",
        "threshold_rule": "global", "core_percentile": P, "threshold": round(float(thr), 6), "min_margin": MM,
        "min_margin_rationale": rationale or None, "reference_seed": meta["reference_seed"],
        "soft_comparison": f"argmax of seed {meta['reference_seed']} HDBSCAN soft membership over persistent "
                           "topics; NULL when all are 0"})
    rows = []
    for i in pi:
        for sid in units.copies[i]:
            rows.append((sid, run, source[i], unit_topic[i], tids[j1[i]], float(s1[i]), tids[j2[i]], float(s2[i]),
                         float(margin[i]), float(thr), float(MM), float(P), bool(assigned[i]),
                         tids[soft_j[i]] if soft_ok[i] else None, float(soft_p[i]), wparams, now))
    df = pd.DataFrame(rows, columns=["statement_id", "run_id", "source", "original_topic_id", "top1_topic_id",
                                     "top1_cosine", "top2_topic_id", "top2_cosine", "margin", "threshold",
                                     "min_margin", "core_percentile", "assigned", "soft_topic_id", "soft_prob",
                                     "params", "created_at"])
    con.execute("BEGIN")
    ensure_topic_tables(con)
    ensure_topic_persistence_table(con)
    ensure_topic_fallback_table(con)
    con.execute("DELETE FROM topic_fallback WHERE run_id = ?", [run])
    con.register("_f", df)
    con.execute(f"INSERT INTO topic_fallback ({', '.join(df.columns)}) SELECT {', '.join(df.columns)} FROM _f")
    con.unregister("_f")
    con.execute("COMMIT")
    print(f"wrote topic_fallback for {run}: {len(df):,} pool statements, {int(df['assigned'].sum()):,} assigned; "
          "view persistent_membership refreshed")


if __name__ == "__main__":
    main()
