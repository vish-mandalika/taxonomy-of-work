# Sprint 6: the live pipeline

Owner: Abhi. Goal: type or upload any initiative and get tasks and skills with evidence, using the
same method that was evaluated in Sprint 5 (test F1 0.67), not the whole-text baseline.

## Run it

```bash
# one initiative
HF_HUB_OFFLINE=1 python -m src.run --initiative "A company wants more of its people to adopt AI."

# a file of initiatives (columns: initiative_id, description)
HF_HUB_OFFLINE=1 python -m src.run --csv my_initiatives.csv

# reproduce without a key / without spending: only cached answers are used
HF_HUB_OFFLINE=1 python -m src.run --csv data/initiatives/initiatives.csv --cache-only

# demo app: type text in "Initiatives" -> "Map it with the full pipeline (Claude)",
# or upload a CSV under "Many initiatives at once" (results table + 5 CSV downloads)
HF_HUB_OFFLINE=1 streamlit run demo/app.py

# tests (no API calls; ~10 s)
HF_HUB_OFFLINE=1 python -m pytest
```

CSV format (command line and upload): a `description` column; `initiative_id` is optional (missing
ids become U01, U02, ...). Blank rows are skipped; duplicate ids and files over `live.max_batch` (50)
rows are rejected with a message. One failing row doesn't stop the others.

Outputs go to `reports/live/` (git-ignored): `<name>_tasks.csv`, `_skills.csv`, `_postings.csv`,
`_activities.csv`, `_summary.csv`, plus one row per run in `run_log.csv`. Exit code 1 if any initiative failed.

## Running without an API key

The LLM answers for the 30 gold initiatives, the extra demo example (X01) and the TA example are
committed in `data/llm_cache/` (62 files, ~40 KB; answers, model name and token counts only, no
prompts or keys). With them, `--cache-only` and the demo map those initiatives with no key and no
cost. Answers are keyed by `llm.provider`, `llm.model` and temperature, so keep the `llm:` settings
as they are. New text still needs a key. The demo does this by itself: with no key, the live button and CSV upload run cache-only (a note says so) and only new text asks for the key (`live.open_pipeline()`). Other cache files stay git-ignored; to add more:
`git add -f data/llm_cache/<file>.json`.

## How it works

`src/initiatives/live.py` (`Pipeline().run(text)`) calls the Sprint 5 functions in
`src/initiatives/map_tasks.py` unchanged:

1. **Activities:** the LLM splits the initiative into 4–8 duty-like activities (`initiative-decompose-v1`).
2. **Candidates:** each activity is embedded (MiniLM) and matched to the 46 tasks (top 5).
3. **Pick:** the LLM keeps 0–2 candidates per activity, or none if nothing fits (`task-pick-v1`).
4. **Skills:** affinity from Vish's `demo/data/task_skill_map.csv`, summed over the chosen tasks,
   cut by `mapping.selection` (`src/mapping/selection.py`; default top 7).
5. **Supporting postings:** for each chosen task, the `live.supporting_postings` (3) duty lines of
   that task, one per posting, closest (MiniLM cosine) to the activities that chose it, with the
   posting title and agency. Lines the clustering placed in a task only as a fallback are used
   only when the task has too few others. No LLM call. The demo shows them under the task cards
   ("Supporting postings"); for gold-set examples they come from the stored activities, for the
   baseline from the whole text.

The matcher is the one chosen on dev (`reports/sprint5_task_params.json`, `llm_pick`); override with
`live.matcher` or `--matcher`.

## Config (`config.yaml`)

| Key | What |
|---|---|
| `llm.provider`, `llm.model`, `llm.effort` | LLM used (Claude Opus 5.5 now; Groq still works) |
| `live.matcher` | `null` = chosen on dev, or `centroid` / `statements` / `llm_pick` |
| `mapping.selection` | skills per initiative: `top_n` (n), `relative` (alpha), or `absolute` (tau), with `min_k`/`max_k` (Vish's block) |
| `live.supporting_postings` | posting lines shown as evidence per task |
| `live.min_activities_matched` | below this share of matched activities -> "outside taxonomy" |
| `live.max_chars` | longer text is rejected with a message, not silently cut |
| `live.max_batch` | most initiatives per CSV upload in the demo |
| `live.price_per_mtok` | USD per million tokens (input, output) for the cost column |
| `live.out_dir`, `live.run_log` | where results and the run log go |

## "No match"

Instead of stretching to the nearest task, each result has a status:

- **in taxonomy:** every activity found a task.
- **partly outside taxonomy:** some activities found none; they are listed ("no good match").
- **outside taxonomy:** no tasks, or under 25% of activities matched; no tasks are claimed.

On the 30 gold-set initiatives: 18 in taxonomy, 12 partly outside, 0 outside.

## Errors and logging

All user-facing problems raise `LiveError` with a message saying what to do: missing API key (the
demo falls back to the baseline), empty or too-long text, a prompt not in the cache in
`--cache-only` mode, or an API/network failure (after the client's own retries). Every run, including
failures, is written to `run_log.csv` with provider, model, matcher, activities, matched activities,
tasks, status, API calls, cache hits, tokens, cost (USD), seconds and error. `-v` turns on INFO logs.

## Tests

`tests/` (pytest, never calls an API; tests that need the local LLM cache skip themselves if it is
missing):

| File | Checks |
|---|---|
| `test_llm_client.py` | missing key -> clear error; cache-only never builds an API client; cached answers cost nothing; cache key changes with prompt/model |
| `test_live_units.py` | status rule (in / partly / outside); CSV reading (ids, blanks, duplicates, size limit); a failed row doesn't stop a batch |
| `test_live_pipeline.py` | empty / too-long text rejected; uncached text fails cleanly in cache-only mode; TA example; **the 30 gold initiatives reproduce the Sprint 5 tasks exactly**; CLI exit code 1 on failure |
| `test_demo_app.py` | the app renders; typed text shows the baseline and the live button; CSV upload maps rows and offers 4 downloads |

Run them after any change to the taxonomy, the prompts or the skill table. If the gold-set test fails
after an intended change (e.g. reworked leaves), re-run `python -m src.initiatives.map_tasks` so the
committed reference matches.

## Checks done

- `--cache-only` on the 30 gold initiatives reproduces the Sprint 5 task output exactly
  (110 of 110 initiative-task pairs), with 0 API calls.
- Typical new initiative: 2 Claude calls, ~3,600 tokens, about $0.02.
- Demo smoke test (`streamlit.testing`): gold-set, pre-computed (X01) and typed paths run with no
  exceptions.
