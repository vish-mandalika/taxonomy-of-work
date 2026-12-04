"""One command: initiative(s) in, tasks and skills out (Sprint 6).

  HF_HUB_OFFLINE=1 python -m src.run --initiative "A company wants more of its people to adopt AI."
  HF_HUB_OFFLINE=1 python -m src.run --csv my_initiatives.csv      # columns: description [, initiative_id]
  HF_HUB_OFFLINE=1 python -m src.run --csv data/initiatives/initiatives.csv --cache-only

Everything comes from config.yaml: LLM provider/model (llm:), matcher, number of skills, cost
table and output folder (live:). The LLM key is read from .env. Answers are cached in
data/llm_cache, so a re-run is free and gives the same output; --cache-only never calls the API
(useful to reproduce results without a key).

Writes to live.out_dir (default reports/live/):
  <name>_tasks.csv        initiative_id, task_id, name, area, group, score, activities
  <name>_skills.csv       initiative_id, skill, score, tasks
  <name>_postings.csv     initiative_id, task_id, rank, text, posting_title, agency, posting_id,
                          similarity: the job-posting lines behind each task (supporting evidence)
  <name>_activities.csv   the LLM's activities and their candidate tasks (picked = chosen)
  <name>_summary.csv      one row per initiative: status, counts, calls, tokens, cost, error
and appends one row per initiative to live.run_log. Exit code 1 if any initiative failed.
"""
import argparse
import logging
import sys
from pathlib import Path

import pandas as pd

from src.config import load_config
from src.initiatives.live import LiveError, Pipeline, read_initiatives, run_many


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--initiative", help="initiative text")
    src.add_argument("--csv", help="CSV with initiative_id and description columns")
    ap.add_argument("--matcher", help="override live.matcher: centroid | statements | llm_pick")
    ap.add_argument("--cache-only", action="store_true", help="never call the LLM API")
    ap.add_argument("--name", help="output file prefix (default: the CSV name, or 'initiative')")
    ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO if a.verbose else logging.WARNING,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    if a.csv:
        try:
            items = read_initiatives(pd.read_csv(a.csv, dtype=str))
        except LiveError as e:
            sys.exit(f"{a.csv}: {e}")
        name = a.name or Path(a.csv).stem
    else:
        items = [("I01", a.initiative)]
        name = a.name or "initiative"

    cfg = load_config()
    try:
        pipe = Pipeline(cfg, matcher=a.matcher, cache_only=a.cache_only)
    except LiveError as e:
        sys.exit(f"error: {e}")

    def progress(n, iid, r, err):
        if err is not None:
            print(f"{iid}: FAILED - {err}", file=sys.stderr)
            return
        print(f"{iid}: {r.summary()}")
        if len(items) == 1:
            show(r)

    res = run_many(pipe, items, on_result=progress)
    out = Path(cfg.get("live", {}).get("out_dir", "reports/live"))
    out.mkdir(parents=True, exist_ok=True)
    for part in ("tasks", "skills", "postings", "activities", "summary"):
        res[part].to_csv(out / f"{name}_{part}.csv", index=False)
    s = res["summary"]
    ok = s[s.status != "error"]
    calls = int(ok.api_calls.sum()) if len(ok) else 0
    cost = pd.to_numeric(ok.get("cost_usd"), errors="coerce").sum() if len(ok) else 0
    print(f"\n{len(ok)}/{len(s)} initiatives mapped; {calls} API calls, cost ${cost:.4f}; "
          f"wrote {out}/{name}_*.csv")
    return 1 if len(ok) < len(s) else 0


def show(r):
    """Readable output for a single initiative."""
    print(f"\nStatus: {r.status}")
    print("\nActivities -> tasks")
    names = r.tasks.set_index("task_id").name
    for no, g in r.activities.groupby("activity_no"):
        hit = [t for t, nos in zip(r.tasks.task_id, r.tasks.activities)
               if str(no) in nos.split(";")]
        found = ", ".join(f"{t} {names[t]}" for t in hit) or "no good match in the taxonomy"
        print(f"  {no}. {g.activity.iloc[0]}\n     -> {found}")
    print("\nTasks")
    for t in r.tasks.itertuples():
        print(f"  {t.task_id} {t.name} ({t.l3_name} > {t.l2_name})  {t.score:.2f}")
        for p in r.postings[r.postings.task_id == t.task_id].itertuples():
            print(f"      \"{p.text}\"\n        - {p.posting_title}, {p.agency}")
    print("\nSkills")
    for s in r.skills.itertuples():
        print(f"  {s.skill}  {s.score:.2f}  (from {s.tasks} task{'s' * (s.tasks != 1)})")


if __name__ == "__main__":
    sys.exit(main())
