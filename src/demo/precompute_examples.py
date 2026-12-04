"""Run extra demo initiatives (not in the gold set) through the full pipeline, ahead of time.

  python -m src.demo.precompute_examples

Typed-in text in the demo only gets the fast whole-text baseline, because the full pipeline
needs LLM calls. Initiatives listed in demo/data/extra_initiatives.csv (initiative_id, title,
description) are run once here with the chosen matcher (reports/sprint5_task_params.json) and
cached, so the demo shows their activities, tasks and skills with no API call. They are never
scored: they are not part of the gold set.

Writes demo/data/extra_activities.csv and demo/data/extra_tasks.csv (same columns as
initiative_activities.csv / initiative_tasks.csv).
"""
import json
from pathlib import Path

import pandas as pd

from src.config import load_config
from src.initiatives import map_tasks as mt

EXTRA = Path("demo/data/extra_initiatives.csv")
ACTS = Path("demo/data/extra_activities.csv")
TASKS = Path("demo/data/extra_tasks.csv")


def main():
    cfg = load_config()
    d, leaves, cen = mt.load_taxonomy()
    stmts = mt.load_statements()
    client = mt.make_client(cfg)
    params = json.loads(mt.PARAMS.read_text(encoding="utf-8"))
    matcher = params["matcher"]
    p = params["matchers"][matcher]
    extra = pd.read_csv(EXTRA, dtype=str)
    parts = []
    for r in extra.itertuples():
        m = mt.map_initiative(client, r.description, d, leaves, cen, stmts, matcher)
        m.insert(0, "initiative_id", r.initiative_id)
        parts.append(m)
    acts = pd.concat(parts, ignore_index=True)
    acts.to_csv(ACTS, index=False)
    tasks = mt.tasks_table(acts, {"threshold": p["threshold"], "second_margin": p["second_margin"]})
    tasks.to_csv(TASKS, index=False)
    print(f"LLM: {client.api_calls} API calls, {client.cache_hits} cached; "
          f"wrote {ACTS} and {TASKS} ({len(tasks)} initiative-task links, {matcher})")


if __name__ == "__main__":
    main()
