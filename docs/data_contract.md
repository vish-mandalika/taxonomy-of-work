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

One row per topic per clustering run (`src/topics/finalize.py`). Only the chosen
run per method is stored. Every candidate run's metrics are in `reports/sprint3_sweep.csv`.

| Column | Meaning |
|---|---|
| `topic_id` | `{run_id}:{nnn}`, unique across runs |
| `run_id` | Run name built from its parameters, e.g. `rules-v2_hdbscan_u10n15_mcs10_ms5`, `rules-v2_kmeans_raw_k50` |
| `method` | `hdbscan` or `kmeans` |
| `params` | JSON with everything needed to reproduce the run: statement filter, embedding model, UMAP settings, method settings, random state, secondary threshold |
| `name` | **Placeholder:** top c-TF-IDF keywords (unigrams + bigrams), computed over the topic's unique texts. Real names come in Sprint 4. |
| `description` | NULL until Sprint 4 |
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

## Notes for Section B (skills)

`qualifications` holds USAJobs `requirementsQualifications` with HTML stripped and
emails/phones masked. **No skill-side boilerplate cleaning has been done.** Expect:
- Equal-opportunity and eligibility text, e.g. "Hiring decisions will not be based on race, sex, color, religion, or national origin", "Who May Apply: US Citizens".
- Long generic blocks on how experience is evaluated, time-in-grade, part-time
  experience and volunteer work. These are often thousands of characters; the median
  field is far longer than the duties.
- Education and degree equivalency text, which is also in the `Education:` section of `raw_text`.

Section B should filter or segment this before skill extraction.
