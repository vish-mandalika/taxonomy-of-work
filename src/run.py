"""One command: initiative(s) in, tasks and skills out (Sprint 6).

  HF_HUB_OFFLINE=1 python -m src.run --initiative "A company wants more of its people to adopt AI."
  HF_HUB_OFFLINE=1 python -m src.run --csv my_initiatives.csv      # columns: initiative_id, description
  HF_HUB_OFFLINE=1 python -m src.run --csv data/initiatives/initiatives.csv --cache-only

Everything comes from config.yaml: LLM provider/model (llm:), matcher, number of skills, cost
table and output folder (live:). The LLM key is read from .env. Answers are cached in
data/llm_cache, so a re-run is free and gives the same output; --cache-only never calls the API
(useful to reproduce results without a key).

Writes to live.out_dir (default reports/live/):
  <name>_tasks.csv        initiative_id, task_id, name, area, group, score, activities
  <name>_skills.csv       initiative_id, skill, score, tasks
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
from src.initiatives.live import LiveError, Pipeline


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
        df = pd.read_csv(a.csv, dtype=str).fillna("")
        missing = {"initiative_id", "description"} - set(df.columns)
        if missing:
            sys.exit(f"{a.csv}: missing column(s) {sorted(missing)}")
        items = list(zip(df.initiative_id, df.description))
        name = a.name or Path(a.csv).stem
    else:
        items = [("I01", a.initiative)]
        name = a.name or "initiative"

    cfg = load_config()
    try:
        pipe = Pipeline(cfg, matcher=a.matcher, cache_only=a.cache_only)
    except LiveError as e:
        sys.exit(f"error: {e}")

    tasks, skills, acts, summary = [], [], [], []
    for iid, text in items:
        row = {"initiative_id": iid}
        try:
            r = pipe.run(text)
        except LiveError as e:
            print(f"{iid}: FAILED - {e}", file=sys.stderr)
            summary.append({**row, "status": "error", "error": str(e)})
            continue
        tasks.append(r.tasks.assign(initiative_id=iid))
        skills.append(r.skills.assign(initiative_id=iid))
        acts.append(r.activities.assign(initiative_id=iid))
        summary.append({**row, "status": r.status, "activities": r.activities.activity_no.nunique(),
                        "unmatched_activities": len(r.unmatched), "tasks": len(r.tasks),
                        "skills": len(r.skills), "api_calls": r.api_calls,
                        "cache_hits": r.cache_hits, "input_tokens": r.input_tokens,
                        "output_tokens": r.output_tokens, "cost_usd": r.cost_usd, "error": ""})
        print(f"{iid}: {r.summary()}")
        if len(items) == 1:
            show(r)

    out = Path(cfg.get("live", {}).get("out_dir", "reports/live"))
    out.mkdir(parents=True, exist_ok=True)
    first = ["initiative_id"]
    for part, frames in (("tasks", tasks), ("skills", skills), ("activities", acts)):
        if frames:
            f = pd.concat(frames, ignore_index=True)
            f[first + [c for c in f.columns if c not in first]].to_csv(
                out / f"{name}_{part}.csv", index=False)
    s = pd.DataFrame(summary)
    s.to_csv(out / f"{name}_summary.csv", index=False)
    ok = s[s.status != "error"]
    cost = pd.to_numeric(ok.get("cost_usd"), errors="coerce").sum() if len(ok) else 0
    print(f"\n{len(ok)}/{len(s)} initiatives mapped; {int(ok.get('api_calls', pd.Series()).sum())} "
          f"API calls, cost ${cost:.4f}; wrote {out}/{name}_*.csv")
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
    print("\nSkills")
    for s in r.skills.itertuples():
        print(f"  {s.skill}  {s.score:.2f}  (from {s.tasks} task{'s' * (s.tasks != 1)})")


if __name__ == "__main__":
    sys.exit(main())
