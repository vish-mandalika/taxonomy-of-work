"""Shared fixtures. Run from anywhere:  HF_HUB_OFFLINE=1 python -m pytest

Tests never call an LLM API: every Pipeline here is cache-only. Tests that need the local LLM
cache (data/llm_cache, git-ignored) skip themselves when the cached answers aren't there.
"""
import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)               # the pipeline reads repo-relative paths


@pytest.fixture(scope="session")
def cfg(tmp_path_factory):
    from src.config import load_config
    c = load_config()
    log = tmp_path_factory.mktemp("live") / "run_log.csv"
    c["live"] = {**c.get("live", {}), "run_log": str(log)}   # keep test runs out of the real log
    return c


@pytest.fixture(scope="session")
def pipe(cfg):
    """A cache-only pipeline: loads the taxonomy and embeddings once, never calls the API."""
    from src.initiatives.live import Pipeline
    return Pipeline(cfg, cache_only=True)


def cached(pipe, text):
    """True if both LLM answers for this text are already in the cache."""
    from src.initiatives.live import LiveError
    try:
        pipe.run(text)
        return True
    except LiveError:
        return False
