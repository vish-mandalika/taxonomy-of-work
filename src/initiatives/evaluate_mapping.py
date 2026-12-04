"""Evaluate initiative -> tasks (and -> skills) on the test split.

  python -m src.initiatives.evaluate_mapping [--skill-map PATH]

Methods compared (all tuned on the 10 dev initiatives only, scored on the 20 test ones):
  baseline              whole initiative text embedded once, top-k leaves (k tuned on dev)
  decompose + <matcher> LLM activities matched to leaves by each matcher in
                        src.initiatives.map_tasks; the one chosen on dev is marked
  human agreement       one labeler's labels scored against the other's: the ceiling a method
                        can reasonably reach

Gold labels (map_tasks.load_golds): gold.csv once adjudicated; until then each labeler is a
separate gold set and the headline numbers are the average over labelers. Two brackets are also
reported: strict (labels both labelers chose) and lenient (labels either chose).

Skills: predicted from the task -> skill table (default demo/data/task_skill_map.csv: task_id,
skill, score) by summing each skill's score over the predicted tasks and keeping the top n
(n tuned on dev). Skipped while that file doesn't exist.

Writes
  reports/sprint5_eval_summary.csv          headline: micro P/R/F1 per method, level, split
  reports/sprint5_eval_by_gold.csv          the same per gold set (each labeler, strict, lenient)
  reports/sprint5_eval_by_initiative.csv    per initiative, averaged over the labelers
  reports/sprint5_eval_errors.csv           chosen matcher: false positives = tasks no labeler
                                            chose; false negatives = tasks both chose but missed
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from src.initiatives import common as c
from src.initiatives import map_tasks as mt

SUMMARY = Path("reports/sprint5_eval_summary.csv")
BY_GOLD = Path("reports/sprint5_eval_by_gold.csv")
BY_INIT = Path("reports/sprint5_eval_by_initiative.csv")
ERRORS = Path("reports/sprint5_eval_errors.csv")
TASK_SKILL = Path("demo/data/task_skill_map.csv")


def prf(pred, gold):
    tp = len(pred & gold)
    p = tp / len(pred) if pred else 0.0
    r = tp / len(gold) if gold else 0.0
    return p, r, (2 * p * r / (p + r) if p + r else 0.0)


def baseline_predictions(inits, leaves, cen, model_name, k):
    sims = mt.embed(inits.description, model_name) @ cen.T
    ok = ~leaves.id.isin(mt.EXCLUDE).to_numpy()
    out = {}
    for i, iid in enumerate(inits.initiative_id):
        s = np.where(ok, sims[i], -1)
        out[iid] = set(leaves.id[np.argsort(-s)[:k]])
    return out


def brackets(golds):
    """strict (all labelers chose) and lenient (any labeler chose) gold sets."""
    if len(golds) < 2:
        return {}
    ids = next(iter(golds.values())).keys()
    return {"strict (both chose)": {i: set.intersection(*(g[i] for g in golds.values())) for i in ids},
            "lenient (either chose)": {i: set.union(*(g[i] for g in golds.values())) for i in ids}}


def skill_predictions(task_sets, n, path=TASK_SKILL):
    m = pd.read_csv(path, dtype={"task_id": str})
    m["task_id"] = m.task_id.str.zfill(3)
    out = {}
    for iid, tasks in task_sets.items():
        s = m[m.task_id.isin(tasks)].groupby("skill").score.sum().sort_values(ascending=False)
        out[iid] = set(s.head(n).index)
    return out


def score(method, level, preds, gold, inits):
    rows = []
    for r in inits.itertuples():
        p, rc, f = prf(preds.get(r.initiative_id, set()), gold[r.initiative_id])
        rows.append({"method": method, "level": level, "initiative_id": r.initiative_id,
                     "split": r.split, "precision": p, "recall": rc, "f1": f,
                     "n_pred": len(preds.get(r.initiative_id, set())),
                     "n_gold": len(gold[r.initiative_id])})
    return pd.DataFrame(rows)


def summarize(by_init, keys=("method", "level", "split")):
    rows = []
    for k, g in by_init.groupby(list(keys)):
        tp = (g.precision * g.n_pred).sum()
        p = tp / g.n_pred.sum() if g.n_pred.sum() else 0.0
        r = tp / g.n_gold.sum() if g.n_gold.sum() else 0.0
        rows.append({**dict(zip(keys, k)), "initiatives": len(g),
                     "micro_precision": p, "micro_recall": r,
                     "micro_f1": 2 * p * r / (p + r) if p + r else 0.0,
                     "macro_f1": g.f1.mean()})
    return pd.DataFrame(rows)


def score_all(preds_by_method, golds, inits, level):
    """Per-initiative scores of every method against every gold set (column `gold`)."""
    return pd.concat([score(method, level, preds, gold, inits).assign(gold=name)
                      for name, gold in golds.items()
                      for method, preds in preds_by_method.items()], ignore_index=True)


def human_rows(golds, inits, level):
    """Each labeler scored against each other labeler (both directions, so P and R are symmetric)."""
    names = list(golds)
    parts = [score("human agreement (labeler vs labeler)", level, golds[a], golds[b], inits)
             .assign(gold=b) for a in names for b in names if a != b]
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()


def errors(task_pred, fp_gold, fn_gold, activities, leaves, inits):
    names = dict(zip(leaves.id, leaves.name))
    split = dict(zip(inits.initiative_id, inits.split))
    rows = []
    for iid in fp_gold:
        a = activities[activities.initiative_id == iid]
        pred = task_pred.get(iid, set())
        for t in sorted(pred - fp_gold[iid]):
            src = a[(a.task_id == t)].sort_values("similarity", ascending=False).iloc[0]
            rows.append({"initiative_id": iid, "split": split[iid], "error": "false positive",
                         "task_id": t, "task_name": names[t], "activity": src.activity,
                         "similarity": src.similarity, "rank": int(src["rank"])})
        for t in sorted(fn_gold[iid] - pred):
            hit = a[a.task_id == t].sort_values("similarity", ascending=False)
            rows.append({"initiative_id": iid, "split": split[iid], "error": "false negative",
                         "task_id": t, "task_name": names[t],
                         "activity": hit.activity.iloc[0] if len(hit) else "(no activity had it in its top 3)",
                         "similarity": hit.similarity.iloc[0] if len(hit) else None,
                         "rank": int(hit["rank"].iloc[0]) if len(hit) else None})
    return pd.DataFrame(rows)


def run(skill_map=TASK_SKILL):
    d, leaves, cen = mt.load_taxonomy()
    inits = c.load_initiatives()
    dev = inits[inits.split == "dev"].initiative_id.tolist()
    golds, source = mt.load_golds()
    extra = brackets(golds)
    params = json.loads(mt.PARAMS.read_text(encoding="utf-8"))

    # baseline: tune k on dev (mean F1 over the gold sets)
    best_k = max(range(1, 9), key=lambda k: (
        mt.mean_prf(baseline_predictions(inits, leaves, cen, d["embedding_model"], k), golds, dev)[2], -k))
    preds = {f"baseline (top-{best_k})": baseline_predictions(inits, leaves, cen,
                                                             d["embedding_model"], best_k)}
    activities = pd.read_csv(mt.ACTIVITIES, dtype={"task_id": str, "initiative_id": str})
    variants = pd.read_csv(mt.VARIANTS, dtype={"task_id": str, "initiative_id": str})
    chosen = params["matcher"]
    for matcher in mt.MATCHERS:
        v = variants[variants.matcher == matcher]
        label = f"decompose + {matcher}" + (" (chosen on dev)" if matcher == chosen else "")
        preds[label] = {i: set(g.task_id) for i, g in v.groupby("initiative_id")}
    decomp = {i: set(g.task_id) for i, g in variants[variants.matcher == chosen].groupby("initiative_id")}

    per = [score_all(preds, {**golds, **extra}, inits, "tasks"), human_rows(golds, inits, "tasks")]

    skill_note = f"skills pending: {skill_map} not found"
    if Path(skill_map).exists():
        sgolds, _ = mt.load_golds("skills")
        best_n = max(range(2, 11), key=lambda n: (
            mt.mean_prf(skill_predictions(decomp, n, skill_map), sgolds, dev)[2], -n))
        per += [score_all({f"decompose + mapping (top-{best_n})":
                           skill_predictions(decomp, best_n, skill_map)},
                          {**sgolds, **brackets(sgolds)}, inits, "skills"),
                human_rows(sgolds, inits, "skills")]
        skill_note = (f"skills: top-{best_n} by summed affinity over predicted tasks "
                      f"(n tuned on dev), table {skill_map}")
    per = pd.concat(per, ignore_index=True)

    by_gold = summarize(per, ("method", "level", "split", "gold")).round(3)
    by_gold.to_csv(BY_GOLD, index=False)
    # headline = average over the primary gold sets (each labeler, or the single adjudicated set)
    primary = by_gold[by_gold.gold.isin(golds)]
    summary = (primary.groupby(["method", "level", "split"], as_index=False)
               [["initiatives", "micro_precision", "micro_recall", "micro_f1", "macro_f1"]].mean())
    summary["initiatives"] = summary.initiatives.astype(int)
    summary = summary.round(3).assign(gold=source)
    summary.to_csv(SUMMARY, index=False)

    by_init = (per[per.gold.isin(golds)]
               .groupby(["method", "level", "initiative_id", "split"], as_index=False)
               [["precision", "recall", "f1", "n_pred", "n_gold"]].mean().round(3))
    by_init.to_csv(BY_INIT, index=False)

    fp_gold = extra.get("lenient (either chose)", next(iter(golds.values())))
    fn_gold = extra.get("strict (both chose)", next(iter(golds.values())))
    err = errors(decomp, fp_gold, fn_gold, activities, leaves, inits)
    err.to_csv(ERRORS, index=False)
    print(f"gold: {source}\nchosen matcher (dev): {chosen}; baseline k={best_k}\n{skill_note}")
    print(summary.drop(columns="gold").to_string(index=False))
    return summary, by_init, err


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--skill-map", default=str(TASK_SKILL))
    run(ap.parse_args().skill_map)
