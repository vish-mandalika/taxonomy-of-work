"""Evaluate initiative -> tasks (and -> skills, once the mapping table exists) on the test split.

  python -m src.initiatives.evaluate_mapping

Methods compared (all tuned on the 10 dev initiatives only, scored on the 20 test ones):
  baseline              whole initiative text embedded once, top-k leaves (k tuned on dev)
  decompose + <matcher> LLM activities matched to leaves by each matcher in
                        src.initiatives.map_tasks; the one chosen on dev is marked
Errors are listed for the chosen matcher.
Skills: predicted from demo/data/task_skill_map.csv (task_id, skill, score) by summing each
skill's score over the predicted tasks and keeping the top n (n tuned on dev). Skipped while that
file doesn't exist.

Writes reports/sprint5_eval_summary.csv, reports/sprint5_eval_by_initiative.csv and
reports/sprint5_eval_errors.csv (every false positive and false negative, with the activity
behind it). The gold labels are data/initiatives/gold.csv once adjudicated, else the author key
(marked provisional in every output).
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from src.initiatives import common as c
from src.initiatives import map_tasks as mt

SUMMARY = Path("reports/sprint5_eval_summary.csv")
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


def load_skill_gold():
    if mt.GOLD.exists():
        g = c.read_csv(mt.GOLD)
        return {r.initiative_id: set(c.split_list(r.skills)) for r in g.itertuples()}
    k = c.read_csv(c.AUTHOR_KEY)
    return {r.initiative_id: set(c.split_list(r.expected_skills)) for r in k.itertuples()}


def skill_predictions(task_sets, n):
    m = pd.read_csv(TASK_SKILL, dtype={"task_id": str})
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


def summarize(by_init):
    rows = []
    for (method, level, split), g in by_init.groupby(["method", "level", "split"]):
        tp = (g.precision * g.n_pred).sum()
        p = tp / g.n_pred.sum() if g.n_pred.sum() else 0.0
        r = tp / g.n_gold.sum() if g.n_gold.sum() else 0.0
        rows.append({"method": method, "level": level, "split": split, "initiatives": len(g),
                     "micro_precision": p, "micro_recall": r,
                     "micro_f1": 2 * p * r / (p + r) if p + r else 0.0,
                     "macro_f1": g.f1.mean()})
    return pd.DataFrame(rows).round(3)


def errors(task_pred, gold, activities, leaves, inits):
    names = dict(zip(leaves.id, leaves.name))
    split = dict(zip(inits.initiative_id, inits.split))
    rows = []
    for iid, g in gold.items():
        a = activities[activities.initiative_id == iid]
        pred = task_pred.get(iid, set())
        for t in sorted(pred - g):
            src = a[(a.task_id == t)].sort_values("similarity", ascending=False).iloc[0]
            rows.append({"initiative_id": iid, "split": split[iid], "error": "false positive",
                         "task_id": t, "task_name": names[t], "activity": src.activity,
                         "similarity": src.similarity, "rank": int(src["rank"])})
        for t in sorted(g - pred):
            hit = a[a.task_id == t].sort_values("similarity", ascending=False)
            rows.append({"initiative_id": iid, "split": split[iid], "error": "false negative",
                         "task_id": t, "task_name": names[t],
                         "activity": hit.activity.iloc[0] if len(hit) else "(no activity had it in its top 3)",
                         "similarity": hit.similarity.iloc[0] if len(hit) else None,
                         "rank": int(hit["rank"].iloc[0]) if len(hit) else None})
    return pd.DataFrame(rows)


def run():
    d, leaves, cen = mt.load_taxonomy()
    inits = c.load_initiatives()
    dev = inits[inits.split == "dev"].initiative_id.tolist()
    gold, source = mt.load_gold()
    params = json.loads(mt.PARAMS.read_text())

    # baseline: tune k on dev
    best_k = max(range(1, 9), key=lambda k: (
        mt.micro_prf(baseline_predictions(inits, leaves, cen, d["embedding_model"], k), gold, dev)[2], -k))
    base = baseline_predictions(inits, leaves, cen, d["embedding_model"], best_k)

    activities = pd.read_csv(mt.ACTIVITIES, dtype={"task_id": str, "initiative_id": str})
    variants = pd.read_csv(mt.VARIANTS, dtype={"task_id": str, "initiative_id": str})
    chosen = params["matcher"]
    parts = [score(f"baseline (top-{best_k})", "tasks", base, gold, inits)]
    for matcher in mt.MATCHERS:
        v = variants[variants.matcher == matcher]
        preds = {i: set(g.task_id) for i, g in v.groupby("initiative_id")}
        label = f"decompose + {matcher}" + (" (chosen on dev)" if matcher == chosen else "")
        parts.append(score(label, "tasks", preds, gold, inits))
    by_init = pd.concat(parts)
    decomp = {i: set(g.task_id) for i, g in variants[variants.matcher == chosen].groupby("initiative_id")}

    skill_note = "pending: demo/data/task_skill_map.csv not found"
    if TASK_SKILL.exists():
        sgold = load_skill_gold()
        best_n = max(range(2, 11), key=lambda n: (
            mt.micro_prf(skill_predictions(decomp, n), sgold, dev)[2], -n))
        by_init = pd.concat([by_init, score(f"decompose + mapping (top-{best_n})", "skills",
                                            skill_predictions(decomp, best_n), sgold, inits)])
        skill_note = f"skills: top-{best_n} by summed affinity over predicted tasks (n tuned on dev)"

    summary = summarize(by_init)
    summary["gold"] = source
    by_init.round(3).to_csv(BY_INIT, index=False)
    summary.to_csv(SUMMARY, index=False)
    err = errors(decomp, gold, activities, leaves, inits)
    err.to_csv(ERRORS, index=False)
    print(f"gold: {source}\nchosen matcher (dev): {chosen}; baseline k={best_k}\n{skill_note}")
    print(summary.drop(columns="gold").to_string(index=False))
    return summary, by_init, err


if __name__ == "__main__":
    run()
