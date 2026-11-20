"""Build reports/evaluation.xlsx: one sheet per evaluation, all sprints, from existing outputs.

  python -m src.report.build_eval_xlsx                 # agreement uses embeddings if available
  python -m src.report.build_eval_xlsx --sim fuzzy     # no sentence-transformers needed
  python -m src.report.build_eval_xlsx --out reports/evaluation.xlsx
  python -m src.report.build_eval_xlsx --include-key   # Sprint 5: add sheets that reveal the expected
                                                       # answers before labeling is adjudicated

No API calls; re-run any time the numbers change. A sheet whose source doesn't exist yet
is skipped and listed as "pending" on the Summary sheet.
"""
import argparse
import re
from datetime import datetime
from pathlib import Path

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from src.config import load_config
from src.evaluate import fuzzy_sim, load_labels, make_embed_sim, match, prf

REPORTS = Path("reports")
GOLD_LABELS = Path("data/gold/labels.csv")
SHEETS = ["Summary", "Gold_Labels", "Labeler_Agreement", "Extraction_Scores", "Extraction_Errors",
          "Clustering_Sweep", "Final_Runs", "Topic_Labels", "Hierarchy", "ONET_Eval",
          "Hand_Review", "S5_Initiatives", "S5_Label_Agreement", "S5_Task_Eval",
          "S5_Eval_By_Gold", "S5_Task_By_Initiative", "S5_Activities", "S5_Task_Errors", "S5_Skill_Eval",
          "S5_Task_Skill_Map", "S5_LLM_Compare", "Token_Usage"]


def read_csv(path, **kw):
    return pd.read_csv(path, encoding="utf-8-sig", **kw)


# ---------- one builder per sheet: return (DataFrame or None, sources, note) ----------

def gold_labels(cfg, args):
    if not GOLD_LABELS.exists():
        return None, [], ""
    df = read_csv(GOLD_LABELS).rename(columns={"text": "statement"})
    df = df[df["statement"].fillna("").str.strip() != ""]
    note = f"{df.posting_id.nunique()} postings, {len(df)} statements, labelers: " + \
        ", ".join(f"{k}={v}" for k, v in df.labeler.value_counts().sort_index().items())
    return df, [str(GOLD_LABELS)], note


def labeler_agreement(cfg, args):
    if not GOLD_LABELS.exists():
        return None, [], ""
    by_post = load_labels(GOLD_LABELS)
    sim_name = args.sim
    if sim_name == "embed":
        try:
            texts = [t for labs in by_post.values() for ts in labs.values() for t in ts]
            sim = make_embed_sim(texts)
        except ImportError:
            sim_name, sim = "fuzzy", fuzzy_sim
    else:
        sim = fuzzy_sim
    thr = cfg["eval"][f"{sim_name}_threshold"]
    rows = []
    for pid, labelers in by_post.items():
        names = sorted(n for n in labelers if n != "final")
        for i in range(len(names)):
            for j in range(i + 1, len(names)):
                a, b = labelers[names[i]], labelers[names[j]]
                m, fp, fn = match(a, b, sim, thr)
                p, r, f = prf(len(m), len(fp), len(fn))
                rows.append({"posting_id": pid, "labeler_a": names[i], "labeler_b": names[j],
                             "n_a": len(a), "n_b": len(b), "matched": len(m),
                             "precision_a_vs_b": round(p, 3), "recall_a_vs_b": round(r, 3),
                             "f1": round(f, 3), "sim": sim_name, "threshold": thr})
    if not rows:
        return None, [str(GOLD_LABELS)], "no posting has 2+ labelers yet"
    df = pd.DataFrame(rows)
    pair_means = df.groupby(["labeler_a", "labeler_b"])["f1"].agg(["mean", "count"]).reset_index()
    summary = pd.DataFrame([{"posting_id": "MEAN (all pairs)", "f1": round(df.f1.mean(), 3),
                             "sim": sim_name, "threshold": thr}] +
                           [{"posting_id": "MEAN", "labeler_a": r.labeler_a, "labeler_b": r.labeler_b,
                             "f1": round(r["mean"], 3), "matched": None, "n_a": r["count"]}
                            for _, r in pair_means.iterrows()])
    note = f"mean pairwise F1 = {df.f1.mean():.3f} over {len(df)} pairs ({sim_name}, thr {thr})"
    return pd.concat([df, summary], ignore_index=True), [str(GOLD_LABELS), "src/evaluate.py"], note


def _eval_files():
    out = []
    for f in sorted(REPORTS.glob("eval_*.csv")):
        m = re.match(r"eval_(.+?)_(.+)_(embed|fuzzy)\.csv$", f.name)
        if m:
            out.append((f, m.group(1), m.group(2), m.group(3)))
    return out


def extraction_scores(cfg, args):
    rows = []
    for f, extractor, version, sim in _eval_files():
        df = read_csv(f)
        tp, fp, fn = (int((df["type"] == t).sum()) for t in ("TP", "FP", "FN"))
        p, r, f1 = prf(tp, fp, fn)
        n_post = df.posting_id.nunique()
        rows.append({"extractor": extractor, "version": version, "sim": sim,
                     "threshold": cfg["eval"][f"{sim}_threshold"], "postings": n_post,
                     "TP": tp, "FP": fp, "FN": fn, "precision": round(p, 3),
                     "recall": round(r, 3), "f1": round(f1, 3),
                     "pred_per_posting": round((tp + fp) / n_post, 1) if n_post else None,
                     "gold_per_posting": round((tp + fn) / n_post, 1) if n_post else None,
                     "source": str(f)})
    if not rows:
        return None, [], ""
    df = pd.DataFrame(rows)
    best = df[df.sim == "embed"].sort_values("recall", ascending=False).head(1)
    note = "" if best.empty else \
        f"highest recall (embed): {best.iloc[0].extractor}/{best.iloc[0].version} = {best.iloc[0].recall}"
    return df, [r["source"] for r in rows], note


def extraction_errors(cfg, args):
    frames = []
    for f, extractor, version, sim in _eval_files():
        df = read_csv(f)
        df.insert(0, "sim", sim)
        df.insert(0, "version", version)
        df.insert(0, "extractor", extractor)
        frames.append(df[df["type"].isin(["FP", "FN"])])
    if not frames:
        return None, [], ""
    df = pd.concat(frames, ignore_index=True)
    df["type"] = df["type"].map({"FP": "FP (extra)", "FN": "FN (miss)"})
    note = (f"{len(df)} errors. Closest-match text/score is not saved for FP/FN by src/evaluate.py yet; "
            "only TPs carry a score")
    return df, [str(f) for f, *_ in _eval_files()], note


def clustering_sweep(cfg, args):
    path = Path(cfg["topics"]["sweep_report"])
    if not path.exists():
        return None, [], ""
    df = read_csv(path)
    sel = cfg["topics"]["selection"]
    ok = (df.silhouette.notna() & df.stability_ari.notna()
          & (df.stability_ari >= sel["min_stability"])
          & (df.largest_pct <= sel["max_largest_pct"])
          & df.n_clusters.between(sel["min_clusters"], sel["max_clusters"])
          & ((df.method != "hdbscan") | (df.noise_pct <= sel["max_noise_pct"])))
    df["passes_filters"] = ok.map({True: "pass", False: "fail"})
    chosen = set(cfg["topics"]["chosen"].values())
    df["chosen"] = df.run_id.isin(chosen).map({True: "yes", False: ""})
    note = (f"{len(df)} runs, {int(ok.sum())} pass (stability >= {sel['min_stability']}, largest <= "
            f"{sel['max_largest_pct']}%, {sel['min_clusters']}-{sel['max_clusters']} clusters, "
            f"HDBSCAN noise <= {sel['max_noise_pct']}%)")
    return df, [str(path), "config.yaml"], note


def final_runs(cfg, args):
    path = Path(cfg["topics"]["final_report"])
    if not path.exists():
        return None, [], ""
    df = read_csv(path).rename(columns={"Unnamed: 0": "metric"})
    return df, [str(path)], "chosen runs: " + ", ".join(c for c in df.columns if c != "metric")


def _duckdb_table(cfg, sql):
    db = Path(cfg["db_path"])
    if not db.exists():
        return None
    try:
        import duckdb
        con = duckdb.connect(str(db), read_only=True)
        try:
            return con.execute(sql).df()
        finally:
            con.close()
    except Exception:  # table missing, duckdb not installed, DB locked
        return None


def _first_glob(*patterns):
    for p in patterns:
        hits = sorted(REPORTS.glob(p))
        if hits:
            return hits
    return []


def topic_labels(cfg, args):
    files = _first_glob("*topic_labels*.csv")
    if files:
        return pd.concat([read_csv(f) for f in files], ignore_index=True), [str(f) for f in files], ""
    df = _duckdb_table(cfg, """SELECT topic_id, run_id, method, name, description, size
                               FROM topics ORDER BY run_id, topic_id""")
    if df is None or df.empty or df["description"].isna().all():
        return None, [], "needs Sprint 4 topic names/descriptions (topics table or reports/*topic_labels*.csv)"
    return df, [f"{cfg['db_path']}:topics"], ""


def hierarchy(cfg, args):
    """One row per leaf with its full path L3 > L2 > leaf (topic_nodes + topic_hierarchy)."""
    df = _duckdb_table(cfg, """
        SELECT l3.node_id AS l3_id, l3.name AS l3_name, l2.node_id AS l2_id, l2.name AS l2_name,
               lf.topic_id AS leaf_topic_id, lf.name AS leaf_name, lf.size AS leaf_statements,
               lf.provisional, t.description AS leaf_description,
               l3.name || ' > ' || l2.name || ' > ' || lf.name AS full_path, lf.hierarchy_id
        FROM topic_nodes lf
        JOIN topic_hierarchy e2 ON e2.child_id = lf.node_id AND e2.level = 2
        JOIN topic_nodes l2 ON l2.node_id = e2.parent_id
        JOIN topic_hierarchy e3 ON e3.child_id = l2.node_id AND e3.level = 3
        JOIN topic_nodes l3 ON l3.node_id = e3.parent_id
        LEFT JOIN topics t ON t.topic_id = lf.topic_id
        WHERE lf.level = 1
        ORDER BY l3.node_id, l2.node_id, lf.topic_id""")
    if df is None or df.empty:
        return None, [], "needs the Sprint 4 hierarchy (topic_nodes / topic_hierarchy; src.topics.hierarchy)"
    df["l3_id"] = df.l3_id.str.split(":").str[-1]
    df["l2_id"] = df.l2_id.str.split(":").str[-1]
    note = (f"{df.leaf_topic_id.nunique()} leaves, {df.l2_id.nunique()} L2, {df.l3_id.nunique()} L3 parents; "
            f"{int(df.provisional.sum())} provisional leaves")
    return df, [f"{cfg['db_path']}:topic_nodes+topic_hierarchy"], note


def onet_eval(cfg, args):
    final_summ, final_leaves = REPORTS / "sprint4_onet_final_summary.csv", REPORTS / "sprint4_onet_final_leaves.csv"
    if final_summ.exists():  # final taxonomy first; Sprint 3 run results kept below for comparison
        s = read_csv(final_summ)
        frames = [s.assign(level="FINAL TAXONOMY")]
        old = REPORTS / "sprint4_onet_summary.csv"
        if old.exists():
            frames.append(read_csv(old).assign(level="SPRINT 3 RUNS (for comparison)"))
        if final_leaves.exists():
            frames.append(read_csv(final_leaves, dtype={"leaf": str}).assign(level="final leaf"))
        df = pd.concat(frames, ignore_index=True)
        df.insert(0, "level", df.pop("level"))
        r = s.set_index("variant").loc["leaves_core_fallback"]
        note = (f"Final 46 leaves: GWA coverage {int(r.gwas_covered)}/{int(r.gwas_total)}, purity "
                f"{r.purity_weighted:.2f} (core only {s.set_index('variant').loc['leaves_core', 'purity_weighted']:.2f}; "
                f"chance {r.chance_purity:.2f}, {r.lift_over_chance:.1f}x), NN agreement {r.nn_agreement:.2f}")
        return df, [str(p) for p in (final_summ, old, final_leaves) if p.exists()], note
    summ = REPORTS / "sprint4_onet_summary.csv"
    topic_files = sorted(REPORTS.glob("sprint4_onet_topics_*.csv"))
    if not summ.exists() and not topic_files:
        return None, [], ""
    frames, note = [], ""
    if summ.exists():
        s = read_csv(summ)
        s.insert(0, "level", "RUN SUMMARY")
        frames.append(s)
        note = "; ".join(f"{r.run_id}: GWA coverage {r.gwa_coverage:.2f}, weighted purity "
                         f"{r.purity_weighted:.2f}, NN agreement {r.nn_agreement:.2f}"
                         for r in s.itertuples())
    for f in topic_files:
        t = read_csv(f)
        t.insert(0, "level", "topic")
        frames.append(t)
    return pd.concat(frames, ignore_index=True), [str(summ)] + [str(f) for f in topic_files], note


def hand_review(cfg, args):
    files = _first_glob("*hand_review*.csv", "sprint4_mixed_topics_*.csv")
    if not files:
        return None, [], ""
    df = pd.concat([read_csv(f) for f in files], ignore_index=True)
    vcol = next((c for c in df.columns if c.startswith("verdict")), None)
    filled = int(df[vcol].fillna("").astype(str).str.strip().ne("").sum()) if vcol else 0
    return df, [str(f) for f in files], f"{len(df)} topics to review, {filled} with a verdict filled in"


def token_usage(cfg, args):
    path = Path(cfg.get("token_log", "reports/token_log.csv"))
    if not path.exists():
        return None, [], ""
    df = read_csv(path)
    agg = (df.groupby(["sprint", "provider", "model"])
             .agg(calls=("input_tokens", "size"), input_tokens=("input_tokens", "sum"),
                  output_tokens=("output_tokens", "sum"),
                  first_call=("timestamp", "min"), last_call=("timestamp", "max"))
             .reset_index())
    agg["total_tokens"] = agg.input_tokens + agg.output_tokens
    note = f"{len(df)} calls, {int(agg.total_tokens.sum()):,} tokens total"
    return agg, [str(path)], note


# ---------- Sprint 5: initiative -> tasks -> skills ----------

S5_GOLD = Path("data/initiatives/gold.csv")


def _s5_labels():
    from src.initiatives.common import load_label_sets
    return load_label_sets()


def _s5_key_ok(args):
    """Sheets that show expected answers stay out until labeling is finished (labelers are blind):
    gold.csv exists, or at least two labelers have labeled every initiative."""
    return S5_GOLD.exists() or len(_s5_labels()) >= 2 or args.include_key


def s5_initiatives(cfg, args):
    path = Path("data/initiatives/initiatives.csv")
    if not path.exists():
        return None, [], ""
    df = read_csv(path, dtype=str)
    sources = [str(path)]
    if S5_GOLD.exists():
        g = read_csv(S5_GOLD, dtype=str)[["initiative_id", "tasks", "skills"]]
        df = df.merge(g.rename(columns={"tasks": "gold_tasks", "skills": "gold_skills"}),
                      on="initiative_id", how="left")
        sources.append(str(S5_GOLD))
    elif len(_s5_labels()) >= 2:
        for name, d in _s5_labels().items():
            df[f"{name}_tasks"] = df.initiative_id.map(lambda i: ";".join(sorted(d[i][0])))
            df[f"{name}_skills"] = df.initiative_id.map(lambda i: ";".join(sorted(d[i][1])))
        sources.append("data/initiatives/labeling/*.xlsx")
    elif args.include_key:
        k = read_csv("data/initiatives/author_key.csv", dtype=str)
        df = df.merge(k, on="initiative_id", how="left")
        sources.append("data/initiatives/author_key.csv")
    n = df.split.value_counts()
    note = (f"{len(df)} initiatives ({n.get('dev', 0)} dev, {n.get('test', 0)} test), "
            f"{df.job_family.nunique()} job families; "
            + ("gold labels adjudicated" if S5_GOLD.exists() else
               "each labeler's answers shown (not adjudicated)" if len(_s5_labels()) >= 2 else
               "expected answers hidden until labeling is done" if not args.include_key
               else "author key shown (provisional)"))
    return df, sources, note


def s5_label_agreement(cfg, args):
    path = REPORTS / "sprint5_label_agreement.csv"
    if not path.exists():
        return None, [], ""
    df = read_csv(path)
    done = df[df.status == "done"] if "status" in df else df.iloc[0:0]
    if done.empty:
        return None, [str(path)], "pending: no initiative double-labeled yet"
    note = (f"{len(done)}/{len(df)} double-labeled; mean task F1 {done.task_f1.mean():.2f}, "
            f"task Jaccard {done.task_jaccard.mean():.2f}, skill F1 {done.skill_f1.mean():.2f}")
    return df, [str(path)], note


def _s5_summary():
    path = REPORTS / "sprint5_eval_summary.csv"
    return (read_csv(path), path) if path.exists() else (None, path)


def s5_task_eval(cfg, args):
    df, path = _s5_summary()
    if df is None:
        return None, [], ""
    df = df[df.level == "tasks"]
    best = df[(df.split == "test") & df.method.str.contains("chosen")]
    base = df[(df.split == "test") & df.method.str.startswith("baseline")]
    human = df[(df.split == "test") & df.method.str.startswith("human")]
    note = "test micro-F1: " + ", ".join(
        f"{r.method} {r.micro_f1:.2f} (P {r.micro_precision:.2f}, R {r.micro_recall:.2f})"
        for r in pd.concat([best, base, human]).itertuples()) + f". Gold: {df.gold.iloc[0]}"
    params = REPORTS / "sprint5_task_params.json"
    return df, [str(path), str(params)], note


def s5_eval_by_gold(cfg, args):
    path = REPORTS / "sprint5_eval_by_gold.csv"
    if not path.exists():
        return None, [], ""
    df = read_csv(path)
    t = df[(df.split == "test") & (df.level == "tasks") & df.method.str.contains("chosen")]
    note = "test micro-F1 of the chosen method against each gold set: " + ", ".join(
        f"{r.gold} {r.micro_f1:.2f}" for r in t.itertuples())
    return df, [str(path)], note


def s5_task_by_initiative(cfg, args):
    path = REPORTS / "sprint5_eval_by_initiative.csv"
    if not path.exists():
        return None, [], ""
    df = read_csv(path)
    df = df[df.level == "tasks"]
    return df, [str(path)], f"{df.initiative_id.nunique()} initiatives x {df.method.nunique()} methods"


def s5_activities(cfg, args):
    path = Path("demo/data/initiative_activities.csv")
    if not path.exists():
        return None, [], ""
    df = read_csv(path, dtype={"task_id": str})
    note = (f"{df.groupby('initiative_id').activity_no.max().sum()} LLM activities for "
            f"{df.initiative_id.nunique()} initiatives, top-5 candidate leaves each")
    if "picked" in df:
        note += f"; {int(df.picked.sum())} picked"
    return df, [str(path)], note


def s5_task_errors(cfg, args):
    path = REPORTS / "sprint5_eval_errors.csv"
    if not path.exists():
        return None, [], ""
    if not _s5_key_ok(args):
        return None, [str(path)], "hidden until labeling is adjudicated (reveals expected tasks); --include-key to add"
    df = read_csv(path)
    n = df[df.split == "test"].error.value_counts()
    return df, [str(path)], (f"test: {n.get('false positive', 0)} false positives, "
                             f"{n.get('false negative', 0)} false negatives (chosen matcher)")


def s5_skill_eval(cfg, args):
    df, path = _s5_summary()
    if df is None or not (df.level == "skills").any():
        return None, [], "pending: needs demo/data/task_skill_map.csv (affinity mapping table)"
    df = df[df.level == "skills"]
    t = df[df.split == "test"].iloc[0]
    h = df[(df.split == "test") & df.method.str.startswith("human")]
    return df, [str(path)], (f"test micro-F1 {t.micro_f1:.2f} (P {t.micro_precision:.2f}, "
                             f"R {t.micro_recall:.2f})"
                             + (f"; human agreement {h.micro_f1.iloc[0]:.2f}" if len(h) else "")
                             + "; skill table: Vish's task_skill_map v0 (untuned, branch "
                               "sprint5-affinity)")


def s5_task_skill_map(cfg, args):
    path = Path("demo/data/task_skill_map.csv")
    if not path.exists():
        return None, [], "pending: affinity mapping table not delivered yet"
    df = read_csv(path, dtype={"task_id": str})
    return df, [str(path)], f"{len(df)} task-skill pairs, {df.skill.nunique()} skills"


def s5_llm_compare(cfg, args):
    """Same pipeline and gold (the draft key both runs were scored on), two LLMs: the archived
    Groq run vs the archived Claude draft-key run."""
    old = REPORTS / "sprint5_groq/sprint5_eval_summary.csv"
    new = REPORTS / "sprint5_draftkey/sprint5_eval_summary.csv"
    if not (old.exists() and new.exists()):
        return None, [], ""
    llm = f"{cfg['llm']['provider']}:{cfg['llm']['model']}"
    df = pd.concat([read_csv(old).assign(llm="groq:openai/gpt-oss-120b"), read_csv(new).assign(llm=llm)])
    df = df[df.level == "tasks"]
    t = df[(df.split == "test") & df.method.str.contains("llm_pick")].set_index("llm").micro_f1
    note = ("test micro-F1 (decompose + llm_pick), both against the draft key: "
            + ", ".join(f"{k} {v:.2f}" for k, v in t.items()))
    return df[["llm"] + [c for c in df.columns if c != "llm"]], [str(old), str(new)], note


BUILDERS = {"Gold_Labels": gold_labels, "Labeler_Agreement": labeler_agreement,
            "Extraction_Scores": extraction_scores, "Extraction_Errors": extraction_errors,
            "Clustering_Sweep": clustering_sweep, "Final_Runs": final_runs,
            "Topic_Labels": topic_labels, "Hierarchy": hierarchy, "ONET_Eval": onet_eval,
            "Hand_Review": hand_review, "S5_Initiatives": s5_initiatives,
            "S5_Label_Agreement": s5_label_agreement, "S5_Task_Eval": s5_task_eval,
            "S5_Eval_By_Gold": s5_eval_by_gold, "S5_Task_By_Initiative": s5_task_by_initiative, "S5_Activities": s5_activities,
            "S5_Task_Errors": s5_task_errors, "S5_Skill_Eval": s5_skill_eval,
            "S5_Task_Skill_Map": s5_task_skill_map, "S5_LLM_Compare": s5_llm_compare,
            "Token_Usage": token_usage}
SPRINT = {"Gold_Labels": 2, "Labeler_Agreement": 2, "Extraction_Scores": 2, "Extraction_Errors": 2,
          "Clustering_Sweep": 3, "Final_Runs": 3, "Topic_Labels": 4, "Hierarchy": 4, "ONET_Eval": 4,
          "Hand_Review": 4, "S5_Initiatives": 5, "S5_Label_Agreement": 5, "S5_Task_Eval": 5,
          "S5_Eval_By_Gold": 5, "S5_Task_By_Initiative": 5, "S5_Activities": 5, "S5_Task_Errors": 5, "S5_Skill_Eval": 5,
          "S5_Task_Skill_Map": 5, "S5_LLM_Compare": 5, "Token_Usage": "all"}


# ---------- formatting ----------

HEADER_FILL = PatternFill("solid", fgColor="DDE4EE")


def format_sheet(ws, wrap_cols=()):
    for cell in ws[1]:
        cell.font = Font(bold=True)
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(vertical="top", wrap_text=True)
    ws.freeze_panes = "A2"
    if ws.max_row > 1:
        ws.auto_filter.ref = ws.dimensions
    for idx, col in enumerate(ws.iter_cols(max_row=min(ws.max_row, 500)), start=1):
        header = str(col[0].value or "")
        longest = max((len(str(c.value)) for c in col if c.value is not None), default=0)
        width = min(max(len(header) + 2, longest + 2, 8), 60)
        ws.column_dimensions[get_column_letter(idx)].width = width
        if width >= 60 or header in wrap_cols:
            for c in col[1:]:
                c.alignment = Alignment(wrap_text=True, vertical="top")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--out", default="reports/evaluation.xlsx")
    ap.add_argument("--sim", choices=["embed", "fuzzy"], default="embed",
                    help="matching for labeler agreement (falls back to fuzzy if no sentence-transformers)")
    ap.add_argument("--include-key", action="store_true",
                    help="Sprint 5: include sheets that reveal expected answers before gold.csv exists")
    args = ap.parse_args()
    cfg = load_config(args.config)

    results = {}
    for name, fn in BUILDERS.items():
        df, sources, note = fn(cfg, args)
        results[name] = (df, sources, note)
        print(f"{name:18s} {'OK     ' if df is not None else 'pending'} "
              f"{len(df) if df is not None else '':>5} rows  {', '.join(sources) or '-'}")

    summary = pd.DataFrame([{
        "sheet": name, "sprint": SPRINT[name],
        "status": "included" if df is not None else "pending",
        "rows": len(df) if df is not None else 0,
        "key_numbers / notes": note, "sources": "; ".join(sources)}
        for name, (df, sources, note) in results.items()])
    chosen = cfg["topics"].get("chosen", {})
    meta = pd.DataFrame([
        {"sheet": "Generated", "key_numbers / notes": datetime.now().strftime("%Y-%m-%d %H:%M")},
        {"sheet": "Extraction gold set", "key_numbers / notes": "data/gold/labels.csv (preliminary)"},
        {"sheet": "Initiative gold set (Sprint 5)", "key_numbers / notes":
            "data/initiatives/gold.csv" if S5_GOLD.exists() else
            "two labelers (A, B), each scored separately and averaged (not adjudicated); "
            "human agreement shown as the ceiling" if len(_s5_labels()) >= 2 else
            "provisional: author key until the two-labeler pass is done"},
        *[{"sheet": f"Chosen run ({m})", "key_numbers / notes": r} for m, r in chosen.items() if r],
        {"sheet": "Rebuild with", "key_numbers / notes": "python -m src.report.build_eval_xlsx"},
    ])
    summary = pd.concat([summary, pd.DataFrame([{}]), meta], ignore_index=True)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(out, engine="openpyxl") as xw:
        summary.to_excel(xw, sheet_name="Summary", index=False)
        format_sheet(xw.sheets["Summary"], wrap_cols=("key_numbers / notes", "sources"))
        for name in SHEETS[1:]:
            df = results[name][0]
            if df is not None:
                df.to_excel(xw, sheet_name=name, index=False)
                format_sheet(xw.sheets[name])
    print(f"-> {out}")


if __name__ == "__main__":
    main()
