# Sprint 6: live pipeline and demo (Abhi)

**Goal.** Type or upload any initiative and get ranked tasks, skills and supporting postings, using
the method evaluated in Sprint 5 (test F1 0.67), not the whole-text baseline. Brief items covered:
one interface, supporting postings, error handling, logging, token and cost accounting.
How to run it, the config keys and the tests are in `docs/sprint6_live_pipeline.md`.

## What was delivered

| Brief item | Delivered | Where |
|---|---|---|
| One command | `python -m src.run --initiative "..."` or `--csv file.csv`; `--cache-only` reruns at no cost | `src/run.py` |
| Config-driven | matcher, limits, prices, output paths in `config.yaml` `live:`; skill cut-off from Vish's `mapping.selection` | `config.yaml` |
| One interface | Streamlit demo: type an initiative, or upload a CSV (up to 50 rows, 5 CSV downloads) | `demo/app.py` |
| Ranked tasks and skills | decompose (LLM), then MiniLM candidates, then LLM pick, then skills by summed affinity | `src/initiatives/live.py` |
| Supporting postings | 3 duty lines per task, one per posting, closest to the activities that chose the task, with posting title and agency; no LLM call | `live.supporting_postings()` |
| "No match" | status per initiative: in taxonomy / partly outside / outside; unmatched activities are listed, not forced onto a task | `live.classify()` |
| Error handling | `LiveError` with an actionable message: missing key, empty or too-long text, uncached text in cache-only mode, API failure; one bad CSV row doesn't stop the rest | `live.py` |
| Logging, tokens, cost | one row per run (including failures) in `reports/live/run_log.csv`: calls, cache hits, tokens, USD, seconds, error | `live._log_run()` |
| Reproducible LLM step | every answer cached on disk; the 30 gold initiatives and demo examples are committed (`data/llm_cache/`, 62 files), so the demo and tests run with no key | `src/llm_client.py` |

## Results

- **Reproduces Sprint 5 exactly.** `--cache-only` on the 30 gold initiatives gives the same
  110 of 110 initiative-task pairs as the Sprint 5 evaluation, with 0 API calls.
- **No-match status on the gold set:** 18 in taxonomy, 12 partly outside, 0 outside.
- **Supporting postings** come from the 2,034 task statements behind the 46 leaves. For a criminal
  investigation initiative (T17), all three lines are investigator duties from different postings.
- **Cost of a new initiative:** 2 Claude calls, about 3,600 tokens, about $0.02. Repeats are free.
- **Tests:** 28 tests for this part (40 in the repo), no API calls, about 15 s. They include the
  exact Sprint 5 reproduction, CSV edge cases, the CLI exit code, and the demo rendering and CSV
  upload with no key.

## LLM token usage (Sprint 6)

| Provider / model | Calls | Input tokens | Output tokens | Cost |
|---|---:|---:|---:|---:|
| Anthropic `claude-opus-5-5` | 2 | 3,237 | 375 | $0.02 |

Source: `reports/token_log.csv` (rows with sprint = sprint6), priced with `live.price_per_mtok`
($4 / $20 per million tokens). Every other Sprint 6 run used the cache: the 33 runs in
`run_log.csv` made 0 API calls.

## Problems found and fixed

- **The demo needed an API key even for cached text.** The CSV upload failed without a key.
  `live.open_pipeline()` now falls back to cache-only, so the cached initiatives still map and only
  new text asks for a key (PR #19). This also fixed the failing
  `test_csv_upload_runs_the_pipeline`.
- **Repeated evidence.** The same duty text appears in several postings, so lines are deduplicated
  by posting and by text.
- **`.gitignore` comment.** An inline comment broke the rule that keeps the rest of
  `data/llm_cache/` ignored. Moved it to its own line.

## Limits and next steps

- New text needs an Anthropic key; without one, the demo offers the whole-text baseline.
- The leaf renames (PR #20) are in the database but not in `demo/data/taxonomy.json`, so the demo
  and live pipeline still show the old names. Leaf names are part of the cached prompts, so
  re-exporting needs a cache refresh and a Sprint 5 re-run; frozen for the final demo.
- Supporting postings show where a task comes from, not proof that the initiative needs it.
- The whole build (ingest to taxonomy) is still separate commands listed in the README; `src.run`
  covers mapping. A single build command is open (to agree with Vish).
- Deployment is optional and not done.
