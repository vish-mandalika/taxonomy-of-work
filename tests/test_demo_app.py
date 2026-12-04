"""Demo app smoke test (streamlit.testing): renders with no exceptions. No API calls."""
from pathlib import Path

import pytest

APP = str(Path(__file__).resolve().parent.parent / "demo/app.py")


@pytest.fixture(scope="module")
def at():
    from streamlit.testing.v1 import AppTest
    return AppTest.from_file(APP, default_timeout=300).run()


def test_app_renders(at):
    assert not at.exception
    assert len(at.tabs) == 4


def test_typed_text_shows_baseline_and_live_button(at):
    at.text_area[0].input("Repair bridges and inspect them every year").run()
    assert not at.exception
    assert any("full pipeline" in b.label for b in at.button)
    assert any("Supporting postings" in m.value for m in at.markdown)


def test_gold_initiative_shows_supporting_postings():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(APP, default_timeout=300)
    at.query_params["view"] = "Initiatives"
    at.query_params["initiative"] = "T17"
    at.run()
    assert not at.exception
    assert any("Supporting postings" in m.value for m in at.markdown)
    assert any("tw-ev" in m.value for m in at.markdown)


def test_csv_upload_runs_the_pipeline(pipe, monkeypatch):
    """Upload 2 gold initiatives with no API key: the demo falls back to the committed cache."""
    import pandas as pd
    import streamlit as st
    from streamlit.testing.v1 import AppTest
    key = {"anthropic": "ANTHROPIC_API_KEY", "groq": "GROQ_API_KEY"}[pipe.cfg["llm"]["provider"]]
    monkeypatch.setenv(key, "")         # empty, so .env doesn't refill it: same as no key
    st.cache_resource.clear()           # don't reuse a pipeline built with a key

    from tests.conftest import cached
    inits = pd.read_csv("data/initiatives/initiatives.csv", dtype=str).head(2)
    if not all(cached(pipe, t) for t in inits.description):
        pytest.skip("gold initiatives not in the local LLM cache")
    data = inits[["initiative_id", "description"]].to_csv(index=False).encode()
    at = AppTest.from_file(APP, default_timeout=300).run()
    at.file_uploader[0].upload("mine.csv", data, "text/csv").run()
    [b for b in at.button if b.label.startswith("Map all")][0].click().run()
    assert not at.exception and not at.error
    table = [d.value for d in at.dataframe if "Initiative" in d.value.columns][0]
    assert list(table.Initiative) == list(inits.initiative_id)
    assert {m.label: m.value for m in at.metric}["New LLM calls"] == "0"
    assert len(at.get("download_button")) == 5
    assert any("No API key" in i.value for i in at.info)
    st.cache_resource.clear()
