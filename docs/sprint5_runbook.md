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
| `label_assignment.csv` | Who labels what: **two labelers (`Labeler_A`, `Labeler_B`) each label all 30, blind**. Names are kept out of reports. Abhisek wrote the initiatives and the draft key, so he does not label |
| `labeling/<name>.xlsx` | Blind labeling workbooks (Label / Tasks / Skills / Instructions sheets) |
| `adjudicate.csv` | Written by the agreement step: labels both chose, and who chose each disputed one |
| `adjudicate.xlsx` | *Optional, not used in Sprint 5 (we scored per labeler instead).* **The meeting sheet:** one row per initiative, lowest agreement first, with its text, the tasks (with names) both chose, each labeler's extras and notes. Fill `final_tasks`, `final_skills`, `decision_notes`. Never overwritten once a final cell is filled |
| `gold.csv` | *Optional:* adjudicated labels (`make_gold`). If it exists, it replaces the per-labeler scoring everywhere |

Tasks are the 46 leaf ids of the final taxonomy (`reports/sprint4_onet_final_leaves.csv`).
Skills are the 35 O*NET Skills for now. Swap them for Section B's skill ids once confirmed
(`ONET_SKILLS` in `src/initiatives/common.py`).

```bash
python -m src.initiatives.make_label_sheets   # validates ids/skills, writes workbooks (don't re-run after labeling starts)
python -m src.initiatives.agreement           # after labeling: reports/sprint5_label_agreement.csv + adjudicate.csv/.xlsx
python -m src.initiatives.make_gold           # optional, after an adjudication meeting: adjudicate.xlsx -> gold.csv
python -m src.initiatives.evaluate_mapping --skill-map <task_skill_map.csv> && python -m src.report.build_eval_xlsx
```

**Labeler agreement (A vs B, 30 initiatives, 2026-11-20):** task F1 **0.53** (Jaccard 0.39),
skill F1 **0.37**; dev 0.55 / 0.39, test 0.52 / 0.35. Labeler A picks more labels per initiative
(3.3 tasks, 5.0 skills) than Labeler B (2.6, 3.5). T11 and T12 have no task in common. Random
choice among 46 tasks would agree at about 0.07, so 0.53 is well above chance but leaves real
room for judgment; it is also a ceiling to keep in mind when reading the pipeline's F1.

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

Results on the 20 test initiatives. Each method is scored against **each labeler's labels
separately** (not adjudicated), then averaged; the matcher was re-chosen on dev against the same
labels (`llm_pick`, dev F1 0.73):

| Method | Precision | Recall | F1 |
|---|---|---|---|
| Baseline: whole initiative, top-3 leaves | 0.46 | 0.47 | 0.46 |
| Decompose + centroid | 0.62 | 0.56 | 0.59 |
| Decompose + statements | 0.53 | 0.53 | 0.53 |
| **Decompose + llm_pick** (chosen on dev) | **0.60** | **0.78** | **0.67** |
| *Human agreement (A vs B)* | | | *0.52* |

- **By gold set** (`reports/sprint5_eval_by_gold.csv`): llm_pick scores 0.82 against Labeler A and
  0.52 against Labeler B. The strict bracket (tasks both chose) gives 0.56; the lenient bracket
  (tasks either chose) gives 0.76.
- **Skills** (Vish's v0 table, untuned; `--skill-map` from branch `sprint5-affinity`): test F1
  0.28, against labeler agreement of 0.36.
- **Archives:** the earlier draft-key results are in `reports/sprint5_draftkey/` (Claude: 0.78
  vs baseline 0.56), and the Groq run is in `reports/sprint5_groq/` (0.70, same draft key).
- **No new LLM calls** were needed: everything was cached.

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
  Example statements are cited with their posting title and agency.
- **Initiatives:** Quick-pick buttons for the demo initiatives (T17, T09, T20), or any of the 30, or
  your own text (whole-initiative baseline). Shows the AI's activities → tasks, then **Skills** with
  one bar per affinity signal and a **Why this skill?** panel (tasks, signal values, evidence
  statement). Until `task_skill_map.csv` exists, skills come from
  `demo/data/task_skill_map_sample.csv` (`python -m src.demo.sample_skill_map`, meaning similarity
  only) under a "Sample data" banner; `evaluate_mapping` never reads the sample.
  "What the two labelers said" shows both labelers' labels and the per-initiative score.
- **How good is it?:** test F1 per method (chosen-on-dev method highlighted), P/R tiles, dev/test
  table and Sprint 5 LLM token use, with human agreement as a dashed line; scored per labeler.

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
Sprint 5 sheets: `S5_Initiatives`, `S5_Label_Agreement`, `S5_Task_Eval`, `S5_Eval_By_Gold`, `S5_Task_By_Initiative`,
`S5_Activities`, `S5_Task_Errors`, `S5_Skill_Eval`, `S5_Task_Skill_Map`. A sheet whose input
doesn't exist yet is listed as pending on the Summary sheet. `S5_Eval_By_Gold` has every method
against each labeler and the strict/lenient brackets. Sheets that reveal expected answers were
held back until labeling was finished; now that both labelers are done they are included.

Demo script: [`docs/sprint5_demo_script.md`](sprint5_demo_script.md). Backup screenshots are in
`docs/demo_screens/`. Rebuild them after app changes by running the app and re-capturing
(a Playwright script was used; any screenshot works).

## 5. Section B link — `src/section_b/`
Section B (skills team) sent their skill taxonomy on 2026-11-20:
`data/section_b/hierarchy_k100_reviewed.csv`, with 98 topics. 87 are skills; the requirement and
generic topics are left out. The file has no posting ids, so there is no co-occurrence signal yet.

```bash
python -m src.section_b.export_for_section_b         # our hand-off: exports/section_a_tasks/ (zip and send)
HF_HUB_OFFLINE=1 python -m src.section_b.map_skills  # task -> Section B skills, crosswalk, coverage report
```
- **What we sent:** `exports/section_a_tasks.zip` contains the 46 tasks (a layout close to theirs), all
  2,034 statements with their postings, posting → task counts, and a README.
- **`demo/data/task_sectionb_map.csv`:** each task's top 8 Section B topics by meaning
  similarity. Similarity is centred per topic, so broad topics don't top every list. Each row
  has evidence: our closest statement. The demo shows these under each initiative and on each
  task card.
- **`reports/sprint5_sectionb_crosswalk.csv`:** each O*NET skill → its 3 closest Section B topics.
- **`reports/sprint5_sectionb_coverage.md`:**
  - Median best match is 0.53. 3 tasks are weakly covered: polygraph, criminal investigations
    and treatment plans.
  - Investigations and legal work, and clinical care, are the least covered groups. Their
    corpus looks private-sector; ours is federal.

O*NET stays the evaluated skill vocabulary for Sprint 5, because the gold labels and Vish's
O*NET prior use it. Section B is a second, linked mapping.
