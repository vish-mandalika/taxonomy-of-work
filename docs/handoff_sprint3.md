# Sprint 3 handoff

## Branches
- **`sprint3-usajobs-corpus`** (PR open): USAJobs Historic JOA loader, postings schema,
  data contract, and the public-notice eligibility rule.
- **`sprint3-extraction`**: extraction sample v1, rule extractor rules-v2, and the
  clustering code (`src/topics/`) with its reports.
  - It is **stacked on the corpus branch** (branched from its tip, `e062ebb`).
  - Merge the corpus PR first, then open the extraction PR against `master`.

## Reproduce
`data/taxonomy.duckdb` and all API caches are gitignored, so each teammate builds their own.
- Setup: `pip install -r requirements.txt`. This pulls in torch for CPU, and the first
  embedding run downloads the model (about 90 MB).
- Run everything from the repo root.

| # | Command | Config keys |
|---|---|---|
| 1 | `python -m src.ingest.load_usajobs_codelist` (series names; step 2 needs it) | none |
| 2 | `python -m src.ingest.load_usajobs` | `usajobs:` `open_date_start/end`, `series`, `max_per_series`, `seed`, `min_duties_chars`, `text_workers`, `request_delay_s`, `max_retries`, `raw_dir` |
| 3 | `python -m src.sample_extraction` | `extraction_sample:` `size`, `seed`, `out`; eligibility comes from `usajobs.include_public_notice` |
| 4 | `python -m src.extract_rules --ids-file data/samples/extraction_sample_v1.csv` | `kind`, `rules.prompt_version` |
| 5 | `python -m src.topics.embed` (`--refresh` redoes all) | `topics.input`, `topics.model`, `topics.batch_size` |
| 6 | `python -m src.topics.sweep` | `topics.umap`, `.hdbscan`, `.kmeans`, `.stability`, `.selection`, `.random_state`, `.sweep_report`, `.shortlist_report` |
| 7 | `python -m src.topics.finalize --scores`, then `python -m src.topics.finalize` | `topics.chosen`, `.secondary`, `.kmeans.reassign_to_raw_centroids`, `.top_keywords`, `.final_report` |

Notes:
- **Step 2:** a first run with an empty `data/raw/usajobs/` makes about 2,700 API calls and
  takes roughly an hour. Re-runs read the cache.
- **Step 3 is optional:** the sample is committed (`data/samples/extraction_sample_v1.csv`).
- **Exact numbers may differ.** Packages aren't pinned, and UMAP is sensitive (see
  Limitations). The runs here used numpy 2.4.6, umap-learn 0.5.12, hdbscan 0.8.44,
  scikit-learn 1.9.1, sentence-transformers 6.2.0 and torch 2.14.1.

## Versions to use
- **Statements:** `extractor = 'rules'`, `prompt_version = 'rules-v2'`, `kind = 'task'`.
  The `rules-v1` rows stay in `statements` for comparison only.
- **Topic runs:** `rules-v2_hdbscan_u10n30_mcs10_ms1` (76 topics) and
  `rules-v2_kmeans_u10n15_k80` (80 topics). Filter `topics` and `topic_membership` on
  `run_id`.
- Topic `name` is a c-TF-IDF keyword placeholder, and `description` is NULL. Both are
  Sprint 4's job.

## Gold set
1. **Draw the sets:** `python -m src.sample_gold`. It draws 100 gold postings plus 20 dev
   postings, with 15 postings labeled by everyone, using seed 42 (`gold:` in config). It
   only uses eligible postings (`db.eligible_sql`).
   - Stratification is by source and text length. With USAJobs as the only source, that
     means length only. Check the series mix before labeling.
2. **Label by hand, from the posting text alone.** Don't look at extractor output first,
   or the labels will drift toward what the rules produce.
   - Follow the rules in `extract_llm.py` PROMPTS: one atomic task per line, written as an
     imperative verb phrase.
   - Write labels to `data/gold/labels.csv` (`posting_id, labeler, text`). For the shared
     postings, add the agreed version as `labeler = final`.
   - Check agreement with `python -m src.evaluate --agreement`.
3. **Score rules-v2 against rules-v1.** v1 rows exist only for the extraction sample, so
   run the extractor on the gold postings once per version (set `rules.prompt_version`),
   then score both:
   ```
   python -m src.extract_rules --ids-file data/gold/gold_postings.csv
   python -m src.evaluate --extractor rules --prompt-version rules-v2
   python -m src.evaluate --extractor rules --prompt-version rules-v1
   ```
   Tune only on the dev set, never on gold.

## Known limitations
Details are in `reports/sprint3_summary.md`.
- **Narrative prose isn't extracted.** Duties written as prose ("The Office is seeking…")
  yield no statements, so Attorney (0905) is underrepresented: 7 of its 27 sampled
  postings produce none.
- **Multi-task statements aren't split.** About 39% of rules-v2 statements have 2+ verbs
  ("Develop and implement X", "…and recommends Y"). Recall and precision against atomic
  gold labels will suffer.
- **Agency vocabulary.** About 10–12% of topics lead with agency or program terms (*dea*,
  *ihsc*, *veterans*, *army*, *gsa / mwr*), so those topics partly reflect the employer
  rather than the work.
- **HDBSCAN noise.** 713 statements (23.9%) have no HDBSCAN topic. K-means covers all of
  them.
- **Fragility.** Selection is sensitive to small changes: removing 3 of 2,658 points
  changed both silhouette-based rule picks, and the UMAP-seed ARI is only about 0.69–0.74.
  The final runs were chosen on stability and granularity, not silhouette rank.

## Suggested Sprint 4 starting point
Before naming or arranging any topics, **find the topics that persist**:
- refit both chosen runs under several UMAP seeds (and HDBSCAN subsamples);
- match topics across refits and across the two methods (centroid cosine or member overlap);
- keep the ones that reappear consistently as leaf candidates.

Label and build the hierarchy on that stable core. Treat one-run topics as provisional, and
attach HDBSCAN noise to the nearest persistent topic.
