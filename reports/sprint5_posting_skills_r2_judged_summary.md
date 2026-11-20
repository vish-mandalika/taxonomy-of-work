# Sprint 5: posting-skills sample, LLM-judged (step 4a, round 2)

- Sample `reports/sprint5_posting_skills_r2_sample.csv`: 67 rows from 20 posting groups (seed 43), tau 0.4, at most 3 tagged skills per group plus the 2 highest-cosine untagged ones. Settings frozen: `mapping.cooc` hash `1d7ee7122f0c`.
- Judge: Claude (in the Claude Code session, not a pipeline LLM call), blind to tagged / cosine / posting: it saw only row id, skill, O*NET definition and best sentence, shuffled (seed 42). Question: does the sentence genuinely ask for this skill as O*NET defines it? Judged on the sentence alone.
- Merged rows: `reports/sprint5_posting_skills_r2_judged_merged.csv` (the sample file is unchanged).

## Headline

- **LLM-judged precision on tagged rows: 8/33 = 24% (95% Wilson 13-41%)**.
- **Near-miss rate on untagged rows** (judged y although below tau): 4/34 = 12% (95% Wilson 5-27%).
- **Judge validation:** no human re-check this round. The same judge and procedure were validated in round 1: 18/20 agreement (90%), Cohen's kappa 0.62 (`reports/sprint5_posting_skills_human20_labels.csv`).

## Stop rule: **DROP cooc**

Precision >= 60% and median tags per group >= 2 -> proceed to 4b; otherwise drop cooc.

| criterion | threshold | value | met |
|---|---|---|---|
| precision at tau 0.40 | >= 60% | 8/33 = 24% (95% Wilson 13-41%) | no |
| median tags per posting group at tau 0.40 (all 451 groups) | >= 2 | 2 | yes |

## By cosine band

Tagged rows are those with cosine >= tau (0.4), so the bands above tau measure precision and the bands below it the near-miss rate. Untagged rows are the 2 highest-cosine untagged skills per group, so their bands are context, not a random draw of untagged pairs.

| cosine band | rows | tagged | LLM y | measures | cosine range |
|---|---|---|---|---|---|
| < 0.30 | 9 | n | 0/9 = 0% (95% Wilson 0-30%) | near-miss rate | 0.039-0.288 |
| 0.30-0.35 | 11 | n | 0/11 = 0% (95% Wilson 0-26%) | near-miss rate | 0.302-0.346 |
| 0.35-0.40 | 14 | n | 4/14 = 29% (95% Wilson 12-55%) | near-miss rate | 0.350-0.398 |
| 0.40-0.45 | 17 | y | 2/17 = 12% (95% Wilson 3-34%) | precision | 0.403-0.448 |
| 0.45-0.50 | 8 | y | 2/8 = 25% (95% Wilson 7-59%) | precision | 0.453-0.489 |
| >= 0.50 | 8 | y | 4/8 = 50% (95% Wilson 22-78%) | precision | 0.501-0.666 |

## Note categories

| note | tagged | untagged |
|---|---|---|
| correct | 8 | 4 |
| instruction text | 3 | 14 |
| skill too generic | 1 | 2 |
| mentions topic but doesn't ask for the skill | 13 | 2 |
| other | 8 | 12 |
| total | 33 | 34 |

## Precision per skill (skills with >= 3 tagged rows)

| skill | tagged_rows | correct | precision |
|---|---|---|---|
| Equipment Selection | 7 | 0 | 0% |
| Management of Personnel Resources | 4 | 0 | 0% |
| Operations Monitoring | 3 | 0 | 0% |

Skills with fewer than 3 tagged rows: Complex Problem Solving (2), Coordination (2), Installation (1), Instructing (1), Judgment and Decision Making (2), Learning Strategies (1), Management of Material Resources (2), Monitoring (2), Operations Analysis (2), Quality Control Analysis (2), Writing (2).
