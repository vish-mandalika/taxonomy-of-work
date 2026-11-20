# Sprint 5: tuning the task-skill affinity weights

- Hierarchy `rules-v2_hdbscan_u10n30_mcs10_ms1_seeds10_ward_L2-12_L3-5`; signals `task_skill_signals` (semantic, centred O*NET prior; cooc NULL).
- Tasks per initiative: matcher chosen on dev (`llm_pick`). Skills: Abhi's `evaluate_mapping.skill_predictions` (top n by summed affinity), scored with `map_tasks.mean_prf` (micro F1 against each labeler separately, averaged). Gold: labelers Labeler A & Labeler B, scored separately and averaged (not adjudicated).
- Tuned on the 10 dev initiatives only; the test set is scored once (`--test`).
- Setting held fixed in the grid: normalize `global`, semantic_center `per_skill`.

## Chosen

- **semantic 0.5 / prior 0.5, top-7**: dev F1 **0.396** (P 0.321, R 0.527). Ties -> semantic weight closest to 0.5, then smaller n.
- Mean gold skills per initiative next to n = 7:

| labeler | mean gold skills / initiative (dev) | (test) |
|---|---|---|
| Labeler A | 5.0 | 5.0 |
| Labeler B | 3.3 | 3.5 |

## v0 reproduction

- Abhi's v0 (reports/sprint5_eval_summary.csv): dev 0.395 / test 0.282 at top-7.
- Current table, semantic 0.5, through Abhi's rounding path: dev 0.395; best n on dev 7. **Reproduced: yes** (test 0.282 is cited).

## Dev grid (F1)

Rows: semantic weight (prior = 1 - w). Columns: top-n. Bold: chosen.

| semantic w \ n | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|
| 0.0 | 0.285 | 0.274 | 0.298 | 0.300 | 0.338 | 0.351 | 0.356 | 0.359 | 0.341 |
| 0.1 | 0.304 | 0.314 | 0.321 | 0.308 | 0.298 | 0.351 | 0.371 | 0.359 | 0.355 |
| 0.2 | 0.304 | 0.314 | 0.334 | 0.318 | 0.335 | 0.340 | 0.354 | 0.367 | 0.369 |
| 0.3 | 0.304 | 0.330 | 0.334 | 0.360 | 0.355 | 0.358 | 0.364 | 0.374 | 0.362 |
| 0.4 | 0.304 | 0.330 | 0.359 | 0.360 | 0.353 | 0.378 | 0.372 | 0.368 | 0.342 |
| 0.5 | 0.289 | 0.318 | 0.359 | 0.350 | 0.355 | **0.396** | 0.388 | 0.366 | 0.348 |
| 0.6 | 0.275 | 0.305 | 0.348 | 0.355 | 0.376 | 0.396 | 0.379 | 0.359 | 0.334 |
| 0.7 | 0.294 | 0.305 | 0.340 | 0.345 | 0.358 | 0.387 | 0.371 | 0.352 | 0.355 |
| 0.8 | 0.294 | 0.302 | 0.364 | 0.345 | 0.358 | 0.369 | 0.356 | 0.344 | 0.334 |
| 0.9 | 0.261 | 0.350 | 0.367 | 0.357 | 0.349 | 0.344 | 0.339 | 0.336 | 0.335 |
| 1.0 | 0.308 | 0.289 | 0.326 | 0.335 | 0.340 | 0.346 | 0.349 | 0.344 | 0.342 |

Top 5 dev cells:

| w | n | precision | recall | f1 |
|---|---|---|---|---|
| 0.5 | 7 | 0.321 | 0.527 | 0.396 |
| 0.6 | 7 | 0.321 | 0.527 | 0.396 |
| 0.5 | 8 | 0.3 | 0.562 | 0.388 |
| 0.7 | 7 | 0.314 | 0.517 | 0.387 |
| 0.6 | 8 | 0.294 | 0.547 | 0.379 |

## Ablations (dev)

Each variant's best cell on its own grid, and its F1 at the chosen cell (w 0.5, n 7).

| variant | best w | best n | dev F1 (best) | dev F1 at chosen cell |
|---|---|---|---|---|
| semantic only (w = 1.0) | 1.0 | 8 | 0.349 | n/a (fixed w) |
| prior only (w = 0.0) | 0.0 | 9 | 0.359 | n/a (fixed w) |
| tuned combination (global, per_skill) | 0.5 | 7 | 0.396 | 0.396 |
| normalize per_leaf, center per_skill | 0.8 | 5 | 0.399 | 0.379 |
| normalize global, center none | 0.3 | 8 | 0.39 | 0.337 |

## Oracle-task diagnostic (dev, n = 7, nothing tuned on it)

Pipeline tasks = the matcher's predicted tasks. Oracle tasks = each labeler's own task labels, scored against the same labeler's skills. The gap is how much of the skill error comes from the task step.

| gold | pipeline tasks P / R / F1 | oracle tasks P / R / F1 |
|---|---|---|
| Labeler A | 0.429 / 0.600 / 0.500 | 0.443 / 0.620 / 0.517 |
| Labeler B | 0.214 / 0.455 / 0.291 | 0.214 / 0.455 / 0.291 |
| average | 0.321 / 0.527 / 0.396 | 0.329 / 0.537 / 0.404 |

Human agreement on skills (labeler vs labeler), dev: 0.386.

## Test (scored once)

- Table `demo/data/task_skill_map.csv` (sha256 0281f083d19e96e9), `tuned-v1|semantic=0.5,prior=0.5,cooc=0|center=per_skill|normalize=global`, top-7.

| gold | P | R | F1 |
|---|---|---|---|
| Labeler A | 0.329 | 0.460 | 0.383 |
| Labeler B | 0.136 | 0.268 | 0.180 |
| **average (headline)** | 0.232 | 0.364 | **0.282** |
| lenient (either chose) | 0.364 | 0.364 | 0.364 |
| strict (both chose) | 0.100 | 0.452 | 0.164 |

| comparison | test F1 |
|---|---|
| **tuned-v1** | **0.282** |
| v0 (untuned, top-7; reports/sprint5_eval_summary.csv (Abhi's run)) | 0.282 |
| human agreement (labeler vs labeler) | 0.363 |

- **Dev-test gap:** dev 0.396 -> test 0.282 (+0.114 dev minus test).

Oracle-task diagnostic on test (n = 7):

| gold | pipeline tasks P / R / F1 | oracle tasks P / R / F1 |
|---|---|---|
| Labeler A | 0.329 / 0.460 / 0.383 | 0.336 / 0.470 / 0.392 |
| Labeler B | 0.136 / 0.268 / 0.180 | 0.179 / 0.352 / 0.237 |
| average | 0.232 / 0.364 / 0.282 | 0.257 / 0.411 / 0.314 |
