"""Sprint 6: the full pipeline for one new initiative, as a function (used by src.run and the demo).

  initiative text -> LLM activities -> candidate tasks per activity -> chosen tasks -> skills

Same steps, prompts and matcher as the Sprint 5 evaluation (src.initiatives.map_tasks), so a typed
initiative is mapped exactly like the 30 gold-set ones. Every LLM answer is cached on disk
(data/llm_cache), so the same text twice costs nothing and gives the same result.

    from src.initiatives import live
    pipe = live.Pipeline()                  # loads config, taxonomy, statements, skill table once
    res = pipe.run("Help people adopt AI")  # a LiveResult
    res.tasks, res.skills, res.status, res.cost_usd

Errors are raised as LiveError with a message meant for the user (missing key, empty or too long
text, LLM failure). "No match" is not an error: res.status says whether the initiative is inside
the taxonomy, partly, or not at all, and res.activities shows which activities found no task.
"""
import csv
import hashlib
import json
import logging
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from src.config import load_config
from src.initiatives import map_tasks as mt
from src.llm_client import MissingKeyError

log = logging.getLogger("taxonomy.live")

SKILL_MAP = Path("demo/data/task_skill_map.csv")
RUN_LOG_COLUMNS = ["timestamp", "run_id", "provider", "model", "matcher", "chars", "activities",
                   "activities_matched", "tasks", "status", "api_calls", "cache_hits",
                   "input_tokens", "output_tokens", "cost_usd", "seconds", "error"]

IN_TAXONOMY = "in taxonomy"
PARTLY = "partly outside taxonomy"
OUTSIDE = "outside taxonomy"


class LiveError(RuntimeError):
    """A problem the user can act on; the message says what to do."""


@dataclass
class LiveResult:
    text: str
    run_id: str
    matcher: str
    activities: pd.DataFrame      # activity_no, activity, rank, task_id, similarity[, picked]
    tasks: pd.DataFrame           # task_id, name, l2_name, l3_name, score, activities
    skills: pd.DataFrame          # skill, score, tasks (summed affinity over the chosen tasks)
    status: str                   # IN_TAXONOMY | PARTLY | OUTSIDE
    unmatched: list = field(default_factory=list)   # activities with no task
    api_calls: int = 0
    cache_hits: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float | None = None
    seconds: float = 0.0

    def summary(self):
        cost = "n/a" if self.cost_usd is None else f"${self.cost_usd:.4f}"
        return (f"{len(self.tasks)} tasks, {len(self.skills)} skills ({self.status}); "
                f"LLM {self.api_calls} calls, {self.cache_hits} cached, "
                f"{self.input_tokens:,} in / {self.output_tokens:,} out tokens, {cost}; "
                f"{self.seconds:.1f}s")


class Pipeline:
    def __init__(self, cfg=None, matcher=None, cache_only=False):
        self.cfg = cfg or load_config()
        self.live = self.cfg.get("live", {})
        params = json.loads(mt.PARAMS.read_text())
        self.matcher = matcher or self.live.get("matcher") or params["matcher"]
        if self.matcher not in mt.MATCHERS:
            raise LiveError(f"unknown matcher {self.matcher!r}; use one of {mt.MATCHERS}")
        p = params["matchers"][self.matcher]
        self.params = {"threshold": p["threshold"], "second_margin": p["second_margin"]}
        try:
            self.client = mt.make_client({**self.cfg, "sprint": "sprint6",
                                          "cache_only": cache_only})
        except MissingKeyError as e:
            raise LiveError(f"{e}. Without a key only the whole-text baseline is available.") from e
        self.d, self.leaves, self.cen = mt.load_taxonomy()
        self.stmts = mt.load_statements()
        self.info = self.leaves.set_index("id")
        self.l2 = {n["id"]: n["name"] for n in self.d["l2"]}
        self.l3 = {n["id"]: n["name"] for n in self.d["l3"]}
        self.skill_map = load_skill_map()

    # ---------- the steps ----------

    def run(self, text):
        text = (text or "").strip()
        max_chars = self.live.get("max_chars", 4000)
        if not text:
            raise LiveError("the initiative text is empty")
        if len(text) > max_chars:
            raise LiveError(f"the initiative is {len(text):,} characters; the limit is "
                            f"{max_chars:,} (live.max_chars). Shorten it to the goal and scope.")
        run_id = hashlib.sha256(text.encode()).hexdigest()[:10]
        before = (self.client.api_calls, self.client.cache_hits, self.client.input_tokens,
                  self.client.output_tokens)
        t0 = time.time()
        log.info("run %s: %d chars, matcher %s", run_id, len(text), self.matcher)
        try:
            acts = mt.map_initiative(self.client, text, self.d, self.leaves, self.cen,
                                     self.stmts, self.matcher)
        except MissingKeyError as e:
            self._log_run(run_id, text, before, t0, error=str(e))
            raise LiveError(f"{e}. Add the API key to .env to map new text.") from e
        except Exception as e:     # API/network/schema problems: log, then give a clear message
            self._log_run(run_id, text, before, t0, error=f"{type(e).__name__}: {e}")
            log.exception("run %s failed", run_id)
            raise LiveError(f"the LLM step failed ({type(e).__name__}: {e}). "
                            "Try again; if it keeps failing, check the key and network.") from e
        if acts.empty:
            self._log_run(run_id, text, before, t0, error="no activities")
            raise LiveError("the LLM returned no activities for this text; describe the "
                            "initiative's goal and the work it involves")

        chosen = mt.select_tasks(acts, **self.params)
        tasks = self._tasks_frame(chosen)
        n_acts = acts.activity_no.nunique()
        matched = {a for _, (_, nos) in chosen.items() for a in nos}
        unmatched = (acts[~acts.activity_no.isin(matched)]
                     .drop_duplicates("activity_no").activity.tolist())
        share = len(matched) / n_acts
        if not chosen or share < self.live.get("min_activities_matched", 0.25):
            status = OUTSIDE       # nothing, or only a stray activity, found a task
        elif unmatched:
            status = PARTLY
        else:
            status = IN_TAXONOMY
        res = LiveResult(text=text, run_id=run_id, matcher=self.matcher, activities=acts,
                         tasks=tasks, skills=self.rank_skills(list(tasks.task_id)),
                         status=status, unmatched=unmatched)
        self._usage(res, before, t0)
        self._log_run(run_id, text, before, t0, res=res, n_acts=n_acts, n_matched=len(matched))
        log.info("run %s: %s", run_id, res.summary())
        return res

    def _tasks_frame(self, chosen):
        rows = [{"task_id": t, "name": self.info.loc[t, "name"],
                 "l2_name": self.l2[self.info.loc[t, "l2"]],
                 "l3_name": self.l3[self.info.loc[t, "l3"]],
                 "score": round(score, 4), "activities": ";".join(map(str, nos))}
                for t, (score, nos) in chosen.items()]
        cols = ["task_id", "name", "l2_name", "l3_name", "score", "activities"]
        return pd.DataFrame(rows, columns=cols).sort_values("score", ascending=False,
                                                             ignore_index=True)

    def rank_skills(self, task_ids):
        """Skills for a set of tasks: affinity summed over the tasks, top N (as the demo)."""
        cols = ["skill", "score", "tasks"]
        if self.skill_map is None or not task_ids:
            return pd.DataFrame(columns=cols)
        hit = self.skill_map[self.skill_map.task_id.isin(task_ids)]
        agg = (hit.groupby("skill").agg(score=("score", "sum"), tasks=("task_id", "nunique"))
               .sort_values("score", ascending=False).head(self.live.get("top_skills", 7)))
        return agg.reset_index()[cols].round({"score": 4})

    # ---------- accounting ----------

    def price(self):
        return (self.live.get("price_per_mtok") or {}).get(self.client.model)

    def _usage(self, res, before, t0):
        c = self.client
        res.api_calls = c.api_calls - before[0]
        res.cache_hits = c.cache_hits - before[1]
        res.input_tokens = c.input_tokens - before[2]
        res.output_tokens = c.output_tokens - before[3]
        p = self.price()
        if p:
            res.cost_usd = round((res.input_tokens * p[0] + res.output_tokens * p[1]) / 1e6, 6)
        elif res.api_calls == 0:
            res.cost_usd = 0.0
        res.seconds = round(time.time() - t0, 2)

    def _log_run(self, run_id, text, before, t0, res=None, n_acts=0, n_matched=0, error=""):
        path = Path(self.live.get("run_log", "reports/live/run_log.csv"))
        path.parent.mkdir(parents=True, exist_ok=True)
        if res is None:
            res = LiveResult(text, run_id, self.matcher, pd.DataFrame(), pd.DataFrame(),
                             pd.DataFrame(), status="error")
            self._usage(res, before, t0)
        row = {"timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "run_id": run_id, "provider": self.client.provider, "model": self.client.model,
               "matcher": self.matcher, "chars": len(text), "activities": n_acts,
               "activities_matched": n_matched, "tasks": len(res.tasks), "status": res.status,
               "api_calls": res.api_calls, "cache_hits": res.cache_hits,
               "input_tokens": res.input_tokens, "output_tokens": res.output_tokens,
               "cost_usd": "" if res.cost_usd is None else res.cost_usd,
               "seconds": res.seconds, "error": error}
        new = not path.exists()
        with open(path, "a", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=RUN_LOG_COLUMNS)
            if new:
                w.writeheader()
            w.writerow(row)


def load_skill_map(path=SKILL_MAP):
    if not path.exists():
        return None
    m = pd.read_csv(path, dtype={"task_id": str})
    m["task_id"] = m.task_id.str.zfill(3)
    return m
