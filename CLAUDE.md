# Taxonomy of Work Capstone
Section A: a task taxonomy (46 leaves -> 12 L2 -> 5 L3) built from USAJobs duty statements, with
O*NET 31.0 as the reference standard; initiatives are mapped to tasks and tasks to skills (35
O*NET Skills and Section B's skill topics). Details: README.md, docs/data_contract.md,
docs/sprint6_live_pipeline.md, docs/sprint6_skill_quality.md, docs/prompt_log.md.

## Setup
- Python 3.11.9 (`.python-version`), venv at `.venv`, Windows/PowerShell; `pip install -r requirements.txt`.
- `.env` (python-dotenv, never commit): ANTHROPIC_API_KEY (llm.provider anthropic), GROQ_API_KEY (groq).
- Reference files are NOT in git: O*NET in data/raw/onet, ESCO in data/raw/esco (config `reference:`;
  overrides TAXONOMY_ONET_DIR / TAXONOMY_ESCO_DIR). Read them only through src/reference.py.
- Everything builds into data/taxonomy.duckdb (not in git). Run commands from the repo root;
  offline embeddings: HF_HUB_OFFLINE=1.

## Pipeline (in order; full list in README.md)
- Ingest: src.ingest.load_usajobs_codelist, load_usajobs, load_reference [--dry-run]
- Statements: src.sample_extraction, src.extract_rules
- Topics: src.topics.embed, sweep, finalize, seed_stability, fallback, hierarchy, label_topics --apply
- Mapping (Vish): src.mapping.onet_match, signals, affinity, tune [--selection], sectionb [--write-map],
  sectionb_judge
- Initiatives (Abhi): src.initiatives.map_tasks, evaluate_mapping; live: src.run; demo: streamlit run demo/app.py

## Current state (Sprint 6)
- Topic run `rules-v2_hdbscan_u10n30_mcs10_ms1_seeds10`; hierarchy `..._seeds10_ward_L2-12_L3-5`.
- Downstream reads: view hierarchy_leaf_membership (final leaf membership), topic_nodes /
  topic_hierarchy, persistent_topics.
- Task -> skill: task_skill_map, weights_version `tuned-v1|semantic=0.5,prior=0.5,cooc=0|...`;
  demo/data/task_skill_map.csv. Skills per initiative: mapping.selection (top_n 7) via
  src/mapping/selection.py.
- Section B: demo/data/task_sectionb_map.csv (dense, variant A, mixed_unresolved excluded);
  initiative view via mapping.sectionb.selection (top_n 8).

## Conventions
- Plan first; wait for an OK before writing code.
- Every DB-writing command has --dry-run (DB opened read-only, reports only).
- New run / hierarchy / weights IDs instead of overwriting; checksums before and after writes.
- No new columns on topics / topic_membership (positional INSERT ... SELECT *); add a table or view.
- Cache every API/LLM response (data/cache, data/llm_cache); re-runs must not re-call APIs.
- Open text files with encoding="utf-8" (Windows defaults to cp1252).
- onet_skills: filter by scale_id (IM or LV); 910 rated occupations.
- Tell the owner before editing someone else's module (Abhi: src/initiatives, src/run.py, demo/app.py,
  src/report, src/section_b; Sid: src/config.py, src/topics/onet_eval.py). New mapping code: src/mapping/.
- docs/prompt_log.md: prompts verbatim, never reconstructed.

## Known issues
- Mojibake in 87 postings / 12 statements from USAJobs ingest (fix needs re-extract; deferred).
- Section B co-occurrence blocked until Section B sends statement -> topic assignments.
- Leaf renames (PR #20, plus the leaf 004 wording fix) are in the DB (label_topics --apply) but
  not in demo/data/taxonomy.json, so the demo and live pipeline still show the old names. Don't
  re-export taxonomy.json without refreshing data/llm_cache: leaf names/descriptions are in the
  cached pick prompts, so a re-export makes the gold set miss the cache.
- Fixed: tests/test_demo_app.py::test_csv_upload_runs_the_pipeline passes since PR #19 (no-key
  cache-only fallback).
