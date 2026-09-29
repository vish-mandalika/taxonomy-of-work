## 2026-09-25 — #1 Inspect reference data before loading
**Goal:** Confirm file names, columns, and row counts before writing a loader.

**Prompt:**
> Read CLAUDE.md. List the files in data/raw/onet/ and data/raw/esco/. For the
> O*NET files named Task Statements, Work Activities, Skills, Occupation Data,
> and Tasks to DWAs, and for the ESCO skills, occupations, and occupation-skill
> relations CSVs, show me the column names and row counts. Don't write any
> loader code yet.

**Result:** All files found except O*NET "Skills". Row counts for tasks,
occupations, ESCO skills, and ESCO occupations matched expected sizes.

**Findings / decisions:**
- O*NET 31.0 has no Skills file; it's split into Essential Skills (18.2k rows)
  and Transferable Skills (25.5k rows), 35 skills total (same as old file).
- Decision: combine into one onet_skills table with a skill_group column.
- Rows-per-skill differs between the two files → check rating scales before
  computing stats.
- Found a transferable skills ↔ work activities linkage file; load for Sprint 5.

**Why this worked:** Inspecting first caught the restructured schema before any code was written, so the loader prompt used real file names.

## 2026-09-25 — #2 Load O*NET 31.0 and ESCO v1.2.1 reference tables
**Goal:** Load all reference data into data/taxonomy.duckdb, with O*NET's
split skills files combined into one table.

**Prompt:**
> Read CLAUDE.md. Create src/ingest/load_reference.py that loads the files
> inspected earlier into data/taxonomy.duckdb as tables: onet_occupations,
> onet_tasks, onet_work_activities, onet_task_dwa, esco_skills,
> esco_occupations, esco_occupation_skill. For skills, load Essential
> Skills.xlsx and Transferable Skills.xlsx into a single onet_skills table
> with a skill_group column ('essential' / 'transferable'). Also load the
> transferable skills to work activities linkage file as
> onet_skill_activity_link. Use snake_case column names, replace tables on
> re-run, and print row counts at the end. Then show the distinct values of
> the scale column in onet_skills with row counts per scale for each
> skill_group.

**Result:** 9 tables loaded. Re-run gave identical counts (idempotent).
All writes happen in one transaction, so a failed run keeps the old tables.

| Table | Rows |
|---|---|
| onet_occupations | 1,016 |
| onet_tasks | 18,838 |
| onet_work_activities | 74,702 |
| onet_task_dwa | 24,087 |
| onet_skills | 63,700 (18,200 essential + 45,500 transferable) |
| onet_skill_activity_link | 122 |
| esco_skills | 13,960 |
| esco_occupations | 3,043 |
| esco_occupation_skill | 126,051 |

**Findings / decisions:**
- Both skill groups use the same two scales: Importance (IM, 1–5) and
  Level (LV, 0–6). Always filter on scale_id before computing stats, since
  each occupation-skill pair appears twice.
- Only 910 of 1,016 occupations have skill ratings; joins from occupations
  to skills drop ~106 occupations. This is normal for O*NET.
- onet_work_activities is the ratings file (occupation × activity × scale),
  not a plain list of Generalized Work Activities.
- The skill-activity linkage covers transferable skills only; no essential
  skills equivalent exists. Use as a Sprint 5 prior.
- ESCO columns are read as text so codes like 2654.1.7 stay intact.

**Follow-up:** Claude Code found data/taxonomy.duckdb had been created as an
empty folder (from the scaffold) and replaced it with a real database file.

**Lesson:** Asking for a scale breakdown in the same prompt surfaced the
long-format structure immediately, preventing double-counting later.
Scaffold database paths as files, not folders.

## 2026-09-29 — #4 Decision: retire Armenian prototype dataset
**Context:** USAJobs and Adzuna API keys received. Group assigned Section A
(task taxonomy).

**Decision:** Drop the Armenian CareerCenter dataset from the corpus.
Prompts #3–3b remain as the prototype that established the postings schema,
stable hash IDs, and privacy masking approach.

**Reasoning:** 2004–2015, single-country, and 20% of postings lack a
job_description, the main source of task statements. USAJobs provides
current, full-text duties sections suited to task extraction.

**Carried forward:** posting_id hashing, [EMAIL]/[PHONE] masking,
per-source replace, shared section columns.

**Next:** #5, USAJobs loader.

