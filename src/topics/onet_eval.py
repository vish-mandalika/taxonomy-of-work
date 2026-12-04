"""Sprint 4: evaluate leaf topics against O*NET (Section A reference standard).

    python -m src.topics.onet_eval --describe   # check files/tables are found, then exit
    python -m src.topics.onet_eval              # run the evaluation for both final runs

Reads the DuckDB file read-only and the O*NET files in config reference.onet_dir (src/reference.py). Never writes
to the database. O*NET task embeddings are cached in data/cache/ so re-runs are fast.

How each O*NET task gets a Generalized Work Activity (GWA):
    Task Statements -> Tasks to DWAs -> DWA Reference (Element ID / Element Name = GWA).
A task linked to several DWAs takes its most common GWA.

Metrics (per run; leaf topics = stored primary topics, HDBSCAN noise excluded):
  * Statement match: each unique statement's nearest O*NET task (cosine) and that task's GWA.
  * Topic GWA: the most common GWA among a topic's statements.
  * Purity: share of a topic's statements whose matched GWA is the topic GWA
    (reported per topic and as a statement-weighted mean).
  * GWA coverage: share of all GWAs that are the topic GWA of at least one topic.
  * Nearest-neighbor agreement: share of topics whose centroid's nearest O*NET task
    has the same GWA as the topic GWA (centroid view vs member view agree).
  * Recognised share: share of statements whose nearest O*NET task has cosine >= --min-sim.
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
from ..reference import DOWNLOADS, ENV, reference_dir
from .plots import chosen_runs, load_embeddings, load_primary, load_topics

CACHE = Path("data/cache")
OUT = Path("reports")
FIG = OUT / "figures"


# ---------------------------------------------------------------- O*NET files
def find_file(*keywords):
    """Find an O*NET file by any of several names (O*NET renames files between releases),
    e.g. 'DWA Reference' (older) or 'GWAs to IWAs to DWAs' (31.0)."""
    norm = lambda x: re.sub(r"[^a-z0-9]", "", x.lower())
    onet_dir = reference_dir(load_config(), "onet")
    files = [p for p in onet_dir.rglob("*") if p.suffix.lower() in (".txt", ".csv", ".xlsx", ".tsv")]
    for keyword in keywords:
        key = norm(keyword)
        hits = [p for p in files if norm(p.stem) == key] or [p for p in files if key in norm(p.stem)]
        if hits:
            return sorted(hits, key=lambda p: (p.suffix.lower() != ".txt", len(p.name)))[0]
    raise SystemExit(f"No O*NET file matching {keywords} under {onet_dir}/.\nDownload: {DOWNLOADS['onet']}\n"
                     f"Put the files there or set {ENV['onet']} (README: 'Get the reference data').")


def read_any(path):
    if path.suffix.lower() == ".xlsx":
        return pd.read_excel(path, dtype=str)
    sep = "," if path.suffix.lower() == ".csv" else "\t"
    return pd.read_csv(path, sep=sep, dtype=str, encoding="utf-8", encoding_errors="replace")


def col(df, *names):
    norm = {re.sub(r"[^a-z]", "", c.lower()): c for c in df.columns}
    for n in names:
        k = re.sub(r"[^a-z]", "", n.lower())
        if k in norm:
            return norm[k]
    raise SystemExit(f"Missing column {names} in O*NET file. Has: {list(df.columns)}")


def load_onet():
    tasks = read_any(find_file("Task Statements"))
    t2d = read_any(find_file("Tasks to DWAs"))
    dref = read_any(find_file("DWA Reference", "GWAs to IWAs to DWAs"))
    tasks = tasks.rename(columns={col(tasks, "Task ID"): "task_id", col(tasks, "Task"): "task",
                                  col(tasks, "O*NET-SOC Code"): "soc"})
    t2d = t2d.rename(columns={col(t2d, "Task ID"): "task_id", col(t2d, "DWA ID", "DWA Element ID"): "dwa_id"})
    dref = dref.rename(columns={col(dref, "Element ID", "GWA Element ID", "GWA ID", "Work Activity ID"): "gwa_id",
                                col(dref, "Element Name", "GWA Element Name", "GWA Title", "GWA Name", "Work Activity"): "gwa",
                                col(dref, "DWA ID", "DWA Element ID"): "dwa_id"})
    tasks = tasks[["task_id", "soc", "task"]].dropna(subset=["task"]).drop_duplicates("task_id")
    link = t2d[["task_id", "dwa_id"]].merge(dref[["dwa_id", "gwa_id", "gwa"]].drop_duplicates("dwa_id"), on="dwa_id")
    # one GWA per task: its most common GWA across linked DWAs
    task_gwa = (link.groupby(["task_id", "gwa_id", "gwa"]).size().reset_index(name="n")
                .sort_values(["task_id", "n"], ascending=[True, False]).drop_duplicates("task_id"))
    tasks = tasks.merge(task_gwa[["task_id", "gwa_id", "gwa"]], on="task_id", how="left")
    gwa_names = dref[["gwa_id", "gwa"]].drop_duplicates("gwa_id").set_index("gwa_id")["gwa"]
    return tasks.reset_index(drop=True), gwa_names


def embed_onet(tasks, model_name):
    CACHE.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r"[^A-Za-z0-9]+", "_", model_name)
    path = CACHE / f"onet_tasks_{safe}_{len(tasks)}.npy"
    if path.exists():
        print(f"  using cached O*NET embeddings: {path}")
        return np.load(path)
    from sentence_transformers import SentenceTransformer
    print(f"  embedding {len(tasks):,} O*NET tasks with {model_name} (first run only, a few minutes) ...")
    model = SentenceTransformer(model_name)
    T = model.encode(tasks["task"].tolist(), batch_size=128, normalize_embeddings=True,
                     show_progress_bar=True).astype(np.float32)
    np.save(path, T)
    return T


# ---------------------------------------------------------------- core metrics
def nearest(A, B, chunk=512):
    """For each row of A, the index and cosine of its nearest row in B (rows unit length)."""
    idx = np.empty(len(A), dtype=np.int64); sim = np.empty(len(A), dtype=np.float32)
    for i in range(0, len(A), chunk):
        S = A[i:i + chunk] @ B.T
        j = S.argmax(1); idx[i:i + chunk] = j; sim[i:i + chunk] = S[np.arange(len(j)), j]
    return idx, sim


def evaluate(X, labels, T, task_gwa, gwa_names, task_text, min_sim):
    """X: unit-length statement embeddings; labels: topic per row (NaN = noise);
    T: unit-length O*NET task embeddings; task_gwa: GWA id per O*NET task (NaN if none)."""
    has_gwa = ~pd.isna(task_gwa)
    Tg, gw, tt = T[has_gwa], np.asarray(task_gwa)[has_gwa], np.asarray(task_text)[has_gwa]
    j, s = nearest(X, Tg)
    stmt = pd.DataFrame({"topic": labels, "gwa": gw[j], "sim": s})
    stmt_all = stmt.copy()
    stmt = stmt[~pd.isna(stmt["topic"])]

    rows = []
    for t, g in stmt.groupby("topic"):
        vc = g["gwa"].value_counts()
        top = vc.index[0]
        members = np.where(labels == t)[0]
        c = X[members].mean(0); c /= np.linalg.norm(c)
        cj, cs = nearest(c[None, :], Tg)
        rows.append({"topic_id": t, "size": len(g), "topic_gwa_id": top, "topic_gwa": gwa_names.get(top, top),
                     "purity": vc.iloc[0] / len(g), "second_gwa": gwa_names.get(vc.index[1], "") if len(vc) > 1 else "",
                     "mean_match_sim": g["sim"].mean(),
                     "centroid_nn_task": tt[cj[0]], "centroid_nn_sim": float(cs[0]),
                     "centroid_nn_gwa": gwa_names.get(gw[cj[0]], gw[cj[0]]),
                     "nn_agrees": gw[cj[0]] == top})
    per_topic = pd.DataFrame(rows).sort_values("purity")
    summary = {
        "topics": len(per_topic),
        "statements_evaluated": len(stmt),
        "gwa_coverage": per_topic["topic_gwa_id"].nunique() / len(gwa_names),
        "gwas_covered": per_topic["topic_gwa_id"].nunique(),
        "gwas_total": len(gwa_names),
        "purity_weighted": float((per_topic["purity"] * per_topic["size"]).sum() / per_topic["size"].sum()),
        "purity_median": float(per_topic["purity"].median()),
        "nn_agreement": float(per_topic["nn_agrees"].mean()),
        "recognised_share": float((stmt_all["sim"] >= min_sim).mean()),
        "min_sim": min_sim,
    }
    return per_topic, summary


# ---------------------------------------------------------------- figures
def figures(results):
    FIG.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(1, len(results), figsize=(6 * len(results), 4), squeeze=False)
    for ax, (method, (pt, sm)) in zip(axes[0], results.items()):
        ax.hist(pt["purity"], bins=20, range=(0, 1))
        ax.axvline(sm["purity_weighted"], color="red", ls="--", label=f"weighted mean {sm['purity_weighted']:.2f}")
        ax.set_title(f"{method}: topic purity vs O*NET GWAs"); ax.set_xlabel("Purity"); ax.set_ylabel("Topics")
        ax.legend(frameon=False); ax.grid(alpha=0.3)
    fig.tight_layout(); fig.savefig(FIG / "onet_purity.png", dpi=150); plt.close(fig)

    fig, axes = plt.subplots(1, len(results), figsize=(7 * len(results), 6), squeeze=False)
    for ax, (method, (pt, sm)) in zip(axes[0], results.items()):
        counts = pt["topic_gwa"].value_counts().sort_values()
        ax.barh([n[:45] for n in counts.index], counts.values)
        ax.set_title(f"{method}: topics per GWA ({sm['gwas_covered']} of {sm['gwas_total']} GWAs covered)")
        ax.set_xlabel("Topics"); ax.tick_params(axis="y", labelsize=7); ax.grid(alpha=0.3, axis="x")
    fig.tight_layout(); fig.savefig(FIG / "onet_gwa_coverage.png", dpi=150); plt.close(fig)


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--min-sim", type=float, default=0.5, help="cosine for 'recognised by O*NET'")
    ap.add_argument("--describe", action="store_true")
    args = ap.parse_args()
    cfg = load_config(args.config)
    model_name = (cfg.get("topics") or {}).get("model", "sentence-transformers/all-MiniLM-L6-v2")
    if "/" not in model_name:
        model_name = "sentence-transformers/" + model_name

    if args.describe:
        print("Final runs:", chosen_runs())
        print("Embedding model:", model_name)
        for keys in [("Task Statements",), ("Tasks to DWAs",), ("DWA Reference", "GWAs to IWAs to DWAs")]:
            p = find_file(*keys); df = read_any(p)
            print(f"\n{keys[-1]}: {p}  ({len(df):,} rows)\n  columns: {list(df.columns)}")
        return

    print("Loading O*NET ...")
    tasks, gwa_names = load_onet()
    print(f"  {len(tasks):,} task statements, {tasks['gwa_id'].notna().sum():,} linked to a GWA, {len(gwa_names)} GWAs")
    T = embed_onet(tasks, model_name)

    con = duckdb.connect(cfg["db_path"], read_only=True)
    sids, X = load_embeddings(con)
    X = X / np.linalg.norm(X, axis=1, keepdims=True)
    results, summaries = {}, []
    for method, run_id in chosen_runs().items():
        print(f"Evaluating {run_id} ...")
        prim = load_primary(con, run_id)
        labels = pd.Series(sids).map(prim).to_numpy(dtype=object)
        labels = np.array([np.nan if pd.isna(v) else v for v in labels], dtype=object)
        pt, sm = evaluate(X, labels, T, tasks["gwa_id"].to_numpy(dtype=object), gwa_names,
                          tasks["task"].to_numpy(), args.min_sim)
        names = load_topics(con, run_id)
        if "name" in names:
            pt = pt.merge(names[["topic_id", "name"]], on="topic_id", how="left")
        pt.insert(0, "run_id", run_id)
        pt.to_csv(OUT / f"sprint4_onet_topics_{method}.csv", index=False)
        results[method] = (pt, sm)
        summaries.append({"run_id": run_id, **sm})
    con.close()

    summary = pd.DataFrame(summaries)
    summary.to_csv(OUT / "sprint4_onet_summary.csv", index=False)
    figures(results)
    with pd.option_context("display.width", 140, "display.max_columns", 20):
        print("\n", summary[["run_id", "topics", "gwas_covered", "gwas_total", "gwa_coverage",
                             "purity_weighted", "nn_agreement", "recognised_share"]].round(3).to_string(index=False))
    print(f"\nSaved: {OUT}/sprint4_onet_summary.csv, sprint4_onet_topics_*.csv, "
          f"figures/onet_purity.png, figures/onet_gwa_coverage.png")


if __name__ == "__main__":
    main()