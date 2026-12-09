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
    sel = pipe.cfg["mapping"]["selection"]
    assert 0 < len(r.skills) <= (sel["n"] if sel["mode"] == "top_n" else sel["max_k"])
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


def test_supporting_postings(pipe):
    """Evidence for each task: k lines from that task, one per posting, best match first."""
    from src.initiatives.live import POSTING_COLUMNS, supporting_postings
    q = {"032": ["Interview witnesses and build criminal cases for prosecutors"],
         "019": ["Audit flagged payments"], "999": ["not a task"], "042": ["  "]}
    p = supporting_postings(pipe.stmts, pipe.d["embedding_model"], q, k=3)
    assert list(p.columns) == POSTING_COLUMNS
    assert set(p.task_id) == {"032", "019"}          # unknown task and blank query skipped
    meta = pipe.stmts[0]
    for t, g in p.groupby("task_id"):
        assert len(g) == 3 and g.posting_id.is_unique and g.text.is_unique
        assert list(g["rank"]) == [1, 2, 3] and g.similarity.is_monotonic_decreasing
        own = meta[meta.leaf == t]
        assert set(g.text) <= set(own.text)          # lines really belong to that task
    assert supporting_postings(pipe.stmts, "unused", {}, k=3).empty


def test_live_result_has_postings(pipe):
    items = read_initiatives(pd.read_csv("data/initiatives/initiatives.csv", dtype=str))
    text = dict(items)["T17"]
    if not cached(pipe, text):
        pytest.skip("T17 not in the local LLM cache")
    r = pipe.run(text)
    assert set(r.postings.task_id) == set(r.tasks.task_id)
    assert (r.postings.groupby("task_id").size() <= pipe.live.get("supporting_postings", 3)).all()
    out = run_many(pipe, [("T17", text)])
    assert len(out["postings"]) == len(r.postings) and set(out["postings"].initiative_id) == {"T17"}


def test_open_pipeline_without_key_is_cache_only(cfg, monkeypatch):
    """No key: open_pipeline() gives a cache-only pipeline; cached text maps, new text asks for it."""
    from src.initiatives.live import open_pipeline
    key = {"anthropic": "ANTHROPIC_API_KEY", "groq": "GROQ_API_KEY"}[cfg["llm"]["provider"]]
    monkeypatch.setenv(key, "")
    p = open_pipeline(cfg)
    assert p.cache_only and p.client._client is None
    with pytest.raises(LiveError, match="Add the API key"):
        p.run("A text nobody has ever mapped: zq9 llamas audit lighthouse budgets")
    if cached(p, TA_EXAMPLE):
        assert len(p.run(TA_EXAMPLE).tasks) > 0
    assert p.client.api_calls == 0


def test_open_pipeline_with_key_calls_the_api(cfg, monkeypatch):
    from src.initiatives.live import open_pipeline
    key = {"anthropic": "ANTHROPIC_API_KEY", "groq": "GROQ_API_KEY"}[cfg["llm"]["provider"]]
    monkeypatch.setenv(key, "test-not-a-real-key")   # client is built, never used here
    assert not open_pipeline(cfg).cache_only
