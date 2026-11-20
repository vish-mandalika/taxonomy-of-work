# Data contract

Tables in `data/taxonomy.duckdb` that the pipeline stages hand to each other.
Column definitions for `postings` and `statements` live in code (`src/db.py`);
this file says what they mean and what downstream stages may rely on.

## postings

One row per job posting. Loaders replace only their own `source` rows and insert
by column name, so a source leaves columns it has no data for as NULL.

| Column | Type | Meaning |
|---|---|---|
| `posting_id` | VARCHAR | Source prefix + first 16 hex chars of SHA-256 of the source's own id (`usaj_…`). Stable across re-runs. |
| `source` | VARCHAR | `usajobs` |
| `title` | VARCHAR | Position title |
| `raw_text` | VARCHAR | Plain-text posting: labelled `Summary:` / `Duties:` / `Qualifications:` / `Education:` sections. HTML stripped, emails/phones masked. Fallback text for both kinds. |
| `industry` | VARCHAR | USAJobs: hiring department; hiring agency when the department is missing or generic ("Other Agencies and Independent Organizations"). |
| `location` | VARCHAR | First location as "City, State", plus "(+N more)" |
| `posted_date` | DATE | Date the posting opened |
| `fetched_at` | TIMESTAMP | UTC time the source response was fetched (from the raw cache, so stable across re-runs) |
| `company` | VARCHAR | Hiring organization (USAJobs: hiring agency) |
| `duties` | VARCHAR | **Task-side text** (`FIELD_FOR_KIND['task']`). One duty per line. Masked. |
| `qualifications` | VARCHAR | **Skill-side text** (`FIELD_FOR_KIND['skill']`). HTML stripped and masked, otherwise uncleaned (see Section B notes). |
| `duties_hash` | VARCHAR | SHA-256 (16 hex) of duties lowercased with punctuation removed. Equal hash = repost with the same duties. |
| `is_usable` | BOOLEAN | False when duties are missing, shorter than `usajobs.min_duties_chars` (200), or the posting takes no applications. |
| `unusable_reason` | VARCHAR | `no_text`, `no_duties`, `short_duties`, `viewing_only`, `public_notice`; NULL when usable. `public_notice` rows can still be sampled (see rules below). |
| `source_id` | VARCHAR | USAJobs control number |
| `occ_series_code` | VARCHAR | The configured series the posting was **sampled under**. Not `job_categories[0]`: USAJobs lists series in arbitrary order. |
| `occ_series_name` | VARCHAR | From `usajobs_occ_series` |
| `job_categories` | JSON | Every series code on the posting. Interdisciplinary postings carry several. |
| `duties_source` | VARCHAR | `majorDutiesList` (split on `\|`) or `duties` (HTML fallback) |
| `position_status` | VARCHAR | e.g. Applications under review, Job canceled, Candidate selected. Canceled postings are kept. |
| `apply_online_disabled` | BOOLEAN | USAJobs `disableAppyOnline`. Not the same as viewing-only; kept for reference. |

**Deprecated:** `job_description`, `job_requirements`, `required_qual`, `year`, `is_it`
are left over from the retired Armenia prototype and are NULL for USAJobs rows.
Proposed: drop them once no code reads them (the archived Armenia loader is the only writer).

**Rules for downstream stages:**
- Sample only eligible rows: `is_usable`, plus `public_notice` rows when
  `usajobs.include_public_notice` is true (currently **true**: notices take no
  applications but their duties describe real work). Public notices keep
  `is_usable = false` and their reason either way. Use `db.eligible_sql(cfg)` so every
  sampler applies the same rule.
- Take one row per `duties_hash` so reposts are not counted twice.
- Balance by `occ_series_code`. A posting appears under exactly one series.

## statements

One row per extracted statement (`src/db.py: ensure_statements_table`).

| Column | Meaning |
|---|---|
| `statement_id` | 16-hex hash of posting, kind, extractor, prompt version and text |
| `posting_id` | FK → `postings.posting_id` |
| `text` | The statement |
| `kind` | `task` (Section A) or `skill` (Section B) |
| `extractor`, `model`, `prompt_version` | Which run produced it (`rules` / `rules-v1`, `llm` / `v1`, …) |
| `source_field` | Posting column it came from (`duties`, `qualifications`, `raw_text`) |
| `evidence` | Short source phrase (LLM extractor only) |
| `created_at` | UTC write time |

## statement_embeddings

One vector per statement and model (`src/topics/embed.py`). Statements with the same
normalized text (lowercased, punctuation stripped, whitespace collapsed) form one
clustering unit and share one vector: the embedding of the original text of the unit's
lowest `statement_id`.

| Column | Meaning |
|---|---|
| `statement_id` | FK → `statements.statement_id` |
| `model` | e.g. `sentence-transformers/all-MiniLM-L6-v2` |
| `text_hash` | 16-hex SHA-256 of the normalized text; equal hash = same clustering unit. Rows whose hash no longer matches the current normalization are re-embedded. |
| `embedding` | FLOAT[], unit length |
| `created_at` | UTC write time |

Primary key `(statement_id, model)`. Re-runs only embed statements that have no row yet.

## topics

One row per topic per stored clustering run. Two kinds of run are stored:
- **Sprint 3 chosen runs** (`src/topics/finalize.py`): one per method, named in
  `topics.chosen`. Every candidate run's metrics are in `reports/sprint3_sweep.csv`.
- **Sprint 4 seed-stability runs** (`src/topics/seed_stability.py`): `{base_run_id}_seeds{N}`,
  plus `_stop` when the agency stoplist was applied to names. These hold the topics of the
  reference UMAP seed among N refits of the chosen HDBSCAN run. `params` adds `base_run_id`,
  `umap_seeds`, `reference_seed`, `reference_rule`, `reference_rationale`,
  `reference_scores` (both scores per seed), `min_jaccard`, `min_frac` and `agency_stoplist`,
  and `random_state` is the reference seed. Per-topic persistence is in `topic_persistence`.

| Column | Meaning |
|---|---|
| `topic_id` | `{run_id}:{nnn}`, unique across runs |
| `run_id` | Run name built from its parameters, e.g. `rules-v2_hdbscan_u10n15_mcs10_ms5`, `rules-v2_kmeans_raw_k50` |
| `method` | `hdbscan` or `kmeans` |
| `params` | JSON with everything needed to reproduce the run: statement filter, embedding model, UMAP settings, method settings, random state, secondary threshold |
| `name` | Top c-TF-IDF keywords (placeholder) for Sprint 3 runs and non-persistent topics. For the persistent topics of `topics.labels.run`: a verb-first activity name (3–7 words) written by `src/topics/label_topics.py --apply`, the human-corrected name if given, else the LLM draft. Drafts, keywords and review verdicts are in `reports/sprint4_topic_labels.csv`. |
| `description` | NULL except for the persistent topics of `topics.labels.run`: a one-sentence description of the activity, set the same way as `name`. |
| `size` | Number of statements whose **primary** topic this is, counting every copy of a repeated text |
| `centroid` | FLOAT[], unit-length mean of the members' embeddings (unique texts, original embedding space) |
| `created_at` | UTC write time |

Clustering runs on **unique texts**. Membership is then copied to every statement that
shares the text, so templated duties repeated across postings don't inflate cluster
density.

## topic_membership

| Column | Meaning |
|---|---|
| `statement_id` | FK → `statements.statement_id` |
| `topic_id` | FK → `topics.topic_id` |
| `run_id` | Same as the topic's run |
| `strength` | K-means: cosine similarity to the topic centroid. HDBSCAN: soft membership probability (`all_points_membership_vectors`). Only comparable within a method. |
| `is_primary` | True for the statement's main topic: the HDBSCAN hard label, or the K-means label. For K-means on UMAP with `reassign_to_raw_centroids`, that is the nearest raw-space centroid after one reassignment step (recorded in `topics.params`). |

Primary key `(statement_id, topic_id, run_id)`. Every assigned statement has exactly one
primary row per run. It may also have **one** secondary row (`is_primary = false`) when
its second-best topic is close to the primary. The threshold is recorded in `topics.params`:
- K-means: cosine gap (best minus second-best centroid similarity) ≤ threshold.
- HDBSCAN: second-best / primary membership probability ≥ threshold.

**HDBSCAN noise points get no membership row.** The noise share is reported separately
(sweep CSV and finalize summary).

Seed-stability runs store **primary rows only** (no secondaries). `strength` is the
HDBSCAN soft membership of the reference seed's fit.

## topic_persistence

One row per topic of a seed-stability run (`src/topics/seed_stability.py`). Topics are
matched across the N UMAP seeds by Jaccard overlap of statement-ID sets (noise is in no
topic). Each reference topic takes its best match in every other seed.

| Column | Meaning |
|---|---|
| `topic_id` | PK, FK → `topics.topic_id` |
| `run_id` | The seed-stability run |
| `persistence` | Share of the other N−1 seeds where the best-match Jaccard ≥ `min_jaccard` |
| `persistent` | `persistence ≥ min_frac` (thresholds recorded in `topics.params`) |
| `mean_best_jaccard`, `min_best_jaccard` | Best-match Jaccard over the other seeds |
| `n_other_runs` | N−1 |
| `created_at` | UTC write time |

Per-seed best-match Jaccards are in `reports/sprint4_seed_stability.csv`, and the threshold
sensitivity grid is in `reports/sprint4_seed_sensitivity.csv`. Unit-level labels for every
seed and the reference seed's soft-membership matrix are cached in
`data/cache/topics/seed_stability/<key>/` (`meta.json` describes the files) for the
noise-fallback step.

## persistent_topics (view)

`topics` joined to `topic_persistence`, keeping `persistent = true`. It adds the
`persistence`, `mean_best_jaccard`, `min_best_jaccard` and `n_other_runs` columns.
This view lists the persistent topics, filtered by `run_id` because it spans every
seed-stability run. The **final Sprint 4 leaf set** also includes provisional leaves, so use
`topic_nodes` (level 1) for it, and `hierarchy_leaf_membership` for leaf membership.

## topic_fallback

One row per **pool statement** of a seed-stability run (`src/topics/fallback.py`), assigned
or not. The pool is the statements that are HDBSCAN noise in the reference seed or that sit in
a non-persistent topic. Each pool statement is compared by cosine (stored MiniLM embeddings)
with the stored centroids of the run's persistent topics. Those centroids are core members
only and are never recomputed.

| Column | Meaning |
|---|---|
| `statement_id`, `run_id` | PK |
| `source` | `noise` or `non_persistent` |
| `original_topic_id` | The statement's non-persistent topic; NULL for noise |
| `top1_topic_id`, `top1_cosine`, `top2_topic_id`, `top2_cosine`, `margin` | Best and second-best persistent topic by cosine; `margin = top1 − top2` |
| `threshold`, `core_percentile`, `min_margin` | Settings applied. `threshold` is the `core_percentile`-th percentile of core members' cosine to their own centroid (unique texts, global) |
| `assigned` | `top1_cosine ≥ threshold AND margin ≥ min_margin` |
| `soft_topic_id`, `soft_prob` | Comparison only: argmax of the reference seed's HDBSCAN soft membership over persistent topics. NULL when every persistent topic has 0 soft membership, which is common for non-persistent members |
| `params` | JSON: settings plus the rationale for `min_margin` |
| `created_at` | UTC write time |

Cosines and margins are stored for every pool statement, so other settings can be derived
later without rerunning (see `reports/sprint4_fallback_sensitivity.csv`). `topics.size` and
`topics.centroid` are **not** updated with fallback members.

## persistent_membership (view)

Membership of the persistent topics (core + fallback). It is superseded for downstream use
by `hierarchy_leaf_membership`, which adds the provisional leaves. Core rows are the
`topic_membership` primary rows whose topic is in `persistent_topics`. Fallback rows are the `topic_fallback` rows with
`assigned = true`. Each statement appears at most once per run.

| Column | Meaning |
|---|---|
| `statement_id`, `topic_id`, `run_id` | As in `topic_membership` |
| `strength` | Core: HDBSCAN soft membership. Fallback: cosine to the topic centroid |
| `membership` | `core` or `fallback` |
| `strength_kind` | `hdbscan_soft` or `cosine`. Strengths are **not comparable** across kinds |

Statements in neither are unassigned. They are in `topic_fallback` with `assigned = false`.

## topic_nodes

Every node of the topic hierarchy (`src/topics/hierarchy.py`): leaves (level 1), L2 parents
and L3 parents. **One hierarchy per run.** A rewrite replaces all of that run's rows. The
current one is `rules-v2_hdbscan_u10n30_mcs10_ms1_seeds10_ward_L2-12_L3-5`: Ward linkage,
46 leaves (43 persistent + 3 provisional), 12 L2 parents and 5 L3 parents.

| Column | Meaning |
|---|---|
| `node_id` | PK. Leaves: the `topics.topic_id`. Parents: `{hierarchy_id}:L2-{nn}` / `{hierarchy_id}:L3-{n}` |
| `hierarchy_id` | `{run_id}_{avg\|ward}_L2-{k}_L3-{k}` |
| `run_id`, `method` | Topic run; linkage method |
| `level` | 1 = leaf, 2, 3 |
| `topic_id` | Leaves only |
| `provisional` | True for provisional leaves: non-persistent topics with ≥ 25 statements and ≤ 20% assigned by the fallback (031, 032, 056). False for persistent leaves and all parents |
| `name` | Leaves: the stored topic name. Parents: **placeholder**, c-TF-IDF top 5 over the parent's unique texts with the agency stoplist. Final names come from manual review |
| `size` | Statements in `hierarchy_leaf_membership` under the node |
| `n_children` | Direct children (0 for leaves) |
| `centroid` | Leaves: stored topic centroid. Parents: size-weighted mean of child centroids, re-normalized |
| `params` | JSON: method, cut sizes, provisional rule, parent-naming rule and stoplist |
| `created_at` | UTC write time |

Parents are **not** stored in `topics`. Existing readers take every `topics` row of a run and
parse topic numbers from `topic_id`.

## topic_hierarchy

One edge per child. PK `(hierarchy_id, child_id)`. L2 and L3 are cuts of the same dendrogram
over leaf centroids, so they nest.

| Column | Meaning |
|---|---|
| `parent_id`, `child_id` | FK → `topic_nodes.node_id` |
| `level` | The parent's level (2 or 3) |
| `method` | `ward` or `average` |
| `merge_distance` | Dendrogram height of the parent's subtree: its highest internal merge, in the method's units (Ward distance or cosine); 0 for a one-child parent |
| `run_id`, `hierarchy_id` | As in `topic_nodes` |

## hierarchy_leaf_membership (view)

**The final leaf membership for Sprint 4.** Downstream evaluation, naming and reporting
should read it. It contains:
- `persistent_membership` (core + fallback rows);
- plus every primary `topic_membership` row of the provisional leaves in `topic_nodes`
  (`membership = 'provisional'`, `strength_kind = 'hdbscan_soft'`);
- minus fallback rows for statements that belong to a provisional leaf. Provisional topics
  keep all their members. 15 such rows are excluded for the current run, and `topic_fallback`
  is unchanged.

Same columns as `persistent_membership`. Each statement appears at most once per run, and
every `topic_id` is a level-1 node. Current run: 1,561 core + 356 fallback + 117 provisional
= 2,034 statements.

## Sprint 5 mapping tables (`src/mapping/`)

Conventions for every table in this group:
- Leaves are identified by **`leaf`**, the 3-digit leaf ID as a string (`'004'`), the same
  as `reports/sprint4_onet_final_leaves.csv` and `demo/data/taxonomy.json`. They are not
  identified by the full `topic_id`.
- Every row carries **`hierarchy_id`**, the `topic_nodes` hierarchy its leaves belong to (one
  constant value). Readers should assert it matches the current `topic_nodes` hierarchy.

### statement_onet_match

The nearest O*NET task statement (top 1, cosine) for every statement in
`hierarchy_leaf_membership` (`python -m src.mapping.onet_match`). Each write replaces the
whole table.

| Column | Meaning |
|---|---|
| `statement_id` | PK, FK → `statements.statement_id` |
| `leaf` | The statement's leaf in `hierarchy_leaf_membership` (`'004'`) |
| `hierarchy_id` | Constant: the current `topic_nodes` hierarchy |
| `onet_task_id` | BIGINT, FK → `onet_tasks.task_id` |
| `onet_soc_code` | The matched task's occupation, FK → `onet_occupations.onet_soc_code` |
| `cosine` | Cosine between the statement and the task embeddings, both unit length |
| `model` | Embedding model (`topics.model`, MiniLM) |
| `created_at` | UTC write time |

The method is the same as `src/topics/onet_eval_final.py`:
- the same model, with O*NET tasks embedded in batches of 128 and normalized;
- the same task set. DB `onet_tasks` is checked against the eval's Excel set, and they are
  currently identical: 18,838 tasks.

Task embeddings are cached in `data/cache/mapping/`, keyed by the model and the task texts.
A write is refused unless the share of **all** embedded statements with cosine ≥ 0.5
reproduces the eval's `recognised_share` (0.9621) to 4 decimals. The cosine cut-off is
`mapping.min_sim`. Check report: `reports/sprint5_onet_match_check.md`.

### task_skill_signals

The raw signals for the task–skill affinity (`python -m src.mapping.signals`): one row per
(leaf, O*NET skill), so 46 × 35 = 1,610 rows. PK `(leaf, element_id)`. Each write replaces
the whole table. The skills are the 35 `ONET_SKILLS` (`src/initiatives/common.py`).

| Column | Meaning |
|---|---|
| `leaf`, `hierarchy_id` | As above |
| `skill`, `element_id` | O*NET skill name, exactly as in `ONET_SKILLS`, and its element ID (`2.A.2.a`) |
| `semantic` | Cosine between the leaf centroid and the skill text. The centroid is the unit-length mean of all the leaf's `hierarchy_leaf_membership` statements, including core, fallback and provisional. The skill text is "Name: definition" from `Content Model Reference.xlsx`. Same MiniLM model |
| `prior` | O*NET importance of the skill in the occupations the leaf's statements match (`statement_onet_match`). It is the mean of centred IM, weighted by each occupation's match weight. NULL when `prior_weight_rated` < `mapping.prior_min_weight` |
| `prior_weight_rated` | The gate: the sum of match weights w = max(0, cosine − `mapping.min_sim`) over the leaf's statements matched to occupations **rated** on the skill |
| `prior_weight_total` | The same sum over **all** the leaf's statements, including occupations without ratings |
| `cooc` | Co-occurrence signal. **NULL for Sprint 5**: dropped by the pre-registered stop rule, because posting-skill tags were judged only 39% / 24% precise against the ≥ 60% required (`reports/sprint5_cooc_decision.md`) |
| `prior_evidence` | The top 2 rated occupations by match weight, with their share of the leaf's total weight. For a NULL prior, it gives the reason |
| `created_at` | UTC write time |

**Prior details:**
- IM ratings come from `onet_skills` with `scale_id = 'IM'`, excluding `recommend_suppress = 'Y'`
  and `not_relevant = 'Y'`. That filter currently removes 0 rows.
- Each skill is centred on its mean IM across the 910 rated occupations, so 0 means average
  importance and positive means more important than usual.
- Every rated occupation has all 35 IM ratings, so `prior_weight_rated` is the same for all 35
  skills of a leaf.

**Current run:**
- Leaf 000 has a NULL prior: its rated weight is 0.29.
- The cut-off of 0.5 sits in the gap between 000 (0.29) and 015 (0.74), the two lowest leaves.

Check report: `reports/sprint5_signals_check.md`.

### task_skill_map

The task–skill affinity table (`python -m src.mapping.affinity`): one row per (task, O*NET
skill), so 46 × 35 = 1,610 rows. PK `(task_id, skill)`. Each write replaces the whole table.

It is also written as the hand-off file **`demo/data/task_skill_map.csv`**, which
`demo/app.py`, `src/initiatives/evaluate_mapping.py` and `src/report/build_eval_xlsx.py` read.
The CSV has exactly the columns `task_id, skill, score, evidence`, UTF-8 encoded. The DB table
adds `hierarchy_id`, `weights_version` and `created_at`.

| Column | Meaning |
|---|---|
| `task_id` | **The same 3-digit leaf ID as `leaf`** in `statement_onet_match` and `task_skill_signals` (`'004'`). It is named `task_id` here to match the CSV that the Sprint 5 consumers read |
| `skill` | O*NET skill name, exactly as in `ONET_SKILLS` |
| `score` | Affinity in [0, 1], rounded to 4 decimals (see below) |
| `evidence` | Text: raw and centred semantic with its percentile (`pct`, under `normalize: global`) or per-leaf `norm`; the prior in centred-IM units, with the leaf's top 2 rated occupations by match weight (title, SOC, contributing statements); cooc; and any weight renormalisation |
| `hierarchy_id` | DB only: the current `topic_nodes` hierarchy |
| `weights_version` | DB only: `<mapping.weights_label>\|semantic=…,prior=…,cooc=…\|center=…\|normalize=…`, currently `tuned-v1\|semantic=0.5,prior=0.5,cooc=0\|center=per_skill\|normalize=global` (it replaces `untuned-v0`, which had the same weights; see below) |
| `created_at` | DB only: UTC write time |

**How the score is built:**
1. Semantic is centred per skill (minus that skill's mean over the 46 leaves;
   `mapping.semantic_center`).
2. Each signal is normalised to [0, 1] (`mapping.normalize`):
   - **`global`** (written): the percentile rank of the signal across all its non-NULL rows,
     over all 46 leaves × 35 skills (ties averaged);
   - `per_leaf` (ablation only): min-max within each leaf across its 35 skills.
3. score = Σ weight × normalised signal over the signals that are present, with the weights
   renormalised over them (`mapping.weights`: semantic 0.5, prior 0.5, cooc 0). The weights
   are **tuned-v1**, from `python -m src.mapping.tune` on the 10 dev initiatives. Tuning chose
   the same 0.5 / 0.5 at top-7 as untuned-v0, tied with 0.6 / 0.4; see `reports/sprint5_tuning.md`.
   Leaf 000 has no prior, so it is scored on semantic alone, and its evidence says so.
4. Under `global`, scores are comparable **across** tasks: a task with weak evidence keeps
   low scores (leaf 000's best skill is 0.35). Under `per_leaf`, every task's best skill
   scores near 1, however weak its evidence.

**Asserted before every write:**
- exactly 46 × 35 rows, with unique `(task_id, skill)`;
- every `task_id` is 3 characters and a current leaf ID;
- every `skill` is in `ONET_SKILLS`;
- every score is finite.

The CSV is read back after writing. Check report: `reports/sprint5_affinity_check.md`.

## Notes for Section B (skills)

`qualifications` holds USAJobs `requirementsQualifications` with HTML stripped and
emails/phones masked. **No skill-side boilerplate cleaning has been done.** Expect:
- Equal-opportunity and eligibility text, e.g. "Hiring decisions will not be based on race, sex, color, religion, or national origin", "Who May Apply: US Citizens".
- Long generic blocks on how experience is evaluated, time-in-grade, part-time
  experience and volunteer work. These are often thousands of characters; the median
  field is far longer than the duties.
- Education and degree equivalency text, which is also in the `Education:` section of `raw_text`.

Section B should filter or segment this before skill extraction.
