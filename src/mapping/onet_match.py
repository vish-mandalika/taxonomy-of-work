"""Sprint 5 mapping, step 1: each leaf statement -> its nearest O*NET task (top-1, cosine).

  python -m src.mapping.onet_match --dry-run   # match + check report; DB opened read-only
  python -m src.mapping.onet_match             # also (re)write the statement_onet_match table

Same method as src.topics.onet_eval_final: the topics.model sentence embedding (MiniLM), O*NET
task statements embedded with normalize_embeddings=True and batch_size=128, nearest task by
cosine over the eval's task set. Tasks are read from the DB table onet_tasks and compared with
the set onet_eval reads from the O*NET Excel files (load_onet); any difference is reported and
the eval's set is used. Task embeddings are cached in mapping.onet_match.cache_dir, keyed by the
model and the ordered (task_id, text) list, so re-runs don't re-embed.

Guard: the share of ALL embedded statements with cosine >= min_sim must reproduce the eval's
recognised_share (mapping.onet_match.eval_summary) after rounding to 4 decimals; otherwise the
run stops before writing.

Table statement_onet_match (replaced on every write): one row per statement in
hierarchy_leaf_membership, with the 3-digit leaf, the constant hierarchy_id, the matched
onet_task_id and onet_soc_code, the cosine and the model.
"""
import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from src.config import load_config
from src.db import connect, ensure_statement_onet_match_table
from src.topics.common import ROOT
from src.topics.hierarchy import md_table
from src.topics.onet_eval import load_onet, nearest

BATCH_SIZE = 128    # as src.topics.onet_eval.embed_onet


def current_hierarchy(con):
    rows = con.execute("SELECT DISTINCT hierarchy_id FROM topic_nodes WHERE level = 1").fetchall()
    if len(rows) != 1:
        raise SystemExit(f"expected exactly one hierarchy in topic_nodes, found {len(rows)}")
    hid = rows[0][0]
    leaves = con.execute("SELECT topic_id, name FROM topic_nodes WHERE level = 1 AND hierarchy_id = ?", [hid]).df()
    leaves["leaf"] = leaves.topic_id.str.rsplit(":", n=1).str[1]
    return hid, leaves


def task_set(con):
    """DB onet_tasks vs the eval's Excel-based set. Returns (tasks in eval order, check lines)."""
    db = con.execute("SELECT task_id, onet_soc_code, task FROM onet_tasks").df()
    ev, _ = load_onet()
    ev = ev[ev.gwa_id.notna()].copy()           # onet_eval.evaluate matches only tasks with a GWA
    ev["task_id"] = ev.task_id.astype("int64")
    m = db.merge(ev[["task_id", "soc", "task"]], on="task_id", how="outer", suffixes=("_db", "_eval"),
                 indicator=True)
    both = m[m._merge == "both"]
    diff = {"db_only": int((m._merge == "left_only").sum()), "eval_only": int((m._merge == "right_only").sum()),
            "text_differs": int((both.task_db != both.task_eval).sum()),
            "soc_differs": int((both.onet_soc_code != both.soc).sum())}
    lines = [f"DB onet_tasks: {len(db):,} tasks; eval set (Task Statements.xlsx, tasks with a GWA): {len(ev):,}",
             "differences: " + (", ".join(f"{k} {v}" for k, v in diff.items() if v) or "none (identical ids, text and SOC)")]
    if any(diff.values()):
        lines.append("using the eval's set, as onet_eval_final does")
    tasks = ev.rename(columns={"soc": "onet_soc_code"})[["task_id", "onet_soc_code", "task"]].reset_index(drop=True)
    return tasks, lines


def task_embeddings(tasks, model_name, cache_dir):
    blob = model_name + "\n" + "\n".join(f"{i}\t{t}" for i, t in zip(tasks.task_id, tasks.task))
    key = hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]
    path = ROOT / cache_dir / f"onet_tasks_{key}.npy"
    if path.exists():
        T = np.load(path)
        if T.shape[0] == len(tasks):
            return T, path, "cache"
    from sentence_transformers import SentenceTransformer
    print(f"embedding {len(tasks):,} O*NET tasks with {model_name} (first run only) ...")
    T = SentenceTransformer(model_name).encode(tasks.task.tolist(), batch_size=BATCH_SIZE, normalize_embeddings=True,
                                               show_progress_bar=False).astype(np.float32)
    path.parent.mkdir(parents=True, exist_ok=True)
    np.save(path, T)
    path.with_suffix(".json").write_text(json.dumps({"model": model_name, "tasks": len(tasks), "key": key}),
                                         encoding="utf-8")
    return T, path, "embedded"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="match and write the check report; no DB writes")
    args = ap.parse_args()
    cfg = load_config()
    mc = cfg["mapping"]["onet_match"]
    model_name, min_sim = cfg["topics"]["model"], float(cfg["mapping"]["min_sim"])

    con = duckdb.connect(cfg["db_path"], read_only=True) if args.dry_run else connect(cfg)
    hid, leaves = current_hierarchy(con)
    names = dict(zip(leaves.leaf, leaves.name))
    tasks, set_lines = task_set(con)
    T, cache_path, cache_src = task_embeddings(tasks, model_name, mc["cache_dir"])

    # all embedded statements (the eval's population for recognised_share), unit length
    emb = con.execute("SELECT statement_id, embedding FROM statement_embeddings WHERE model = ? ORDER BY statement_id",
                      [model_name]).df()
    X = np.vstack(emb.embedding.to_numpy()).astype(np.float32)
    X /= np.linalg.norm(X, axis=1, keepdims=True)
    j, sim = nearest(X, T)
    allm = pd.DataFrame({"statement_id": emb.statement_id, "j": j, "cosine": sim.astype(np.float64)})

    mem = con.execute("SELECT statement_id, topic_id, membership FROM hierarchy_leaf_membership").df()
    mem["leaf"] = mem.topic_id.str.rsplit(":", n=1).str[1]
    if set(mem.leaf) - set(leaves.leaf):
        raise SystemExit("hierarchy_leaf_membership has leaves that are not in the current hierarchy")
    df = mem.merge(allm, on="statement_id", how="left")
    if df.j.isna().any():
        raise SystemExit(f"{int(df.j.isna().sum())} leaf statements have no {model_name} embedding")
    df["onet_task_id"] = tasks.task_id.to_numpy()[df.j.astype(int)]
    df["onet_soc_code"] = tasks.onet_soc_code.to_numpy()[df.j.astype(int)]

    # ---- guard: reproduce the eval's recognised_share on all embedded statements
    ev = pd.read_csv(ROOT / mc["eval_summary"])
    ref = ev.recognised_share.unique()
    if len(ref) != 1 or not np.isclose(ev.min_sim.iloc[0], min_sim):
        raise SystemExit(f"unexpected eval summary: recognised_share {ref}, min_sim {ev.min_sim.unique()}")
    share_all = float((allm.cosine >= min_sim).mean())
    guard_ok = round(share_all, 4) == round(float(ref[0]), 4)

    # ---- checks
    nulls = int(df[["onet_task_id", "onet_soc_code", "cosine"]].isna().sum().sum())
    pop = {"all embedded statements (eval population)": allm,
           "leaf statements (hierarchy_leaf_membership)": df,
           "core + provisional (eval's leaves_core)": df[df.membership.isin(["core", "provisional"])],
           "core only": df[df.membership == "core"],
           "fallback only": df[df.membership == "fallback"]}
    shares = pd.DataFrame([{"population": k, "statements": len(v),
                            f"share_cos_ge_{min_sim:g}": round(float((v.cosine >= min_sim).mean()), 4),
                            "median_cosine": round(float(v.cosine.median()), 4)} for k, v in pop.items()])
    occ = dict(con.execute("SELECT onet_soc_code, title FROM onet_occupations").fetchall())
    per = []
    for leaf, g in df.groupby("leaf"):
        top = g.onet_soc_code.value_counts().head(3)
        per.append({"leaf": leaf, "name": names[leaf], "statements": len(g),
                    f"share_ge_{min_sim:g}": round(float((g.cosine >= min_sim).mean()), 3),
                    "median_cosine": round(float(g.cosine.median()), 3),
                    "occupations": g.onet_soc_code.nunique(), "onet_tasks": g.onet_task_id.nunique(),
                    "top_3_occupations": "; ".join(f"{occ.get(s, s)} ({n})" for s, n in top.items())})
    per = pd.DataFrame(per)

    checks = [("rows = statements in hierarchy_leaf_membership", len(df) == len(mem), f"{len(df):,} vs {len(mem):,}"),
              ("no NULL matches", nulls == 0, f"{nulls} NULL cells"),
              ("one row per statement", not df.statement_id.duplicated().any(), ""),
              (f"all-statement share >= {min_sim:g} matches eval recognised_share (4 dp)", guard_ok,
               f"{share_all:.4f} vs {float(ref[0]):.4f}")]
    md = ["# Sprint 5: statement -> nearest O*NET task (check)", "",
          f"- Hierarchy: `{hid}` ({len(leaves)} leaves). Model: `{model_name}`.",
          f"- {set_lines[0]}.", f"- Task set {set_lines[1]}." + (f" {set_lines[2]}." if len(set_lines) > 2 else ""),
          f"- Task embeddings: `{cache_path.relative_to(ROOT).as_posix()}` ({cache_src}).",
          f"- Eval reference: `{mc['eval_summary']}`, recognised_share {float(ref[0]):.4f} at min_sim {min_sim:g}. "
          "The eval computes it over all embedded statements, not only leaf statements.", "",
          "## Checks", "", md_table(pd.DataFrame(checks, columns=["check", "pass", "detail"])), "",
          "## Share of statements matched at cosine >= min_sim", "", md_table(shares), "",
          "## Per leaf", "", md_table(per.sort_values(f"share_ge_{min_sim:g}")), ""]
    out = ROOT / mc["check_report"]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(md), encoding="utf-8")

    print("\n".join(set_lines))
    print(f"task embeddings: {cache_path.relative_to(ROOT).as_posix()} ({cache_src})")
    for name, ok, detail in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}  {detail}")
    print(shares.to_string(index=False))
    print(f"check report -> {mc['check_report']}")
    if not all(ok for _, ok, _ in checks):
        raise SystemExit("checks failed; nothing written to the DB")
    if args.dry_run:
        print("--dry-run: no DB writes")
        return

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    rows = df.assign(hierarchy_id=hid, model=model_name, created_at=now)[
        ["statement_id", "leaf", "hierarchy_id", "onet_task_id", "onet_soc_code", "cosine", "model", "created_at"]]
    con.execute("BEGIN")
    ensure_statement_onet_match_table(con)
    con.execute("DELETE FROM statement_onet_match")
    con.register("_r", rows)
    con.execute(f"INSERT INTO statement_onet_match ({', '.join(rows.columns)}) SELECT {', '.join(rows.columns)} FROM _r")
    con.unregister("_r")
    con.execute("COMMIT")
    print(f"wrote statement_onet_match: {len(rows):,} rows ({hid})")


if __name__ == "__main__":
    main()
