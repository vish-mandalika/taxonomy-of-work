"""Secondary-topic scores and the final topics / topic_membership rows.

  python -m src.topics.finalize --scores        # distributions + candidate thresholds, no writes
  python -m src.topics.finalize                 # write topics + topic_membership
  ... --run kmeans=RUN_ID --run hdbscan=RUN_ID  # override topics.chosen

Primary topic = K-means label / HDBSCAN hard label. Secondary = the best other topic, kept when
  K-means: cosine gap (primary centroid sim - second-best sim) <= topics.secondary.kmeans_max_gap
  HDBSCAN: second-best / primary soft membership >= topics.secondary.hdbscan_min_ratio
Clustering is on unique texts; every statement sharing a text gets the same rows.
"""
import argparse
import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from src.config import load_config
from src.db import connect, ensure_topic_tables
from src.topics.common import (ROOT, centroids, closer_to_other, ctfidf_keywords, load_units, main_labels,
                               pairwise_ari, run_specs, silhouette_raw, spec_params, stability_runs, text_key,
                               umap_seed_runs, verb_counts_by_text)

THRESHOLD_KEY = {"kmeans": "kmeans_max_gap", "hdbscan": "hdbscan_min_ratio"}


def chosen_runs(cfg, overrides):
    runs = {m: r for m, r in cfg["topics"]["chosen"].items() if r}
    for o in overrides or []:
        method, run_id = o.split("=", 1)
        runs[method] = run_id
    if not runs:
        raise SystemExit("no runs chosen: set topics.chosen in config.yaml or pass --run METHOD=RUN_ID")
    specs = {s["run_id"]: s for s in run_specs(cfg)}
    for method, run_id in runs.items():
        if run_id not in specs or specs[run_id]["method"] != method:
            raise SystemExit(f"{run_id} is not a {method} run in the current sweep settings")
    return {m: specs[r] for m, r in runs.items()}


def scores(spec, units, cfg):
    """Primary/second-best topic and strengths per unit. `score` is the gap (K-means, small =
    ambiguous) or the ratio (HDBSCAN, large = ambiguous); NaN for HDBSCAN noise."""
    X = units.X
    labels, model, moved = main_labels(spec, X, cfg)
    C = centroids(X, labels)
    n, rows = len(X), np.arange(len(X))
    assigned = labels >= 0
    if spec["method"] == "kmeans":
        M = X @ C.T                                   # cosine similarity to each centroid
    else:
        import hdbscan
        M = hdbscan.all_points_membership_vectors(model)
    s1 = np.full(n, np.nan)
    s1[assigned] = M[rows[assigned], labels[assigned]]
    other = M.copy()
    other[rows[assigned], labels[assigned]] = -np.inf
    j2, s2 = other.argmax(axis=1), other.max(axis=1)
    if spec["method"] == "kmeans":
        score = s1 - s2
    else:
        score = np.where(assigned & (s1 > 0), s2 / np.where(s1 > 0, s1, 1), np.nan)
    return {"labels": labels, "C": C, "s1": s1, "s2": s2, "j2": j2, "score": score, "assigned": assigned,
            "moved": moved}


def final_metrics(spec, sc, units, cfg):
    """Metrics on the labels as stored (after K-means reassignment, if enabled)."""
    X, labels, w = units.X, sc["labels"], units.weights
    a = sc["assigned"]
    stab, stab_min = pairwise_ari(stability_runs(spec, X, cfg))
    useed, useed_min = pairwise_ari(umap_seed_runs(spec, X, labels, cfg)) if spec["space"] == "umap" else (None, None)
    sizes = [int(w[labels == c].sum()) for c in range(labels.max() + 1)]
    closer = closer_to_other(X, labels, sc["C"])
    return {
        "run_id": spec["run_id"], "method": spec["method"], "n_clusters": len(sizes),
        "assigned_texts": int(a.sum()), "assigned_statements": int(w[a].sum()),
        "noise_pct_texts": round(100 * (~a).mean(), 2), "noise_pct_statements": round(100 * w[~a].sum() / w.sum(), 2),
        "largest_pct": round(100 * max(sizes) / w[a].sum(), 2), "median_topic_size": int(np.median(sizes)),
        "silhouette": round(silhouette_raw(X, labels), 4),
        "stability_ari": round(stab, 4), "stability_ari_min": round(stab_min, 4),
        "umap_seed_ari": None if useed is None else round(useed, 4),
        "umap_seed_ari_min": None if useed_min is None else round(useed_min, 4),
        "texts_moved": sc["moved"], "closer_to_other_texts": closer,
        "closer_to_other_pct": round(100 * closer / a.sum(), 2),
    }


def secondary_mask(method, score, threshold):
    with np.errstate(invalid="ignore"):
        return score <= threshold if method == "kmeans" else score >= threshold


def print_scores(method, spec, sc, units, multi, cfg):
    a = sc["assigned"]
    s = sc["score"][a]
    w = units.weights[a]
    name = "gap = sim(primary) - sim(2nd best); small = close to another topic" if method == "kmeans" \
        else "ratio = p(2nd best) / p(primary); large = close to another topic"
    print(f"\n===== {method}: {spec['run_id']} =====\n{name}")
    print(f"assigned: {a.sum():,} unique texts / {w.sum():,} statements "
          f"(noise: {(~a).sum():,} texts / {units.weights[~a].sum():,} statements)")
    if method == "kmeans":
        print(f"units whose own centroid is not the most similar (gap < 0): {(s < 0).sum()}")
        shown = s
    else:  # p(primary) can be ~0, so the ratio is unbounded; display is clipped at 1.5
        print(f"units whose 2nd-best soft membership beats the hard label (ratio > 1): {(s > 1).sum()}; "
              f"ratio > 1.5 (shown in the last bin): {(s > 1.5).sum()}")
        shown = np.minimum(s, 1.5)
    pct = [1, 5, 10, 15, 20, 25, 50, 75, 90, 95, 99]
    print("percentiles: " + "  ".join(f"p{p}={v:.3f}" if v < 10 else f"p{p}>10"
                                      for p, v in zip(pct, np.percentile(s, pct))))
    hist, edges = np.histogram(shown, bins=20 if method == "kmeans" else 30)
    top = hist.max()
    for h, lo, hi in zip(hist, edges[:-1], edges[1:]):
        print(f"  {lo:>7.3f} .. {hi:>7.3f} | {'#' * round(40 * h / top):<40} {h}")

    m = multi[a]
    known = ~np.isnan(m)
    print(f"multi-verb (2+ verbs) statements among assigned: "
          f"{int(w[known & (m == 1)].sum()):,} of {int(w[known].sum()):,}")
    side = (5, 10, 15, 20, 25) if method == "kmeans" else (95, 90, 85, 80, 75)
    print(f"\n  {'threshold':>10}  {'texts':>6}  {'stmts':>6}  {'% stmts':>8}  {'multi-verb %':>13}  {'single-verb %':>14}")
    for p in side:
        thr = float(np.percentile(s, p))
        sec = secondary_mask(method, s, thr)
        rate = lambda g: 100 * w[sec & known & g].sum() / max(w[known & g].sum(), 1)
        print(f"  {('<=' if method == 'kmeans' else '>=') + f'{thr:.3f}':>10}  {sec.sum():>6}  "
              f"{w[sec].sum():>6}  {100 * w[sec].sum() / w.sum():>7.1f}%  "
              f"{rate(m == 1):>12.1f}%  {rate(m == 0):>13.1f}%")


def examples(method, sc, units, kw, threshold, n=6, seed=42):
    """A few statements that would get a secondary at this threshold."""
    a = sc["assigned"]
    sec = np.where(a & secondary_mask(method, sc["score"], threshold))[0]
    rng = np.random.default_rng(seed)
    for i in sorted(rng.choice(sec, min(n, len(sec)), replace=False)):
        l1, l2 = sc["labels"][i], sc["j2"][i]
        print(f"   [{sc['score'][i]:.3f}] {units.texts[i][:110]}\n"
              f"        primary {l1:03d}: {', '.join(kw[l1][:4])}\n        second  {l2:03d}: {', '.join(kw[l2][:4])}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scores", action="store_true", help="print distributions only; no writes")
    ap.add_argument("--run", action="append", help="METHOD=RUN_ID, overrides topics.chosen")
    args = ap.parse_args()
    cfg = load_config()
    t = cfg["topics"]
    con = connect(cfg)
    units = load_units(con, cfg)
    vc = verb_counts_by_text(con, cfg) or {}
    multi = np.array([np.nan if text_key(x) not in vc else float(vc[text_key(x)] >= 2) for x in units.texts])
    runs = chosen_runs(cfg, args.run)

    results = {}
    for method, spec in runs.items():
        sc = scores(spec, units, cfg)
        kw = ctfidf_keywords(units.texts, sc["labels"], t["top_keywords"])
        results[method] = (spec, sc, kw)
        if args.scores:
            print(f"\n{method}: texts moved by reassignment {sc['moved']}; assigned texts closer to another "
                  f"topic's centroid (raw space) {closer_to_other(units.X, sc['labels'], sc['C'])}")
            print_scores(method, spec, sc, units, multi, cfg)
            mid = float(np.percentile(sc["score"][sc["assigned"]], 15 if method == "kmeans" else 85))
            print(f"\n  examples that get a secondary at the 15%-ish threshold ({mid:.3f}):")
            examples(method, sc, units, kw, mid)
    if args.scores:
        return

    missing = [THRESHOLD_KEY[m] for m in runs if t["secondary"].get(THRESHOLD_KEY[m]) is None]
    if missing:
        raise SystemExit(f"set topics.secondary.{', '.join(missing)} in config.yaml first (see --scores)")

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    metrics = {m: final_metrics(spec, sc, units, cfg) for m, (spec, sc, _) in results.items()}
    con.execute("BEGIN")
    ensure_topic_tables(con)
    for method, (spec, sc, kw) in results.items():
        run_id, thr = spec["run_id"], t["secondary"][THRESHOLD_KEY[method]]
        labels, w = sc["labels"], units.weights
        params = {**spec_params(cfg, spec), "secondary": {THRESHOLD_KEY[method]: thr}}
        K = labels.max() + 1
        tid = lambda c: f"{run_id}:{c:03d}"
        topics = pd.DataFrame({
            "topic_id": [tid(c) for c in range(K)], "run_id": run_id, "method": method,
            "params": json.dumps(params), "name": [", ".join(kw[c]) for c in range(K)], "description": None,
            "size": [int(w[labels == c].sum()) for c in range(K)],
            "centroid": [sc["C"][c].tolist() for c in range(K)], "created_at": now})
        sec = sc["assigned"] & secondary_mask(method, sc["score"], thr)
        mem = []
        for i in np.where(sc["assigned"])[0]:
            for sid in units.copies[i]:
                mem.append((sid, tid(labels[i]), run_id, float(sc["s1"][i]), True))
                if sec[i]:
                    mem.append((sid, tid(sc["j2"][i]), run_id, float(sc["s2"][i]), False))
        mem = pd.DataFrame(mem, columns=["statement_id", "topic_id", "run_id", "strength", "is_primary"])
        con.execute("DELETE FROM topic_membership WHERE run_id = ?", [run_id])
        con.execute("DELETE FROM topics WHERE run_id = ?", [run_id])
        con.register("_t", topics)
        con.execute("""INSERT INTO topics SELECT topic_id, run_id, method, params::JSON, name, description,
                       size, centroid::FLOAT[], created_at FROM _t""")
        con.register("_m", mem)
        con.execute("INSERT INTO topic_membership SELECT * FROM _m")
        con.unregister("_t")
        con.unregister("_m")

        a, m = sc["assigned"], multi
        known = ~np.isnan(m)
        rate = lambda g: round(100 * w[sec & known & g].sum() / max(w[a & known & g].sum(), 1), 1)
        metrics[method].update({
            "secondary_threshold": thr, "secondary_statements": int(w[sec].sum()),
            "secondary_pct": round(100 * w[sec].sum() / w[a].sum(), 1),
            "secondary_multi_verb_pct": rate(m == 1), "secondary_single_verb_pct": rate(m == 0),
            "membership_rows": len(mem)})
    con.execute("COMMIT")

    table = pd.DataFrame(metrics.values()).set_index("run_id").T
    out = ROOT / t["final_report"]
    table.to_csv(out)
    print(f"final metrics (labels as stored) -> {t['final_report']}\n{table.to_string()}")


if __name__ == "__main__":
    main()
