# Taxonomy of Work

This project builds a **task taxonomy** (Section A) from US federal job postings on
USAJobs. Duty statements are extracted from each posting. They are then embedded and
clustered into leaf topics, and the leaves are arranged into a three-level hierarchy.
**O*NET 31.0** is the reference standard: tasks, DWAs and GWAs. ESCO v1.2.1 is also loaded
for the skills side (Section B).

## Run the demo

1. **Create the environment** (Python 3.11.9, from the repo root, PowerShell):
   ```
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```
2. **Start the app:** `streamlit run demo/app.py`. The first run downloads the MiniLM embedding
   model once.
3. **API key:** the 30 gold-set initiatives and the demo examples run **without an API key**,
   from the committed LLM cache (`data/llm_cache/`). Mapping new text needs
   `ANTHROPIC_API_KEY` in `.env`; if you add the key while the app is running, restart it.

The demo reads only committed files (`demo/data/`, `data/initiatives/`, `data/llm_cache/`, and a
few `reports/` CSVs). The O*NET/ESCO reference data and `data/taxonomy.duckdb` are needed only
to rebuild the pipeline, not to run the demo.

## Setup

- **Python 3.11.9** in a virtual environment at `.venv`:
  ```
  python -m venv .venv
  .venv\Scripts\activate
  pip install -r requirements.txt
  ```
- **`.env`** in the repo root, read with python-dotenv. Never commit it. Keys:
  - `GROQ_API_KEY`: LLM extractor with the default provider (`llm.provider: groq`).
  - `ANTHROPIC_API_KEY`: only if `llm.provider` is set to `anthropic`.
  - The USAJobs Historic JOA and codelist APIs need no key.
- **Reference files** (O*NET 31.0, ESCO v1.2.1) are **not in git**; see
  [Get the reference data](#get-the-reference-data) below.
- Everything is built into `data/taxonomy.duckdb`, which is not in git. Run every command
  from the repo root. Settings are in `config.yaml`.

### Before you pull the Sprint 6 cleanup (if you have an older checkout)

The cleanup removes `data/onet/` and `data/esco/` from git, so **pulling deletes those folders
from your working copy**. Your `taxonomy.duckdb` is not affected (the reference tables are already
loaded); you only need the files to reload them or to run the O*NET evaluation and mapping steps.

1. **Before pulling**, copy the folders to their new place (PowerShell, from the repo root):
   ```
   New-Item -ItemType Directory -Force data/raw
   Copy-Item -Recurse data/onet data/raw/onet
   Copy-Item -Recurse data/esco data/raw/esco
   ```
2. Then pull. `data/onet/` and `data/esco/` disappear; `data/raw/` is git-ignored, so your copies stay.
3. **Already pulled?** Restore them from the last commit that tracked them, then move them:
   ```
   git restore --source=284bd06 --worktree -- data/onet data/esco
   Move-Item data/onet data/raw/onet
   Move-Item data/esco data/raw/esco
   ```
   Or download them again (next section).

### Get the reference data

| Data | Download | Put the files in | Override |
|---|---|---|---|
| O*NET 31.0 database, Excel | https://www.onetcenter.org/database.html | `data/raw/onet/` | `TAXONOMY_ONET_DIR` |
| ESCO v1.2.1 classification, CSV, English | https://esco.ec.europa.eu/en/use-esco/download | `data/raw/esco/` | `TAXONOMY_ESCO_DIR` |

- Unzip so the files sit directly in those folders (e.g. `data/raw/onet/Task Statements.xlsx`,
  `data/raw/esco/skills_en.csv`). The folders are set in `config.yaml` (`reference:`); the
  environment variables (also read from `.env`) point elsewhere without editing config.
- Files the code reads: O*NET `Occupation Data`, `Task Statements`, `Work Activities`,
  `Tasks to DWAs`, `GWAs to IWAs to DWAs`, `Essential Skills`, `Transferable Skills`,
  `Transferable Skills to Work Activities`, `Content Model Reference` (all `.xlsx`); ESCO
  `skills_en.csv`, `occupations_en.csv`, `occupationSkillRelations_en.csv`.
- Every reader goes through `src/reference.py`; a missing file stops with its name, the folder
  searched and the download link. Check with `python -m src.ingest.load_reference --dry-run`
  (reads every file and compares it with the database; writes nothing).

## Pipeline

Run in this order. The seed-stability, fallback and hierarchy steps have a --dry-run option, which opens the database read-only and writes only reports. Run it first, then rerun without the flag to write.

label_topics --apply writes the reviewed names from reports/sprint4_topic_labels.csv and reports/sprint4_parent_labels.csv to topics and topic_nodes, replacing Unicode hyphens and no-break spaces with plain characters. The CSVs are left as recorded. Re-running hierarchy resets the parent names to keywords, so run --apply again after it. Running label_topics without --apply re-drafts the names with the LLM, which is only needed to redo the naming. See docs/sprint4_runbook.md.

```
python -m src.ingest.load_usajobs_codelist                                  # occupational series names
python -m src.ingest.load_usajobs                                           # USAJobs postings (responses cached in data/raw/usajobs)
python -m src.ingest.load_reference --dry-run                               # O*NET + ESCO files (data/raw/{onet,esco}) vs the DB; drop --dry-run to reload
python -m src.sample_extraction                                             # extraction sample (committed: data/samples/extraction_sample_v1.csv)
python -m src.extract_rules --ids-file data/samples/extraction_sample_v1.csv  # rule-based task statements (rules-v2)
python -m src.topics.embed                                                  # MiniLM embeddings
python -m src.topics.sweep                                                  # UMAP + HDBSCAN / K-means sweep
python -m src.topics.finalize --scores                                      # secondary-topic score distributions (no writes)
python -m src.topics.finalize                                               # Sprint 3 topics + topic_membership
python -m src.topics.seed_stability --dry-run                               # refit under 10 UMAP seeds -> persistent topics
python -m src.topics.fallback --dry-run                                     # assign noise / non-persistent statements to persistent topics
python -m src.topics.hierarchy --dry-run                                    # leaves -> L2 -> L3 hierarchy
python -m src.topics.label_topics --apply                                   # reviewed leaf + parent names (rerun after hierarchy)
```

Reports (read-only):
```
python -m src.topics.plots          # Sprint 3 figures
python -m src.topics.onet_eval      # leaf topics vs O*NET GWAs
python -m src.topics.mixed_topics   # mixed-topic listing
python -m src.topics.review_pack    # cluster review pack + topic diversity table
python -m src.topics.onet_eval_final  # final 46 leaves vs O*NET GWAs
python -m src.report.build_eval_xlsx  # evaluation workbook -> reports/evaluation.xlsx
```

Gold set and evaluation:
```
python -m src.sample_gold                                              # draw dev + gold postings
python -m src.evaluate --agreement                                     # labeler agreement
python -m src.evaluate --extractor rules --prompt-version rules-v2     # P/R/F1 against data/gold/labels.csv
python -m src.extract_llm --ids-file data/gold/dev_postings.csv --dry-run  # LLM extractor (add --limit N to scale)
```

## Current state (Sprint 4)

- **Statements:** `kind = task`, `extractor = rules`, `prompt_version = rules-v2`.
- **Topic run:** `rules-v2_hdbscan_u10n30_mcs10_ms1_seeds10`. These are the topics of
  reference seed 4, from the Sprint 3 HDBSCAN run refit under 10 UMAP seeds.
- **Hierarchy:** `rules-v2_hdbscan_u10n30_mcs10_ms1_seeds10_ward_L2-12_L3-5`. It uses Ward linkage and has 46 leaves (43 persistent + 3 provisional), 12 L2 parents and 5 L3 parents. All 63 nodes are named: leaves by activity, L2 parents by shared activity, L3 parents by field.
- **Leaf Quality:** of the 43 persistent leaves, 31 are clean, 5 mixed and 7 vague. The verdicts are only in `reports/sprint4_topic_labels.csv`, not in the database.
- **Agency stoplist:** `topics.agency_stoplist.terms` in `config.yaml`. It’s applied to topic names and keywords only; clustering is unchanged.
- **What to read:**
  - `hierarchy_leaf_membership` (view): **the final leaf membership**, one row per statement.
  - `topic_nodes` / `topic_hierarchy`: the hierarchy's nodes (leaves, L2, L3) and edges.
  - `persistent_topics` (view): the persistent topics with their persistence scores.
- The Sprint 3 runs `rules-v2_hdbscan_u10n30_mcs10_ms1` and `rules-v2_kmeans_u10n15_k80` are
  kept unchanged.

## Sprint 5: initiative → tasks → skills

A business **initiative** (e.g. "investigate benefits fraud") is mapped to the tasks it needs and the
skills those tasks require. Full steps: [docs/sprint5_runbook.md](docs/sprint5_runbook.md).

- **Gold set:** 30 initiatives (10 dev, 20 test) in `data/initiatives/`, labeled independently by
  two independent labelers (task agreement F1 0.53, skill F1 0.37).
- **Initiative → tasks** (`src/initiatives/map_tasks.py`): Claude Opus 5.5 splits the initiative into
  4–8 activities; each is matched to the 46 leaves and the LLM picks among the top 5. Test F1
  **0.67** (P 0.60, R 0.78) vs a whole-text baseline of 0.46, averaged over the two labelers; the
  two labelers agree with each other at 0.52.
- **Tasks → skills:** Vish's affinity table (`src/mapping/`, branch `sprint5-affinity`: semantic +
  O*NET prior), scored on the 35 O*NET Skills. Section B's skill taxonomy is linked in
  `src/section_b/` (task → Section B topics, O*NET crosswalk, coverage gaps).
- **Demo:** `HF_HUB_OFFLINE=1 streamlit run demo/app.py` (taxonomy explorer, find tasks, initiatives
  with skills and evidence, scores). Script: [docs/sprint5_demo_script.md](docs/sprint5_demo_script.md).
- **Evaluation:** [notebooks/sprint5_evaluation.ipynb](notebooks/sprint5_evaluation.ipynb) and the
  `S5_*` sheets of `reports/evaluation.xlsx`.

## Sprint 6: live system (in progress)

Any initiative, not only the 30 gold-set ones, goes through the same pipeline. Details:
[docs/sprint6_live_pipeline.md](docs/sprint6_live_pipeline.md).

- **One command:** `HF_HUB_OFFLINE=1 python -m src.run --initiative "..."` or `--csv file.csv`
  (columns `initiative_id, description`). Settings come from `config.yaml` (`llm:` and `live:`).
- **Demo:** typed text gets a "Map it with the full pipeline (Claude)" button; the fast baseline
  stays as the no-LLM fallback. A CSV upload maps many initiatives at once, with downloads.
- **Tests:** `HF_HUB_OFFLINE=1 python -m pytest` (no API calls, ~10 s).
- **Supporting postings:** each task comes with the real job-posting lines behind it (title and
  agency), closest to the activities that chose it; also written to `<name>_postings.csv`.
- **No match:** each result says *in taxonomy*, *partly outside* (some activities have no task) or
  *outside taxonomy* (no tasks claimed).
- **Reproducible and costed:** answers cached in `data/llm_cache`; `--cache-only` never calls the
  API; every run logs calls, tokens and cost to `reports/live/run_log.csv`.

## Documentation

- [docs/data_contract.md](docs/data_contract.md): every table and view, and what downstream
  stages may rely on.
- [docs/labeling_guide.md](docs/labeling_guide.md): how gold labels are written.
- [docs/handoff_sprint3.md](docs/handoff_sprint3.md): Sprint 3 handoff and known limitations.
- [docs/sprint4_runbook.md](docs/sprint4_runbook.md): naming, agency stoplist and evaluation workbook steps.
- [docs/sprint5_runbook.md](docs/sprint5_runbook.md): Sprint 5 gold set, initiative → tasks, Section B link, demo.
- [docs/prompt_log.md](docs/prompt_log.md): Claude Code and LLM prompts, by sprint and author.

Sprint 4 reports:
- [reports/sprint4_summary.md](reports/sprint4_summary.md): summary and known issues (in progress).
- **Seed stability:** [reports/sprint4_seed_stability.csv](reports/sprint4_seed_stability.csv),
  [reports/sprint4_seed_sensitivity.csv](reports/sprint4_seed_sensitivity.csv),
  [reports/figures/seed_persistence.png](reports/figures/seed_persistence.png).
- **Noise fallback:** [reports/sprint4_fallback_topics.csv](reports/sprint4_fallback_topics.csv),
  [reports/sprint4_fallback_sensitivity.csv](reports/sprint4_fallback_sensitivity.csv),
  [reports/sprint4_fallback_pool.csv](reports/sprint4_fallback_pool.csv),
  [reports/sprint4_fallback_lowmargin_pairs.csv](reports/sprint4_fallback_lowmargin_pairs.csv).
- **Cluster review:** [reports/sprint4_cluster_review.md](reports/sprint4_cluster_review.md),
  [reports/sprint4_cluster_review_pack.md](reports/sprint4_cluster_review_pack.md),
  [reports/sprint4_topic_diversity.csv](reports/sprint4_topic_diversity.csv).
- **Hierarchy:** [reports/sprint4_hierarchy_eval.md](reports/sprint4_hierarchy_eval.md) (includes
  the manual review), [reports/sprint4_hierarchy_tree.txt](reports/sprint4_hierarchy_tree.txt),
  [reports/sprint4_hierarchy_sweep.csv](reports/sprint4_hierarchy_sweep.csv),
  [reports/figures/hierarchy_dendrogram.png](reports/figures/hierarchy_dendrogram.png)
  (average-linkage comparison: [reports/figures/hierarchy_dendrogram_average.png](reports/figures/hierarchy_dendrogram_average.png)).
- **O*NET evaluation of the Sprint 3 runs:** [reports/sprint4_onet_summary.csv](reports/sprint4_onet_summary.csv),
  [reports/sprint4_onet_topics_hdbscan.csv](reports/sprint4_onet_topics_hdbscan.csv),
  [reports/sprint4_onet_topics_kmeans.csv](reports/sprint4_onet_topics_kmeans.csv).
- **Mixed topics (K-means):** [reports/sprint4_mixed_topics_kmeans.csv](reports/sprint4_mixed_topics_kmeans.csv).
- **Naming:** reports/sprint4_topic_labels.csv, reports/sprint4_parent_labels.csv, reports/sprint4_hierarchy_review.md.
- **O*NET evaluation of the final leaves:** reports/sprint4_onet_final.md, reports/sprint4_onet_final_summary.csv, reports/sprint4_onet_final_leaves.csv, reports/figures/onet_final_purity.png. The workbook is reports/evaluation.xlsx.
