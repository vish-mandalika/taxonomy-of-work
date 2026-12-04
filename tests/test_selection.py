"""src.mapping.selection: pure functions, small hand-made tables (no DB, no models, no API)."""
import pandas as pd
import pytest

from src.mapping.selection import rank_skills, select_skills

# 2 tasks x 5 skills; totals: A 1.8, B 1.6, C 1.0, D 0.5, E 0.2
TABLE = pd.DataFrame({
    "task_id": ["001"] * 5 + ["002"] * 5,
    "skill": list("ABCDE") * 2,
    "score": [0.9, 0.8, 0.6, 0.3, 0.1, 0.9, 0.8, 0.4, 0.2, 0.1],
})
TASKS = ["001", "002"]


def sel(**s):
    return list(select_skills(TASKS, TABLE, selection=s).skill)


def test_rank_skills_totals_mean_and_contributions():
    r = rank_skills(TASKS, TABLE)
    assert list(r.skill) == list("ABCDE")
    assert r.total.round(6).tolist() == [1.8, 1.6, 1.0, 0.5, 0.2]
    assert r["mean"].round(6).tolist() == [0.9, 0.8, 0.5, 0.25, 0.1]
    assert r.tasks.tolist() == [2] * 5
    assert r.contributions[2] == [("001", 0.6), ("002", 0.4)]


def test_rank_skills_ignores_other_tasks_and_duplicate_ids():
    r = rank_skills(["001", "001", "999"], TABLE)
    assert r.total.round(6).tolist() == [0.9, 0.8, 0.6, 0.3, 0.1]
    # 2 distinct given tasks ("001" once, "999" has no rows and counts as 0)
    assert r["mean"].round(6).tolist() == [0.45, 0.4, 0.3, 0.15, 0.05]
    assert rank_skills([], TABLE).empty and rank_skills(["999"], TABLE).empty


def test_ties_broken_by_skill_name():
    t = pd.DataFrame({"task_id": ["001"] * 3, "skill": ["Zeta", "Alpha", "Mid"], "score": [0.5, 0.5, 0.9]})
    assert list(rank_skills(["001"], t).skill) == ["Mid", "Alpha", "Zeta"]


def test_top_n():
    assert sel(mode="top_n", n=2) == ["A", "B"]
    assert sel(mode="top_n", n=9) == list("ABCDE")


def test_relative_with_bounds():
    assert sel(mode="relative", alpha=0.5, min_k=0, max_k=9) == ["A", "B", "C"]    # >= 0.9
    assert sel(mode="relative", alpha=0.5, min_k=0, max_k=2) == ["A", "B"]         # trimmed
    assert sel(mode="relative", alpha=0.95, min_k=3, max_k=8) == ["A", "B", "C"]   # padded


def test_absolute_with_bounds():
    assert sel(mode="absolute", tau=0.5, min_k=0, max_k=9) == ["A", "B", "C"]      # mean >= 0.5
    assert sel(mode="absolute", tau=0.99, min_k=1, max_k=9) == ["A"]


def test_reads_config_and_validates():
    cfg = {"mapping": {"selection": {"mode": "top_n", "n": 3}}}
    assert list(select_skills(TASKS, TABLE, cfg).skill) == ["A", "B", "C"]
    with pytest.raises(ValueError, match="mode"):
        sel(mode="best")
    with pytest.raises(ValueError, match="alpha"):
        sel(mode="relative", alpha=None, min_k=3, max_k=8)
    with pytest.raises(ValueError, match="min_k"):
        sel(mode="absolute", tau=0.5, min_k=5, max_k=3)


def test_section_b_style_table_sparse_and_negative():
    """Other column names; sparse rows (missing = 0 in the mean); centred scores can be negative."""
    sb = pd.DataFrame({"task_id": ["001", "001", "002"], "sb_topic": [7, 9, 7],
                       "semantic_centred": [0.2, -0.1, 0.4]})
    kw = dict(skill_col="sb_topic", score_col="semantic_centred")
    r = rank_skills(TASKS, sb, **kw)
    assert list(r.sb_topic) == [7, 9]
    assert r["mean"].round(6).tolist() == [0.3, -0.05]
    s = select_skills(TASKS, sb, selection={"mode": "relative", "alpha": 0.9, "min_k": 0, "max_k": 8}, **kw)
    assert list(s.sb_topic) == [7]
    neg = sb.assign(semantic_centred=[-0.2, -0.1, -0.4])    # best total <= 0 -> keep min_k
    s = select_skills(TASKS, neg, selection={"mode": "relative", "alpha": 0.9, "min_k": 1, "max_k": 8}, **kw)
    assert list(s.sb_topic) == [9]


def test_matches_live_pipeline_on_real_table():
    """Default top_n 7 on the committed table equals the old groupby / head(7) for every task pair."""
    m = pd.read_csv("demo/data/task_skill_map.csv", dtype={"task_id": str})
    ids = sorted(m.task_id.unique())
    for tasks in [ids[:3], ids[10:12], ids[-5:]]:
        old = (m[m.task_id.isin(tasks)].groupby("skill").score.sum()
               .sort_values(ascending=False).head(7))
        new = select_skills(tasks, m, selection={"mode": "top_n", "n": 7})
        assert list(new.skill) == list(old.index)
        assert new.total.tolist() == old.tolist()
