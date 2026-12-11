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

## 2026-10-22 — #5 Repo audit before Sprint 3
**Goal:** Get up to speed after teammates' Sprint 2 push, and list what blocks Sprint 3
before writing code.

**Prompt:**
> Before we write any code, get up to speed on the repo. My teammates pushed updates since my last session.
>
> 1. Run `git log --oneline -20` and `git diff --stat HEAD~10` (adjust as needed) and summarize what changed and who touched what.
> 2. Read CLAUDE.md and the last few entries of docs/prompt_log.md.
> 3. Find the rule-based extractor (likely under src/) and explain: its inputs, outputs, how it splits postings into statements, and any config/params.
> 4. Inspect the DuckDB database: list tables, and show the schemas for postings, statements, topics, and topic_membership if they exist. Compare them to the data contract (statements need posting_id + kind flag; topics need name/description/size/representation; membership needs an optional strength score).
> 5. Tell me what's missing or inconsistent before we start Sprint 3.
>
> Don't modify anything yet.

**Result:**
- **Git history:** only 4 commits. Sprint 2 (`6a44ce8`, by SIDDHARTH107) is a generic course
  template: rules and LLM extractors, gold sampler, evaluator. The remote wasn't reachable
  from the shell (no credentials).
- **Database:** opened read-only. `postings` existed with **0 rows**; `statements`, `topics`
  and `topic_membership` didn't exist.

**Findings / decisions:**
- **Blockers:**
  - no postings, because the Armenia data was retired and the USAJobs loader (#5) was
    never written;
  - `docs/data_contract.md` was committed empty;
  - no topic schema or code;
  - `FIELD_FOR_KIND` pointed at Armenia-only columns.
- **Inconsistencies:**
  - `postings` lacked `industry` and `fetched_at`;
  - the cache dir differed (`data/cache/` in CLAUDE.md, `data/llm_cache` in config), and
    `data/llm_cache` wasn't gitignored;
  - the venv is Python 3.11, not 3.12;
  - raw O*NET and ESCO files are committed;
  - `.env.example` is missing;
  - this log has no #3, #3b or #5;
  - `load_reference.py` points at `data/raw/onet`, but the files are in `data/onet`.

**Follow-up:** Fixing the corpus came first; the contract was written alongside the loader (#8).

**Lesson:** An explicit "don't modify anything" audit, with one question per item, surfaced
the blockers in priority order before any code existed.

**Next:** #6, probe the live API and check volume.

## 2026-10-22 — #6 Live USAJobs API probe, series codelist, volume check
**Goal:** Learn the live Search API's structure, then pick occupational series deliberately
with real posting counts.

**Prompts:**
> We're unblocking Sprint 3: postings is empty. Build src/ingest/load_usajobs.py.
>
> Step 1 (stop after this): Using USAJOBS_API_KEY and the registration email from .env, make ONE small search request and show me the JSON structure of a single result. Point out which fields hold duties text and which hold qualifications/requirements text. Don't write the loader yet.
>
> Step 2 (after I approve the mapping):
> - Fix the postings schema to match the contract: add industry and fetched_at; decide what to do with the Armenia-only columns (propose, don't delete).
> - Update FIELD_FOR_KIND in db.py so task -> duties field and skill -> qualifications field, with raw_text as the fallback.
> - Loader requirements: usaj_ + SHA-256 posting_ids, per-source replace, email/phone masking, snake_case, paging with rate-limit handling and retries, and save raw JSON responses to data/raw/usajobs/ so re-runs don't re-hit the API.
> - Target ~800 postings spread across varied occupational series, so clustering isn't dominated by one job family.
> - Finish with summary stats: count, postings per occupational series, median duties length, and % of postings where the duties field is empty.

> Approved, with changes:
> 1. Keep JobCategory[0] in occ_series_code/name, but also store the full JobCategory list as JSON.
> 2. Add a duties_hash (normalized duties text) and report the duplicate rate after loading.
> 3. Add an is_usable flag: false if duties are empty, under ~200 chars, or the posting is viewing-only. Report how many are flagged.
> 4. Keep qualifications as mapped, but don't build skill-side filtering. Note the EEO boilerplate in docs/data_contract.md for Section B.
> 5. Don't change the extractor in this step. We'll handle inline lead-ins separately after loading.
>
> Do not proceed with Step 2 yet. I want to select which series I be querying and sampling and I want to pick these deliberately. For this, I need to know the USAJobs occupational series code list. First: Fetch the USAJobs occupational series code list (the codelist API, not the search API). Save the raw response to data/cache/ and write it to a reference table usajobs_occ_series (code, name, family code, family name). Then print the families with their series counts, so I can browse by family.
> Don't query posting counts yet. I'll pick candidates first.

> I want you to now query posting counts (ResultsPerPage=1, read SearchResultCountAll) for these 26 series below. I have split it into Primary and Backup so I can see whether I need to swap any of the primary series out for the backup in case of low counts.
> Primary:
> 0803  Safety Engineering
> 0850  Electrical Engineering
> 0855  Electronics Engineering
> 0610   Nurse
> 0630  Dietitian And Nutritionist
> 0633  Physical Therapist
> 0304  Information Receptionist
> 0326  Office Automation Clerical And Assistance
> 0319   Closed Microphone Reporter
> 0510   Accounting
> 0526  Tax Specialist
> 1165  Loan Specialist
> 1176  Building Management
> 1825 Aviation Safety
> 1863  Food Inspection
> 4717 Boat Building And Repairing
> 4754 Cemetery Caretaking
> 2805 Electrician
> 2810 High Voltage Electrician
> 2210 Information Technology Management
>
> Backups:
>
> 0905 Attorney
> 1102 Contracting
> 0343 Management and Program Analysis
> 0201 Human Resources Management
> 1811 Criminal Investigation
> 0856 Electronics Technical
>
> Report a table sorted by count, and flag any primary under 50.

**Result:**
- **Probe:** one search request, cached. Duties are in `UserArea.Details.MajorDuties` (a
  list) and qualifications in `QualificationSummary`. The series is in `JobCategory[]`.
  `DepartmentName` can be vague ("Other Agencies and Independent Organizations").
- **Codelist:** `usajobs_occ_series` loaded with 822 series in 61 families (66 disabled).
  `src/ingest/load_usajobs_codelist.py`.
- **Counts:** 15 of the 20 primaries had fewer than 50 open postings, and 3 had none.
  Nurse (571) and IT (359) made up 70% of primary volume.

**Findings / decisions:**
- The API gives family codes but no family names, so names come from OPM's Handbook of
  Occupational Groups and Families.
- The loader's "unknown family" check caught two buckets that aren't in the handbook:
  2300 Postal and 9900 Vessel.
- The live Search API only returns **currently open** postings. Counts are a snapshot, and
  `JobCategoryCode` matches any series listed on a posting.
- Even with every backup added, a per-series cap would give only about 550–650 postings.

**Lesson:** "Stop after Step 1" plus "don't query counts yet" kept each decision with the
user (field mapping, then series choice) and found the volume problem before any loader
was written.

**Next:** #7, final series list and Historic JOA check.

## 2026-10-22 — #7 Pivot to the Historic JOA API
**Goal:** Finalize the series list and check whether the Historic JOA API can supply
duties text.

**Prompt:**
> - Drop 1825, 1863, 4717, 0326, 4754, 0304, 0319, 0526, 1176, 1165.
> - Keep the rest of the primaries plus all 6 backups.
> - Check counts for 0018 and [0511 Auditing, 0646 Pathology Technician, 2220 Cybersecurity Architecture]; add any with 40+.
> - Load ALL available postings for the final series (no cap at load time). Balancing happens at extraction sampling: stratified by series, cap 40–50 each, fixed seed.
> - Before Step 2, check whether the USAJobs Historic JOA API includes duties text. Just report back, don't build anything for it yet.

**Result:**
- **Candidates:** none reached 40 (0511: 36, 0018: 35, 0646: 5, 2220: 0).
- **Historic JOA:** no API key needed. `/api/historicjoa` returns metadata and
  `/api/historicjoa/announcementtext` returns text; they join on `usajobsControlNumber`.
- **Probe (0850, January 2025):** 202 postings, against 96 open today. Every posting had
  duties: `majorDutiesList` (pipe-separated plain text) in 163, `duties` HTML in 39.
  Qualifications are long HTML (median 5,938 chars). 27% of postings were canceled.

**Findings / decisions:** In #8, the Historic API became the **primary source**, not a
top-up, for three reasons:
1. **Reproducibility:** a fixed open-date window doesn't change, unlike live snapshots.
2. **Volume:** every series can fill its quota.
3. **Pre-segmented duties:** `majorDutiesList` already splits duties.

**Follow-up:** The pre-segmentation advantage was smaller than this probe suggested. Across
the full corpus, only 916 of 2,600 postings use `majorDutiesList`; VA postings use HTML
duties (#8).

**Lesson:** A one-series probe gives the field structure but not the field mix. Check the
mix on the full sample before treating it as a design reason.

**Next:** #8, corpus loader.

## 2026-10-22 — #8 Corpus load (2,600 postings) and the public_notice decision
**Goal:** Build `load_usajobs.py` on the Historic API, load the corpus, commit it, and
decide how to treat public-notice flyers.

**Prompts:**
> Go with historic as the primary source, not a top-up. Live API code stays as-is but isn't used for this corpus.
> - Fixed window: postings opened 2025-01-01 to 2026-06-30. Put the window and series list in config.yaml.
> - Series: the 16 final series plus 0018 and 0511 back in.
> - Check paging behavior on a larger window before building the full loader, and handle rate limits/retries. Cache every raw response.
> - Join metadata + announcementtext on usajobsControlNumber.
> - Duties: use majorDutiesList split on '|', joined with '\n'; fall back to duties HTML, converting list items/paragraphs to newlines before stripping tags. Record which field was used in a duties_source column.
> - Keep canceled postings, store status; duties_hash dedup handles reposts. Report the duplicate rate.
> - Strip HTML from qualifications/summary/education for raw_text, but no skill-side boilerplate cleaning. Note it in data_contract.md for Section B.
> - Load up to ~150 per series; extraction sampling (500, stratified, cap ~30/series, fixed seed) happens later as a separate step.
> - Keep all earlier Step 2 changes (JobCategory JSON, duties_hash, is_usable, fetched_at, industry fallback).
> Propose the plan, then build.

> where are we up to now?

> let's do the parallel requests

> Commit on branch sprint3-usajobs-corpus with a descriptive message, include scripts/q.py, confirm raw/cache folders are gitignored, then draft a PR description summarizing the corpus decisions

> Before I push this, I want you to add data/llm_cache/ to .gitignore now. Add it as a second small commit on the same branch

> One more commit on sprint3-usajobs-corpus:
> 1. Add `include_public_notice: true` to the usajobs block in config.yaml, and have the extraction sampling honor it (public_notice postings keep their flag and reason, but are eligible for the sample when this is true).
> 2. Update docs/data_contract.md if it describes public_notice as excluded.
> Commit both with a clear message.

**Result:**
- **Corpus:** 2,600 postings (150 each for 17 series, plus all 50 available for 0803).
  2,486 usable; 114 flagged (83 `public_notice`, 30 `short_duties`, 1 `viewing_only`).
  Duties empty 0%, median 1,283 chars, duplicate rate 7.8%. 2,309 usable after removing
  reposts.
- **Commits:** `2543439` (loader, schema, contract), `82764f1` (ignore `data/llm_cache/`),
  `e062ebb` (`include_public_notice`). PR description drafted.

**Findings / decisions:**
- **Paging:** 500 postings per page with a continuation token. Pages aren't in date order,
  so all metadata is pulled before seeded sampling. The text endpoint rejects lists of IDs,
  so it's fetched one posting at a time.
- **`JobCategory` order is arbitrary** (only 42% of 0850 postings list 0850 first). So
  `occ_series_code` is the series a posting was sampled under, with the full list stored
  as JSON. This reverses the earlier "keep JobCategory[0]" decision, for that reason.
- **Public-notice flyers:** 13% of engineering postings say they take no applications but
  have real duties. They got their own reason (`public_notice`), then were made
  **eligible** for sampling via `db.eligible_sql` (2,569 eligible). `sample_gold.py` now
  respects eligibility; it previously ignored `is_usable`.

**Follow-up:**
- The text stage ran at about 5 s per request, roughly 2¾ hours sequentially. I stopped it
  and restarted with 4 workers: about 61 per minute, 5 times faster, with no 503s. The
  cache meant no lost work, and the seeded selection gave an identical sample.
- **PR description:** the draft's follow-ups still say extraction sampling uses only
  `is_usable` rows. Update that to "eligible rows" before posting.

**Lesson:** Measure throughput early in a long API job. Check-ins ("where are we up to
now?") caught a run that was 5 times slower than estimated. Caching plus deterministic
selection made the mid-run restart safe.

**Next:** #9, draw the extraction sample.

## 2026-10-22 — #9 Extraction sample v1 and rules-v1 baseline
**Goal:** Draw a balanced 500-posting sample and measure the unchanged rule extractor on it.

**Prompt:**
> Draw the extraction sample: 500 postings from eligible rows (db.eligible_sql), deduplicated on duties_hash (keep one per hash) BEFORE stratifying, then stratified by occ_series_code at ~28 per series, using the fixed seed from config. If a series has fewer than 28, take all of it and report the shortfall. Save the sampled posting_ids to data/samples/extraction_sample_v1.csv and commit it.
>
> Then run the rule-based extractor on that sample (kind=task, --ids-file). Report:
> - statements per posting overall and by series
> - postings with zero statements, split by duties_source (majorDutiesList vs HTML)
> - 20 random statements, plus 10 from HTML-sourced postings
> Don't change the extractor yet.

**Result:**
- **Sample:** `src/sample_extraction.py` gives 2,386 eligible postings after dedup. Per-series
  quotas are 27 or 28 (seed 42), so the total is exactly 500; no shortfall (smallest pool:
  0803 with 37). 481 usable plus 19 public notices; 181 `majorDutiesList`, 319 HTML. A rerun
  produces a byte-identical file. Committed as `ac4d4ff` on `sprint3-extraction`.
- **rules-v1:** 2,973 statements (mean 5.95, median 5). 28 postings produced none:
  `majorDutiesList` 4 of 181 (2%), HTML 24 of 319 (8%). Attorney (0905) was 8 of 27.

**Findings / decisions:**
- **Causes of zero statements** (377 segments, classified with the extractor's own logic):
  334 narrative prose, 11 "Duty N:" labels, 5 inline lead-ins, 2 over the 40-word limit.
- **Precision looks good on inspection:** none of the 30 sampled statements were non-tasks.
- **Quality bugs:**
  - the comma after the first verb was dropped ("Install modifies");
  - only the first verb was converted to base form ("Manage and maintains");
  - HTML lines broken mid-sentence were truncated.

**Lesson:** "Don't change the extractor yet" kept a clean, reproducible baseline, which made
the v1/v2 comparison in #10 possible.

**Next:** #10, rules-v2.

## 2026-10-22 — #10 rules-v2 fix pass
**Goal:** Fix the v1 bugs and recall gaps without splitting tasks or parsing prose, and keep
v1 for comparison.

**Prompt:**
> Create rules-v2 of the rule extractor. Read prompt_version from config instead of hard-coding it, and keep the rules-v1 rows in statements for comparison.
> Fixes:
> 1. Keep punctuation after the first verb (no more "Install modifies").
> 2. Convert every verb in a leading coordinated verb list to base form ("Manage and maintains" -> "Manage and maintain"; "Installs, modifies, repairs" -> "Install, modify, repair").
> 3. Strip leading labels like "Duty 1:", "Major Duty 2 (40%):".
> 4. For inline lead-ins ending in ":" (e.g. "As an Auditor, you will perform the following duties:"), extract from the text after the colon.
> 5. For HTML-sourced duties, join a line to the next when it doesn't end in terminal punctuation and the next line starts lowercase.
> Don't split multi-task statements and don't attempt narrative prose; just count how many v2 statements contain 2+ verbs.
> Run v2 on the same sample. Report v1 vs v2 side by side: total statements, mean per posting by series, zero-statement postings by duties_source, and the same 20 posting IDs' statements before/after.

**Result:**
- **Versioning:** the version now comes from `rules.prompt_version` in config, and each
  version maps to a set of fixes (`RULES`). The v1 path reproduces all 2,973 stored rows
  exactly.
- **rules-v2:** 2,983 statements. Zero-statement postings fell from 28 to 25 (HTML 24 → 21);
  about 500 statements were rewritten. Committed as `62039d6`.

**Findings / decisions:**
- **Ablation, one fix off at a time:**
  - labels: +12 statements, 2 postings rescued;
  - HTML joins: 50 broken lines merged in 10 postings, so fewer but complete statements;
  - fixes 1–2: rewrites only.
- **Fix 4 self-correction.** My first version treated any colon after a cue word as a
  lead-in. That cut the verb-first part off real tasks ("Serve as … including, but not
  limited to: launch vehicles…"): 7 good statements lost, 2 false ones added.
  - Tightened rule: take the text after the colon only when the part before isn't a task,
    or when the text after is also a task.
  - Net result: +2 statements, 1 posting rescued. Two false positives remain, from nouns
    in the verb list ("Market research…", "Consult screening…").
- **Multi-verb statements:** about 39% of v2 statements have 2+ verbs (approximate
  heuristic). They're counted, not split.

**Lesson:** Aggregate totals hid a net-harmful fix: the first v2 run's small net gain (+3
statements) masked fix 4 losing 7 good statements. Per-fix ablation and diffs caught it. Implement a fix only as broadly as
its spec; "inline lead-in" didn't mean "any colon".

**Next:** #11, clustering.

## 2026-10-22 — #11 Clustering plan, sweeps, dedup re-sweeps, final runs
**Goal:** Cluster the rules-v2 task statements with HDBSCAN and K-means, choose one run per
method, and write `topics` and `topic_membership`.

**Prompts:**
> Commit rules-v2 on sprint3-extraction first.
>
> Then Sprint 3 clustering on rules-v2 task statements only:
> 1. Add the topics and topic_membership schemas to docs/data_contract.md first:
>    - topics: topic_id, run_id, method, params (JSON), name (placeholder: top keywords via c-TF-IDF or similar), description (null for now), size, centroid embedding
>    - topic_membership: statement_id, topic_id, run_id, strength, is_primary
>    HDBSCAN noise points get no membership row; report noise % separately.
> 2. Embed with sentence-transformers all-MiniLM-L6-v2, normalized to unit length; store embeddings in DuckDB keyed by statement_id with the model name. Cache so re-runs don't recompute.
> 3. HDBSCAN: first reduce with UMAP (n_components 5–10, cosine metric, fixed random_state), then sweep min_cluster_size (e.g. 5, 10, 15, 25) and min_samples. Report clusters, noise %, and stability.
> 4. K-means: run on both raw normalized embeddings and the UMAP-reduced ones; sweep k (e.g. 20–80 in steps). Report silhouette and stability.
>    For both methods: compute silhouette in the raw normalized embedding space (cosine) so runs are comparable; measure stability as mean pairwise ARI across 3 seeds (for HDBSCAN, across 3 subsamples, on overlapping non-noise points).
> 5. Multi-membership: primary topic for every assigned statement, plus a secondary topic when it's close to the primary (K-means: cosine similarity to centroids; HDBSCAN: soft membership vectors). Propose the threshold from the distribution of primary-vs-second-best scores and show me that distribution before finalizing. Report how many statements get a secondary, and whether multi-verb statements get them more often.
> 6. Put all sweep parameters in config.yaml. Write sweep metrics to reports/sprint3_sweep.csv. Save full topics/topic_membership rows only for the chosen run per method.
> Propose the module layout, chosen parameter ranges, and how you'll pick the final run per method, then STOP and wait for my approval before implementing. Don't name topics beyond top keywords; that's Sprint 4.

> Approved, with these notes:
> 1. Repeated texts: cluster the unique texts and propagate membership to every copy. Compute centroids and c-TF-IDF keywords from unique texts too; size counts all copies.
> 2. Filler: keep it, no exclusion list. Dedup reduces it to one point.
> 3. Installs: go ahead. If numpy gets pinned, confirm pandas/duckdb still work. If hdbscan fails to install (e.g. needs C++ build tools), stop and tell me. Don't switch libraries on your own.
> 4. Thresholds: keep as proposed. If nothing passes, report and wait.
> 5. When you show the top 5 per method, include for each: cluster count, noise %, and 5 sample topics (keywords + 3 example statements), so I can judge granularity and coherence by eye. Leaf topics should lean fine-grained, since Sprint 4 builds the hierarchy above them.
> Proceed.

> Decisions:
> 1. Before finalizing: dedup on normalized text (lowercase, strip punctuation, collapse whitespace) instead of exact text. Re-run the sweep and tell me if the rule picks change. If they don't change materially, proceed with the steps below without waiting.
> 2. Runs: accept the HDBSCAN pick (u10n30_mcs10_ms1) and K-means u10n15_k80. Don't extend k; 80 matches HDBSCAN's 81 for a fair comparison. Note the grid-edge in the report.
> 3. K-means: option (b). After reassignment, recompute silhouette and stability on the final labels and report how many texts moved.
> 4. HDBSCAN: don't reassign, but report how many assigned texts are closer (original space) to another topic's centroid, for comparison with K-means.
> 5. Thresholds: HDBSCAN >= 0.65. For K-means, redraw the gap distribution under (b), propose a value, and use it unless it gives fewer than 5% or more than 25% secondaries; in that case stop and ask.
> 6. Write the topic tables, then summarize final metrics for both runs side by side and add a "Known issues for Sprint 4" section to reports/ covering agency-vocabulary topics, the 28% HDBSCAN noise, and UMAP-seed sensitivity.
> Commit on sprint3-extraction when done.

> Option 1: dedup on normalized text, but embed the original text of one statement per unit (lowest statement_id). Re-embed and re-sweep.
>
> Then, without waiting:
> - If my accepted runs (HDBSCAN u10n30_mcs10_ms1, K-means u10n15_k80) still pass the filters, finalize them regardless of rule-pick rank. Silhouette differences this small aren't a reason to switch.
> - Only stop and ask if either accepted run fails the filters, or its cluster count changes by more than 15%.
> Then continue with steps 3–6 from my previous message (K-means option (b) with re-measured metrics, the HDBSCAN centroid check, thresholds, topic tables, Known Issues section, commit).
> Add the silhouette-fragility finding to the Known Issues section: both sweeps, before/after picks, and why final runs were chosen on stability and granularity.

**Result:**
- **Code:** `src/topics/` (`embed`, `sweep`, `finalize`). All parameters are in
  `config.yaml` under `topics:`. The installs used prebuilt wheels; numpy was not pinned.
- **Sweep:** 83 runs. Raw-space K-means was unstable (ARI 0.36–0.53) and filtered out.
- **Final runs**, both with secondaries at about 13–14% of assigned statements:

  | | Topics | Noise | Silhouette | Stability ARI | Secondary threshold |
  |---|---:|---:|---:|---:|---|
  | `rules-v2_hdbscan_u10n30_mcs10_ms1` | 76 | 23.9% of statements | 0.077 | 0.744 | ratio ≥ 0.65 |
  | `rules-v2_kmeans_u10n15_k80` | 80 | 0% | 0.072 | 0.714 | gap ≤ 0.025 |

  For K-means, 332 texts (12.5%) were reassigned to their nearest raw-space centroid.
- **Reports:** `reports/sprint3_summary.md` (with Known Issues), `sprint3_sweep.csv`,
  `sprint3_shortlist.md`, `sprint3_final_metrics.csv`. Committed as `8e244d4`.

**Findings / decisions:**
- **K-means misplacements.** UMAP-space K-means put 12.5% of texts closer to another
  centroid in the original space (e.g. an anesthesia statement in an electrical topic).
  Option (b) moved them to the nearest raw-space centroid, after which 3.4% remain. For
  comparison, HDBSCAN without reassignment has 6.6%.
- **Tie-break flipped** to prefer *more* clusters, following the "lean fine-grained" note.
- **Unrequested change.** For the dedup re-sweep I also switched the *embedding input* to
  punctuation-stripped text. That changed 2,007 vectors, the HDBSCAN run went from 81 to 67
  topics, and the experiment was confounded. Only 3 units had actually merged. Option 1
  restored original-text embeddings. The tokenizer lowercases, which I checked directly, so
  sweeps 1 and 3 differ only by those 3 units.
- **`params` rewrite.** The first table write didn't record the K-means reassignment in
  `topics.params`. I fixed it and rewrote; the metrics were identical.
- **Multi-verb statements** don't get secondaries noticeably more often (HDBSCAN 13.7% vs
  14.0%; K-means 14.2% vs 12.3%).

**Follow-up:** Known Issues for Sprint 4: agency-vocabulary topics (about 10–12% of topics),
HDBSCAN noise, UMAP-seed ARI of only 0.69–0.74, and the fact that k = 80 sits at the edge of
the grid.

**Lessons:**
- **Silhouette is fragile here.** Every run scores 0.05–0.11, and the leading runs differ
  by about 0.005. Removing 3 of 2,658 points changed both rule picks and moved the accepted
  HDBSCAN run from 81 to 76 topics, because UMAP's layout shifts. Choose runs on stability
  and granularity, and don't re-rank by silhouette after small data changes.
- **Scope prompts tightly, and keep changes inside the scope.** The unrequested
  embedding-input change turned a one-variable experiment into a confounded one and cost a
  round-trip. Design changes beyond the prompt should be proposed separately, not bundled
  in.
- **Explicit stop conditions** ("only stop and ask if… fails the filters or… changes by more
  than 15%") let a multi-step finalize run without check-ins while keeping the real
  decisions with the user.
- **Store every setting that affects reproducibility** in the run's `params` when the rows
  are written; the missing reassignment flag was caught only by checking afterwards.

**Next:** Sprint 3 handoff doc (`docs/handoff_sprint3.md`). Sprint 4 starts by finding the
topics that persist across runs and seeds, before labeling.


## 2026-11-06 — #12 Agency stoplist, topic naming, hierarchy parent names (Abhi)

**Tool:** Claude Code. **Naming model:** Groq `openai/gpt-oss-120b` (JSON mode, cached), prompt
`topic-labels-v1` in `src/topics/label_topics.py`; 43 calls, logged as sprint4 in
`reports/token_log.csv`.

**What was done:**
- **Agency stoplist:** `topics.agency_stoplist.terms` (Vish's 20 terms, plus `dod` and `ng`
  from the cluster review) is applied to topic keywords only. Statements shown to the LLM have
  agency names replaced by `[agency]` (`src/topics/agency.py`: stoplist plus built-in acronym
  and phrase lists; `reserve` is not masked because it is an ordinary word). Clustering is
  unchanged.
- **Leaf names:** the LLM drafted a name, description and clean/mixed/vague flag for the 43
  persistent topics (core members closest to the centroid, plus 4 random members). Review:
  Vish's names and verdicts for the 7 topics in his cluster review (PR #9), Claude-suggested
  verdicts for the rest, accepted by Abhi. Result: 31 clean, 5 mixed, 7 vague.
- **Hierarchy:** names for the 3 provisional leaves and the 12 L2 / 5 L3 parents were proposed
  from the leaf names and accepted (`reports/sprint4_parent_labels.csv`). L3 parents name the
  field and L2 parents the shared activity. Review notes: `reports/sprint4_hierarchy_review.md`.
- **Applied** with `python -m src.topics.label_topics --apply`, which writes `topics.name` /
  `description` and refreshes `topic_nodes` names.

**Lessons:**
- **The LLM is lenient on quality.** It flagged 0 of 43 topics as vague. The human review found
  7 (generic management wording and the "perform other duties" boilerplate). Keep the human
  check.
- **Mask employer names in the input, not only in the output.** Stoplisting keywords alone still
  lets the LLM see "VA" or "Army" in the example statements.
- **A Claude API path exists** (`topics.labels.llm` override, structured outputs) but wasn't
  used: no valid API key.

## 2026-11-17 — #13 Sprint 5: initiative gold set, labeling sheets, demo explorer (Abhi)

**Tool:** Claude Code. **No LLM API calls** (the demo's search uses the local
`all-MiniLM-L6-v2` embeddings that built the taxonomy).

**Prompt (summary):** "Now we do the next sprint; we can do a demo too", with the team's
Sprint 5 split pasted in. My part: 30 initiatives with expected tasks and skills, the demo app
(taxonomy explorer first), the evaluation xlsx and the demo script.

**What was done:**
- **30 initiatives** (`data/initiatives/initiatives.csv`): 10 dev and 20 test, covering all 11
  job families in the corpus. The descriptions are written as managers would phrase a goal and
  avoid the leaf names, so matching is not string lookup. T20 (recruiting campaign) is a hard
  case that is mostly outside the taxonomy.
- **Author key** (`data/initiatives/author_key.csv`): expected leaf ids and O*NET skills per
  initiative. Drafted with Claude and to be checked by Abhi; kept separate so labelers stay blind.
- **Skill vocabulary:** the 35 O*NET Skills, provisional until Section B's skill table is
  confirmed.
- **Blind labeling** (`python -m src.initiatives.make_label_sheets`): each initiative goes to
  two of the three labelers, round-robin over the pairs, 20 per person. One workbook per
  labeler with the Label, Tasks (46 leaves), Skills and Instructions sheets.
- **Agreement** (`python -m src.initiatives.agreement`): task-set F1/Jaccard and skill-set F1 per
  initiative, plus `adjudicate.csv` with the agreed labels and the labels only one person chose.
  Tested on simulated labels.
- **Demo** (`streamlit run demo/app.py`, data from `python -m src.demo.export_taxonomy`): a
  sunburst explorer with a job-family filter and task cards, free-text task search, and an
  Initiatives tab. That tab uses a whole-initiative embedding baseline until Sid's
  initiative→tasks output and Vish's task–skill table land in `demo/data/`.

**Lessons:**
- **The baseline is already strong for single-domain initiatives.** On D03 it finds 020/019/041,
  but it misses cross-cutting tasks such as compliance (034), which is the case for splitting
  initiatives into activities first.

## 2026-11-17 — #14 Sprint 5: initiative → tasks step and evaluation notebook (Abhi, covering Sid)

**Tool:** Claude Code. **LLM:** Groq `openai/gpt-oss-120b`, JSON mode, cached; 60 calls
(30 decompositions + 30 picks), logged as sprint5 in `reports/token_log.csv`.

**Prompt (summary):** "Do Sid's part also, because he doesn't have his laptop." Sid's part was the
initiative → tasks step, the backup skill list and the evaluation notebook. The Section B
contact is still open.

**What was done:**
- `src/initiatives/map_tasks.py`: the LLM breaks each initiative into 4–8 activities, which are
  matched to the 46 leaves by three matchers (centroid, real statements, LLM pick among the top 5).
  Thresholds and the matcher were chosen on dev only; `llm_pick` won (dev F1 0.75).
- `src/initiatives/evaluate_mapping.py` + `notebooks/sprint5_evaluation.ipynb`: P/R/F1 on the 20
  test initiatives, dev vs test, per-initiative scores, false positive/negative examples, one
  worked example, token use. The skills section runs once Vish's `task_skill_map.csv` exists.
- Test results (provisional gold = author key): baseline F1 0.56, LLM pick 0.70 (P 0.64, R 0.77).

**Lessons:**
- **The first test run was a reality check.** With centroid matching, the LLM split didn't beat
  the baseline on test (0.55 vs 0.56) even though it did on dev (0.72 vs 0.66). Ten dev
  initiatives overfit easily. The alternative matchers were then compared and chosen on dev
  only, and all of them are reported on test. The test numbers were already known by then,
  which is a mild leak, so all four are reported, not just the winner.
- **Averaging a leaf to one centroid blurs it.** An LLM choosing among the top 5 candidates
  mainly raised recall (0.53 → 0.77).

## 2026-11-17 — #15 Sprint 5: evaluation workbook sheets, demo script (Abhi)

**Tool:** Claude Code. No LLM API calls.

**What was done:**
- `src/report/build_eval_xlsx.py`: 8 Sprint 5 sheets (initiatives, label agreement, task scores,
  per-initiative scores, LLM activities, errors, skill scores, task–skill map). Pending inputs
  show as pending. Sheets that reveal expected answers are hidden until adjudication
  (`--include-key` overrides).
- `docs/sprint5_demo_script.md`: an 8-minute flow (taxonomy → T17 fraud, T04 detention health,
  T20 as the honest limit → scores), a pre-demo checklist (`HF_HUB_OFFLINE=1`; pre-computed
  initiatives, so no API calls live), likely questions, a rehearsal log. Backup screenshots in
  `docs/demo_screens/`, captured with the app running offline.
- Demo: the activities are shown as a readable list (activity → task · area › group).
- Labeling re-assigned after Sid lost his laptop: Abhisek and Vish each label all 30.

## 2026-11-18 — #16 Sprint 5: switch the LLM to Claude Opus 5.5 (Abhi)

**Prompt (summary):** "Can we use the Claude API key from our professor instead of Groq?"

**What was done:**
- `config.yaml` → `llm`: `anthropic` / `claude-opus-5-5`, effort `medium`, server-side refusal
  fallback on. Groq is kept as a commented option. The key is in `.env` (`ANTHROPIC_API_KEY`),
  which is git-ignored.
- `src/llm_client.py`: structured outputs accept only `minItems` 0/1 and no `maxItems`, so the
  Claude path drops those bounds (the prompt states 4–8 and the caller trims to 8). The Groq path
  is unchanged.
- Re-ran `map_tasks --tune` (60 Claude calls, 112k input / 14.5k output tokens, about $0.74) and the
  evaluation. The matcher was re-chosen on dev only; `llm_pick` won again (dev F1 0.80).
- Test F1: Claude 0.78 (P 0.77, R 0.80) vs Groq 0.70 (P 0.64, R 0.77); baseline 0.56. The Groq
  run is archived in `reports/sprint5_groq/`, and the comparison is in sheet `S5_LLM_Compare`.
- Demo script: T09 replaces T04 as the "biggest improvement" example (T04 fell from 0.86 to
  0.67 with Claude); T17 is still perfect.

**Lessons:**
- **The stronger model mostly raised precision** (0.64 → 0.77) with the same prompts. Claude
  writes more specific activities, which the matcher maps more cleanly.
- **Per-example claims in demo scripts go stale.** Re-check them after any model change.

## 2026-11-19/20 — #17 Sprint 5: demo extras, labeling, agreement, adjudication tooling (Abhi)

**Tool:** Claude Code. No LLM API calls.

**What was done:**
- Demo (`demo/app.py`):
  - **Skills view:** one bar per affinity signal, and a "Why this skill?" panel per skill (the
    tasks it comes from, each signal value, the evidence).
  - **"How good is it?" tab:** test F1 per method (the one chosen on dev highlighted), P/R tiles,
    a dev/test table and LLM token use.
  - **Quick-pick buttons** for T17/T09/T20, and the posting title + agency under each example
    statement.
  - Reads Vish's `task_skill_map.csv` (v0, branch `sprint5-affinity`): his `prior`/`cooc`
    column names, or the signal percentiles parsed from his evidence text until he adds the
    columns.
- `src/demo/sample_skill_map.py`: a clearly labeled **sample** table (meaning similarity only;
  co-occurrence and prior left empty, not faked) so the view could be built before Vish's table.
  The app shows a "Sample data" banner; `evaluate_mapping` never reads it.
- Labeling: **Sid and Vish** labeled all 30 initiatives, blind (Sid in Excel Online, no laptop
  needed). Abhisek wrote the initiatives and saw the draft key, so he does not label.
- `src/initiatives/agreement.py`: works for any number of labelers (pairwise scores plus
  votes). Also writes the adjudication meeting sheet `data/initiatives/adjudicate.xlsx` (hardest
  first, task names included), which is never overwritten once filled.
- `src/initiatives/make_gold.py`: meeting sheet → `gold.csv`. It refuses while any row is
  unfinished or has an unknown task or skill.
- Agreement: task F1 0.53, skill F1 0.37 (Sid vs Vish).

**Lessons:**
- **Human agreement (0.53) is well below the pipeline's F1 against the draft key (0.78).**
  The draft key was easier to match than independent human labels; expect the pipeline score to
  fall when it is re-scored on `gold.csv`, and compare it with the 0.53 ceiling.
- **The labeling only counts if it is independent.** We considered having one person or the AI
  fill a second sheet and rejected it: it would make the agreement number meaningless.

## 2026-11-20 — #18 Sprint 5: Section B skill taxonomy link (Abhi)

**Tool:** Claude Code. No LLM API calls.

**What was done:**
- Received Section B's skill taxonomy (98 topics, 87 skills). It's saved in `data/section_b/`.
- `src/section_b/export_for_section_b.py`: our hand-off package for them (tasks, statements,
  posting → task, README).
- `src/section_b/map_skills.py`:
  - task → Section B skills by meaning similarity, centred per topic, with an evidence statement
  - O*NET ↔ Section B crosswalk
  - coverage report
- Demo: Section B skills under each initiative ("Why these Section B skills?"), and on each task card.

**Decision:** keep O*NET as the evaluated vocabulary, because the labels and Vish's O*NET prior
depend on it. Add Section B alongside, rather than relabel.

**Lessons:**
- **Centring per topic matters.** Raw similarity put generic topics ("General Data Handling",
  "Regulatory Compliance") first for most tasks. After centring, criminal investigations →
  "Legal Practice & Litigation".
- **Coverage gaps are a finding.** Their skills barely describe polygraph work or criminal
  investigations (best match < 0.40): a federal vs private-sector corpus difference.

## 2026-11-20 — #19 Sprint 5: final evaluation against the two labelers (Abhi)

**Prompt (summary):** "Can we skip the adjudication meeting? Build it and complete Sprint 5."

**What was done:**
- **No adjudication.** Every method is scored against Sid's and Vish's labels separately, then
  averaged. There are two brackets: strict (tasks both chose) and lenient (tasks either chose).
  Human agreement, one labeler scored against the other, is reported as the ceiling.
  - `map_tasks.load_golds()` / `mean_prf()`
  - `evaluate_mapping` (new `reports/sprint5_eval_by_gold.csv`; errors are FP = no labeler chose,
    FN = both chose)
  - workbook sheet `S5_Eval_By_Gold`
  - the demo's score tab, with a dashed human-agreement line and a "What the two labelers said"
    panel
  - the notebook, which now reads the saved results instead of re-running
- **Re-tuned on dev against the labelers:** 0 LLM calls, all cached. `llm_pick` was chosen again
  (dev F1 0.73).
- **Test F1:** llm_pick **0.67** (P 0.60, R 0.78), baseline 0.46, human agreement 0.52. Against
  Sid 0.82, against Vish 0.52; strict 0.56, lenient 0.76.
- **Skills,** using Vish's v0 table from his branch (`--skill-map`): test F1 0.28 vs human
  agreement 0.36.
- **Archives:** the draft-key results are in `reports/sprint5_draftkey/`. The LLM comparison
  (Groq 0.70 vs Claude 0.78) now uses the two draft-key runs, so both are on the same gold.
- **Housekeeping:**
  - README: resolved six leftover merge-conflict blocks (kept the newer side) and added a
    Sprint 5 section.
  - The demo script and runbook now use the final numbers.
  - `author_key.csv` is committed now that labeling is done.

**Lessons:**
- **The draft key flattered the pipeline** (0.78). Against independent human labels it is 0.67,
  still well above the baseline and above human agreement.
- **Labeler style shows up in the scores.** Sid picks more tasks, and so does the pipeline, so
  it scores 0.82 against Sid but 0.52 against Vish. Report the average, plus each one.

## 2026-11-20 — #20 Sprint 5: anonymous labeler names in outputs (Abhi)

**What was done:** the two labelers appear as **Labeler A** and **Labeler B** in every output:
- the sheets were renamed to `Labeler_A.xlsx` and `Labeler_B.xlsx`, and `LABELERS` updated
- reports, the workbook, the demo, the notebook, the demo script, the runbook and the README

This is standard practice in evaluation write-ups. Who labeled is recorded in the team's
contribution notes, not in the results. The scores are unchanged: re-run with 0 LLM calls, the
same numbers. Vish is still credited by name as the author of the task → skill affinity table.

## 2026-11-20 — #21 Sprint 5: task–skill affinity table, steps 1–3 (Vish)

**Tool:** Claude Code. **LLM:** none. No LLM API calls, so no tokens. Embeddings come from the
local MiniLM model (`topics.model`).

**Context and standing rules (verbatim):**
> Context: I'm building the Sprint 5 task–skill affinity table.
>
> Standing rules for this session:
> - Don't open or print data/initiatives/labeling/Abhisek.xlsx, any author_key or gold file,
>   demo/data/initiative_tasks.csv, initiative_activities.csv, or any reports/sprint5_* file.
>   The gold labels aren't adjudicated yet and I must stay blind to the pipeline's predictions.
> - Don't modify Abhi's modules (src/initiatives/*, demo/app.py, src/report/*). New code goes in
>   src/mapping/. config.yaml changes: add a new `mapping:` block only.
> - Every DB-writing command gets a --dry-run that opens the DB read-only and writes only reports.
> - Use the existing MiniLM model from config (topics.model) and existing statement embeddings.
> - No LLM calls in this work.
> - Before writing code for each step, show me a short plan and wait for my OK.
>
> Confirm you've read this, create the branch, and summarise where ONET_SKILLS, the leaf IDs
> (46 leaves) and hierarchy_leaf_membership live. Don't write code yet.

### Step 1: statement → nearest O*NET task (`src/mapping/onet_match.py`)
**Prompt (verbatim):**
> Step 1: create src/mapping/onet_match.py (python -m src.mapping.onet_match [--dry-run]).
>
> For every statement in hierarchy_leaf_membership, find its nearest O*NET task by cosine,
> using the same method as src/topics/onet_eval_final.py (same model, same O*NET task set).
> Read O*NET tasks from the DB table onet_tasks; if its task set differs from what
> onet_eval_final reads from Excel, report the difference and match the eval's set.
> Cache the O*NET task embeddings to disk so re-runs don't re-embed.
>
> Write a DB table statement_onet_match: statement_id, leaf_id, onet_task_id, onet_soc_code,
> cosine, model, created_at. Top-1 match only.
> Use `leaf` (3-digit string, e.g. "004", as in common.LEAVES) rather than the full topic_id in
> statement_onet_match and every table this work creates; keep topic_id only if a join needs it.
>
> Verification (print and save to reports/sprint5_onet_match_check.md):
> - row count = statements in hierarchy_leaf_membership; no NULL matches
> - share of statements with cosine >= 0.5, overall and core-only, compared with the
>   "recognised" figure in reports/sprint4_onet_final_summary.csv; they should agree
> - per-leaf: matched statements, share >= 0.5, number of distinct occupations, top 3 occupation
>   titles (join onet_occupations)
> Add the table to docs/data_contract.md.

**Follow-up (verbatim):**
> OK with the plan. Two answers and one change:
> 1. Yes: `leaf`, holding "004", in every table this work creates.
> 2. Add a `hierarchy_id` column (constant, the current hierarchy ID) to statement_onet_match
>    and every later table, so downstream code can assert it's reading the right hierarchy.
> 3. Guard: compare the 2,983-statement share with 0.9621 after rounding to 4 decimals,
>    not exact float equality. Stop and report if it doesn't match.
> Go ahead.

**What was done:**
- Table `statement_onet_match`: the top-1 O*NET task by cosine for each of the 2,034 statements
  in `hierarchy_leaf_membership`, with the 3-digit `leaf`, a constant `hierarchy_id`, the task
  ID, its SOC code and the cosine.
- Same method as `onet_eval_final`. DB `onet_tasks` and the eval's Excel set were identical
  (18,838 tasks). The task embeddings are cached in `data/cache/mapping/`.
- A guard refuses to write unless the share of **all** 2,983 embedded statements with
  cosine ≥ 0.5 reproduces the eval's `recognised_share` (0.9621). It did, to 4 decimals.

**Lessons:**
- **Check what a reference number was computed over.** The eval's "recognised" figure covers
  all embedded statements, not just leaf statements. Its "core-only" variant is core +
  provisional.
- **A cosine of 0.5 is a loose cut.** 97% of leaf statements clear it. Single top-1
  occupations are scattered: leaf 044 matches 43 occupations across 56 statements, and leaf
  000's 15 statements match 15 different occupations.

### Step 2: per (leaf, skill) signals (`src/mapping/signals.py`)
**Prompt (verbatim):**
> Step 2: create src/mapping/signals.py (python -m src.mapping.signals [--dry-run]).
> Add config.yaml block mapping: with min_sim: 0.5 and the paths below.
>
> O*NET prior, per (leaf, skill), for the 35 ONET_SKILLS:
>
>
> Change to the O*NET prior, based on the step 1 findings:
> - each statement's match gets weight w = max(0, cosine - mapping.min_sim), min_sim = 0.5
> - occupation weight = sum of w over the leaf's statements matched to that occupation
> - prior = occupation-weighted mean of the centred IM, as before
> - prior_weight_total = sum of w for the leaf; store it in task_skill_signals
> - if prior_weight_total < mapping.prior_min_weight, set prior to NULL for that leaf and flag it.
>   Set prior_min_weight provisionally so that leaf 000 falls below it, and report the
>   distribution of prior_weight_total across all 46 leaves so I can check the cut-off
>   isn't arbitrary.
> - evidence: top 2 occupations by weight, with their share of the leaf's total weight
>
>
> - skill rating = onet_skills, scale_id = 'IM', excluding rows with recommend_suppress = 'Y'
>   or not_relevant = 'Y'
> - centre each skill: IM minus that skill's mean IM across all occupations
> - prior = weighted mean of the centred IM over the leaf's occupations
> - if a leaf has no matches >= min_sim, prior is NULL and the leaf is flagged
> - keep the top 2 contributing occupations (title, statement count) for evidence
>
> Semantic, per (leaf, skill):
> - skill text = "<name>: <definition>", definitions from the Content Model Reference file
>   in data/onet/ (element IDs as in ONET_SKILLS)
> - leaf centroid = unit-length mean of member embeddings from hierarchy_leaf_membership
>   (core + fallback); report its cosine with the stored topics.centroid where one exists
> - semantic = cosine(leaf centroid, skill embedding)
>
> Write a DB table task_skill_signals: leaf_id, skill, element_id, semantic, prior,
> cooc (NULL for now), prior_evidence, created_at. 46 x 35 rows.
>
> Report (reports/sprint5_signals_check.md):
> - per signal: min / median / max, and per-leaf spread (std across the 35 skills); flag
>   leaves where semantic spread is very small
> - flagged leaves with NULL prior
> - Spearman correlation between semantic and prior, overall and per leaf
> - for 5 leaves (050, 020, 042, 011, 069): top 5 skills by each signal
> Add the table to docs/data_contract.md.

**Follow-up (verbatim):**
> OK with the plan. Answers and one change:
> 1. Yes: mapping.min_sim as the single key; update onet_match.py to read it.
> 2. Yes: prior_min_weight: 0.5. Note in the report that it sits in the gap between 000 (0.29)
>    and 015 (0.74), and that the gate measures amount of evidence (total), while mean w per
>    statement is shown alongside for match quality.
> 3. Change: gate on rated weight. Store prior_weight_rated (sum of W_o over occupations rated
>    on the skills) as the gating value, keep prior_weight_total for the report, and show the
>    rated share per leaf. If the change moves any leaf across the 0.5 cut-off, flag it.
> Go ahead.

**What was done:**
- Table `task_skill_signals` (46 × 35).
- **semantic** = cosine between the leaf centroid (all members) and "Name: definition" from
  the Content Model Reference.
- **prior** = the O*NET importance (IM, centred per skill) of the matched occupations, weighted
  by match weight w = max(0, cosine − 0.5).
  - It's NULL when the rated weight is below `prior_min_weight` = 0.5. That cut sits in the gap
    between leaf 000 (0.29) and leaf 015 (0.74).
  - Only leaf 000 is NULL; its top matches were Medical Records Specialists and Tutors.
  - Gating on rated instead of total weight moved no leaf across the cut-off.
- **cooc** is NULL for now.

**Results:**
- Semantic and prior barely agree: Spearman 0.11 pooled, with a per-leaf median of 0.06, and
  17 of 45 leaves negative.
- They agree on concrete leaves (050 electrical, 042 training) but diverge on abstract ones.
  For 011 (medical records), semantic misses Writing, while prior reflects the nurses' skill
  profile.

**Lessons:**
- **The exclusion filters were no-ops.** All IM rows have `recommend_suppress = 'N'`, and O*NET
  only fills `not_relevant` for LV. Report "removed 0 rows" rather than assume the filter did
  something.
- **A total-weight gate measures amount, not quality.** Mean w per statement is reported
  alongside, because total weight grows with leaf size.

### Step 3: affinity table (`src/mapping/affinity.py`)
**Prompt (verbatim):**
> Step 3: create src/mapping/affinity.py (python -m src.mapping.affinity [--dry-run]).
> Config: mapping.weights {semantic: 0.5, prior: 0.5, cooc: 0.0} (untuned, provisional).
>
>
> Before combining: add mapping.semantic_center (default: per_skill). semantic_c = semantic
> minus that skill's mean semantic across the 46 leaves. Use semantic_c in the combination;
> keep raw semantic in task_skill_signals.
>
> In reports/sprint5_affinity_check.md, for leaves 050, 020, 042, 011, 069, show top 5 skills
> by: raw semantic, centred semantic, prior, and combined score (with centred semantic). Also
> report, across all 46 leaves, how often each skill appears in a leaf's top 5 under raw vs
> centred semantic, so I can see whether hub skills like Equipment Selection drop.
>
>
> - For each leaf, min-max each signal across its 35 skills to [0, 1]
> - score = weighted sum; if a signal is NULL for a leaf, renormalise the weights over the
>   available signals and note it in evidence
> - evidence string per row, e.g.:
>   "semantic 0.41 (norm 0.78); prior +0.62 IM via Electricians 47-2111 (31 stmts),
>    ... (norm 0.90); cooc n/a"
> - write demo/data/task_skill_map.csv with columns task_id, skill, score, evidence:
>   task_id as a 3-digit zero-padded string; score rounded to 4 decimals
> - also write DB table task_skill_map with the same columns plus weights_version and created_at
>
> Before writing, assert and fail loudly if any of these break:
> - exactly 46 x 35 rows, unique (task_id, skill)
> - every task_id is one of the 46 leaf IDs, 3 characters
> - every skill is exactly in ONET_SKILLS
> - every score is finite and numeric
>
> Report (reports/sprint5_affinity_check.md): for every leaf, its top 5 skills by score.
> Add task_skill_map to docs/data_contract.md. Then draft a docs/prompt_log.md entry for
> steps 1-3 (I'll paste in my prompts verbatim); tokens: none, no LLM used.

**Follow-up (verbatim):**
> OK with the plan. Use task_id in both the CSV and task_skill_map, plus hierarchy_id in the DB
> table. In docs/data_contract.md, state that task_skill_map.task_id holds the same 3-digit leaf
> ID as `leaf` in statement_onet_match and task_skill_signals. Go ahead.

**What was done:**
- Semantic is centred per skill (minus its mean over the 46 leaves).
- Each signal is min-max normalised within each leaf.
- score = 0.5 × semantic + 0.5 × prior. The weights are **untuned**, and cooc has weight 0.
- Outputs: `demo/data/task_skill_map.csv` (`task_id, skill, score, evidence`) and table
  `task_skill_map` (plus `hierarchy_id`, `weights_version`, `created_at`).
- Asserts before writing: 1,610 rows, unique keys, valid task IDs and skills, finite scores.
  The CSV is read back the way the consumers read it.

**Results:**
- Centring removes the hub skills from raw semantic. The number of leaves with each skill in
  their top 5:
  - Monitoring: 22 → 8;
  - Operations Analysis: 19 → 9;
  - Management of Material Resources: 12 → 3;
  - Equipment Selection: 12 → 7.
- Writing, Speaking, Active Listening and Reading Comprehension move into leaves where they fit,
  such as 011 (documentation).

**Lessons:**
- **Centring also lifts skills that are low everywhere.** Programming enters the centred top 5
  for 020 (accounting) and 042 (training) on differences of about 0.05. Below the first one or
  two skills, centred semantic differences are within noise.
- **Per-leaf min-max hides weak evidence.** Every task's best skill scores near 1.0. Leaf 000
  (polygraph) scores Active Listening at 1.0 from a raw semantic of 0.11 and no O*NET prior.
  Scores rank skills **within** a task, but `demo/app.py` and `evaluate_mapping` **sum** them
  across tasks, so weak tasks count as much as strong ones.

**Follow-up (verbatim):**
> Change the normalisation before committing:
> - add mapping.normalize: global (options: global | per_leaf). global = percentile rank of each
>   signal across all its non-NULL rows (all 46 leaves), after per-skill centring of semantic.
>   per_leaf = current behaviour, kept for the ablation.
> - weights, renormalisation for NULL signals and evidence stay as they are; evidence shows the
>   percentile instead of the per-leaf norm.
> - weights_version must include normalize=...
> Re-run and update reports/sprint5_affinity_check.md with, for global vs per_leaf side by side:
> - top 5 per leaf for 050, 020, 042, 011, 069 and 000
> - the hub table (leaves with each skill in their top 5)
> - the distribution of each leaf's max score (min / median / max), and leaf 000's max score
> - whether Programming is still in 020's or 042's top 5
> Keep the CSV written with normalize: global. Don't commit.

**What was done:**
- Added `mapping.normalize`. `global` is the percentile rank of each signal across all its
  non-NULL rows (all 46 leaves), after per-skill centring. `per_leaf` is the old min-max, kept
  for the ablation.
- Both are computed in every run, and the check report shows them side by side. The CSV and
  table are written with `global`. `weights_version` now ends in `|normalize=global`.
- Weights, renormalisation and the evidence format are unchanged, except that the evidence
  shows `pct` instead of the per-leaf `norm`.

**Results:**
- Each leaf's max score: min 0.354, median 0.934, max 0.996 under `global`; min 0.770,
  median 0.938, max 1.000 under `per_leaf`.
- Leaf 000's best skill (Active Listening) drops from 1.000 to 0.354. The next lowest are
  018 (0.675) and 040 (0.694).
- Within-leaf top 5s barely change. The hub counts move by 2 leaves at most.
- Programming is still 5th for 020 under both. For 042 it is out of the top 5 under both
  (18th global, 12th per_leaf).

**Lessons:**
- **Global ranks mainly fix leaf 000.** The median leaf max hardly moves (0.934 vs 0.938).
  A generic leaf such as 049 ("Perform other duties as assigned") still has a best skill at
  0.83, so weak but non-NULL evidence is only partly down-weighted.
- **Normalisation doesn't fix Programming in 020.** That comes from the centred semantic
  signal, not from the scaling.

**Next:** tune the weights and top-n on the dev initiatives once the gold set is adjudicated,
and compare `global` with `per_leaf` there. Then build cooc.

## 2026-11-20 — #22 Sprint 5: posting skill tags for cooc (step 4a), dropped by stop rule (Vish)
**Tool:** Claude Code. **Pipeline LLM calls:** none. **LLM as judge:** yes. Claude, in the Claude
Code session, judged both hand-check samples blind; this was not an API call from the pipeline.
**Tokens:** not logged (session usage, not `reports/token_log.csv`).

**Standing rules:** the same as #21. Plan first, dry run before writing, new code only in
`src/mapping/`, config changes only in `mapping:`, and stay blind to the gold labels.

### 4a: posting → skill tags (`src/mapping/posting_skills.py`)
**Prompt (verbatim):**
> Step 4a: create src/mapping/posting_skills.py (python -m src.mapping.posting_skills [--dry-run]).
> Standing rules from Prompt 0 still apply.
>
> Postings: the 451 postings that have statements in hierarchy_leaf_membership.
> - Collapse duplicates: postings with identical (duties, qualifications) text count as one
>   "posting group"; report how many groups there are.
> - Split qualifications into sentences. Drop boilerplate: sentences (normalised: lowercase,
>   whitespace collapsed) appearing in >= mapping.cooc.boilerplate_min_postings posting groups
>   (start at 10). Report the most frequent dropped sentences and how many were dropped.
> - Embed the remaining sentences with topics.model. Reuse the 35 skill vectors from
>   signals.py ("name: definition").
> - A posting group has skill S if the max cosine of any of its sentences to S >= tau.
>
> Run as --dry-run first, for tau in {0.35, 0.40, 0.45, 0.50}. Report per tau:
> - tags per posting group (min / median / max)
> - prevalence of each skill (share of posting groups tagged); flag skills tagged in > 80%
> - skills never tagged
> Also write reports/sprint5_posting_skills_sample.csv for me to hand-check: 20 random posting
> groups (fixed seed), one row per (posting, tagged skill) at tau = 0.40 plus the 2 untagged
> skills with the highest cosine, columns: posting_id, skill, cosine, best_sentence, tagged,
> correct (empty for me to fill: y/n).
> Don't write any DB table yet.

**Follow-ups (verbatim):**
> OK with the plan. Answers: (1) qualifications only, yes; (2) drop fragments under 3 words, yes.
> One change to the sample: per group, keep at most 3 tagged skills (random, seed 42) plus the
> 2 highest-cosine untagged ones, so the sample is at most 100 rows. Report the uncapped number
> of tagged rows too. Go ahead.

> Don't write anything yet. Two changes to posting_skills, then re-run the dry run:
> 1. Instruction filter: after the boilerplate step, drop sentences matching a pattern list in
>    mapping.cooc.instruction_patterns (case-insensitive), starting with: sentences ending in ":",
>    and phrases like "you must", "your resume", "questions about", "will be evaluated",
>    "applicants", "click", "submit", "be clear and specific". Report, per pattern, the number of
>    sentences dropped and 3 example sentences, so I can check no real requirement is removed.
> 2. Best skill per sentence: add mapping.cooc.max_skills_per_sentence: 1. A sentence counts only
>    for its top-scoring skill; a group has skill S if any sentence's top skill is S with cosine >= tau.
> Re-run all four taus and regenerate the sample with the same seed and cap. In the report, show
> the before/after tags-per-group and prevalence tables side by side.

> Apply your proposed fix: instruction_keep_patterns: ['specialized experience'] and
> \bsubmit(ted|ting)?\b. Plus two additions:
> 1. Clause split: after the sentence split and before the fragment/boilerplate steps, split
>    sentences on ";" into clauses (each must still pass min_words). Report how many sentences
>    were split and the new unit count.
> 2. In the report, list the sentences still dropped by the instruction filter that are longer
>    than 25 words (pattern, word count, text; up to 40), so I can check for real requirements.
> Re-run the dry run with all four taus, the before/after tables, and regenerate the sample with the
> same seed and cap.

> Apply only the splitter fix: also split at a period followed directly by an uppercase letter
> and then a lowercase letter (".This", ".GS-09" stays intact only if it isn't followed by
> lowercase — check this case), without splitting "U.S." or "Ph.D.". Skip the extra keep patterns;
> instead add a line to the report noting the residual loss (~3 of the 40 longest dropped units
> contain skill content). Re-run the dry run, regenerate the sample (same seed and cap), and then
> freeze the posting_skills settings: no further filter changes before the hand check.

**What was done:**
- **Input:** the qualifications text of the 451 postings in the leaf hierarchy, giving 451 posting
  groups (none are duplicates).
- **Units:**
  - split into sentences, including a split at a missing space (".This");
  - then into clauses at ";";
  - short units dropped (`min_words`);
  - boilerplate dropped (units in 10 or more groups);
  - instruction text dropped by pattern, with `specialized experience` as a keep pattern.
- **Matching:** MiniLM embeddings against the 35 O*NET skill texts. Each unit counts only for its
  best skill, and a group is tagged when that cosine is ≥ tau.
- **Reporting and freeze:** the report covers tau 0.35 / 0.40 / 0.45 / 0.50, with before/after
  tables. The settings were frozen with a hash (`a4ec88b9d70f`) before the hand check.

### Judging round 1 (`src/mapping/posting_skills_judge.py`)
**Prompt (verbatim):**
> Judge the posting_skills sample, blind to the tagger:
> 1. From reports/sprint5_posting_skills_sample.csv, write a judging copy with a row id, skill,
>    the skill's O*NET definition (Content Model Reference) and best_sentence only:
>    no tagged, no cosine, no posting_id. Shuffle the rows (seed 42).
> 2. For each row decide: does best_sentence genuinely ask for this skill as O*NET defines it?
>    Judge the sentence only, not the topic or the posting. Answer y/n with a reason of at most
>    15 words, using these note categories where they apply: instruction text, skill too generic,
>    mentions topic but doesn't ask for the skill, correct.
> 3. Write the answers to reports/sprint5_posting_skills_judged.csv (row id, correct, note, reason).
>    Don't merge them into the sample yet.
> 4. Pick 20 row ids at random (seed 7), stratified 10 tagged / 10 untagged, and list only those
>    ids and their skill + best_sentence for me to label myself. Don't show me your answers for
>    them.

**Follow-ups (verbatim):**
> Here are my 20 labels. I want you to compute my agreement with your judgments and only show answers for those 20
>
> r004 n, r015 n, r020 n, r022 n, r023 n, r025 n, r032 n, r037 n, r039 y, r040 n, r047 y, r051 n, r055 n, r058 n, r059 n, r067 n, r070 n, r071 y, r072 y, r076 n

> Merge reports/sprint5_posting_skills_judged.csv with the judging key and the sample (don't
> overwrite the sample; write reports/sprint5_posting_skills_judged_merged.csv). Report:
> - LLM-judged precision on tagged rows (count and %), and near-miss rate on untagged rows
> - counts of each note category, separately for tagged and untagged rows
> - precision per skill where a skill has >= 3 tagged rows
> - human-check line: 18/20 agreement (90%), kappa 0.62, human-labelled 20 rows (10 tagged /
>   10 untagged), labelled before the LLM answers were shown
> Settings stay frozen.

> 1. Break precision down by cosine band (0.40-0.45, 0.45-0.50, >=0.50) using the merged labels;
>    include the untagged rows' cosines for context. No settings change.
> 2. Move make_judging.py, pick_human20.py and merge_judged.py into src/mapping/ (one module
>    or three, your call), paths from config, with a short docstring each. Don't re-run judging.

**What was done:**
- **Blind copy:** row id, skill, O*NET definition and sentence only, shuffled (seed 42). The row
  ids were assigned after the shuffle so their order can't leak the tagging.
- **LLM judge:** the LLM answered y/n for each row, with a note category and a reason of at most
  15 words.
- **Human check:** 20 rows (10 tagged, 10 untagged, seed 7), labelled before the LLM's answers
  were shown.

**Results:**
- Precision **16/41 = 39%** (26–54%).
- Human vs LLM: **18/20, kappa 0.62**.
- The main error is "mentions topic but doesn't ask for the skill" (14 of the 25 wrong tags).

### Fix round + round 2
**Prompt (verbatim):**
> Unfreeze mapping.cooc for one fix round. Changes, all general rules:
> 1. Headings: a unit ending in ":" is dropped even if it matches instruction_keep_patterns.
> 2. Series names: drop units matching \bseries,?\s*\d{4}\b (case-insensitive).
> 3. Short units: raise min_words from 3 to 6. Report the units newly dropped (count and 20
>    examples) so I can check no real requirement is lost.
> 4. Conditions of employment / eligibility: add to instruction_patterns: "subject to",
>    "tour of duty", "nights, weekends", "may have been gained", "volunteer", "i have a",
>    "combination of", "certification", "license". Report per-pattern counts and 3 examples each.
> Then:
> - re-run the dry run (all four taus), refreeze, record the new settings hash
> - draw a FRESH sample: seed 43, same cap and stratification
> - judge it blind with the same LLM procedure and note categories (no tagged/cosine shown)
> - report precision at tau 0.40 with its interval, the cosine-band table, note categories,
>   median tags per group, and the result against this stop rule:
>   precision >= 60% and median tags per group >= 2 -> proceed to 4b; otherwise drop cooc.
> No human re-check needed; the judge was validated at 18/20, kappa 0.62.

**What was done:**
- **General rules added:**
  - headings (units ending in ":") always dropped, even when a keep pattern matches;
  - series names dropped;
  - `min_words` raised from 3 to 6;
  - nine eligibility and condition-of-employment patterns added.
- **Refrozen:** new settings hash `1d7ee7122f0c`.
- **Fresh sample** (seed 43), judged blind by the LLM with the same procedure. There was no human
  re-check; the judge had been validated in round 1.

**Results:**
- Precision **8/33 = 24%** (13–41%). The median is 2 tags per group.
- The stop rule (precision ≥ 60% and median tags ≥ 2) **fails on precision → drop cooc**.

### Decision
**Prompt (verbatim):**
> Record the decision: drop cooc for Sprint 5 per the pre-registered stop rule.
> - docs/data_contract.md: task_skill_signals.cooc stays NULL; note why, in one line.
> - reports/sprint5_cooc_decision.md: both rounds (39% and 24%, intervals, human check 18/20,
>   kappa 0.62), the cosine bands, the main error type, the fix round, and the structural
>   reasons (qualifications describe O*NET Knowledge more than Skills; 451 postings).
> - prompt_log entry for step 4 with placeholders for my prompts, including that an LLM judged
>   the samples.
> Then I'll commit.

`task_skill_signals.cooc` stays NULL and `mapping.weights.cooc` stays 0. Step 4b is not built.
Details are in `reports/sprint5_cooc_decision.md`.

**Lessons:**
- **Pre-register the stop rule and freeze the settings before judging.** Without the freeze,
  every round invites one more filter tweak.
- **A blind LLM judge, checked against a human on a stratified subset, is a cheap precision
  check.** But it judges the sentence, not the posting, and it knew the round-1 results by
  round 2.
- **Filtering fixes the noise, not the core problem.** Instruction-text errors fell (6 → 3), but
  the main error didn't change: qualifications describe O*NET Knowledge, credentials and
  experience more than Skills.
- **Embedding similarity confuses topic with requirement.** A sentence about tools sits near
  Equipment Selection without asking anyone to choose tools.

**Next:** none for cooc in Sprint 5. If it's revisited, try tagging O*NET Knowledge domains or a
larger posting set, using the same frozen-settings, blind-judging procedure.

## 2026-11-20 — #23 Sprint 5: tuning the task–skill weights on dev, test scored once (Vish)
**Tool:** Claude Code. **LLM:** none. No pipeline LLM calls, no judging. **Tokens:** none.

**Standing rules:** the same as #21, with the blind-to-predictions rule lifted (no answer key
will be agreed). Plan first. Reuse Abhi's evaluation from `src/initiatives/` without modifying
it. Tune on the 10 dev initiatives only, and score the test set once.

**Prompt (verbatim):**
> Blind-to-predictions rule is lifted (no answer key will be agreed). Create
> src/mapping/tune.py, reusing Abhi's evaluation (import from src/initiatives, don't modify it):
> - tune on the 10 dev initiatives only, scoring skills F1 against each labeler separately and
>   averaging, as evaluate_mapping now does
> - grid: semantic weight 0.0-1.0 in steps of 0.1 (prior = 1 - semantic, cooc = 0), jointly with
>   the existing top-n (2-10); ties -> semantic 0.5, then smaller n
> - ablations on dev: semantic only, prior only, tuned combo; normalize global vs per_leaf;
>   semantic_center per_skill vs none
> - write the tuned weights to config, regenerate task_skill_map (weights_label: tuned-v1),
>   then run the test set ONCE and report test F1 (per labeler, average, strict, lenient)
>   next to human agreement 0.36 and the v0 score 0.28
> - report: reports/sprint5_tuning.md with the dev grid, the ablations and the dev-test gap

**Follow-ups (verbatim):**
> Answers: (1) yes, merge origin/sprint5-initiatives-demo into sprint5-affinity, keep both sides
> of prompt_log.md and renumber mine #21/#22; (2) ablation protocol OK as described; (3) cite
> Abhi's 0.282 only if the current table reproduces dev 0.395 at top-7; if not, score v0 on test
> once too, as a fixed baseline, in the same --test run.
>
> One addition: an oracle-task diagnostic. For each labeler, feed their own task labels (instead
> of llm_pick's tasks) into skill_predictions, and score against that same labeler's skills;
> average over labelers. Tune nothing on it; report it on dev in the main run and on test inside
> the single --test run, next to the pipeline-task scores. Also report the mean number of gold
> skills per initiative per labeler next to the chosen n.
> Go ahead.

> Update weights_version in docs/data_contract.md

> add the prompt log entry

**What was done:**
- **Merged** `origin/sprint5-initiatives-demo` into `sprint5-affinity` (`d911501`). This brings
  Abhi's per-labeler evaluation: `map_tasks.load_golds` / `mean_prf` and `evaluate_mapping`.
  The only conflict was `prompt_log.md`; both sides were kept and these entries renumbered
  #21 and #22.
- **New `src/mapping/tune.py`:**
  - Each setting's table is built in memory by `affinity.score_table`. Skills are predicted
    with Abhi's `skill_predictions` from the tasks of the matcher chosen on dev (`llm_pick`).
    Scoring uses `mean_prf`: micro F1 against each labeler, averaged.
  - **Dev grid:** semantic weight 0.0–1.0 (prior = 1 − semantic, cooc 0) × top-n 2–10. Ties
    go to the semantic weight closest to 0.5, then the smaller n.
  - **Ablations (dev):**
    - semantic only, prior only and the tuned combination;
    - normalize `per_leaf`, and semantic_center `none`, each re-tuned on its own grid, plus
      its F1 at the chosen cell.
  - **Oracle-task diagnostic:** each labeler's own task labels go into `skill_predictions`
    and are scored against the same labeler's skills. Nothing was tuned on it.
  - **Commands:**
    - `--apply` writes the weights and `weights_label: tuned-v1` to config, then regenerates
      `task_skill_map`.
    - `--test` scores the test set once and records `reports/sprint5_tuning_test.json`; a
      second run is refused.
- **v0 check:** the current table reproduces Abhi's dev 0.395 at top-7, so his test 0.282 is
  cited and v0 was not scored again.
- **Data contract:** `weights_version` is now `tuned-v1|…`.

**Results:**
- **Chosen: semantic 0.5 / prior 0.5, top-7, dev F1 0.396.** This is the same as untuned-v0.
  Semantic 0.6 tied it; the best region is a broad plateau (semantic 0.4–0.7, n 7–8).
- **Ablations (dev):**

  | variant | dev F1 |
  |---|---|
  | semantic only | 0.349 |
  | prior only | 0.359 |
  | combination | 0.396 |
  | normalize per_leaf (own best cell) | 0.399 |
  | semantic_center none (own best cell) | 0.390 |

  At the chosen cell, per_leaf scores 0.379 and semantic_center none scores 0.337.
- **Test, scored once:**
  - average **0.282** (P 0.232, R 0.364);
  - Labeler A 0.383, Labeler B 0.180;
  - strict 0.164, lenient 0.364.

  That is the same as v0 (0.282) and below human agreement (0.363).
- **Dev–test gap:** 0.396 → 0.282 (−0.114). Human agreement drops only 0.386 → 0.363 between
  the two sets.
- **Oracle tasks:** dev 0.404 (vs 0.396), test 0.314 (vs 0.282). The task step costs only
  about 0.01–0.03 F1.
- **Mean gold skills per initiative:** Labeler A 5.0, Labeler B 3.3–3.5, against n = 7.

**Lessons:**
- **Ten dev initiatives can't separate nearby settings.** The grid is a plateau, ties are
  common, and the per_leaf "win" (0.399 vs 0.396) is noise. A tie rule fixed in advance keeps
  the choice honest.
- **Combining the two signals helps (+0.04 over either alone); fine-tuning their ratio
  doesn't.**
- **The error lives in the task → skill table and in labeler disagreement, not in the task
  step.** The oracle tasks barely help. Lenient F1 (0.364) is about the same as human
  agreement.
- **A single n for both labelers favours the one who labels more skills.** n = 7 is above both
  labelers' means, which caps precision against Labeler B at about 0.5.

**Next:** none planned for Sprint 5. Options for later:
- an n per initiative (e.g. a score threshold instead of top-n);
- a calibrated per-task confidence;
- more dev initiatives before re-tuning.

## 2026-12-03 — #24 Sprint 6: read-only scoping report for skill quality (Vish)
**Tool:** Claude Code. **LLM:** none. No pipeline LLM calls. **Tokens:** none from the pipeline;
the work was done in a Claude Code session (usage not metered per prompt).

**Goal:** before any Sprint 6 code, find out:
- what the repo has from Section B;
- every place that sets how many skills an initiative gets;
- whether the parked repo cleanup still applies;
- which branches are open.

**Standing rules (set in this prompt):**
- Don't modify Abhi's modules or Sid's work without telling Vish first.
- Every DB-writing command keeps a `--dry-run`.
- New code goes in `src/mapping/`.

**Prompt (verbatim):**
> Sprint 6 context: I own skill quality (variable-n skill selection, Section B's 87 skill topics
> in the mapping, co-occurrence on Section B data if it arrives) and the parked repo cleanup.
> Standing rules: don't modify Abhi's modules (src/initiatives/*, demo/app.py, src/run* or
> anything he's adding) or Sid's work without telling me first; every DB-writing command keeps
> a --dry-run; new code goes in src/mapping/.
>
> Read-only, change nothing. Report:
> 1. Section B link (commit dbb21e7 and anything since): which files hold Section B's 87 skill
>    topics; what each topic has (name, description, statements, embeddings, ESCO/O*NET IDs,
>    posting IDs); how our 46 tasks were mapped to them (method, scores, where stored); whether
>    any Section B posting data or posting -> topic data exists in the repo.
> 2. Skill selection today: every place that picks a skill count (top 7 / top 8): demo/app.py,
>    evaluate_mapping, src.run if it exists, my tune.py. The function names and where n is set.
> 3. Repo cleanup: summarise docs/cleanup_plan_sprint4.md, check which steps still apply on
>    current master, list every file that reads data/onet, data/esco or data/raw/*, and the
>    size of those folders.
> 4. Current branches on origin and anything open that touches src/mapping/ or the reference data.

**What was done:** read-only inspection of master (`222795b`) and
`origin/sprint6-live-pipeline`, using `git grep`, `git diff`, `du` and the PR refs on origin
(`gh` isn't installed). No files changed.

**Results:**
- **Section B topics:** they exist only in `data/section_b/hierarchy_k100_reviewed.csv`
  (commit `dbb21e7`).
  - 98 topics: 87 skill, 8 requirement and 3 generic.
  - Skill topics by status: 58 keep, 22 low_specificity, 7 mixed_unresolved.
  - Each topic has a name, a description, a size and L2/L3 names. There are no statements,
    embeddings, ESCO/O\*NET IDs or posting IDs.
- **Section B mapping:** done by Abhi's `src/section_b/map_skills.py`.
  - Score: the MiniLM embedding of "name: description" · the task centroid, centred per topic.
  - It keeps the top 8 topics per task and writes `demo/data/task_sectionb_map.csv` (368 rows,
    83 of the 87 topics used). Nothing is stored in the DB.
- **No Section B posting data, or posting → topic data, exists.** Co-occurrence on Section B is
  blocked until they share it.
- **The skill count was set in four independent places:**
  - `demo/app.py`: top 8 on master, top 7 on the sprint6 branch;
  - `live.top_skills: 7` (sprint6 branch);
  - `evaluate_mapping`, which picks its own `best_n` over 2–10 on dev;
  - `tune.py`, whose n = 7 is written only to a report JSON.

  Section B uses a separate `TOP = 8` per task, and the demo's task card shows 5.
- **Repo cleanup** (`docs/cleanup_plan_sprint4.md`): all four parts still apply, and none has
  been started.
  - Reference data: `data/onet` (54 MB, 46 tracked files) and `data/esco` (50 MB, 19 tracked).
  - `data/raw` is git-ignored: usajobs 157 MB, kaggle_armenia 93 MB, onet.rar 42 MB,
    esco.rar 5.1 MB.
- **Readers of `data/onet`:**
  - `src/topics/onet_eval.py` and `src/section_b/map_skills.py` hard-code the path;
  - `src/mapping/signals.py` and `posting_skills_judge.py` read it through config.
  - `load_reference.py` still expects `data/raw/{onet,esco}`, which doesn't exist.
- **Branches:** the only unmerged branch was `origin/sprint6-live-pipeline`, with no PR open
  yet.
  - It didn't touch `src/mapping/` or the reference data.
  - It added a `live:` block (`top_skills: 7`) and edited `README.md` and `.gitignore`, which
    the cleanup also touches.

**Lessons:**
- **The skill count was duplicated** across code and config owned by two people. One shared
  function and one config key fixes that (#25).
- **Section B gave us topic names, not data.** Anything beyond meaning similarity needs their
  posting → topic assignments.
- **Re-check a parked plan against new readers before running it.** Moving `data/onet` now
  touches two of our modules and Abhi's `map_skills.py`.

**Next:** step 2, shared skill selection (#25). Ask Section B for posting → topic assignments.
The cleanup stays parked.

## 2026-12-03 — #25 Sprint 6 step 2: shared skill selection and threshold tuning (Vish)
**Tool:** Claude Code. **LLM:** none. No pipeline LLM calls, and no LLM end-to-end run.
**Tokens:** none from the pipeline; the work was done in a Claude Code session (usage not
metered per prompt).

**Goal:**
- One shared function decides how many skills an initiative gets: a fixed top n, or a
  threshold.
- `live.py` and the demo both use it.
- The threshold is tuned on dev against top-7.

**Standing rules:** the same as #24. Plan first. Change only the call sites in Abhi's files and
list every line changed.

**Prompt (verbatim):**
> Step 2: one shared skill-selection function plus threshold tuning. We're on branch
> sprint6-skill-quality, created from origin/sprint6-live-pipeline. Plan first, wait for my OK.
>
> 1. src/mapping/selection.py, pure functions (no DB, no I/O):
>    - rank_skills(task_ids, table, skill_col="skill", score_col="score"): sum score per skill
>      over the given tasks; return skill, total, mean (total / number of tasks), and the
>      contributing tasks with their scores, sorted by total.
>    - select_skills(task_ids, table, cfg, ...): applies cfg["mapping"]["selection"]:
>        mode: top_n (n) | relative (keep skills with total >= alpha * best total)
>            | absolute (keep skills with mean >= tau)
>        min_k / max_k bounds for relative and absolute.
>    It must work for both task_skill_map.csv and a Section B table (column names as params).
> 2. config.yaml: add a mapping.selection block. Default: mode top_n, n 7, so behaviour is
>    unchanged until I choose. Remove live.top_skills only if live.py reads selection instead;
>    otherwise leave it.
> 3. Wire it in with minimal edits to Abhi's files: Pipeline.rank_skills in
>    src/initiatives/live.py and skills_view in demo/app.py should call select_skills instead of
>    taking a fixed top n. Change only those call sites and nothing else in his files. List
>    every line changed in those files in the report, so I can explain it to him.
> 4. Tuning, in src/mapping/tune.py as a new --selection command, dev only, same scoring as
>    before (Abhi's llm_pick tasks, mean_prf per labeler then averaged):
>    - relative: alpha 0.50-0.95 in steps of 0.05, with min_k 3 and max_k 8 fixed (labelers chose
>      3-5), so only alpha is tuned
>    - absolute as an ablation: tau over a grid of mean-score percentiles, same bounds
>    - report per setting: P/R/F1 (per labeler, average, strict, lenient) and the distribution of
>      predicted skill counts against each labeler's counts; compare with top-7 (dev 0.396)
> 5. A separate test-once command for the chosen selection, with its own guard file
>    (reports/sprint6_selection_test.json). The report must state that the 20 test initiatives
>    were already used once for tuned-v1, so this is a second use.
> 6. Check that src.run and the app still run end to end with the default (top_n 7) and give
>    the same skills as before for one gold initiative.

**Follow-ups (verbatim):**
> OK with the plan. Decisions:
> 1. Remove live.top_skills. Also update tests/test_live_pipeline.py:31 to assert against
>    mapping.selection (max_k in relative/absolute, n in top_n) and update
>    docs/sprint6_live_pipeline.md:42,53 to point to mapping.selection. List all three edits in
>    the report with the call-site diffs.
> 2. Yes, install streamlit, plotly and pytest from requirements.txt into .venv.
> 3. Skip the full LLM end-to-end run for now; do the tasks-onward verification you described.
>    Note in the report that a full src.run check needs Abhi's cache or an API key.
> Also: in the dev report, show the F1 of the neighbouring alphas next to the chosen one, so I can
> see whether it sits on a plateau. Run pytest (his tests plus tests/test_selection.py) at the end.
> Go ahead.

> Update docs/prompt_log.md for my work. Read the file first and follow its existing format.
> Don't edit anyone else's entries.
>
> 1. Add new entries, numbered after the highest existing entry number, covering every request I
>    made in this session and the previous one that's still in your window history. Group them by
>    step: the Sprint 6 read-only report; step 2 (shared skill selection + threshold tuning,
>    including the decisions on live.top_skills, packages and the LLM cache); and anything else I
>    asked that changed files or produced reports.
> 2. For each entry: the goal; my prompt(s) VERBATIM, copied from your history; my follow-up
>    decisions verbatim; what was done; results (key numbers, e.g. dev 0.394 for alpha 0.75 vs
>    0.396 top-7; absolute 0.404 within noise; decision: keep top_n 7, selection test not run);
>    the files changed, including the call-site edits to Abhi's live.py, app.py, test and doc;
>    lessons; next.
> 3. Tokens: no LLM calls in the pipeline for these steps. Note that the work was done in a
>    Claude Code session (usage not metered per prompt).
> 4. Fill any existing _[paste ...]_ placeholders in my earlier entries (#21-#23 and any others
>    marked as mine) ONLY where the exact prompt text is in your history. Never reconstruct or
>    paraphrase a prompt; if you can't find it verbatim, leave the placeholder.
> 5. At the end, list: the entries you added, the placeholders you filled, and the placeholders
>    still open (with the prompt each one needs), so I can fill those by hand.
> Don't commit.

**What was done:**
- **New `src/mapping/selection.py`** (pure functions):
  - `rank_skills`: per skill, the total over the given tasks, the mean (total ÷ distinct given
    tasks, so missing rows count as 0) and the contributing tasks. Ties are broken by skill
    name.
  - `select_skills` applies `mapping.selection`:
    - `top_n`;
    - `relative`: total ≥ alpha × best;
    - `absolute`: mean ≥ tau.
  - For `relative` and `absolute`, the count is then held within `min_k`/`max_k`. If the best
    total is ≤ 0, `relative` keeps `min_k`.
  - Column names are parameters, so it also works on Section B's table.
- **`config.yaml`:**
  - added `mapping.selection` (default `top_n`, n 7, min_k 3, max_k 8) and
    `mapping.selection_tune`;
  - removed `live.top_skills` (Abhi's block, removed with Vish's OK).
- **Edits to Abhi's files** (call sites only):
  - `src/initiatives/live.py`:
    - added `from src.mapping.selection import select_skills`;
    - the `Pipeline.rank_skills` docstring now says "chosen by mapping.selection";
    - its groupby / `.head(self.live.get("top_skills", 7))` body is replaced by
      `select_skills(task_ids, self.skill_map, self.cfg)`, renamed to the same
      `skill, score, tasks` output.
  - `demo/app.py`:
    - added two imports (`load_config`, `select_skills`);
    - `def skills_view(task_ids, top=7)` becomes `def skills_view(task_ids)`;
    - added `sel = select_skills(task_ids, hit, load_config())`;
    - `.sort_values("score", ascending=False).head(top))` becomes `.loc[sel.skill])`.
  - `tests/test_live_pipeline.py:31` now asserts against `mapping.selection` (n for `top_n`,
    max_k otherwise) instead of `live.top_skills`.
  - `docs/sprint6_live_pipeline.md:42,53` now point to `mapping.selection` instead of
    `live.top_skills`.
- **`src/mapping/tune.py`:**
  - **`--selection` (dev):** a relative grid (alpha 0.50–0.95 in steps of 0.05, min_k 3,
    max_k 8 fixed) and an absolute ablation (tau at the 50th–95th percentiles of the 350 dev
    (initiative, skill) means).
    - Reported per setting: P/R/F1 per labeler, the average, strict and lenient; the predicted
      counts against each labeler's; how often min_k or max_k changed the count; and the
      neighbouring alphas next to the chosen one.
  - **Gates before tuning:**
    - `select_skills` at top_n 7 equals `evaluate_mapping.skill_predictions(n=7)` on all 30
      initiatives (sets only).
    - Its dev F1 reproduces tuned-v1 (0.3956).
    - The table's sha256 is the one scored on test in Sprint 5 (`0281f083d19e96e9`).
  - **`--selection-test`:** scores `mapping.selection` on test once.
    - It refuses if `reports/sprint6_selection_test.json` exists, and it refuses `top_n 7`
      (already tested as tuned-v1).
    - Its report states that the 20 test initiatives are being used a second time.
- **New `tests/test_selection.py`:** 9 tests covering the modes, bounds, ties, a sparse
  Section B-style table with negative scores, and equality with the old top-7 on the real
  table.
- **Packages:** streamlit 1.68.0, plotly 7.2.0 and pytest 9.2.0 installed into `.venv`, from
  `requirements.txt`.
- **Verification** (from tasks onward; no LLM step):
  - Outputs were captured before and after the edits:
    - `Pipeline.rank_skills` for 31 initiatives (30 gold + X01): identical frames, in the same
      order.
    - The app's skills table for gold initiative T17 and for a typed-text baseline, rendered
      headless with streamlit `AppTest`: identical.
  - `python -m src.run --cache-only` starts and fails cleanly ("not in the cache").
  - A full `src.run` check needs Abhi's LLM cache or an API key; neither was on this machine.
  - pytest: 29 passed, 3 skipped (the three tests that need the LLM cache).
- **Reports:** `reports/sprint6_selection.md` and `reports/sprint6_selection_dev.json`.

**Results (dev, 10 initiatives):**
- Relative alphas near the chosen one:

  | alpha | dev F1 | change from chosen | mean skills |
  |---|---|---|---|
  | 0.65 | 0.388 | −0.006 | 8.0 |
  | 0.70 | 0.388 | −0.006 | 8.0 |
  | **0.75 (chosen)** | **0.394** | — | 7.8 |
  | 0.80 | 0.381 | −0.013 | 6.9 |
  | 0.85 | 0.354 | −0.040 | 4.9 |

- **Relative doesn't beat top-7:** 0.394 vs **0.396**.
  - With alpha 0.50–0.65, max_k cuts all 10 initiatives to 8 skills. At alpha 0.75 it still
    cuts 8 of them.
- **Absolute (ablation):** best at the 75th percentile, **0.404** (+0.008 vs top-7, 6.8 skills
  on average). Its neighbours score 0.401 (70th) and 0.387 (80th). That's within the noise of
  10 initiatives.
- **Labelers:** Labeler A chose 5 skills on every dev initiative, and Labeler B chose 3–4
  (mean 3.3).
  - Fewer skills raise strict F1 (alpha 0.90: 0.302 vs 0.233 for top-7) but lower the average.
- **Decision: keep `top_n 7`.** `--selection-test` was not run, so the test set has still been
  scored only once (tuned-v1).

**Files changed:**
- **New:** `src/mapping/selection.py`, `tests/test_selection.py`,
  `reports/sprint6_selection.md`, `reports/sprint6_selection_dev.json`.
- **Modified:**
  - `config.yaml`;
  - `src/mapping/tune.py`;
  - Abhi's `src/initiatives/live.py`, `demo/app.py`, `tests/test_live_pipeline.py` and
    `docs/sprint6_live_pipeline.md` (call sites only, as listed above).

**Lessons:**
- **The summed affinities are flat near the top.** In 8 of 10 dev initiatives, 9 or more skills
  are within 25% of the best (alpha 0.75 had to trim them to 8), so a cut relative to the best can't separate them, and max_k decides.
- **One count can't fit two labelers who choose 5 and 3.3 skills.** Fewer skills help
  Labeler B and strict F1, but hurt Labeler A and the average.
- **Capture outputs before refactoring.** Comparing whole frames for 31 initiatives and the app
  made "behaviour unchanged" a checked fact, not an assumption.
- **With 10 dev initiatives, ±0.01 is noise.** Absolute's +0.008 isn't a reason to switch.

**Next:**
- **Status (2026-12-03): step 2 now sits on top of Abhi's PR #17** (supporting postings and
  the committed gold-set LLM cache).
  - `sprint6-skill-quality` was fast-forwarded to master (`514d646`) and the step 2 changes
    re-applied.
  - Three conflicts were resolved by keeping all of PR #17 and re-applying only the call-site
    edits: in `config.yaml`, `demo/app.py` and `docs/sprint6_live_pipeline.md`.
- **Full check, re-run on top of PR #17:**
  - Both gates pass (dev F1 0.3956), and the selection reports regenerate byte-identical.
  - `rank_skills` output is identical for all 31 initiatives, and so is the app's T17 skills
    table.
  - **`src.run --csv data/initiatives/initiatives.csv --cache-only` passed only in Python's
    UTF-8 mode** (`PYTHONUTF8=1`): 30/30 mapped, 0 API calls, the committed Sprint 5 tasks
    reproduced exactly, and skills identical to before step 2. The TA example also mapped
    (7 skills).
  - **In the default Windows mode only 4/30 map.** `map_tasks.load_taxonomy` reads
    `taxonomy.json` with `read_text()` and no encoding, so it decodes as cp1252. Six leaves
    with non-ASCII text (e.g. U+2011) then build a different pick prompt, which misses the
    cache. This is in Abhi's code and is unrelated to step 2.
  - **pytest:** 31 passed and 4 skipped in default mode. In UTF-8 mode, 34 passed and 1
    failed: `test_csv_upload_runs_the_pipeline` finds no "Map all" button. It fails the same
    way on untouched master.
- **Encoding fix (2026-12-03, before commit; prompt verbatim):**
  > Two small additions before I commit:
  > 1. Encoding fix: in src/initiatives/map_tasks.py, make load_taxonomy open taxonomy.json with
  >    encoding="utf-8". Then search the repo for other open(), read_text() or pd.read_csv() calls
  >    that read our JSON, CSV or text files without an explicit encoding, and list them (path:line);
  >    fix only the ones on the live pipeline / app path, and list the rest for later. Verify
  >    WITHOUT PYTHONUTF8: src.run --cache-only maps 30/30 with 0 API calls, the TA example maps,
  >    and pytest gives the same results as UTF-8 mode (34 passed, 1 failed:
  >    test_csv_upload_runs_the_pipeline, pre-existing on master).
  > 2. Add a retrospective prompt-log entry for the seed-stability refit (11-06), in the same style
  >    as #26-#30, verbatim prompts only, and note the encoding fix in #25.
  > Then stage everything and show me git status. Don't commit.

  - **Fixed** the reads on the live pipeline and app path with `encoding="utf-8"`:
    - `src/initiatives/map_tasks.py` (`load_taxonomy`, `taxonomy.json`);
    - `demo/app.py` (`taxonomy.json`; the app had been showing misread leaf names on
      Windows);
    - `src/initiatives/live.py` (the params JSON, which is ASCII today).
  - **Verified without UTF-8 mode:**
    - `src.run --cache-only` maps 30/30 with 0 API calls, reproduces the committed tasks and
      leaves the skills unchanged;
    - the TA example maps (7 skills);
    - pytest: 34 passed, 1 failed (`test_csv_upload_runs_the_pipeline`, which also fails on
      master). That's the same result as UTF-8 mode.
  - **Listed for later** (not on the live or app path):
    - reads without an encoding (all of the params JSON, ASCII today):
      - `src/demo/precompute_examples.py:32`;
      - `src/initiatives/evaluate_mapping.py:146`;
      - `src/initiatives/map_tasks.py:324`;
      - `src/mapping/tune.py:65`;
    - `src/section_b/export_for_section_b.py:58`, which reads `taxonomy.json` (that file
      contains non-ASCII).
    - Writes without an encoding:
      - `src/section_b/map_skills.py:111`;
      - `src/section_b/export_for_section_b.py:93`;
      - ASCII-only JSON in `llm_client.py:75`, `map_tasks.py:316`, `onet_match.py:84`,
        `seed_stability.py:294` and `tests/test_llm_client.py:34`.
    - `pd.read_csv` and `to_csv` default to UTF-8, so they are not affected.
- **Taxonomy export write (follow-up, verbatim):**
  > One more before I commit: add encoding="utf-8" to the write in src/demo/export_taxonomy.py:97,
  > then regenerate taxonomy.json in a temp location and confirm it's byte-identical to the
  > committed demo/data/taxonomy.json (cp1252 mode, no PYTHONUTF8). Add it to #25's encoding item
  > and stage it. Leave the other writers and the five "later" reads for the cleanup step.

  - **Fixed:** `src/demo/export_taxonomy.py:97` now writes `taxonomy.json` with
    `encoding="utf-8"`. It writes with `ensure_ascii=False`, so under cp1252 the 9 U+2011
    characters in the committed file would have crashed the write.
  - **Regenerated to a temp folder** (cp1252 mode, no `PYTHONUTF8`), with all three outputs
    redirected. The committed `taxonomy.json`, `statements.csv.gz` and `statement_emb.npy`
    were untouched (md5 checked).
  - **Not byte-identical, for two reasons, neither of them encoding:**
    - The committed file was exported on 2026-11-18 at 03:42, **before the hyphen fix (#30)**
      normalised the DB text at 21:43. So it still has 9 U+2011 characters in 7 name and
      description fields (leaves 002, 003, 008, 020, 052, 053); the fresh export has plain
      hyphens.
    - In leaf 049, two job families tie at 6 statements and come out in the opposite order.
      pandas `value_counts` doesn't guarantee an order for ties.
    - With both normalised, the files are **byte-identical**, and as data they are equal.
    - The fresh export has no non-ASCII characters, so for today's DB the fix doesn't change
      the bytes.
  - **Don't re-export without refreshing the LLM cache.** The leaf names and descriptions go
    into the pick prompt, so a new `taxonomy.json` would change the cache keys for every
    initiative whose candidates include those 6 leaves.
- **Tell Abhi:**
  - the edits to his files: the four call-site edits and the four encoding fixes;
  - the failing CSV-upload test (it probably needs `?view=Initiatives`, like his T17 test).
- **If a variable n is revisited:** a per-task confidence, or more dev initiatives, rather than
  a ratio to the best skill.
- **Section B:** the same function, with `skill_col="sb_topic"` and
  `score_col="semantic_centred"`.

## 2026-11-06 — #26 Sprint 4 task 2: noise fallback for the seeds10 run (Vish)
_Written retrospectively on 2026-12-03 from the Claude Code transcript. The prompts are verbatim._

**Tool:** Claude Code. **LLM:** none. No pipeline LLM calls, so no tokens; the work was done in
a Claude Code session (usage not metered per prompt).

**Goal:** give the 1,422 statements without a stable leaf a persistent topic when they are
clearly close to one, and leave the rest unassigned. It builds on the seed-stability refit
(`rules-v2_hdbscan_u10n30_mcs10_ms1_seeds10`, reference seed 4).

**Prompt (verbatim):**
> Sprint 4 task 2: noise fallback for rules-v2_hdbscan_u10n30_mcs10_ms1_seeds10.
> Plan first, no code until I approve.
>
> Pool: the 1,422 statements that are HDBSCAN noise in the reference seed or belong
> to non-persistent topics.
> Targets: the 43 topics in persistent_topics only.
>
> Method:
> - Primary: cosine similarity (stored MiniLM embeddings) to each persistent topic's
>   centroid, computed from core members only. Do not recompute topic centroids with
>   fallback members.
> - Threshold: calibrated from the distribution of core members' cosine to their own
>   centroid (config: fallback.core_percentile, default 10; report results at 5/10/25).
> - Margin: also require top1 - top2 >= fallback.min_margin (default 0.02, report a
>   couple of values). Below threshold or margin → stays unassigned.
> - Comparison: for the same pool, the argmax over persistent topics of seed 4's
>   cached HDBSCAN soft membership. Report the agreement rate with the primary method.
>
> Write: membership rows for assigned statements must be distinguishable from core
> rows (core vs fallback) and carry the cosine as strength. Check the topic_membership
> schema and finalize.py first; if adding a column would break the positional INSERT
> again, propose an alternative (e.g. a separate table or a view).
>
> Outputs: assigned / unassigned counts and % (overall and for noise vs non-persistent
> sources), per-topic size before and after, the threshold sensitivity table, and 3
> example statements per outcome (assigned confidently, assigned near threshold,
> left unassigned) so I can check them by eye.
>
> Dry run first, as before.

The plan was approved in plan mode, with a new table and view instead of a new column.

**Follow-ups (verbatim):**
> Change topics.fallback.min_margin to 0.05 (keep global p10). Record in config and
> topic params: chosen over 0.02 because soft-argmax agreement rises (48.4 → 57.5%)
> and low-margin absorption by catch-all topics (043, 034) drops; topic_fallback keeps
> cosines/margins so other settings can be derived later.
>
> Then write topic_fallback and the persistent_membership view, run the checksum
> comparison, the view checks, and finalize --scores. After the write, print counts,
> the top-10 per-topic growth table, and 043/034/044 sizes at the new setting.
>
> Don't add provisional leaves yet; I'll handle 032 and 031 in the hierarchy step.

> No, leave topics.params as is. Config and topic_fallback params are enough.

**What was done:**
- **New `src/topics/fallback.py`** (`python -m src.topics.fallback [--dry-run]`).
  - It compares the cosine of each pool statement to the 43 stored core-only centroids.
  - The global threshold is the 10th percentile of core members' cosine to their own centroid
    (0.545).
  - A statement is assigned only if its top-1 cosine clears the threshold and its margin over
    top-2 clears `min_margin`.
- **Cross-check:** the argmax of seed 4's HDBSCAN soft membership over the persistent topics.
  - It is treated as **undefined** (NULL) where all soft memberships are 0. That's 28% of the
    pool texts, all from non-persistent topics.
  - Without that, `argmax` silently returned topic 000 for them.
- **Storage:** a new table `topic_fallback` (one row per pool statement, assigned or not, with
  the cosines and the margin) and a new view `persistent_membership` (core + fallback).
  - `topic_membership` is unchanged, so the positional `INSERT … SELECT *` is safe.
  - Both are documented in `docs/data_contract.md`.
- **`min_margin` changed from 0.02 to 0.05** (global p10 kept). The rationale is recorded in
  `topics.fallback.min_margin_rationale` and in each `topic_fallback` row's params, not in
  `topics.params`.
- **Checks:**
  - checksums of `topics`, `topic_membership` and `topic_persistence` unchanged for all runs;
  - the view checks pass;
  - `finalize --scores` exits 0.

**Results:**
- **At margin 0.02** (dry run): 630 of 1,422 assigned (44.3%), with soft-argmax agreement of
  48.4%.
  - 043 oversight grew +148%, and 043 appeared in 4 of the top 15 low-margin pairs.
- **At margin 0.05** (written): **371 assigned (26.1%)**, 1,051 unassigned, agreement
  **57.5%**.
  - Leaf coverage is 1,932 of 2,983 statements (64.8%).
  - Median topic growth is +16.7%.
- **The three flagged topics, after:**
  - 043: 23 → 39;
  - 034: 49 → 83;
  - 044: 41 → 58.
- **Dropped topics without a good home:** 032 criminal investigations (13% assigned) and
  031 legal/litigation (16%). They were left for the hierarchy step.

**Files changed** (commit `42c800d`, PR #8):
- new `src/topics/fallback.py`;
- `src/db.py` (`ensure_topic_fallback_table`);
- `config.yaml` (`topics.fallback`);
- `docs/data_contract.md`;
- `reports/sprint4_fallback_topics.csv`, `_sensitivity.csv`, `_pool.csv` and
  `_lowmargin_pairs.csv`.

**Lessons:**
- **Check what an argmax returns when every value is 0.** It picked topic 000 silently and made
  the cross-check look worse than it was.
- **A wider margin trades coverage for trust.** Agreement rose 48 → 58% and the catch-all
  topics (043, 034) absorbed less.
- **Store the raw cosines and margins,** so other settings can be derived later without a
  re-run.

**Next:** provisional leaves for 032 and 031 in the hierarchy step (#28).

## 2026-11-06 — #27 Sprint 4 task 4: cluster review pack and topic diversity (Vish)
_Written retrospectively on 2026-12-03 from the Claude Code transcript. The prompts are verbatim._

**Tool:** Claude Code. **LLM:** none, read-only (no DB writes). **Tokens:** none; the work was
done in a Claude Code session (usage not metered per prompt).

**Goal:** a pack for reviewing the topics flagged by the fallback (043, 034, 044) by eye,
against contrast topics chosen by a fixed rule.

**Prompt (verbatim):**
> Sprint 4 task 4: build a cluster review pack. Read-only, no DB writes.
>
> Topics: 043, 034, 044 (flagged by the fallback step), plus 2 contrast topics chosen
> by rule: the two persistent topics with the highest persistence score, breaking ties
> by highest own-centroid p10, excluding any topic with fallback growth > 50%.
> Print the rule and the two picks.
>
> For each topic, write a section to reports/sprint4_cluster_review_pack.md with:
> - topic_id, c-TF-IDF top 10 keywords, core size, fallback size, persistence,
>   own-centroid p10
> - 10 core statements sampled at random (seed 42), not nearest-to-centroid
> - up to 5 fallback statements sampled at random (seed 42), with their cosine
> - the 3 most frequent low-margin partner topics from
>   reports/sprint4_fallback_lowmargin_pairs.csv
> - the 5 most common posting titles among its statements

**Follow-ups (verbatim):**

_(Sent with lines 1–234 of `reports/sprint4_cluster_review_pack.md` selected in the IDE.)_
> Thanks, good catch on the contrasts. Changes:
>
> 1. Add a source-diversity table for all 43 persistent topics to
>    reports/sprint4_topic_diversity.csv: n_postings, n_agencies, share of statements
>    from the single most frequent posting, share from the most repeated text.
>    Print the topics with n_postings <= 3 or top-text share >= 0.3.
> 2. Contrast rule v2: same as before plus n_postings >= 5 and n_agencies >= 3.
>    Add the two new picks to the pack as contrast topics.
> 3. Keep 000 and 004 in the pack under a new heading "Persistent, low source
>    diversity" with their diversity numbers.
> 4. Compute low-margin partners from topic_fallback (margin < 0.05) instead of the
>    top-15 CSV, so every topic gets up to 3.
> 5. Encoding: leave the data as is. Add a short "Known issues" note to
>    docs/handoff or the README: mojibake in 87 postings / 12 statements, caused at
>    USAJobs ingest, fix requires re-extract, deferred.
>
> Read-only as before.

> Remove the known issue from the sprint 3 handoff and make a sprint 4 summary document. Put the known issue in there for now. At the end of my tasks I will give you the contents to fill the rest of the sprint 4 summary document with

> Can you print out 10 random core statements in the same format as the sprint4_cluster_review_pack but just for topic 045?

> In the same way print for topics 018, 069 and 066

**What was done:**
- **New `src/topics/review_pack.py`** (`python -m src.topics.review_pack`). It is read-only and
  writes `reports/sprint4_cluster_review_pack.md`.
  - Each topic gets: keywords, core and fallback size, persistence, own-centroid p10, 10
    random core statements and up to 5 random fallback statements (seed 42), its low-margin
    partners, and its top posting titles.
- **Contrast rule v1** picked 000 (polygraph) and 004 (veterans care). Both are persistent
  because of where their statements come from:
  - 000 comes from one posting;
  - 004 comes from one agency, and 41% of it is one template.
- **Contrast rule v2** (also requiring ≥ 5 postings and ≥ 3 agencies) picked **060** program
  operations and **068** HR. 000 and 004 moved to a section "Persistent, low source diversity".
- **`reports/sprint4_topic_diversity.csv`:** covers all 43 persistent topics. Six have low
  diversity (000, 002, 004, 011, 037, 049); 049 is "perform duties as assigned" boilerplate.
- **Low-margin partners** are now computed from `topic_fallback` (margin < 0.05), so every
  topic gets 3.
- **Known issue:** mojibake in 87 postings and 12 statements, from the USAJobs ingest.
  - The note was first added to `docs/handoff_sprint3.md`.
  - It then moved to a new `reports/sprint4_summary.md`.
- **Printed samples** (no writes): 10 core statements each for 045, then 018, 069 and 066.

**Results:**
- **044 behaves like an agency magnet:** military vocabulary pulls in Army safety and Air Force
  contracting statements.
- **One procurement (069) core statement is about trade instruction.**

**Files changed** (commit `fc26d7c`, PR #9):
- new `src/topics/review_pack.py`;
- `reports/sprint4_cluster_review_pack.md`, `reports/sprint4_topic_diversity.csv` and
  `reports/sprint4_summary.md`.
- The same commit also has `reports/sprint4_cluster_review.md`, the 7-topic review, which these
  prompts didn't produce.

**Lessons:**
- **Persistence measures stable sources, not stable work.** A topic built from one posting or
  one agency template persists perfectly. Check source diversity before using a topic as a
  contrast.
- **Sample at random, not nearest-to-centroid.** Nearest-to-centroid hides the mixed members.

**Next:** use the diversity flags and review verdicts in the hierarchy step (#28) and the topic
labels.

## 2026-11-06 — #28 Sprint 4 task 3: topic hierarchy, Ward L2 = 12 / L3 = 5 (Vish)
_Written retrospectively on 2026-12-03 from the Claude Code transcript. The prompts are verbatim._

**Tool:** Claude Code. **LLM:** none. No pipeline LLM calls, so no tokens; the work was done in
a Claude Code session (usage not metered per prompt).

**Goal:** a two-level hierarchy over the persistent leaves (plus provisional leaves by rule),
stored without touching the existing topic tables.

**Prompt (verbatim):**
> Sprint 4 task 3: build the topic hierarchy for
> rules-v2_hdbscan_u10n30_mcs10_ms1_seeds10. Plan first, no code until I approve.
>
> Leaves:
> - The 43 topics in persistent_topics.
> - Plus provisional leaves by rule: non-persistent topics with >= 25 statements and
>   <= 20% of their statements assigned by the fallback. Print which topics qualify
>   (expected: 032, 031). Their members are their primary rows in topic_membership.
>   Mark them provisional wherever leaves are stored.
>
> Method:
> - Agglomerative clustering on leaf centroids (stored, unit-normalized).
> - Primary: average linkage, cosine distance. Comparison: Ward on the normalized
>   centroids. Report cophenetic correlation for both.
> - Cut levels: L2 sweep over {10, 12, 15} parents, L3 over {4, 5, 6}. L3 must nest
>   inside L2 (cut the same tree).
> - Parent centroid = size-weighted mean of child centroids, re-normalized. Parent
>   size = statements in persistent_membership (plus provisional members) under it.
> - Parent placeholder names: c-TF-IDF top keywords over the parent's statements,
>   with the agency stoplist applied.
>
> Storage:
> - Check the existing schema and data_contract.md for the hierarchy table and
>   decide where parent nodes live (topics table vs a separate table). Watch for the
>   positional INSERT problem in finalize.py and seed_stability.py again.
> - hierarchy rows: parent_id, child_id, level, method, merge distance, run_id.
>
> Evidence checks (stdout and reports/sprint4_hierarchy_eval.md):
> 1. Low-margin pairs: share of the top 30 pairs from topic_fallback (margin < 0.05)
>    whose two topics share an L2 parent, and an L3 parent. Compare across methods
>    and cut sizes.
> 2. Review constraints: for each pair 043–045, 044–068, 004–008, 004–010, 000–032,
>    report the lowest level at which they share a parent.
> 3. Parent balance: children per parent and statements per parent; flag any L2
>    parent holding > 25% of all statements.
>
> Outputs:
> - reports/sprint4_hierarchy_tree.txt: indented tree, each node with id, size and
>   placeholder name, leaves marked provisional where applicable. This is for Abhi's
>   review.
> - reports/figures/hierarchy_dendrogram.png
> - A summary table across methods × cut sizes with the evidence metrics.
>
> Dry run first, no DB writes.

**Follow-ups (verbatim):**
> Decisions:
> 1. Include 056 as a provisional leaf; keep the rule as stated. Total leaves should
>    be 46 (43 persistent + 3 provisional) — please confirm, the plan says "45 + 3".
> 2. Use your recommended option: provisional topics keep all their members, the 15
>    fallback rows are excluded from hierarchy_leaf_membership, topic_fallback
>    unchanged. Document in data_contract.md that hierarchy_leaf_membership is the
>    final leaf membership for Sprint 4.
>
> Additions:
> - Review pairs: add 053–056, 068–072 and 034–060.
> - Summary table: add the number of L2 parents with only one child, per configuration.
> - Eval report header: state leaf count (persistent + provisional).
>
> Otherwise the plan is approved. Run the dry run and show me the summary table,
> the review-pair levels, and the tree for the configured choice.

> Use ward, L2 = 12, L3 = 5. Set topics.hierarchy.chosen accordingly and regenerate
> reports/sprint4_hierarchy_tree.txt and the dendrogram for Ward (keep the
> average-linkage dendrogram as hierarchy_dendrogram_average.png for the report).
> Show me the Ward tree. Don't write to the DB yet.

> Approved: write topic_nodes, topic_hierarchy and the hierarchy_leaf_membership view
> for ward L2=12 L3=5, update data_contract.md, and run the verification checks.
>
> Then add a "Manual review" section to reports/sprint4_hierarchy_eval.md with:
> - Method choice: Ward over average linkage for balance and lift over chance
>   (~7x vs ~4.5x), despite lower cophenetic correlation (0.655 vs 0.753). Average
>   linkage over-merged into one 14-child parent (26.2%) and left 5 one-child parents.
> - Over-merges: L2-02 (food/nutrition + detainee medical + anesthesia, late merge at
>   1.07); L2-10 (safety/compliance + construction 058; puts safety under the
>   financial L3).
> - Under-merges: 043–045 and 068–072 split across L2-03/L2-04, meeting only at L3;
>   058 construction separated from L2-06 equipment/maintenance; 003 and 002
>   separated from L2-01 clinical care; 034–060 meet only at L3.
> - Placements to confirm: 044 army/military under L2-03 with HR (agency-vocabulary
>   leaf); 000 polygraph with provisional 031/032 in L2-08.
> - Observation: upper levels group by field (healthcare, IT, finance,
>   investigations) rather than by activity type as in O*NET GWAs, likely because
>   embeddings weight field vocabulary.
> Leave parent names as placeholders; Abhi names them.

**What was done:**
- **Leaves:** 46, which is 43 persistent plus 3 provisional (032, 031, 056).
  - The rule (≥ 25 statements, ≤ 20% fallback-assigned) also selected 056.
  - Provisional topics keep all their members, so 15 fallback rows are excluded from the
    hierarchy.
- **Clustering:** agglomerative on the stored leaf centroids, average linkage vs Ward, swept
  over L2 ∈ {10, 12, 15} and L3 ∈ {4, 5, 6} (cuts of the same tree).
- **Evidence checks:** share of low-margin pairs under one parent, with a chance baseline;
  review pairs; balance; one-child parents.
- **Storage:** new `topic_nodes` and `topic_hierarchy` tables and a `hierarchy_leaf_membership`
  view, documented as the final leaf membership for Sprint 4. No change to `topics` or
  `topic_membership`.
- **Report:** a "Manual review" section in `reports/sprint4_hierarchy_eval.md`, kept when the
  report is regenerated. Parent names were left as placeholders for Abhi.

**Results:**
- **Average linkage at 12/5:**
  - cophenetic correlation 0.753;
  - low-margin pairs under one L2 parent: 63% (about 4.5× chance);
  - one catch-all parent with 14 children (26.2%) and 5 one-child parents.
- **Ward at 12/5 (chosen):**
  - cophenetic 0.655;
  - low-margin L2 share 50% (about 7× chance);
  - no one-child parents; the largest L2 is 14.0% and the largest L3 28.4%.
- **Written:**
  - `topic_nodes`: 63 nodes (46 leaves, 12 L2, 5 L3);
  - `topic_hierarchy`: 58 edges;
  - the view: 1,561 core + 356 fallback + 117 provisional = 2,034 statements.
- **Checks:**
  - existing tables' checksums unchanged;
  - every leaf has one L2 parent and every L2 one L3 parent;
  - sizes add up and no statement appears twice;
  - `finalize --scores` and `review_pack` still run.

**Files changed** (commit `1961212`, PR #10):
- new `src/topics/hierarchy.py`;
- `src/db.py` (`ensure_hierarchy_tables`);
- `config.yaml` (`topics.hierarchy`);
- `docs/data_contract.md`;
- `reports/sprint4_hierarchy_eval.md`, `_sweep.csv` and `_tree.txt`;
- `reports/figures/hierarchy_dendrogram.png` and `hierarchy_dendrogram_average.png`.

**Lessons:**
- **A high cophenetic correlation can come from chaining.** Judge cuts by their lift over a
  chance baseline and by balance, not by raw shares.
- **Upper levels group by field** (healthcare, IT, finance, investigations), not by activity
  type as O\*NET GWAs do. The embeddings weight field vocabulary.

**Next:** Abhi names the parents. L2-02 and L2-10 are known over-merges, and 044 sits under HR.

## 2026-11-06 — #29 Sprint 4 task 5: repo cleanup inspected and parked; README (Vish)
_Written retrospectively on 2026-12-03 from the Claude Code transcript. The prompts are verbatim._

**Tool:** Claude Code. **LLM:** none. **Tokens:** none; the work was done in a Claude Code
session (usage not metered per prompt).

**Goal:** plan moving the reference data out of git, fixing the reference loader, pinning the
Python version and updating CLAUDE.md.

**Prompt (verbatim):**
> Sprint 4 task 5: repo cleanup. Inspect first and propose a plan; no changes until
> I approve.
>
> 1. Reference data out of git
>    - Find every O*NET / ESCO / Lightcast file tracked in git (git ls-files) and
>      their total size.
>    - Plan: add the raw-data directories to .gitignore and untrack them with
>      git rm --cached (files stay on disk). Don't rewrite history.
>    - Tell me what teammates will see when they pull this (git deletes untracked-
>      by-commit files from their working copy) and what they must do first.
>
> 2. load_reference.py
>    - Check whether a reference loader already exists and how O*NET/ESCO tables get
>      into the DB today (paths, hard-coded locations, which tables).
>    - Plan a single entry point (python -m src.load_reference or the existing
>      script) that reads raw files from a configurable path: config key, with an
>      environment variable override, default data/raw/onet and data/raw/esco.
>    - Fail with a clear message naming the missing file and where to download it
>      (official O*NET and ESCO download pages). Idempotent: re-running replaces
>      the reference tables, never touches posting/statement/topic tables.
>    - Verify: after reloading, reference table row counts and checksums match
>      what's in the DB now.
>
> 3. Python version
>    - Check what's there (requirements.txt, pyproject.toml, .python-version,
>      README) and which version the current environment uses.
>    - Plan: pin it in one authoritative place and reference it from the README.
>
> 4. CLAUDE.md
>    - Read the current file. Propose an update covering: project purpose, how to
>      run each pipeline step (commands), current Sprint 4 state (run IDs, which
>      views downstream reads: hierarchy_leaf_membership, persistent_topics,
>      topic_nodes/topic_hierarchy), conventions we've used (plan first, dry run
>      before DB writes, new run_ids instead of overwriting, checksum checks,
>      positional-INSERT caution), and known issues (mojibake at ingest, agency
>      stoplist names-only, masked re-embed deferred).
>    - Keep it concise; link to docs/data_contract.md and the reports instead of
>      duplicating them.
>
> List the files you'll touch for each part.

**Follow-up (verbatim):**
> Park the repo cleanup: make no changes for parts 1–3 (no git rm, no file moves,
> no .python-version, no loader or onet_eval changes). If anything has already been
> changed or staged, revert it and confirm git status is clean apart from what's below.
> Save your cleanup plan to docs/cleanup_plan_sprint4.md so we can run it later.
>
> Instead, update README.md only (it's currently empty):
> - Project purpose (one paragraph: task taxonomy from USAJobs postings, O*NET 31.0
>   as reference; Section A = tasks)
> - Setup: Python 3.11.9 (venv), pip install -r requirements.txt, .env keys needed
>   (names only, no values), where reference files currently live (data/onet,
>   data/esco)
> - Pipeline commands in order, one line each, matching the current code
> - Current state (Sprint 4): topic run ID, hierarchy ID, and which views to read
>   (hierarchy_leaf_membership = final leaf membership; topic_nodes /
>   topic_hierarchy; persistent_topics)
> - Links to docs/data_contract.md, docs/labeling_guide.md and the Sprint 4 reports
>   that exist
> Describe the repo as it is now, not as it will be after the cleanup. Stage only.

**What was done:**
- **Inspection only** for all four parts; no cleanup change was made.
- **The plan was saved to `docs/cleanup_plan_sprint4.md`.** It covers the findings, the
  teammate pull instructions, the verification steps and three open decisions: Python version,
  data location, and how to commit.
- **`README.md` written** to describe the repo as it was:
  - purpose and setup (Python 3.11.9, `.env` key names only);
  - pipeline commands checked against each script's argparse;
  - the Sprint 4 run and hierarchy IDs and the views to read;
  - links to the data contract and reports.
- Staged only.

**Results:**
- **Tracked reference data:** 65 files, 107.9 MB (`data/onet` 46 files, `data/esco` 19). No
  Lightcast files.
- **`src/ingest/load_reference.py` can't run as the repo stands:** it hard-codes
  `data/raw/{onet,esco}`, which don't exist. `src/topics/onet_eval.py` hard-codes `data/onet`.
- **Python:** the `.venv` is 3.11.9, but CLAUDE.md says 3.12. There's no `.python-version`, and
  `scipy` is imported but not in `requirements.txt`.

**Files changed** (commit `3ae2c65`): `README.md` and `docs/cleanup_plan_sprint4.md`. The
later README update (`a3cb247`, 2026-11-18) isn't covered by these prompts.

**Lessons:**
- **Inspect before cleaning up.** The loader's path mismatch and `onet_eval.py`'s hard-coded
  path would both have broken in a blind `git rm` and move.
- **Parking a plan is cheap if it is written down** with its findings, and re-checked before it
  runs (see #24).

**Next:** the cleanup is still parked (status re-checked in #24).

## 2026-11-18/19 — #30 Sprint 4: topic-label hyphen fix (Vish)
_Written retrospectively on 2026-12-03 from the Claude Code transcript. The prompts are verbatim._

**Tool:** Claude Code. **LLM:** none (the LLM name drafts in the labels CSV were not touched).
**Tokens:** none; the work was done in a Claude Code session (usage not metered per prompt).

**Goal:** check that the reviewed topic names and verdicts reached `topic_nodes`, then remove
the Unicode hyphens and no-break spaces from the names written to the DB.

**Prompts (verbatim):**
> list the topic_nodes by level. I want to see the reviewed topics carrying names and verdicts, the vague or mixed leaves and no empty names in topic_nodes

> In src/topics/label_topics.py, make --apply normalize text before writing it to the database. Replace U+2010 and U+2011 (hyphens) with a plain -, and U+00A0 and U+202F (non-breaking spaces) with a plain space. Apply it to every name and description that --apply writes, to both topics and topic_nodes, including the parent and provisional labels. Don’t modify the labels CSVs: the LLM drafts stay as recorded. Keep the change small, put the character mapping in one place, and show me the diff before running anything.

**Follow-up (verbatim):**
> update def db_text(s): return s.translate(DB_TEXT_MAP) if isinstance(s, str) else s. After this edit then run --apply and the verification you suggested.

**What was done:**
- **Read-only check:** all 63 nodes (5 L3, 12 L2, 46 leaves) are named, with no empty names.
  - The 43 persistent leaves have verdicts in `reports/sprint4_topic_labels.csv`: 31 clean,
    7 vague, 5 mixed. `topic_nodes` has no verdict column.
  - Leaf 002's name contained a non-breaking hyphen (U+2011, "non‑citizens").
- **`src/topics/label_topics.py`:**
  - one mapping, `DB_TEXT_MAP` (U+2010/U+2011 → "-", U+00A0/U+202F → " ");
  - `db_text()`, applied to every name and description `--apply` writes (to `topics` and
    `topic_nodes`, including parent and provisional labels);
  - non-string values are left alone. The labels CSVs are unchanged.
- **Ran `--apply`.**

**Results:**
- 0 of the four characters remain in `topics.name`, `topics.description` and
  `topic_nodes.name`. Leaf 002 now reads "…detained non-citizens".
- Both labels CSVs are byte-identical to before. Every other column and table matches its
  pre-run checksum.

**Files changed** (commit `6c1884f`, PR #13): `src/topics/label_topics.py` (+9 lines).

**Lessons:**
- **Invisible Unicode in names breaks Windows consoles (cp1252) and plain-text search.**
  Normalise at the DB boundary and keep the recorded drafts as they are.
- **The same character caused trouble downstream:** U+2011 in `demo/data/taxonomy.json`, read
  with the Windows default encoding, broke the LLM cache lookup until it was fixed in #25.

**Next:** none for the labels. The `taxonomy.json` reads were fixed in #25.

## 2026-11-06 — #31 Sprint 4 task 1: seed-stability refit, seeds10 run (Vish)
_Written retrospectively on 2026-12-03 from the Claude Code transcript. The prompts are verbatim.
This step came before #26–#28 and produced the run they build on._

**Tool:** Claude Code. **LLM:** none. No pipeline LLM calls, so no tokens; the work was done in
a Claude Code session (usage not metered per prompt).

**Goal:** find which Sprint 3 topics are stable across UMAP random seeds, without overwriting
the Sprint 3 rows, and record a per-topic persistence score.

**Prompt (verbatim):**
> Goal: Sprint 4 seed-stability refit. Read the existing clustering code and config
> first, then propose a plan before writing anything.
>
> Requirements:
> - Reuse the Sprint 3 UMAP + HDBSCAN parameters from config; vary only the UMAP
>   random_state across N seeds (config: stability.n_seeds, default 10).
> - Use the current statements table and the stored MiniLM embeddings; do not
>   re-embed if embeddings already exist.
> - Pick a reference run (the run whose topics best match all the other runs).
>   For each reference topic, find its best match in every other run by Jaccard
>   overlap of statement IDs.
> - A topic is persistent if its best-match Jaccard >= stability.min_jaccard
>   (default 0.5) in at least stability.min_frac (default 0.7) of runs.
> - Write results under a new run_id; do not overwrite the Sprint 3 topics or
>   topic_membership rows. Store a per-topic persistence score.
> - Save a summary CSV and one plot (persistence score distribution) to
>   reports/ and reports/figures/.
> - Add an option for the agency stoplist (default off) so we can rerun later.
>
> Before coding: list the files you'll touch, the new tables or columns, and
> anything in the existing code that conflicts with this plan.

The plan was approved in plan mode before the dry run.

**Follow-up (verbatim):**
> Use seed 4 as the reference. Rationale to record in topics.params and the CSV header:
> reference selection by size-weighted mean best-match Jaccard (seed 4 = 0.672 vs
> seed 1 = 0.669, effectively tied); unweighted selection picked seed 1 (0.674) but
> favors the coarsest run, and finer leaves are preferred because the hierarchy can
> merge but not split. Add reference_rule and both scores per seed to the stdout
> table and the CSV.
>
> Then proceed with the write, verify Sprint 3 row counts/checksums are unchanged,
> and confirm finalize --scores still runs. Report the final counts for the
> persistent_topics view and the number of statements left for the noise fallback
> (noise + non-persistent topics).

**What was done:**
- **New `src/topics/seed_stability.py`:**
  - It refits the Sprint 3 UMAP + HDBSCAN settings over 10 seeds (42 and 0–8), using the stored
    MiniLM embeddings (2,655 unique texts, 2,983 statements).
  - Each reference topic is matched in the other runs by Jaccard overlap of statement IDs.
  - A topic is persistent if its best match has Jaccard ≥ 0.5 in ≥ 70% of the runs.
- **Sprint 3 check:** the seed-42 refit reproduces the stored Sprint 3 labels exactly
  (ARI 1.0, same noise points).
- **Reference seed:**
  - The dry run picked seed 1 by unweighted mean best-match Jaccard (0.674). But seed 1 is the
    coarsest run (65 topics).
  - On the follow-up, the rule became **size-weighted**, which picks seed 4 (0.672 vs seed 1's
    0.669, effectively tied). Finer leaves are preferred because the hierarchy can merge but
    not split.
  - The rule and both scores per seed are recorded in `topics.params`, in the CSV header and
    in the stdout table.
- **Written:** run `rules-v2_hdbscan_u10n30_mcs10_ms1_seeds10` (73 topics, 2,264 membership
  rows), per-topic persistence, and a `persistent_topics` view.
  - The labels of each seed and seed 4's soft-membership matrix are cached for the fallback
    step.
- **Checks:**
  - row counts and per-column MD5s of both Sprint 3 runs are unchanged (HDBSCAN 76 topics /
    2,585 rows, K-means 80 / 3,371);
  - `finalize --scores` exits 0 with the same Sprint 3 numbers.

**Results:**
- **43 of 73 topics persist** (mean persistence 0.91). They cover 1,561 of 2,983 statements
  (52.3%), or 68.9% of the statements the reference run put in a topic.
- **Left for the noise fallback (#26):** 1,422 statements (47.7%). Of these, 719 are HDBSCAN
  noise in seed 4 and 703 are in the 30 non-persistent topics.
- **Sensitivity:** at min_jaccard 0.3 / min_frac 0.7, 54 topics persist and cover 65.9%. The
  full 3×3 grid is in `reports/sprint4_seed_sensitivity.csv`.

**Files changed** (commit `bb18726`, PR #7):
- new `src/topics/seed_stability.py`;
- `src/topics/common.py`, `src/db.py`, `config.yaml` and `docs/data_contract.md`;
- `reports/sprint4_seed_stability.csv` (it has a comment header, so read it with
  `comment='#'`), `reports/sprint4_seed_sensitivity.csv` and
  `reports/figures/seed_persistence.png`.
- The label cache is in `data/cache/topics/seed_stability/0c66fc76bdfcaf50/` (git-ignored).

**Lessons:**
- **How the reference is chosen decides the grain.** An unweighted mean favours the coarsest
  run. Weight by topic size, and prefer finer leaves when the scores tie, because the
  hierarchy can merge but not split.
- **Reproduce the old result before refitting.** ARI 1.0 on seed 42 showed the refit uses the
  same settings, so the differences between seeds are real.
- **Persistence keeps only about half the statements.** Plan the fallback (#26) from the start.

**Next:** the noise fallback for the 1,422 pool statements (#26).

## 2026-12-03 — #32 Sprint 6 step 3: Section B skill table, judged A vs B, dense map (Vish)
**Tool:** Claude Code. **Pipeline LLM calls:** none. **LLM as judge:** yes. Claude, in the Claude
Code session, judged the topic pairs blind, as in #22; this was not an API call from the pipeline.
**Tokens:** not logged; the work was done in a Claude Code session (usage not metered per prompt).

**Goal:** map our 46 tasks to Section B's 87 skill topics with a tested method, by comparing:
- **A:** meaning similarity only (Abhi's approach, made dense over all task × topic pairs);
- **B:** A plus an O\*NET prior transferred from each task's O\*NET skills to the topics.

The method is chosen by a decision rule fixed before judging. The demo's Section B view then goes
through `select_skills`.

**Standing rules:** the same as #24/#25. Plan first, new code in `src/mapping/`, and tell Vish
about edits to Abhi's files. There were no DB writes in this step.

**Prompt (verbatim):**
> Step 3: Section B skill table, on sprint6-skill-quality. Plan first, wait for my OK. Same
> standing rules; new code in src/mapping/.
>
> Inputs: data/section_b/hierarchy_k100_reviewed.csv, the 87 rows with skill topics only (exclude
> the 8 requirement and 3 generic rows); our leaf centroids (as in signals.py); task_skill_signals.
>
> 1. Signals per (task, topic), 46 x 87, dense:
>    - semantic: leaf centroid vs the MiniLM embedding of "name: description", centred per topic.
>      Gate: reproduce the semantic and semantic_centred values in Abhi's
>      demo/data/task_sectionb_map.csv for all 368 of its rows before going further.
>    - transferred prior: prior_sb(task, topic) = sum over O*NET skills s of
>      max(0, sim(topic, s)) * prior(task, s) / sum of the weights, where sim uses the same
>      "name: definition" skill vectors as signals.py. NULL where the task's prior is NULL
>      (leaf 000). Report how concentrated each topic's weights are (top-1 share, number of
>      skills with positive weight).
>    - global percentile normalisation of each signal, as in affinity.py
> 2. Variants: A = semantic only (Abhi's approach, made dense); B = 0.5 semantic + 0.5 transferred
>    prior, falling back to semantic alone where the prior is NULL.
> 3. Keep each topic's status (keep / low_specificity / mixed_unresolved), plus l2/l3 names, as
>    columns; don't filter on status yet.
> 4. Evaluation (no gold exists for these topics), reusing the blind-judging approach and code
>    style of src/mapping/posting_skills_judge.py:
>    - take each variant's top 5 topics per task; judge the union of pairs blind (no variant,
>      score or rank shown): "Is this skill topic genuinely needed to do this task?", y/n plus a
>      reason of at most 15 words, shown the task name, description and 3 example statements, and
>      the topic name and description
>    - first, a fresh human check: 20 random pairs from the union (seed 11) for me to label before
>      I see the judge's answers; then report agreement and kappa
>    - report precision@5 for each variant, overall and by topic status, with 95% intervals
>    - decision rule, fixed now: adopt B only if its precision@5 beats A's by >= 5 points;
>      otherwise A
> 5. Output: check how demo/app.py (section_b_view, the task card), live.py and anything else read
>    demo/data/task_sectionb_map.csv, and propose a replacement that keeps their columns working
>    and routes initiative-level Section B skills through select_skills. Say what to do with Abhi's
>    src/section_b/map_skills.py (superseded, but don't delete it). Don't write the CSV until I
>    choose the variant.
> Reports under reports/sprint6_sectionb_*.

**Follow-ups (verbatim):**
> OK with the plan, with one change to variant B, made now before any judging:
> - transferred prior weights = each topic's top 3 O*NET skills by sim(topic, s), weights
>   renormalised over those 3 (negative sims excluded). This is the B that gets judged. Keep the
>   "all positive weights" and "centred" versions in the signals report as diagnostics only, and
>   report B's new overlap with A and its concentration. Record in the report that B was changed
>   on the concentration diagnostic, before any judging.
> Decisions: (1) yes, separate mapping.sectionb.selection with top_n 8; (2) yes, add the guard and
> docstring note to src/section_b/map_skills.py and list the lines; (3) no DB table.
> Run the gate first and stop if it fails. Then build the judging copy and give me my 20 pairs
> before you judge anything, so my labels come first.

> Amend the gate as you proposed: exact 368/368 at 4 decimals from the float32 replica of Abhi's
> computation, plus our float64 values within 1e-4 and identical top 5s for all 46 tasks. Keep
> everything else in float64. Record in the signals report why the strict float64 check missed
> 3 rows per column (rounding boundaries; example 068 x topic 82). Then carry on: signals and the
> top-3 diagnostics, the map_skills.py guard, the judging copy, and my 20 pairs before you judge
> anything.

_Labels, first sent without the rules and interrupted:_
> s009 y, s023 n, s040 y, s041 y, s042 n, s047 y, s127 n, s152 y, s154 y, s173 y,
> s174 n, s182 n, s186 y, s201 y, s221 n, s242 y, s244 y, s293 n, s305 y, s316 y

_Then re-sent with the rules:_
> s009 y, s023 n, s040 y, s041 y, s042 n, s047 y, s127 n, s152 y, s154 y, s173 y,
> s174 n, s182 n, s186 y, s201 y, s221 n, s242 y, s244 y, s293 n, s305 y, s316 y
>
> Rules: broad soft skills count only if central; boilerplate tasks need no specific topic.

> Go with variant A (set mapping.sectionb.variant: A). Also:
> 1. Exclude status == mixed_unresolved topics from the ranking (add mapping.sectionb.exclude_status:
>    [mixed_unresolved]); justification in the report: Section B's own status label, with 0/55
>    judged needed across both variants, recorded as a post-hoc follow-up.
> 2. Judge ONLY the new top-5 pairs that the exclusion brings in, blind, in a fresh judging copy
>    (same question, same two rules). I won't send any labels into this session for it. Report
>    precision@5 for A with the exclusion, next to plain A's 35%.
> 3. In the eval report, present the 35% as a conservative lower bound (judge stricter than the
>    human; 13/20, kappa 0.38), keep the note that the judge saw my 20 labels before judging, and
>    state that the A vs B comparison is unaffected.
> 4. Then write the dense task_sectionb_map.csv (save Abhi's original first), switch section_b_view
>    to select_skills with top_n 8, check the task card and section_b_view with AppTest on 3
>    tasks, and list every app.py edit for Abhi.
> 5. Draft the prompt-log entry for step 3 (verbatim prompts, including my label message), then
>    stage everything and show me git status. Don't commit.

**What was done:**
- **New `src/mapping/sectionb.py`** (reports only; the DB is opened read-only):
  - **Signals:** a dense 46 × 87 table of `semantic` (leaf centroid as in `signals.py` · the
    topic's "name: description"), `semantic_centred` (centred per topic), `prior_sb`, and the
    global percentiles of each.
  - **Gate first.** It initially **failed**: in float64, with Abhi's centroids, 365/368 rows
    matched exactly instead of 368.
    - All 6 misses sat on a 4th-decimal rounding boundary. Example: 068 × topic 82 is 0.534549
      in float64 but 0.5346 in his float32.
    - **Amended with Vish's OK** to three conditions:
      - an exact float32 replica of his computation reproduces 368/368;
      - our float64 values are within 1e-4 (max 5.5e-5);
      - identical top 5s for all 46 tasks.
    - All three pass. Everything else stays float64.
  - **Variant B changed before any judging, on the concentration diagnostic.**
    - With all positive weights, each topic's prior was nearly uniform over the 35 O\*NET skills
      (median top-1 weight share 6.4%).
    - B now uses each topic's top 3 skills, renormalised (median top-1 share 37%; top-5
      overlap with A 60%).
    - The all-positive and centred weightings are kept as diagnostics only.
  - **`--write-map`** writes the dense demo CSV for the chosen variant. Abhi's original is saved
    first to `reports/sprint6_sectionb_abhi_map_v0.csv` (byte-identical copy).
- **New `src/mapping/sectionb_judge.py`**, in the style of `posting_skills_judge.py`:
  - `make-copy`: the union of A's and B's top-5 pairs, 323 in all, shuffled with seed 42. The
    copy shows no variant, score or rank.
  - `pick-human`: 20 pairs with seed 11, which Vish labelled **before any judging**.
  - `make-copy-excl`: the exclusion follow-up.
  - `merge`: precision@5 with Wilson intervals, a bootstrap over tasks for B − A, and the
    decision rule.
- **Judging:** Claude judged all 323 pairs blind ("Is this skill topic genuinely needed to do
  this task?", y/n with a reason of at most 15 words), applying Vish's two rules.
- **Follow-up (post-hoc):** `mapping.sectionb.exclude_status: [mixed_unresolved]`. The exclusion
  brings 24 pairs into A's top 5:
  - 7 had already been judged blind (they were in B's top 5) and are reused;
  - 17 were judged blind in a fresh copy (seed 43), with no human labels.
- **Demo CSV:** `demo/data/task_sectionb_map.csv`, written for variant A with the exclusion.
  - Dense: 46 × 80 = 3,680 rows, `rank` 1–80 per task.
  - Abhi's columns are kept, and his evidence text is identical on the 331 shared rows.
  - New columns: `prior_sb`, `semantic_pct`, `prior_pct`, `score`, `variant`.
- **Edits to Abhi's files:**
  - **`src/section_b/map_skills.py`:**
    - the docstring now says it is superseded by `src.mapping.sectionb` for the demo CSV;
    - `m.to_csv(OUT, …)` is now guarded so it never overwrites a CSV that has a `variant`
      column. The crosswalk and coverage reports are still written.
  - **`demo/app.py`, `section_b_view` (the only function changed):**
    - `def section_b_view(task_ids, top=8)` → `def section_b_view(task_ids)`, with a config
      comment;
    - the docstring is updated;
    - new: `sel = select_skills(task_ids, hit, selection=load_config()["mapping"]["sectionb"]["selection"], skill_col="sb_name", score_col="score")`;
    - the aggregation sums `score` instead of `semantic_centred`;
    - "From tasks" now counts the tasks with the topic in their top 5 (rank ≤ 5);
    - `.sort_values("score", ascending=False).head(top)` → `.loc[sel.sb_name]` (top_n 8 from
      `mapping.sectionb.selection`);
    - the caption now gives the topic count, notes that mixed_unresolved topics are left out,
      and defines "From tasks".
    - The task card (`.sort_values("rank").head(5)`) is unchanged and works with the dense
      ranks.
- **Small shared fix:** `posting_skills_judge.pct` clamps the Wilson lower bound at 0 (display
  only).
- **Checks:**
  - AppTest: the task cards for 050, 020 and 042 show the CSV's top 5. `section_b_view` for
    T17, T09 and T20 shows exactly `select_skills`' top 8, with matching "From tasks" counts.
  - pytest: 34 passed, 1 failed (`test_csv_upload_runs_the_pipeline`, which fails the same way
    on master).

**Results:**
- **Precision@5:**

  | Ranking | Precision@5 | keep | low_specificity | mixed_unresolved |
  |---|---|---|---|---|
  | A (meaning similarity) | **81/230 = 35%** (29–42%) | 36% | 45% | 0/24 |
  | B (+ top-3 transferred prior) | 65/230 = 28% (23–34%) | 29% | 40% | 0/31 |
  | A without mixed_unresolved (post-hoc) | **88/230 = 38%** (32–45%) | 34% | 45% | n/a |

- **B − A = −7.0 points** (95% bootstrap over tasks −11.7 to −2.2).
  - **Decision rule (fixed before judging): B only if it beats A by ≥ 5 points → A.**
  - B's own additions to the top 5 were weak: only 16% were needed, against 33% for A's.
- **Human check:** 13/20 agreement, kappa 0.38. All 7 disagreements are human y / judge n.
  - **The judge is stricter than the human, so 35% is a conservative lower bound.** The A vs B
    comparison is unaffected, because one judge scored both on the same pairs.
  - **Caveat:** the human labels came first, so the judge had seen them before judging. The
    agreement is not a fully independent check.
- **Exclusion:** none of the 55 mixed_unresolved slots was judged needed (34 distinct pairs).
  Excluding them gives +3 points, but because it was chosen after seeing that result it is
  optimistic.

**Files changed:**
- **New:**
  - `src/mapping/sectionb.py` and `src/mapping/sectionb_judge.py`;
  - `reports/sprint6_sectionb_*`: signals (csv, md), judging copy and key, judged, human ids
    and labels, merged, eval, the exclusion copy, key and judged, and `abhi_map_v0`.
- **Modified:**
  - `config.yaml` (`mapping.sectionb`);
  - `demo/data/task_sectionb_map.csv`;
  - `demo/app.py` (`section_b_view`);
  - `src/section_b/map_skills.py` (docstring and guard);
  - `src/mapping/posting_skills_judge.py` (Wilson clamp).

**Lessons:**
- **Make a reproduction gate match the original's arithmetic.** Requiring exact 4-decimal
  equality across float32 and float64 failed on rounding boundaries alone, while the method was
  identical. A float32 replica plus a tolerance separates "same method" from "same bits".
- **Check how concentrated a transferred signal's weights are before judging it.** With MiniLM
  cosines almost never negative, positive-only weights spread across every skill, and the prior
  became a per-task constant.
- **Transferring the O\*NET prior hurt.** B's new pairs were mostly wrong. Skills that a task's
  occupations rate highly don't carry over to Section B's private-sector topics through text
  similarity.
- **Get the human labels in before the judge's answers exist.** In this sequence the judge saw
  them first, which weakens the agreement number. Next time: judge, then pick the human sample,
  as in #22.
- **Absolute precision is low (35–38%) even under a strict judge.** Section B's topics are
  private-sector (SaaS, banking, retail), and many federal tasks have no close topic.

**Next:**
- Tell Abhi about the `section_b_view` and `map_skills.py` edits.
- Section B co-occurrence still needs their posting → topic assignments.
- If precision matters for the demo, consider a minimum-score cut for Section B topics.
- `docs/sprint5_runbook.md:129` still describes the sparse top-8 CSV. It's Abhi's Sprint 5
  runbook and was left as a historical record.

## 2026-12-03 — #33 Sprint 6 step 4: repo cleanup (reference data out of git, one resolver) (Vish)
**Tool:** Claude Code. **LLM:** none. No pipeline LLM calls, so no tokens; the work was done in
a Claude Code session (usage not metered per prompt).

**Goal:** run the parked Sprint 4 cleanup plan (`docs/cleanup_plan_sprint4.md`):
- take the O\*NET and ESCO files out of git;
- give every reader one path resolver;
- pin the Python version;
- finish the encoding leftovers from #25;
- bring CLAUDE.md and the README up to date.

**Before this step, a doc note (verbatim):**
> Also: in docs/sprint6_live_pipeline.md (or a new docs/sprint6_skill_quality.md if that fits
> better), add a short "Co-occurrence: blocked" note: Section B hasn't sent statement -> topic
> assignments; what's needed (statement -> topic with posting IDs, posting source, duties text);
> the Sprint 5 result (39% / 24% tagging precision) and that the method in
> src/mapping/posting_skills*.py is ready to rerun once the data arrives.

That request was done as the new `docs/sprint6_skill_quality.md` ("Co-occurrence: blocked"),
committed separately (`284bd06`).

**Prompt (verbatim):**
> Step 4: repo cleanup per docs/cleanup_plan_sprint4.md, on sprint6-skill-quality. Plan first,
> wait for my OK.
> Decisions: Python 3.11 (.python-version 3.11.9); reference data in data/raw/{onet,esco};
> commit on this branch.
> 1. Untrack data/onet and data/esco (git rm --cached, no history rewrite); move them to
>    data/raw/; add .gitignore rules. Keep data/llm_cache/ tracked (it's on master now).
> 2. A reference: {onet_dir, esco_dir} config block with env overrides and one resolver function.
>    Point every reader at it: load_reference.py, onet_eval.py, signals.py,
>    posting_skills_judge.py, sectionb.py, and Abhi's src/section_b/map_skills.py (path only).
>    A missing-file check that prints the download links.
> 3. Encoding leftovers from prompt-log #25: add encoding="utf-8" to the five "later" reads and
>    the writers in map_skills.py and export_for_section_b.py. Fix the leaf 049 tie order in
>    src/demo/export_taxonomy.py with a deterministic tie-break, but DON'T regenerate
>    demo/data/taxonomy.json (the committed LLM cache depends on its text).
> 4. Add scipy to requirements.txt; rewrite CLAUDE.md (about 50 lines, current state).
> 5. README: a "Get the reference data" section, plus the steps teammates must follow BEFORE
>    pulling (copy data/onet and data/esco to data/raw/).
> 6. Verify: checksums of the reference files before and after the move; every reader loads its
>    files through the resolver; src.run --cache-only maps 30/30; AppTest on T17; pytest
>    (expect the one known failure only).
> 7. Prompt-log entry for this step, verbatim prompts. Stage everything, show git status, don't
>    commit.

**Follow-up (verbatim):**
> OK with the plan. Decisions: (1) yes, src/reference.py as the shared resolver; don't touch
> Sid's config.py; (2) yes, add --dry-run to load_reference.py and use it for verification, no
> real reload; report any table/column differences instead of forcing a match; (3) I'll tell
> Abhi and Sid myself: in the report, list the changed lines per owner (Sid: onet_eval.py;
> Abhi: map_skills.py, export_taxonomy.py, export_for_section_b.py, precompute_examples.py,
> evaluate_mapping.py, map_tasks.py), each with a one-line reason.
> Go ahead. Stop after step 7 with git status; don't commit.

**What was done:**
1. **Reference data out of git:**
   - Recorded the md5 of all 65 files, then ran `git rm -r --cached data/onet data/esco` (no
     history rewrite) and moved the folders to `data/raw/onet` and `data/raw/esco`.
   - `.gitignore` gets `data/onet/` and `data/esco/`; `data/raw/` was already ignored.
   - `data/llm_cache/` stays tracked (62 files).
2. **One resolver:** new `src/reference.py`, with `reference_dir`, `reference_file` and
   `require`.
   - Config `reference: {onet_dir: data/raw/onet, esco_dir: data/raw/esco}`, with
     `TAXONOMY_ONET_DIR` / `TAXONOMY_ESCO_DIR` overrides.
   - A missing file stops the run with its name, the folder searched and the download link.
   - `mapping.signals.content_model` is now just the file name.
   - Readers switched: `load_reference.py`, `onet_eval.py` (and through its `load_onet`, also
     `onet_eval_final.py` and `onet_match.py`), `signals.py` (and through `skill_vectors`, also
     `sectionb.py`), `posting_skills_judge.py`, and `map_skills.py`.
   - `load_reference.py` now uses `db_path`, checks every file first, and has a read-only
     `--dry-run` that compares each table's rows, columns and per-column checksums with the DB.
3. **Encoding:** `encoding="utf-8"` added to the five reads listed in #25 and to the two writers
   in `map_skills.py` and `export_for_section_b.py`. `export_taxonomy.py` now breaks ties in
   the job-family order by name. `demo/data/taxonomy.json` was not regenerated.
4. **Other files:**
   - `scipy` added to `requirements.txt`;
   - `.python-version` 3.11.9;
   - `CLAUDE.md` rewritten (about 50 lines, Sprint 6 state);
   - the cleanup plan marked as executed.
5. **README:** "Before you pull the Sprint 6 cleanup" (copy the folders first, or restore them
   from `284bd06`) and "Get the reference data" (links, folders, overrides, the files the code
   needs, the `--dry-run` check).

**Changed lines in teammates' files** (for Vish to pass on):
- **Sid, `src/topics/onet_eval.py`:** docstring line 6 (where the files are); an added
  `from ..reference import DOWNLOADS, ENV, reference_dir`; `ONET_DIR = Path("data/onet")`
  removed; in `find_file`, `onet_dir = reference_dir(load_config(), "onet")` replaces
  `ONET_DIR`, and the not-found message adds the download link and override. *Reason: the files
  moved to `data/raw/onet`; one resolver for all readers.*
- **Abhi:**
  - **`src/section_b/map_skills.py`:** imports `load_config` and `reference_file`;
    `ONET_REF = "Content Model Reference.xlsx"` (a file name instead of a path); `read_excel`
    goes through `reference_file`; `COVERAGE.write_text(..., encoding="utf-8")`. *Reason: the
    path moved, and the report must be written as UTF-8 on Windows.*
  - **`src/demo/export_taxonomy.py:68`:** families sorted by (−count, name). *Reason: tied
    counts came out in a different order between runs.*
  - **`src/section_b/export_for_section_b.py`:** line 58 `read_text(encoding="utf-8")` and line
    93 `write_text(..., encoding="utf-8")`. *Reason: `taxonomy.json` contains non-ASCII
    characters; cp1252 misreads it.*
  - **`src/demo/precompute_examples.py:32`**, **`src/initiatives/evaluate_mapping.py:146`**,
    **`src/initiatives/map_tasks.py:324`:** `read_text(encoding="utf-8")` for the params JSON.
    *Reason: the same safeguard as the live path (#25); the file is ASCII today.*

**Results:**
- **Move:** all 65 md5s are identical after the move. Nothing is left tracked under
  `data/onet` or `data/esco`, and `git check-ignore` covers both new locations.
- **Every reader goes through the resolver.**
  - No `data/onet` or `data/esco` literals remain in `src/`, `demo/` or `tests/`.
  - `load_reference --dry-run`: **all 9 tables identical** to the DB (rows, columns and
    per-column checksums), so the feared pandas / openpyxl differences did not appear.
  - `onet_eval --describe` finds its 3 files.
  - The Sprint 5 judge's `make-copy` regenerates its copy identically.
  - `sectionb` regenerates its reports byte-identically.
  - `map_skills` reads the content model from `data/raw/onet`.
  - With `TAXONOMY_ONET_DIR` set to an empty folder, the run stops with the file list and the
    download link.
  - The DB file's md5 is unchanged.
- **The tie-break doesn't reproduce the committed `taxonomy.json` byte for byte.**
  - The committed file's tied families follow pandas' order on Abhi's machine, not names.
    Leaf 049 happened to match by name, but 23 leaves list tied families differently.
  - The data is equal, and the file is not regenerated now.
  - A future re-export would reorder only tied families. They are not in the LLM prompts (the
    pick prompt uses leaf names and descriptions), so the cache warning is still only about the
    U+2011 hyphens (#25).
- **End to end:**
  - `src.run --cache-only` maps 30/30 with 0 API calls, and the tasks equal the committed
    output;
  - AppTest T17: no exception, the skills table is identical to the pre-step-2 baseline, and
    the Section B table has 8 rows;
  - pytest: 34 passed, 1 failed (the known `test_csv_upload_runs_the_pipeline`).

**Files changed:**
- **Removed from git (moved to `data/raw/`):** 65 files under `data/onet/` and `data/esco/`.
- **New:** `src/reference.py`, `.python-version`.
- **Modified:**
  - `.gitignore`, `config.yaml`, `requirements.txt`, `CLAUDE.md`, `README.md`,
    `docs/cleanup_plan_sprint4.md`, `docs/prompt_log.md`;
  - our code: `src/ingest/load_reference.py`, `src/mapping/signals.py`,
    `src/mapping/posting_skills_judge.py`, `src/mapping/tune.py`;
  - teammates' files, as listed above.

**Lessons:**
- **Check an "ordering is already X" assumption on every row, not on one example.** The tie
  order looked alphabetical on leaf 049 and wasn't elsewhere. The temporary export caught it
  before anything was regenerated.
- **A read-only dry run that compares with the DB verifies a loader** without rewriting
  reference tables. Per-column checksums show which column changed, if any.
- **Moving files out of git is cheap but breaks teammates on pull.** Put the "before you pull"
  steps in the README next to the change, with a commit that still has the files.

**Next:**
- Vish tells Abhi and Sid about their files.
- After merging, teammates follow the README before pulling.
- Section B co-occurrence is still blocked (`docs/sprint6_skill_quality.md`).

## 2026-12-04/09 — #34 Sprint 6: review of PR #19 / #20, final fixes before the freeze (Vish)
**Tool:** Claude Code. **LLM:** none. No pipeline LLM calls (all runs were cache-only, and the
token log is unchanged). **Tokens:** none from the pipeline; the work was done in a Claude Code
session (usage not metered per prompt).

**Goal:**
- review Abhi's PR #19 (demo without an API key) and Sid's PR #20 (renames of the 12 vague and
  mixed leaves), read-only;
- make the last small fixes before the freeze: a leaf 004 wording fix, the demo note, the README
  demo section, CLAUDE.md, `.env` support in the resolver, and the "flat top" figure in the
  selection report.

**Before the review, the PR #18 description (verbatim):**
> Draft the PR description for sprint6-skill-quality -> master from prompt-log entries #24-#33.
> Sections: summary; results (selection: top-7 kept, why; Section B: variant A, P@5 35% as a
> conservative lower bound and 38% with mixed_unresolved excluded; variant B rejected at -7 points
> with its interval; co-occurrence blocked and what's needed); changes to other people's files
> (per owner, each with its reason, from #25, #32 and #33); before you pull (the data move);
> verification (30/30 cache-only, AppTest, pytest with the one known failure); known issues.
> Write it to a scratch file and show me; don't open the PR.

That was a draft in a scratch file; the PR itself was opened by Vish.

### Review of PR #19 and PR #20
**Prompt (verbatim):**
> Read-only review of two PRs; change nothing on my branches.
> git fetch origin pull/19/head:pr-19 pull/20/head:pr-20
>
> PR #19 (Abhi, no-key fallback):
> - diff against its base; list the 5 files and summarise each change
> - check: with a key set, behaviour is unchanged (code path identical); with no key, cached
>   text maps and uncached text gives a clear "needs an API key" message, not a crash; the UTF-8
>   fixes from #18 are intact in map_tasks.py, live.py and app.py
> - check out pr-19 in a temporary worktree, unset ANTHROPIC_API_KEY, run full pytest and
>   src.run --csv data/initiatives/initiatives.csv --cache-only; report whether
>   test_csv_upload_runs_the_pipeline now passes
> PR #20 (Sid, leaf renames):
> - confirm only human_name / human_description / human_note changed in
>   reports/sprint4_topic_labels.csv, only for the 12 vague/mixed leaves; topic IDs and verdicts
>   identical; no other files changed
> - list old -> new name for the 12 leaves; flag any new name that contains non-ASCII
>   characters or mentions an agency
> - confirm that nothing in src/ reads leaf names from topics.name for prompts (they should come
>   from taxonomy.json), so --apply can't change any LLM prompt
> Report; don't merge anything.

**Follow-ups (verbatim):**
> Yes, install anthropic from requirements.txt into .venv, then rerun pytest on pr-19
> (with my normal .env). Report the result; don't change anything else.

> Read-only. (1) In reports/sprint6_selection.md (and _dev.json), is there a figure showing how
> many of the 10 dev initiatives have 9 or more skills within 25% of the best total? Quote the
> line if so; otherwise compute it from the dev data and tell me the number. (2) Does
> src/reference.py load .env (load_dotenv or via src.config) before reading TAXONOMY_ONET_DIR /
> TAXONOMY_ESCO_DIR? Answer yes/no with the line numbers.

**What was found:**
- **PR #19** (5 files: `live.py`, `demo/app.py`, two test files, one doc line):
  - `open_pipeline()` falls back to a cache-only `Pipeline` only when the key is missing; with
    a key, the code path is identical.
  - **With no key** (temporary worktree, key removed from the environment): `src.run --csv …
    --cache-only` mapped 30/30 with 0 API calls, and the tasks equal the committed output. New
    text gets a clear `LiveError` asking for the key.
  - The UTF-8 fixes from #18 are intact.
  - pytest first gave 36 passed, 1 failed. The failing with-key test hit
    `ModuleNotFoundError: anthropic`: the package is in `requirements.txt` but wasn't in
    `.venv`.
  - With `anthropic` 2.18.0 installed (Vish's OK) and the normal `.env`: **37 passed**,
    including `test_csv_upload_runs_the_pipeline`, which had failed since PR #17.
- **PR #20** (`reports/sprint4_topic_labels.csv` only):
  - only `human_name` (11 cells), `human_description` (12) and `human_note` (12) changed, on
    exactly the 7 vague and 5 mixed rows; topic IDs and verdicts are identical;
  - no non-ASCII and no agency terms in the new names. Leaf 044's unchanged name keeps
    "military" and "commanders", and leaf 004's new description said "veterans";
  - no LLM prompt reads names from the DB: the pick prompt uses `taxonomy.json`, and
    `label_topics` drafts from keywords and statements;
  - the renames reach the demo only through a `taxonomy.json` re-export, which needs an LLM
    cache refresh.
- **Read-only questions:**
  - The selection report had no explicit "within 25%" figure, only `0 / 8` trimmed at
    alpha 0.75. Computed: **8 of 10** dev initiatives have 9 or more skills within 25% of the
    best total.
  - `src/reference.py` did not call `load_dotenv` itself; it relied on callers passing a
    `load_config()` config.

### Final fixes
**Prompt (verbatim):**
> Final fixes before the freeze, on branch final-fixes. Small edits only; stop before commit
> and show me git status plus each diff.
> 1. reports/sprint4_topic_labels.csv, leaf 004: remove the VA-specific word "veterans" from
>    human_description (e.g. "patients" or "patients and their caregivers"); change only that
>    cell and confirm the diff is one line. Then run python -m src.topics.label_topics --apply
>    and confirm: 43 names, verdicts 31/7/5, 63 topic_nodes rows. Don't touch taxonomy.json.
> 2. demo/app.py (Abhi's): extend the "No API key" note in the CSV upload so it ends with
>    "If you add a key, restart the app." Text only, nothing else in the file.
> 3. README.md: at the top, add a short "Run the demo" section in 3 steps: create the venv and
>    pip install -r requirements.txt; streamlit run demo/app.py; and a note that the gold
>    initiatives and examples run without an API key (from the committed cache), while new text
>    needs ANTHROPIC_API_KEY in .env. Say that the reference data is only needed to rebuild the
>    pipeline, not for the demo.
> 4. CLAUDE.md: update the known issues (the CSV-upload test is fixed by #19; the leaf renames
>    are in the DB but not in taxonomy.json, which must not be re-exported without refreshing
>    the cache).
> 5. docs/prompt_log.md: list any open _[paste ...]_ placeholders anywhere in the file. Add entry
>    #34 covering the PR #19/#20 review and these final fixes, with my prompts verbatim.
> 6. Verify, without PYTHONUTF8: src.run --csv data/initiatives/initiatives.csv --cache-only
>    (30/30), full pytest (all passing now, or the with-key test skipped for no key), and
>    AppTest on T17 and X01.
>
>
>
> 7. src/reference.py: call load_dotenv() (python-dotenv, as src/config.py does) before reading
>    TAXONOMY_ONET_DIR / TAXONOMY_ESCO_DIR, so .env overrides work for any caller. Add a test in
>    tests/ that sets the override only via a temporary .env and checks reference_dir picks it up.
> 8. The "9 or more skills within 25% of the best" figure: move the logic of the scratch script
>    (s6sel/within25.py) into src/mapping/tune.py's --selection report, so
>    reports/sprint6_selection.md shows the per-initiative table (D01-D10: tasks, skills within
>    25% of best) and the summary line "8 of 10 dev initiatives". Regenerate the report and
>    confirm every other number in it is unchanged; don't run --selection-test.

**What was done:**
1. **Leaf 004:** `human_description` changed from "Coordinate veterans' care across providers
   and educate patients and caregivers." to "Coordinate patient care across providers and
   educate patients and their caregivers.".
   - One cell, a one-line diff.
   - `label_topics --apply`: 43 names, verdicts clean 31 / vague 7 / mixed 5, 63 `topic_nodes`
     rows.
   - This DB had not had PR #20 applied yet, so `--apply` brought in all 12 leaves (11 names,
     12 descriptions).
   - Every other column and table is unchanged (checksums of 22 tables). `taxonomy.json` was
     not touched.
2. **`demo/app.py`** (Abhi's; text only): the CSV-upload "No API key" note now ends "If you add
   a key, restart the app."
3. **README:** a "Run the demo" section at the top:
   - venv and `pip install -r requirements.txt`, then `streamlit run demo/app.py`;
   - the gold set and examples run without a key from the committed cache, while new text needs
     `ANTHROPIC_API_KEY`;
   - the reference data and the DB are needed only to rebuild the pipeline.
4. **CLAUDE.md known issues:**
   - the CSV-upload test is fixed by PR #19;
   - the leaf renames are in the DB but not in `taxonomy.json`, which must not be re-exported
     without refreshing the cache.
5. **Prompt log:** no open `_[paste ...]_` placeholders. The only match is inside a verbatim
   prompt quoted in #25.
6. **`src/reference.py`:** `reference_dir` calls `load_dotenv()` before reading
   `TAXONOMY_ONET_DIR` / `TAXONOMY_ESCO_DIR`, with an optional `dotenv_path`. New
   `tests/test_reference.py` (3 tests):
   - an override set only in a temporary `.env` is picked up;
   - an environment variable still wins over `.env`;
   - the default comes from config, relative to the repo root.
7. **`src/mapping/tune.py --selection`:** a new "How flat the top is (dev)" section (D01–D10:
   tasks, skills within 25% of the best) and the line "**8 of 10 dev initiatives**".
   - The JSON gains a `flat_top` key.
   - Every other number in the report and the JSON is unchanged: the report diff has only
     added lines, and every pre-existing JSON key is identical.
   - The count matches alpha 0.75's "trimmed to max_k" figure (8), by construction.
   - `--selection-test` was not run.

**Results (verification, without `PYTHONUTF8`):**
- `src.run --cache-only`: 30/30, 0 API calls; the tasks equal the committed output.
- **pytest: 40 passed** (37 before plus the 3 new resolver tests), with none skipped or failed.
- AppTest on T17 and X01: no exception; the 7 skills are the same as the pre-step-2 baseline,
  and the Section B table has 8 topics.

**Files changed:**
- `reports/sprint4_topic_labels.csv` (one cell);
- `demo/app.py` (the note text);
- `README.md`, `CLAUDE.md`;
- `src/reference.py`, `tests/test_reference.py` (new);
- `src/mapping/tune.py`, `reports/sprint6_selection.md`, `reports/sprint6_selection_dev.json`;
- `docs/prompt_log.md`.
- The DB is updated by `label_topics --apply` (it is not in git).

**Lessons:**
- **`monkeypatch.delenv(name, raising=False)` records nothing when the variable is unset.**
  A value that `load_dotenv` sets later would leak into the next tests. Set the variable and
  then delete it, so monkeypatch restores the original state.
- **A PR that changes only a labels CSV doesn't change the DB.** Each checkout needs its own
  `label_topics --apply`, and the demo needs a `taxonomy.json` re-export plus a cache refresh.
- **Put a figure used in a write-up into the report that produces it.** The "8 of 10" claim now
  comes from `tune --selection`, not from a scratch script.

**Next:**
- Freeze.
- If the renames should show in the demo: re-export `taxonomy.json` and refresh the LLM cache
  for the gold set and examples, which needs the API key.

## 2026-12-02/10 — #35 Sprint 6: live pipeline, CSV upload, demo redesign, supporting postings, no-key fallback (Abhi)
**Tool:** Claude Code (one session; usage not metered per prompt). **LLM in the pipeline:**
Anthropic `claude-opus-5-5`, **2 calls, 3,237 input / 375 output tokens, $0.02** (rows with
sprint = sprint6 in `reports/token_log.csv`). Both calls were made by mistake: `--cache-only`
still reached the API when a key was in `.env`. That was fixed the same day, and every later
Sprint 6 run made 0 API calls (33 runs in `reports/live/run_log.csv`).

The prompts were short follow-ups to plans Claude proposed in the session. Each is quoted
verbatim, with the plan it answered.

### 1. Plan and live pipeline (2026-12-02; commit 8a497fb, PR #17)
**Prompts (verbatim):**
> i've to do the sprint 6, what are the things to do? we have to distribute the work b/w vish, sid, me

> yes start my part

**Plan it answered:** a three-way split from the Sprint 6 brief. Abhi: the live system (a live
interface for typed or uploaded initiatives; one command run from config; a reproducible LLM step
with a cache and a clear missing-key error; a "no match" option; error handling, logging and
token/cost accounting). Vish: skill quality (Section B topics, co-occurrence, variable skill count,
repo cleanup). Sid: the leaf rework.

**What was done:**
- `src/initiatives/live.py`: `Pipeline().run(text)` runs the Sprint 5 method on any text
  (Claude decomposes into activities → MiniLM candidates → Claude picks the task → skills by
  summed affinity).
- Status per initiative: **in taxonomy / partly outside / outside**; unmatched activities are
  listed, not forced onto a task.
- `src/run.py`: `python -m src.run --initiative "..."` or `--csv file.csv`, `--cache-only`.
  Settings in a new `live:` block in `config.yaml`.
- `LiveError` messages for a missing key, empty or too-long text, uncached text in cache-only
  mode, and API failures. One row per run, including failures, in `reports/live/run_log.csv`.
- **Check:** `--cache-only` on the 30 gold initiatives gives the Sprint 5 tasks exactly,
  110/110 pairs, 0 API calls.
- **Bug found while checking:** `--cache-only` built an API client when a key was in `.env`
  (the 2 calls above). Cache-only now never builds a client.

### 2. CSV upload, tests, demo redesign (2026-12-03; commit 6194aae)
**Prompts (verbatim):**
> what's next in my part?

> what exactly the pipeline is doing?

> yes start on csv upload and tests

> make it state of the art, so the ui looks good

> make the UI more better

**What was done:**
- **CSV upload** in the Initiatives tab: a `description` column (`initiative_id` optional), up
  to 50 rows (`live.max_batch`), progress, calls and cost, and CSV downloads. Missing column,
  duplicate IDs or too many rows give a clear message; one failing row doesn't stop the rest.
  The CLI and the app share `read_initiatives` / `run_many`.
- **23 offline tests:** the LLM client (missing key, cache-only), the status rule, CSV reading,
  the batch continuing after a failure, the exact Sprint 5 reproduction, the CLI exit code, and
  the demo (AppTest).
- **Redesign, round 1:** theme in `.streamlit/config.toml` (light and dark), a header with the
  four headline numbers, numbered steps (Activities → Tasks → Skills → Check), activity → task
  labels coloured by area, status labels with calls and cost, and shareable links
  (`?view=Initiatives&initiative=T17`).
- **Round 2:** a "How it works" strip, task cards (area stripe, similarity bar, the activities
  that chose the task), a skills chart beside a "Why this skill?" panel, and status markers in
  the upload results.
- **Also fixed:** `requirements.txt` had two packages on one line, and live runs were logged as
  sprint5 in the token log.
- Checked in screenshots (light, dark, phone width): no errors, 0 API calls.

### 3. Supporting postings, shared cache (2026-12-04; commits 665c4b2, 91837c0, 919716b)
**Prompts (verbatim):**
> do i have to something else in sprint 6

> yes start on the supporting postings

> yes commit and push both

**Gap it answered:** checked against the brief, the live results had no "supporting postings".

**What was done:**
- `live.supporting_postings()`: 3 duty lines per task, one per posting, closest to the
  activities that chose the task, with posting title and agency. Deduplicated by posting and by
  text. No LLM call. Shown under the task cards, printed by `src.run`, and written as a fifth
  CSV.
- The LLM cache for the 30 gold initiatives and the demo examples is committed
  (`data/llm_cache/`, 62 answers, no prompts or keys), so the demo and tests run with no key.
- `.gitignore`: an inline comment broke the rule that keeps the rest of `data/llm_cache/`
  ignored; moved to its own line.

### 4. No-key fallback (2026-12-04; commit 7f6c8d1, PR #19)
**Prompts (verbatim):**
> yes fix it

> push it

**Problem it answered:** testing Vish's branch in a copy with no `.env` (like his machine),
`test_csv_upload_runs_the_pipeline` failed: without a key the upload errored even for text
already in the committed cache.

**What was done:**
- `live.open_pipeline()`: with a key, unchanged; without one, a cache-only `Pipeline`. Cached
  text maps; new text gets "Add the API key to .env to map new text."
- The demo's live button and CSV upload use it, with a "No API key" note.
- The upload test always runs with no key, so it can never call the API; two new tests cover
  the key and no-key cases (28 tests for this part).
- Rebased onto master after PR #18 (same line changed in `live.py`; both edits kept); 37 tests
  passed on the new master.

### 5. Final checks and coordination (2026-12-09/10)
**Prompts (verbatim):**
> Also these are the checks for the App to make sure our features are working

> the thing is the issue is our scope is heavily limited. If we can easily expand this then I think it is worth doing for a better final demo

**What was done:**
- **App checklist** (no key, AppTest on the `final-demo` tag): all 7 views pass; 40 tests pass;
  30/30 gold initiatives map with no API calls.
- **Section B's statement → topic file** (`skill_statements_topics_k100.csv`): their postings
  are a different set from our USAJobs corpus, so no posting is shared and task × skill
  co-occurrence can't be counted. Not committed.
- **Expanding to skill extraction on our own postings:** already tried in Sprint 5
  (`src/mapping/posting_skills.py`, `reports/sprint5_cooc_decision.md`): judged precision 39%
  and 24% against a 60% stop rule. Not redone during the freeze.

**Lessons:**
- **Test with the setup your teammates have.** The no-key failure only showed in a copy without
  `.env`. A committed cache plus a cache-only fallback makes the demo independent of the key.
- **"Cache-only" has to mean no client at all.** Checking for a cached answer before the call
  wasn't enough; an API client existed and was used.
- **Check the brief item by item before calling a sprint done.** That is how the missing
  supporting postings were found.
- **Before expanding scope, check the repo for earlier attempts.** The skill-extraction idea
  had already failed a pre-registered stop rule.

**Next:** Sprint 7 demo script (`docs/sprint7_demo_script.md`).
