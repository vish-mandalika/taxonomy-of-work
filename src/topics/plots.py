"""Sprint 3 figures: cluster scatter, sweep curves, topic size histograms.

    python -m src.topics.plots              # make all figures in reports/figures/
    python -m src.topics.plots --describe   # print detected tables/columns and exit

Read-only: opens the DuckDB file with read_only=True, never writes to it, and never
reruns clustering. The 2-D UMAP is a fresh fit for display only (cosine,
random_state 42); topic assignments come from the stored topic_membership rows.
Column names are detected from the schema; if detection fails, the error lists
the available columns so the candidate lists below can be adjusted.
"""
import argparse
import re
from pathlib import Path

import duckdb
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from ..config import load_config

SUMMARY = Path("reports/sprint3_summary.md")
SWEEP = Path("reports/sprint3_sweep.csv")
OUT = Path("reports/figures")
RUN_RE = re.compile(r"rules-v\d+_(?:hdbscan|kmeans)_[A-Za-z0-9_]+")
NOISE_COLOR = "#d0d0d0"


# ---------------------------------------------------------------- helpers
def pick(columns, candidates, what, required=True):
    """Return the first column whose lowercase name matches a candidate (exact, then substring)."""
    low = {c.lower(): c for c in columns}
    for cand in candidates:
        if cand in low:
            return low[cand]
    for cand in candidates:
        for lc, c in low.items():
            if cand in lc:
                return c
    if required:
        raise SystemExit(f"Could not find a column for {what}. Available: {list(columns)}")
    return None


def table_columns(con, table):
    return con.sql(f"DESCRIBE {table}").df()[["column_name", "column_type"]]


def chosen_runs():
    runs = sorted(set(RUN_RE.findall(SUMMARY.read_text(encoding="utf-8"))))
    hdb = [r for r in runs if "_hdbscan_" in r]
    km = [r for r in runs if "_kmeans_" in r]
    if not hdb or not km:
        raise SystemExit(f"Could not find both final run IDs in {SUMMARY}. Found: {runs}")
    # The summary's results table lists the final runs first; shortlist/sweep IDs may also appear.
    text = SUMMARY.read_text(encoding="utf-8")
    first = lambda ids: min(ids, key=text.index)
    return {"hdbscan": first(hdb), "kmeans": first(km)}


def distinct_colors(n, seed=0):
    """n visually distinct colors (golden-ratio hue spacing, varied lightness)."""
    import colorsys
    rng = np.random.default_rng(seed)
    hues = (np.arange(n) * 0.618033988749895) % 1.0
    return [colorsys.hls_to_rgb(h, 0.45 + 0.15 * (i % 3) / 2, 0.75 + 0.2 * rng.random())
            for i, h in enumerate(hues)]


# ---------------------------------------------------------------- loading
def load_embeddings(con):
    cols = table_columns(con, "statement_embeddings")
    names = list(cols["column_name"])
    sid = pick(names, ["statement_id"], "statement id in statement_embeddings")
    vec_cols = [r.column_name for r in cols.itertuples() if "[" in r.column_type]
    if not vec_cols:
        raise SystemExit(f"No vector (LIST/ARRAY) column in statement_embeddings. Columns: {names}")
    vec = pick(vec_cols, ["embedding", "vector", "vec"], "embedding vector", required=False) or vec_cols[0]
    df = con.sql(f"SELECT {sid} AS statement_id, {vec} AS v FROM statement_embeddings").df()
    X = np.vstack(df["v"].to_numpy()).astype(np.float32)
    return df["statement_id"].to_numpy(), X


def load_primary(con, run_id):
    """statement_id -> primary topic_id for one run (missing = HDBSCAN noise)."""
    names = list(table_columns(con, "topic_membership")["column_name"])
    run = pick(names, ["run_id"], "run_id in topic_membership")
    sid = pick(names, ["statement_id"], "statement_id in topic_membership")
    tid = pick(names, ["topic_id"], "topic_id in topic_membership")
    flag = pick(names, ["is_primary", "primary"], "primary flag", required=False)
    rank = pick(names, ["rank", "membership_rank"], "rank", required=False)
    strength = pick(names, ["strength", "score", "prob"], "strength", required=False)
    if flag:
        where = f"AND {flag}"
    elif rank:
        where = f"AND {rank} = 1"
    else:
        where = ""
    df = con.sql(f"SELECT {sid} AS statement_id, {tid} AS topic_id"
                 f"{', ' + strength + ' AS s' if strength else ''} "
                 f"FROM topic_membership WHERE {run} = ? {where}", params=[run_id]).df()
    if not where and strength:  # no flag or rank: take the strongest membership
        df = df.sort_values("s", ascending=False)
    return df.drop_duplicates("statement_id").set_index("statement_id")["topic_id"]


def load_topics(con, run_id):
    names = list(table_columns(con, "topics")["column_name"])
    run = pick(names, ["run_id"], "run_id in topics")
    tid = pick(names, ["topic_id"], "topic_id in topics")
    name = pick(names, ["name", "label"], "topic name", required=False)
    size = pick(names, ["size", "n_statements"], "topic size", required=False)
    sel = f"{tid} AS topic_id{', ' + name + ' AS name' if name else ''}{', ' + size + ' AS size' if size else ''}"
    return con.sql(f"SELECT {sel} FROM topics WHERE {run} = ?", params=[run_id]).df()


# ---------------------------------------------------------------- figures
def scatter(xy, labels, topics, run_id, path, annotate=12):
    fig, ax = plt.subplots(figsize=(11, 8))
    noise = pd.isna(labels)
    ax.scatter(xy[noise, 0], xy[noise, 1], s=4, c=NOISE_COLOR, label=f"noise ({noise.sum()})", zorder=1)
    ids = sorted(pd.unique(labels[~noise]))
    colors = dict(zip(ids, distinct_colors(len(ids))))
    ax.scatter(xy[~noise, 0], xy[~noise, 1], s=6, c=[colors[t] for t in labels[~noise]], zorder=2)
    # Label the largest topics at their median position.
    names = dict(zip(topics["topic_id"], topics["name"])) if "name" in topics else {}
    counts = pd.Series(labels[~noise]).value_counts()
    for t in counts.index[:annotate]:
        m = labels == t
        x, y = np.median(xy[m, 0]), np.median(xy[m, 1])
        text = str(names.get(t, t))[:28]
        ax.annotate(text, (x, y), fontsize=7, ha="center",
                    bbox=dict(boxstyle="round,pad=0.2", fc="white", alpha=0.75, lw=0))
    ax.set_title(f"{run_id}: {len(ids)} topics, primary topic per unique statement\n"
                 "(2-D UMAP fit for display only; clustering used the stored 10-D runs)")
    ax.set_xticks([]); ax.set_yticks([])
    if noise.any():
        ax.legend(loc="lower right", markerscale=3, frameon=False)
    fig.tight_layout(); fig.savefig(path, dpi=150); plt.close(fig)


def sweep_curves(chosen):
    """Uses the columns written by src.topics.sweep (see reports/sprint3_sweep.csv)."""
    sw = pd.read_csv(SWEEP)
    needed = ["run_id", "method", "space", "umap_n_components", "umap_n_neighbors",
              "min_cluster_size", "min_samples", "k", "n_clusters",
              "noise_pct_statements", "silhouette", "stability_ari"]
    missing = [c for c in needed if c not in sw.columns]
    if missing:
        raise SystemExit(f"{SWEEP} is missing columns {missing}. Has: {list(sw.columns)}")

    def space_label(r):
        if r["space"] != "umap":
            return "raw space"
        return f"UMAP {int(r['umap_n_components'])}-d, n={int(r['umap_n_neighbors'])}"

    sw["series"] = sw.apply(space_label, axis=1)
    note = ("Sweep values. The final K-means run was later reassigned to raw-space centroids, "
            "so its stored silhouette/ARI differ (see sprint3_summary.md).")

    km = sw[sw["method"] == "kmeans"].sort_values("k")
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.4))
    for metric, ax, label in [("silhouette", axes[0], "Silhouette (cosine)"),
                              ("stability_ari", axes[1], "Stability (mean pairwise ARI)")]:
        for name, g in km.groupby("series"):
            ax.plot(g["k"], g[metric], marker="o", ms=3, label=name)
        c = km[km["run_id"] == chosen["kmeans"]]
        ax.scatter(c["k"], c[metric], s=220, marker="*", c="red", zorder=5, label="chosen")
        ax.set_xlabel("k"); ax.set_ylabel(label); ax.grid(alpha=0.3)
    axes[1].axhline(0.6, color="gray", ls=":", lw=1)
    axes[0].legend(fontsize=8, frameon=False)
    fig.suptitle(f"K-means sweep (chosen: {chosen['kmeans']})")
    fig.text(0.5, 0.005, note, ha="center", fontsize=7, color="gray")
    fig.tight_layout(rect=(0, 0.03, 1, 1)); fig.savefig(OUT / "sweep_kmeans.png", dpi=150); plt.close(fig)

    hd = sw[sw["method"] == "hdbscan"].copy().sort_values("min_cluster_size")
    hd["ms"] = hd["min_samples"].astype(str).str.lstrip("=")
    spaces = sorted(hd["series"].unique())
    colors = dict(zip(spaces, plt.cm.tab10.colors))
    styles = dict(zip(sorted(hd["ms"].unique()), ["-", "--", ":", "-."]))
    mcs_values = sorted(hd["min_cluster_size"].unique())
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8))
    for metric, ax, label in [("noise_pct_statements", axes[0], "Noise (% of statements)"),
                              ("n_clusters", axes[1], "Number of clusters")]:
        for (space, ms), g in hd.groupby(["series", "ms"]):
            ax.plot(g["min_cluster_size"], g[metric], marker="o", ms=3, lw=1.2,
                    color=colors[space], ls=styles[ms])
        c = hd[hd["run_id"] == chosen["hdbscan"]]
        ax.scatter(c["min_cluster_size"], c[metric], s=220, marker="*", c="red", zorder=5)
        ax.set_xticks(mcs_values); ax.set_xlabel("min_cluster_size")
        ax.set_ylabel(label); ax.grid(alpha=0.3)
    axes[0].axhline(30, color="gray", ls=":", lw=1)      # noise filter used in selection
    axes[1].axhspan(15, 100, color="green", alpha=0.06)  # 15-100 topic filter
    from matplotlib.lines import Line2D
    handles = ([Line2D([], [], color=colors[s], lw=2, label=s) for s in spaces]
               + [Line2D([], [], color="black", ls=styles[m], label=f"min_samples = {m}") for m in styles]
               + [Line2D([], [], marker="*", color="red", ls="", ms=12, label="chosen")])
    fig.legend(handles=handles, loc="lower center", ncol=4, fontsize=8, frameon=False)
    fig.suptitle(f"HDBSCAN sweep (chosen: {chosen['hdbscan']})\n"
                 "dotted line: 30% noise filter; shaded band: 15-100 topics", fontsize=11)
    fig.tight_layout(rect=(0, 0.13, 1, 1)); fig.savefig(OUT / "sweep_hdbscan.png", dpi=150); plt.close(fig)


def size_histograms(con, chosen):
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.2))
    for ax, (method, run_id) in zip(axes, chosen.items()):
        t = load_topics(con, run_id)
        if "size" in t:
            sizes = t["size"]
        else:
            sizes = load_primary(con, run_id).value_counts()
        ax.hist(sizes, bins=25)
        ax.axvline(np.median(sizes), color="red", ls="--", label=f"median {np.median(sizes):.0f}")
        ax.set_title(f"{method}: {len(sizes)} topics"); ax.set_xlabel("Statements per topic")
        ax.set_ylabel("Topics"); ax.legend(frameon=False); ax.grid(alpha=0.3)
    fig.suptitle("Topic size distribution, final runs")
    fig.tight_layout(); fig.savefig(OUT / "topic_sizes.png", dpi=150); plt.close(fig)


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--describe", action="store_true", help="print detected schema and exit")
    args = ap.parse_args()

    cfg = load_config(args.config)
    con = duckdb.connect(cfg["db_path"], read_only=True)
    chosen = chosen_runs()

    if args.describe:
        print("Final runs:", chosen)
        for t in ["statement_embeddings", "topic_membership", "topics"]:
            print(f"\n{t}:\n{table_columns(con, t).to_string(index=False)}")
        print(f"\n{SWEEP} columns: {list(pd.read_csv(SWEEP, nrows=1).columns)}")
        return

    OUT.mkdir(parents=True, exist_ok=True)

    print("Sweep curves ...")
    sweep_curves(chosen)
    print("Topic size histograms ...")
    size_histograms(con, chosen)

    print("2-D UMAP for display (cosine, random_state=42) ...")
    import umap
    sids, X = load_embeddings(con)
    xy = umap.UMAP(n_components=2, metric="cosine", random_state=42).fit_transform(X)
    for method, run_id in chosen.items():
        prim = load_primary(con, run_id)
        labels = pd.Series(sids).map(prim).to_numpy(dtype=object)
        labels = np.array([np.nan if pd.isna(v) else v for v in labels], dtype=object)
        scatter(xy, labels, load_topics(con, run_id), run_id, OUT / f"scatter_{method}.png")

    con.close()
    print(f"Saved: {', '.join(sorted(p.name for p in OUT.glob('*.png')))} -> {OUT}/")


if __name__ == "__main__":
    main()