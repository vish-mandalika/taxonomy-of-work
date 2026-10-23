# Sprint 3: task-statement clustering summary

**Input.** 2,983 `rules-v2` task statements from `extraction_sample_v1` (500 postings, 18
occupational series).
- Statements are grouped into **2,655 unique texts** (lowercased, punctuation stripped,
  whitespace collapsed).
- Each text is embedded once with `all-MiniLM-L6-v2`, from the original text of the
  statement with the lowest `statement_id`. Vectors are unit length.
- Every copy of a text gets the same topic rows. Topic sizes count all copies.

**Pipeline.** `python -m src.topics.embed`, then `sweep`, then `finalize`. Settings are in
`config.yaml` (`topics:`). Sweep metrics are in `sprint3_sweep.csv`, the shortlist in
`sprint3_shortlist.md`, and final metrics in `sprint3_final_metrics.csv`. Tables:
`statement_embeddings`, `topics`, `topic_membership` (see `docs/data_contract.md`).

## Final runs

| | HDBSCAN `rules-v2_hdbscan_u10n30_mcs10_ms1` | K-means `rules-v2_kmeans_u10n15_k80` |
|---|---:|---:|
| Space | UMAP 10-d, n_neighbors 30 | UMAP 10-d, n_neighbors 15, then reassigned to nearest raw centroid |
| Topics | 76 | 80 |
| Assigned statements | 2,270 | 2,983 |
| Noise (no topic) | 713 statements (23.9%); 642 texts (24.2%) | 0 |
| Largest topic | 6.1% of assigned statements | 4.0% |
| Median topic size | 18 statements | 35 statements |
| Silhouette (cosine, raw space, noise excluded) | 0.077 | 0.072 |
| Stability: mean pairwise ARI (min) | 0.744 (0.692), 3 subsamples of 80% | 0.714 (0.699), 3 init seeds |
| UMAP-seed ARI, 3 seeds (min) | 0.735 (0.592) | 0.689 (0.662) |
| Texts moved by raw-centroid reassignment | (not reassigned) | 332 (12.5%) |
| Assigned texts closer to another topic's centroid | 133 (6.6%) | 90 (3.4%) after reassignment; 332 (12.5%) before |
| Secondary threshold | 2nd/primary soft membership ≥ 0.65 | cosine gap ≤ 0.025 |
| Statements with a secondary topic | 315 (13.9% of assigned) | 388 (13.0%) |
| Secondary rate: multi-verb vs single-verb | 13.7% vs 14.0% | 14.2% vs 12.3% |
| Membership rows | 2,585 | 3,371 |

All metrics are measured on the labels as stored. For K-means that means after reassignment,
which raised silhouette (0.056 → 0.072) and lowered stability (0.772 → 0.714) compared with
the sweep's pre-reassignment figures.

**How the runs were chosen.**
- Both pass every filter: stability ≥ 0.6, largest topic ≤ 20%, 15–100 topics, HDBSCAN
  noise ≤ 30%.
- They were picked for **stability and granularity**, not silhouette rank (see "Silhouette
  fragility" below):
  - fine-grained leaf topics, because Sprint 4 builds the hierarchy above them;
  - similar topic counts (76 vs 80), so the two methods can be compared fairly.
- **K-means k = 80 is the top of the swept range (20–80).** It was not extended, to keep
  the count comparable with HDBSCAN. Finer K-means solutions are unexplored.

**Secondary topics.**
- Neither score distribution has a natural break:
  - K-means gaps have a single peak around 0.08;
  - HDBSCAN ratios are about half near 0, then spread flat from 0.1 to 0.9.
- Both thresholds were set near the top 14% of ambiguity.
- Multi-verb statements (approximate 2+ verb heuristic) get secondaries at about the same
  rate as single-verb ones. HDBSCAN shows no difference; K-means is about 2 points higher.
  So secondary membership is not mainly picking up multi-task statements.

## Known issues for Sprint 4

### 1. Agency-vocabulary topics
c-TF-IDF keywords (and probably the clusters themselves) partly reflect **who the employer
is**, not **what the work is**.
- **HDBSCAN:** 14 of 76 topics (235 statements, 10.4%) have agency, program or military
  terms among their top-5 keywords, e.g. *dea*, *ihsc*, *veteran(s)*, *amc*, *mwr*,
  *army / commanders / military*, *uscis*, *oig / daeo / hud*, *nls*, *cy program*.
- **K-means:** 13 of 80 topics (346 statements, 11.6%), e.g. *treasury*, *wings*,
  *gsa / mwr*, *army / air force / reserve*, *veteran(s)*.
- The term list was compiled by hand from the keywords, so these counts are a floor.
- Options for Sprint 4:
  - an agency/acronym stoplist for c-TF-IDF;
  - masking organization names before embedding;
  - judging these topics by their member statements rather than their keywords when
    building the hierarchy.

### 2. HDBSCAN noise
**713 statements (23.9%) have no HDBSCAN topic.** This run was at 28% noise in the first
sweep, before dedup on normalized text; the final figure is 23.9%. The K-means run covers
every statement.
- If Sprint 4 builds the hierarchy from HDBSCAN, these statements need a fallback, e.g.
  the nearest topic centroid or the K-means topic.
- Otherwise about a quarter of the corpus drops out of the taxonomy.
- Noise is also why HDBSCAN silhouette looks better: it is computed on assigned points
  only, so noisier runs score higher.

### 3. UMAP-seed sensitivity
Changing only the UMAP seed (3 seeds, same data) gives:
- HDBSCAN: mean ARI 0.735, minimum 0.592;
- K-means: mean ARI 0.689, minimum 0.662.

Roughly a quarter to a third of the pairwise co-assignments change with the seed. The topic
structure is moderately stable, but individual statement-to-topic assignments shouldn't be
treated as fixed. Sprint 4 could check whether the hierarchy holds up across seeds, or build
consensus clusters over several seeds.

### 4. Silhouette fragility
The selection rule (filters, then best silhouette, ties within 0.005 go to more clusters)
was run on three variants of the same data:

| Sweep | Units / embedding input | HDBSCAN rule pick | K-means rule pick | Accepted HDBSCAN run (clusters, sil., ARI) | Accepted K-means run (sil., ARI) |
|---|---|---|---|---|---|
| 1 | 2,658 units, exact-text dedup; original text | `u10n30_mcs10_ms1` (81, 0.090) | `u10n15_k80` (0.057) | 81, 0.090, 0.86 | 0.057, 0.81 |
| 2 | 2,655 units, punctuation-stripped dedup; **stripped text embedded** | `u5n30_mcs10_ms5` (43, 0.091) | `u5n30_k50` (0.058) | 67, 0.061, 0.78 | 0.057, 0.78 |
| 3 (final) | 2,655 units, punctuation-stripped dedup; original text | `u5n15_mcs10_ms1` (88, 0.088) | `u10n30_k50` (0.059) | 76, 0.077, 0.74 | 0.056, 0.77 |

- **Sweeps 1 and 3 use identical vectors for every text except 3 merged units.** The model's
  tokenizer lowercases, so the earlier lowercased input embeds the same as the original
  text; this was checked directly.
- Removing those 3 points out of 2,658 still changed both rule picks and moved the accepted
  HDBSCAN run from 81 to 76 topics, because UMAP's layout shifts with tiny changes to its
  input.
- Sweep 2 shows the same effect from a larger change: the model input for 2,007 statements
  changed.
- **Silhouette is a weak signal here.** Every run scores between 0.05 and 0.11, and the
  leading runs differ by about 0.005. That's smaller than the run-to-run noise from UMAP.

The final runs were therefore chosen on stability and granularity. The accepted runs passed
the filters in all three sweeps. In the final sweep, the HDBSCAN topic count was within 15%
of the first sweep (76 vs 81); in sweep 2 it was 67 (−17%).

For Sprint 4:
- don't re-rank runs by silhouette after small data changes;
- if re-selection is needed, prefer stability-based or consensus criteria.

### Smaller items
- **Wording variants still form separate units**, e.g. "set and adjust priorities" vs
  "setting and adjusting priorities". Normalization only removes case and punctuation.
- **HDBSCAN soft memberships sometimes disagree with the hard label.**
  - For 122 assigned texts, the second-best soft membership is higher than that of the
    assigned topic.
  - Some primary strengths are close to 0 (minimum 0.004).
  - `strength` is only comparable within a method.
- **Both runs have a filler topic** ("Perform other duties (as) assigned"), as expected,
  since filler statements were kept.
- **One HDBSCAN grid point duplicates another:** with `min_cluster_size` 5,
  `min_samples=null` is the same as `min_samples=5`.
