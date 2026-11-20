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

**Standing rules for the session (summary):**
- Stay blind to the initiative gold labels and the pipeline's predictions.
- Don't modify Abhi's modules; new code goes in `src/mapping/`, plus a `mapping:` block in config.
- Every DB write gets a `--dry-run`.
- Use the existing MiniLM model and embeddings, with no LLM calls.
- Plan first, and wait for an OK before writing each step.

### Step 1: statement → nearest O*NET task (`src/mapping/onet_match.py`)
**Prompt (verbatim):**
> _[paste step 1 prompt]_

**Follow-up (verbatim):**
> _[paste the reply: `leaf` naming, `hierarchy_id` column, 4-decimal guard]_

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
> _[paste step 2 prompt, including the prior change]_

**Follow-up (verbatim):**
> _[paste the reply: single `mapping.min_sim`, `prior_min_weight` 0.5, gate on rated weight]_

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
> _[paste step 3 prompt, including the semantic-centring change]_

**Follow-up (verbatim):**
> _[paste the reply: `task_id` in the CSV and DB, `hierarchy_id` in the DB, contract note]_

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
> _[paste the normalisation change: `mapping.normalize: global | per_leaf`]_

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
> _[paste step 4a prompt]_

**Follow-ups (verbatim):**
> _[paste plan OK + sample cap of 3 tagged per group]_
> _[paste instruction filter + max_skills_per_sentence: 1]_
> _[paste keep pattern + `submit` fix + clause split + long-dropped list]_
> _[paste splitter fix + freeze]_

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
> _[paste the blind-judging prompt]_

**Follow-ups (verbatim):**
> _[paste the 20 human labels]_
> _[paste merge request]_
> _[paste cosine bands + move scripts into src/mapping/]_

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
> _[paste the fix-round prompt with the stop rule]_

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
> _[paste the decision prompt]_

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
> _[paste the step 5 tuning prompt]_

**Follow-ups (verbatim):**
> _[paste the answers: merge the demo branch, ablation protocol, v0 reproduction rule, oracle-task diagnostic]_
> _[paste "Update weights_version in docs/data_contract.md"]_
> _[paste "add the prompt log entry"]_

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
