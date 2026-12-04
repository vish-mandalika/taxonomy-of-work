"""Fast checks of the live-pipeline rules (no model loading, no API)."""
import pandas as pd
import pytest

from src.initiatives.live import (IN_TAXONOMY, OUTSIDE, PARTLY, LiveError, classify,
                                  read_initiatives, run_many)


@pytest.mark.parametrize("n, matched, want", [
    (8, 8, IN_TAXONOMY),
    (8, 7, PARTLY),
    (8, 2, PARTLY),        # 25% is enough to claim tasks
    (8, 1, OUTSIDE),       # a single stray activity is not
    (6, 0, OUTSIDE),
])
def test_status(n, matched, want):
    assert classify(n, matched, 0.25) == want


def test_read_initiatives_ids_blanks_and_case():
    df = pd.DataFrame({"Description": ["Fix roads", "  ", "Hire nurses"]})
    assert read_initiatives(df) == [("U01", "Fix roads"), ("U03", "Hire nurses")]
    df = pd.DataFrame({"initiative_id": ["A", ""], "description": ["x", "y"]})
    assert read_initiatives(df) == [("A", "x"), ("U02", "y")]


@pytest.mark.parametrize("df, msg", [
    (pd.DataFrame({"text": ["x"]}), "description"),
    (pd.DataFrame({"description": ["", None]}), "no non-empty"),
    (pd.DataFrame({"initiative_id": ["A", "A"], "description": ["x", "y"]}), "duplicate"),
    (pd.DataFrame({"description": ["a", "b", "c"]}), "limit is 2"),
])
def test_read_initiatives_rejects(df, msg):
    with pytest.raises(LiveError, match=msg):
        read_initiatives(df, max_rows=2)


class FakeResult:
    def __init__(self, text):
        self.status, self.unmatched = IN_TAXONOMY, []
        self.activities = pd.DataFrame({"activity_no": [1], "activity": [text]})
        self.tasks = pd.DataFrame({"task_id": ["042"], "name": ["Train"], "score": [0.5],
                                   "activities": ["1"]})
        self.skills = pd.DataFrame({"skill": ["Instructing"], "score": [1.0], "tasks": [1]})
        self.postings = pd.DataFrame({"task_id": ["042"], "rank": [1], "text": ["Teach"]})
        self.api_calls = self.cache_hits = self.input_tokens = self.output_tokens = 0
        self.cost_usd = 0.0


class FakePipe:
    def run(self, text):
        if text == "bad":
            raise LiveError("boom")
        return FakeResult(text)


def test_run_many_keeps_going_after_a_failure():
    seen = []
    out = run_many(FakePipe(), [("A", "ok"), ("B", "bad"), ("C", "ok too")],
                   on_result=lambda n, iid, r, e: seen.append((iid, e is None)))
    assert seen == [("A", True), ("B", False), ("C", True)]
    s = out["summary"].set_index("initiative_id")
    assert list(s.status) == [IN_TAXONOMY, "error", IN_TAXONOMY]
    assert s.loc["B", "error"] == "boom"
    assert list(out["tasks"].initiative_id) == ["A", "C"]
    assert out["tasks"].columns[0] == "initiative_id"
