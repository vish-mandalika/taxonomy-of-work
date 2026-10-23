"""Sweep HDBSCAN (on UMAP) and K-means (raw + UMAP) over topics.* settings.

  python -m src.topics.sweep
Writes one metrics row per run to topics.sweep_report and a shortlist with sample
topics to topics.shortlist_report. Does not write topics/topic_membership.

Metrics (on unique texts): clusters, noise %, largest cluster %, cosine silhouette in
the raw embedding space (noise excluded), and stability = mean/min pairwise ARI
(K-means: init seeds; HDBSCAN: random subsamples, shared non-noise points).
"""
import csv
import math
import random
import time
from pathlib import Path

import numpy as np

from src.config import load_config
from src.db import connect
from src.topics.common import (ROOT, centroids, ctfidf_keywords, load_units, main_labels, pairwise_ari,
                               representatives, run_specs, silhouette_raw, stability_runs, umap_seed_runs)

FIELDS = ["run_id", "method", "space", "umap_n_components", "umap_n_neighbors", "min_cluster_size",
          "min_samples", "k", "n_units", "n_clusters", "noise_pct", "noise_pct_statements",
          "largest_pct", "silhouette", "stability_ari", "stability_ari_min", "seconds"]


def evaluate(spec, units, cfg):
    X, n = units.X, len(units.X)
    start = time.time()
    labels = main_labels(spec, X, cfg, reassign=False)[0]  # the sweep ranks runs as fitted
    ari_mean, ari_min = pairwise_ari(stability_runs(spec, X, cfg, reassign=False))
    assigned = labels >= 0
    sizes = np.bincount(labels[assigned]) if assigned.any() else np.array([0])
    w = units.weights
    u = spec["umap"] or {}
    row = {
        "run_id": spec["run_id"], "method": spec["method"], "space": spec["space"],
        "umap_n_components": u.get("n_components"), "umap_n_neighbors": u.get("n_neighbors"),
        "min_cluster_size": spec.get("min_cluster_size"),
        "min_samples": ("=mcs" if spec.get("min_samples") is None else spec["min_samples"])
        if spec["method"] == "hdbscan" else None,
        "k": spec.get("k"), "n_units": n, "n_clusters": int((sizes > 0).sum()),
        "noise_pct": round(100 * (1 - assigned.mean()), 2),
        "noise_pct_statements": round(100 * w[~assigned].sum() / w.sum(), 2),
        "largest_pct": round(100 * sizes.max() / max(assigned.sum(), 1), 2),
        "silhouette": round(silhouette_raw(X, labels), 4),
        "stability_ari": round(ari_mean, 4), "stability_ari_min": round(ari_min, 4),
        "seconds": round(time.time() - start, 1),
    }
    return row, labels


def select(rows, method, sel):
    """Filter by the selection rules, rank by silhouette; ties (within silhouette_tie of the
    best) go to more clusters, i.e. finer leaf topics. Returns (shortlist, pick)."""
    ok = [r for r in rows if r["method"] == method
          and not math.isnan(r["silhouette"]) and not math.isnan(r["stability_ari"])
          and r["stability_ari"] >= sel["min_stability"]
          and r["largest_pct"] <= sel["max_largest_pct"]
          and sel["min_clusters"] <= r["n_clusters"] <= sel["max_clusters"]
          and (method != "hdbscan" or r["noise_pct"] <= sel["max_noise_pct"])]
    if not ok:
        return [], None
    ranked = sorted(ok, key=lambda r: (-r["silhouette"], r["run_id"]))
    best = ranked[0]["silhouette"]
    tied = [r for r in ranked if r["silhouette"] >= best - sel["silhouette_tie"]]
    pick = max(tied, key=lambda r: (r["n_clusters"], -r["noise_pct"]))
    shortlist = ranked[:sel["shortlist"]]
    if pick not in shortlist:
        shortlist.append(pick)
    return shortlist, pick


def describe(row, labels, units, cfg, pick):
    """Markdown block: metrics + 5 random topics with keywords and 3 central examples."""
    t = cfg["topics"]
    X, texts, w = units.X, units.texts, units.weights
    K = labels.max() + 1
    kw = ctfidf_keywords(texts, labels, t["top_keywords"])
    C = centroids(X, labels)
    sizes = [int(w[labels == c].sum()) for c in range(K)]
    lines = [f"### `{row['run_id']}`{'  ← rule pick' if row is pick else ''}",
             f"clusters **{row['n_clusters']}** | noise **{row['noise_pct']}%** of texts "
             f"({row['noise_pct_statements']}% of statements) | silhouette {row['silhouette']} | "
             f"stability ARI {row['stability_ari']} (min {row['stability_ari_min']}) | "
             f"largest {row['largest_pct']}% | median topic size {int(np.median(sizes))} statements", ""]
    for c in sorted(random.Random(t["random_state"]).sample(range(K), min(5, K))):
        lines.append(f"- **{c:03d}** ({sizes[c]} stmts): {', '.join(kw[c])}")
        for i in representatives(X, labels, C, c):
            lines.append(f"    - {texts[i][:150]}")
    return lines


def main():
    cfg = load_config()
    t = cfg["topics"]
    con = connect(cfg)
    units = load_units(con, cfg)
    norms = np.linalg.norm(units.X, axis=1)
    print(f"{len(units.hashes):,} unique texts from {sum(map(len, units.copies)):,} statements "
          f"(norms {norms.min():.4f}-{norms.max():.4f})")

    specs = run_specs(cfg)
    print(f"{len(specs)} runs: {sum(s['method'] == 'hdbscan' for s in specs)} HDBSCAN, "
          f"{sum(s['method'] == 'kmeans' for s in specs)} K-means")
    rows, labels = [], {}
    for i, spec in enumerate(specs, 1):
        row, lab = evaluate(spec, units, cfg)
        rows.append(row)
        labels[spec["run_id"]] = lab
        print(f"  [{i:>2}/{len(specs)}] {row['run_id']:<40} clusters {row['n_clusters']:>4}  "
              f"noise {row['noise_pct']:>5}%  sil {row['silhouette']:>7}  ari {row['stability_ari']:>6}  "
              f"largest {row['largest_pct']:>5}%  {row['seconds']}s")

    out = ROOT / t["sweep_report"]
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    print(f"\nwrote {len(rows)} rows -> {t['sweep_report']}")

    sel = t["selection"]
    md = ["# Sprint 3 clustering shortlist", "",
          f"Input: {t['input']}, {len(units.hashes):,} unique texts / {sum(map(len, units.copies)):,} statements. "
          f"Filters: stability ≥ {sel['min_stability']}, largest ≤ {sel['max_largest_pct']}%, "
          f"{sel['min_clusters']}–{sel['max_clusters']} clusters, HDBSCAN noise ≤ {sel['max_noise_pct']}%. "
          f"Ranked by silhouette; ties within {sel['silhouette_tie']} go to more clusters.", ""]
    by_id = {s["run_id"]: s for s in specs}
    for method in ("hdbscan", "kmeans"):
        n_ok = len(select(rows, method, {**sel, "shortlist": 10 ** 6})[0])
        shortlist, pick = select(rows, method, sel)
        md += [f"## {method}: {n_ok} of {sum(r['method'] == method for r in rows)} runs pass the filters", ""]
        if not shortlist:
            md += ["**No run passes the filters.**", ""]
            continue
        for row in shortlist:
            md += describe(row, labels[row["run_id"]], units, cfg, pick) + [""]
        spec = by_id[pick["run_id"]]
        if spec["space"] == "umap":  # does the pick survive a different UMAP seed?
            m, lo = pairwise_ari(umap_seed_runs(spec, units.X, labels[pick["run_id"]], cfg, reassign=False))
            md += [f"UMAP seed sensitivity for the pick (random_state 42 + seeds {t['stability']['seeds']}): "
                   f"mean ARI {m:.3f}, min {lo:.3f}", ""]
    report = ROOT / t["shortlist_report"]
    report.write_text("\n".join(md), encoding="utf-8")
    print(f"wrote shortlist -> {t['shortlist_report']}\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
