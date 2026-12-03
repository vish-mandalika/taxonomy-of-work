"""The live pipeline end to end, cache-only (loads the embedding model; no API calls)."""
import pandas as pd
import pytest

from src.initiatives.live import IN_TAXONOMY, PARTLY, LiveError, read_initiatives, run_many
from tests.conftest import cached

TA_EXAMPLE = "A company wants more of its people to adopt AI."


def test_rejects_empty_and_too_long_text(pipe):
    with pytest.raises(LiveError, match="empty"):
        pipe.run("   ")
    with pytest.raises(LiveError, match="limit"):
        pipe.run("x" * (pipe.live.get("max_chars", 4000) + 1))


def test_uncached_text_in_cache_only_mode_fails_cleanly(pipe):
    with pytest.raises(LiveError, match="not in the cache"):
        pipe.run("A text nobody has ever mapped: zq9 llamas audit lighthouse budgets")
    assert pipe.client.api_calls == 0


def test_ta_example(pipe):
    if not cached(pipe, TA_EXAMPLE):
        pytest.skip("TA example not in the local LLM cache")
    r = pipe.run(TA_EXAMPLE)
    assert r.api_calls == 0 and r.cost_usd == 0.0
    assert "042" in set(r.tasks.task_id)            # training programs
    assert r.status in (IN_TAXONOMY, PARTLY)
    assert 0 < len(r.skills) <= pipe.live.get("top_skills", 7)
    assert set(r.tasks.task_id) <= set(pipe.leaves.id)


def test_reproduces_sprint5_gold_results(pipe):
    """Cache-only on the 30 gold initiatives gives exactly the committed Sprint 5 task output."""
    items = read_initiatives(pd.read_csv("data/initiatives/initiatives.csv", dtype=str))
    if not cached(pipe, items[0][1]):
        pytest.skip("Sprint 5 answers not in the local LLM cache")
    out = run_many(pipe, items)
    assert (out["summary"].status != "error").all()
    got = set(zip(out["tasks"].initiative_id, out["tasks"].task_id))
    ref = pd.read_csv("demo/data/initiative_tasks.csv", dtype=str)
    assert got == set(zip(ref.initiative_id, ref.task_id))
    assert pipe.client.api_calls == 0


def test_cli_exit_code_and_outputs(cfg, tmp_path, monkeypatch):
    import src.run as run
    monkeypatch.setattr(run, "load_config", lambda: {**cfg, "live": {**cfg["live"],
                                                                     "out_dir": str(tmp_path)}})
    csv = tmp_path / "in.csv"
    pd.DataFrame({"description": ["A text nobody has ever mapped: zq9 llamas"]}).to_csv(csv, index=False)
    assert run.main(["--csv", str(csv), "--cache-only"]) == 1      # failed row -> exit 1
    s = pd.read_csv(tmp_path / "in_summary.csv")
    assert list(s.status) == ["error"]
