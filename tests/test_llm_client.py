"""LLM client: cache, cache-only mode, missing-key error. No API calls."""
import json

import pytest

from src.llm_client import LLMClient, MissingKeyError

SCHEMA = {"type": "object", "properties": {"x": {"type": "string"}}}


def make(tmp_path, **extra):
    return LLMClient({"llm": {"provider": "anthropic", "model": "claude-opus-5-5"},
                      "cache_dir": str(tmp_path / "cache"),
                      "token_log": str(tmp_path / "tokens.csv"), **extra})


def test_missing_key_is_a_clear_error(tmp_path, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(MissingKeyError, match="ANTHROPIC_API_KEY"):
        make(tmp_path)


def test_cache_only_never_builds_an_api_client(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "not-a-real-key")
    c = make(tmp_path, cache_only=True)
    assert c._client is None
    with pytest.raises(MissingKeyError, match="not in the cache"):
        c.extract_json("sys", "user", "t", SCHEMA)
    assert c.api_calls == 0


def test_cached_answer_is_returned_without_a_call(tmp_path):
    c = make(tmp_path, cache_only=True)
    c.cache_path("sys", "user", SCHEMA).write_text(json.dumps({"result": {"x": "hi"}}))
    assert c.extract_json("sys", "user", "t", SCHEMA) == {"x": "hi"}
    assert (c.cache_hits, c.api_calls, c.input_tokens) == (1, 0, 0)
    assert not (tmp_path / "tokens.csv").exists()       # cache hits cost nothing, log nothing


def test_cache_key_depends_on_prompt_and_model(tmp_path):
    c = make(tmp_path, cache_only=True)
    a = c.cache_path("sys", "user", SCHEMA)
    assert a == c.cache_path("sys", "user", SCHEMA)
    assert a != c.cache_path("sys", "user 2", SCHEMA)
    c.model = "other-model"
    assert a != c.cache_path("sys", "user", SCHEMA)
