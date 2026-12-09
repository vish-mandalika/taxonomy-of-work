# Sprint 6: skill selection (how many skills per initiative)

- Table `demo/data/task_skill_map.csv` (sha256 0281f083d19e96e9, the tuned-v1 table scored in Sprint 5); tasks from the matcher chosen on dev (`llm_pick`); gold: labelers Labeler A & Labeler B, scored separately and averaged (not adjudicated).
- Scoring as Sprint 5: micro P/R/F1 against each labeler, averaged (the headline); strict = skills both labelers chose, lenient = either.
- Dev only (10 initiatives). min_k 3 and max_k 8 fixed; only alpha is tuned. Ties -> fewer predicted skills, then higher alpha.
- Gates passed: `select_skills` top_n 7 gives exactly `evaluate_mapping.skill_predictions(n=7)` on all 30 initiatives (sets only; nothing scored on test), and its dev F1 reproduces Sprint 5 tuned-v1 (0.3956).
- **With 10 dev initiatives, F1 differences of about 0.01 are noise.**

## Chosen (relative)

- **relative alpha 0.75** (min_k 3, max_k 8): dev F1 **0.394** vs top-7 0.396 (-0.001); 7.8 skills per initiative on average vs 7.
- Neighbouring alphas (6 of 10 alphas are within 0.01 of the chosen F1):

| alpha | dev F1 | minus chosen | skills mean |
|---|---|---|---|
| 0.65 | 0.388 | -0.006 | 8.0 |
| 0.70 | 0.388 | -0.006 | 8.0 |
| 0.75 (chosen) | 0.394 | +0.000 | 7.8 |
| 0.80 | 0.381 | -0.013 | 6.9 |
| 0.85 | 0.354 | -0.040 | 4.9 |

- **Relative does not beat top-7 on dev.** Best absolute (ablation): absolute tau 0.626 (p75), dev F1 0.404 (+0.009 vs top-7).
- Config still says `mapping.selection: top_n 7`; nothing switches until you choose.

## How flat the top is (dev)

Skills whose summed total is at least 0.75 x the initiative's best total (tasks from `llm_pick`):

| initiative | tasks | skills within 25% of best |
|---|---|---|
| D01 | 4 | 10 |
| D02 | 4 | 10 |
| D03 | 4 | 9 |
| D04 | 3 | 11 |
| D05 | 2 | 7 |
| D06 | 3 | 9 |
| D07 | 4 | 11 |
| D08 | 4 | 9 |
| D09 | 3 | 15 |
| D10 | 2 | 7 |

- **8 of 10 dev initiatives** have 9 or more skills within 25% of the best total, so a cut relative to the best can't separate them; these are the initiatives relative alpha 0.75 trims to max_k 8.

## Dev: relative (alpha), with top-7 for comparison

padded / trimmed = initiatives whose count min_k raised / max_k cut.

| setting | avg P / R / F1 | Labeler A F1 | Labeler B F1 | strict F1 | lenient F1 | skills mean (min-max) | padded / trimmed |
|---|---|---|---|---|---|---|---|
| top_n 7 (tuned-v1) | 0.321 / 0.527 / 0.396 | 0.500 | 0.291 | 0.233 | 0.511 | 7.0 (7-7) | n/a |
| relative alpha 0.50 | 0.300 / 0.562 / 0.388 | 0.492 | 0.283 | 0.208 | 0.517 | 8.0 (8-8) | 0 / 10 |
| relative alpha 0.55 | 0.300 / 0.562 / 0.388 | 0.492 | 0.283 | 0.208 | 0.517 | 8.0 (8-8) | 0 / 10 |
| relative alpha 0.60 | 0.300 / 0.562 / 0.388 | 0.492 | 0.283 | 0.208 | 0.517 | 8.0 (8-8) | 0 / 10 |
| relative alpha 0.65 | 0.300 / 0.562 / 0.388 | 0.492 | 0.283 | 0.208 | 0.517 | 8.0 (8-8) | 0 / 10 |
| relative alpha 0.70 | 0.300 / 0.562 / 0.388 | 0.492 | 0.283 | 0.208 | 0.517 | 8.0 (8-8) | 0 / 9 |
| relative alpha 0.75 | 0.308 / 0.562 / 0.394 | 0.500 | 0.288 | 0.213 | 0.524 | 7.8 (7-8) | 0 / 8 |
| relative alpha 0.80 | 0.312 / 0.502 / 0.381 | 0.487 | 0.275 | 0.235 | 0.485 | 6.9 (6-8) | 0 / 1 |
| relative alpha 0.85 | 0.337 / 0.382 / 0.354 | 0.465 | 0.244 | 0.246 | 0.431 | 4.9 (3-6) | 0 / 0 |
| relative alpha 0.90 | 0.351 / 0.312 / 0.327 | 0.368 | 0.286 | 0.302 | 0.346 | 3.7 (3-6) | 4 / 0 |
| relative alpha 0.95 | 0.359 / 0.276 / 0.309 | 0.341 | 0.277 | 0.292 | 0.323 | 3.2 (3-5) | 9 / 0 |

## Dev: absolute (tau) ablation

tau = percentiles of the 350 dev (initiative, skill) mean scores.

| setting | avg P / R / F1 | Labeler A F1 | Labeler B F1 | strict F1 | lenient F1 | skills mean (min-max) | padded / trimmed |
|---|---|---|---|---|---|---|---|
| top_n 7 (tuned-v1) | 0.321 / 0.527 / 0.396 | 0.500 | 0.291 | 0.233 | 0.511 | 7.0 (7-7) | n/a |
| absolute tau 0.505 (p50) | 0.300 / 0.562 / 0.388 | 0.492 | 0.283 | 0.208 | 0.517 | 8.0 (8-8) | 0 / 10 |
| absolute tau 0.527 (p55) | 0.300 / 0.562 / 0.388 | 0.492 | 0.283 | 0.208 | 0.517 | 8.0 (8-8) | 0 / 10 |
| absolute tau 0.548 (p60) | 0.300 / 0.562 / 0.388 | 0.492 | 0.283 | 0.208 | 0.517 | 8.0 (8-8) | 0 / 10 |
| absolute tau 0.578 (p65) | 0.304 / 0.562 / 0.391 | 0.496 | 0.286 | 0.211 | 0.521 | 7.9 (7-8) | 0 / 9 |
| absolute tau 0.600 (p70) | 0.316 / 0.562 / 0.401 | 0.508 | 0.294 | 0.217 | 0.531 | 7.6 (5-8) | 0 / 8 |
| absolute tau 0.626 (p75) | 0.331 / 0.532 / 0.404 | 0.492 | 0.317 | 0.238 | 0.519 | 6.8 (4-8) | 0 / 5 |
| absolute tau 0.659 (p80) | 0.333 / 0.472 / 0.387 | 0.473 | 0.301 | 0.263 | 0.472 | 6.0 (3-8) | 1 / 4 |
| absolute tau 0.694 (p85) | 0.358 / 0.447 / 0.394 | 0.485 | 0.302 | 0.290 | 0.467 | 5.3 (3-8) | 2 / 1 |
| absolute tau 0.754 (p90) | 0.352 / 0.362 / 0.353 | 0.447 | 0.260 | 0.267 | 0.414 | 4.4 (3-8) | 5 / 1 |
| absolute tau 0.806 (p95) | 0.353 / 0.286 / 0.313 | 0.357 | 0.269 | 0.280 | 0.337 | 3.4 (3-6) | 7 / 0 |

## Predicted skill counts vs the labelers (dev)

Labelers' skills per initiative:

| gold | mean | median | min-max | per-initiative counts |
|---|---|---|---|---|
| Labeler A | 5.0 | 5 | 5-5 | 5: 10 |
| Labeler B | 3.3 | 3 | 3-4 | 3: 7, 4: 3 |

Predicted skills per initiative (number of initiatives with k skills):

| setting | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|
| top_n 7 (tuned-v1) | 0 | 0 | 0 | 0 | 10 | 0 |
| relative alpha 0.75 | 0 | 0 | 0 | 0 | 2 | 8 |
| absolute tau 0.626 (p75) | 0 | 1 | 1 | 2 | 1 | 5 |

Human agreement on skills (labeler vs labeler), dev: 0.386.
