# Sprint 5 runbook: initiative gold set, initiative → tasks, evaluation, demo

Sprint 5 maps business **initiatives** to the task taxonomy (and, with Section B, to skills).
Team split: Vish owns the task–skill affinity score. Sid owns the Section B link, the
initiative → tasks step and the evaluation notebook, and Abhi owns the gold set, the demo, the
evaluation xlsx and the demo script. Abhi built Sid's initiative → tasks step, backup skill
list and evaluation notebook on 2026-11-17 while Sid was without a laptop. The Section B
contact is also now Abhi's.

## 1. Initiative gold set — `data/initiatives/`
| File | What |
|---|---|
| `initiatives.csv` | 30 initiatives: `D01–D10` dev (for tuning weights), `T01–T20` test. Columns: id, split, job_family, title, description |
| `author_key.csv` | The author's expected task leaf ids and skills. **Don't show it to labelers before they finish** |
| `label_assignment.csv` | Who labels what: Abhisek and Vish each label all 30 (Sid's share moved on 2026-11-17, no laptop) |
| `labeling/<name>.xlsx` | Blind labeling workbooks (Label / Tasks / Skills / Instructions sheets) |
| `adjudicate.csv` | Written by the agreement step: agreed labels + disputed ones, with `final_*` columns to settle together |

Tasks are the 46 leaf ids of the final taxonomy (`reports/sprint4_onet_final_leaves.csv`).
Skills are the 35 O*NET Skills for now. Swap them for Section B's skill ids once confirmed
(`ONET_SKILLS` in `src/initiatives/common.py`).

```bash
python -m src.initiatives.make_label_sheets   # validates ids/skills, writes workbooks (don't re-run after labeling starts)
python -m src.initiatives.agreement           # after labeling: reports/sprint5_label_agreement.csv + adjudicate.csv
```

## 2. Initiative → tasks — `src/initiatives/map_tasks.py`
```bash
python -m src.initiatives.map_tasks --tune     # LLM calls cached in data/llm_cache (60 calls on a cold cache)
python -m src.initiatives.evaluate_mapping     # scores + errors in reports/sprint5_eval_*.csv
jupyter notebook notebooks/sprint5_evaluation.ipynb
```
1. **Decompose:** the LLM (`config.yaml` → `llm`: Claude Opus 5.5 via `ANTHROPIC_API_KEY`; Groq `gpt-oss-120b` before 2026-11-18) rewrites the initiative as 4–8 activities, phrased like posting duty statements (prompt `initiative-decompose-v1`).
2. **Match:** each activity is embedded (MiniLM) and compared with the leaves. There are three matchers: leaf
   `centroid`; `statements` (mean of the 3 closest real statements per leaf); and `llm_pick`, where the LLM picks 0–2 of the
   statements matcher's top 5 (prompt `task-pick-v1`).
3. **Choose:** thresholds and the matcher are chosen on the **10 dev initiatives only**
   (`reports/sprint5_task_params.json`). Test is scored once, afterwards.

Results on 20 test initiatives against the **provisional** author key (re-run after adjudication):

| Method | Precision | Recall | F1 |
|---|---|---|---|
| Baseline: whole initiative, top-4 leaves | 0.54 | 0.58 | 0.56 |
| Decompose + centroid | 0.80 | 0.60 | 0.68 |
| Decompose + statements | 0.58 | 0.60 | 0.59 |
| **Decompose + llm_pick** (chosen on dev) | **0.77** | **0.80** | **0.78** |

These are the Claude Opus 5.5 numbers (60 calls, about $0.74). The earlier Groq run is archived in
`reports/sprint5_groq/`: llm_pick got test F1 0.70 (P 0.64, R 0.77). Sheet `S5_LLM_Compare` has both.

**Backup skill list:** the 35 O*NET Skills (`ONET_SKILLS` in `src/initiatives/common.py`). The
gold set's skill labels use them until Section B's taxonomy is confirmed.

## 3. Demo app — `demo/`
```bash
pip install -r requirements.txt
python -m src.demo.export_taxonomy   # only when the taxonomy changes; needs data/taxonomy.duckdb
streamlit run demo/app.py
```
`demo/data/taxonomy.json` is committed, so the app runs without the database.

- **Explore the taxonomy:** a sunburst of 5 areas › 12 groups › 46 tasks, sized by task statements and filterable
  by job family. The task card shows the description, postings, agencies, job-family mix, examples and the closest O*NET match.
- **Find tasks:** free text, ranked against task centroids with the same MiniLM model.
- **Initiatives:** pick one of the 30 or type your own. Until the pipeline outputs exist it
  shows a whole-initiative embedding baseline.

**Week-2 hand-off contract.** Drop these files in `demo/data/` and the app uses them
automatically:

| File | Owner | Columns |
|---|---|---|
| `initiative_tasks.csv` | `map_tasks` (done) | `initiative_id, task_id, score, activities` (task_id = 3-digit leaf id) |
| `initiative_activities.csv` | `map_tasks` (done) | each activity with its top-5 candidate leaves and `picked` |
| `task_skill_map.csv` | Vish | `task_id, skill, score, evidence` |

## 4. Evaluation workbook and demo script
```bash
python -m src.report.build_eval_xlsx                 # reports/evaluation.xlsx, now with S5_* sheets
python -m src.report.build_eval_xlsx --include-key   # also the sheets that reveal expected answers
```
Sprint 5 sheets: `S5_Initiatives`, `S5_Label_Agreement`, `S5_Task_Eval`, `S5_Task_By_Initiative`,
`S5_Activities`, `S5_Task_Errors`, `S5_Skill_Eval`, `S5_Task_Skill_Map`. A sheet whose input
doesn't exist yet is listed as pending on the Summary sheet. Until `data/initiatives/gold.csv`
exists, sheets that reveal expected answers are left out unless `--include-key` is passed, so the
workbook can be shared without un-blinding labelers.

Demo script: [`docs/sprint5_demo_script.md`](sprint5_demo_script.md). Backup screenshots are in
`docs/demo_screens/`. Rebuild them after app changes by running the app and re-capturing
(a Playwright script was used; any screenshot works).
