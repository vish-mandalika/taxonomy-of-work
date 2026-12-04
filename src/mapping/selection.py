"""Skill selection for a set of tasks (Sprint 6): how many skills an initiative gets.

Pure functions: no DB, no file reads. Used by src.initiatives.live (Pipeline.rank_skills),
demo/app.py (skills_view) and src.mapping.tune --selection.

    ranked = rank_skills(task_ids, table)              # every skill, summed over the tasks
    chosen = select_skills(task_ids, table, cfg)       # cut by cfg["mapping"]["selection"]

`table` has one row per (task, skill) with a score: demo/data/task_skill_map.csv
(task_id, skill, score) or a Section B table (pass skill_col="sb_topic" or "sb_name",
score_col="semantic_centred").

mapping.selection modes:
  top_n     the n skills with the highest total
  relative  skills with total >= alpha * best total, kept within [min_k, max_k]
  absolute  skills with mean >= tau, kept within [min_k, max_k]
`total` is the score summed over the given tasks; `mean` is total / number of distinct given
tasks (a task with no row for a skill counts as 0, which matters for sparse tables such as
Section B's top-8 topics per task). Ties in total are broken by skill name.
"""
import pandas as pd

MODES = ("top_n", "relative", "absolute")


def rank_skills(task_ids, table, skill_col="skill", score_col="score", task_col="task_id"):
    """Every skill with a row for at least one of the tasks, highest total first.

    Columns: skill_col, total, mean, tasks (number of contributing tasks), contributions
    (list of (task_id, score), highest score first).
    """
    tasks = list(dict.fromkeys(task_ids))
    cols = [skill_col, "total", "mean", "tasks", "contributions"]
    hit = table[table[task_col].isin(tasks)]
    if not tasks or hit.empty:
        return pd.DataFrame(columns=cols)
    g = hit.groupby(skill_col)       # sorted by skill name, as live.py / evaluate_mapping
    out = pd.DataFrame({"total": g[score_col].sum(), "tasks": g[task_col].nunique()})
    out["mean"] = out.total / len(tasks)
    contrib = (hit.sort_values([skill_col, score_col], ascending=[True, False], kind="mergesort")
               .groupby(skill_col)[[task_col, score_col]]
               .apply(lambda d: list(zip(d[task_col], d[score_col]))))
    out["contributions"] = contrib
    out = out.sort_values("total", ascending=False, kind="mergesort")   # stable: name breaks ties
    return out.reset_index()[cols]


def selection_settings(cfg=None, selection=None):
    """The selection dict: `selection` if given, else cfg["mapping"]["selection"]; validated."""
    s = dict(selection if selection is not None else cfg["mapping"]["selection"])
    mode = s.get("mode")
    if mode not in MODES:
        raise ValueError(f"mapping.selection.mode must be one of {MODES}, got {mode!r}")
    need = {"top_n": ["n"], "relative": ["alpha", "min_k", "max_k"],
            "absolute": ["tau", "min_k", "max_k"]}[mode]
    missing = [k for k in need if s.get(k) is None]
    if missing:
        raise ValueError(f"mapping.selection mode {mode} needs {missing}")
    if mode == "top_n" and int(s["n"]) < 1:
        raise ValueError("mapping.selection.n must be >= 1")
    if mode != "top_n" and not 0 <= int(s["min_k"]) <= int(s["max_k"]):
        raise ValueError("mapping.selection needs 0 <= min_k <= max_k")
    return s


def keep_count(ranked, s):
    """How many of the ranked skills (highest total first) the settings keep."""
    if s["mode"] == "top_n":
        return min(int(s["n"]), len(ranked))
    if s["mode"] == "relative":
        best = ranked.total.iloc[0] if len(ranked) else 0.0
        k = int((ranked.total >= s["alpha"] * best).sum()) if best > 0 else 0
    else:
        k = int((ranked["mean"] >= s["tau"]).sum())
    return min(max(k, int(s["min_k"])), int(s["max_k"]), len(ranked))


def select_skills(task_ids, table, cfg=None, *, selection=None, skill_col="skill",
                  score_col="score", task_col="task_id"):
    """rank_skills, cut to the skills that mapping.selection keeps (highest total first).

    relative/absolute pick the skills above the cut, then trim to max_k or pad to min_k from
    the ranking. relative with a best total <= 0 (possible with centred scores) keeps min_k.
    """
    s = selection_settings(cfg, selection)
    ranked = rank_skills(task_ids, table, skill_col, score_col, task_col)
    return ranked.head(keep_count(ranked, s)).reset_index(drop=True)
