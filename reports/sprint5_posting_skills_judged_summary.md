# Sprint 5: posting-skills sample, LLM-judged (step 4a)

- Sample `reports/sprint5_posting_skills_sample.csv`: 79 rows from 20 posting groups, tau 0.4, at most 3 tagged skills per group plus the 2 highest-cosine untagged ones. Settings frozen: `mapping.cooc` hash `a4ec88b9d70f`.
- Judge: Claude (in the Claude Code session, not a pipeline LLM call), blind to tagged / cosine / posting: it saw only row id, skill, O*NET definition and best sentence, shuffled (seed 42). Question: does the sentence genuinely ask for this skill as O*NET defines it? Judged on the sentence alone.
- Merged rows: `reports/sprint5_posting_skills_judged_merged.csv` (the sample file is unchanged).

## Headline

- **LLM-judged precision on tagged rows: 16/41 = 39% (95% Wilson 26-54%)**.
- **Near-miss rate on untagged rows** (judged y although below tau): 2/38 = 5% (95% Wilson 1-17%).
- **Human check:** 18/20 agreement (90%), Cohen's kappa 0.62; the human labelled 20 rows (10 tagged / 10 untagged, random, seed 7) before the LLM answers were shown. Disagreements: r039 Quality Control Analysis (human y / LLM n), r047 Service Orientation (human y / LLM n).

## By cosine band

Tagged rows are those with cosine >= tau (0.4), so the bands above tau measure precision and the bands below it the near-miss rate. Untagged rows are the 2 highest-cosine untagged skills per group, so their bands are context, not a random draw of untagged pairs.

| cosine band | rows | tagged | LLM y | measures | cosine range |
|---|---|---|---|---|---|
| < 0.30 | 11 | n | 0/11 = 0% (95% Wilson 0-26%) | near-miss rate | 0.122-0.294 |
| 0.30-0.35 | 9 | n | 0/9 = 0% (95% Wilson 0-30%) | near-miss rate | 0.315-0.347 |
| 0.35-0.40 | 18 | n | 2/18 = 11% (95% Wilson 3-33%) | near-miss rate | 0.353-0.400 |
| 0.40-0.45 | 22 | y | 7/22 = 32% (95% Wilson 16-53%) | precision | 0.402-0.449 |
| 0.45-0.50 | 14 | y | 5/14 = 36% (95% Wilson 16-61%) | precision | 0.452-0.489 |
| >= 0.50 | 5 | y | 4/5 = 80% (95% Wilson 38-96%) | precision | 0.503-0.625 |

## Note categories

| note | tagged | untagged |
|---|---|---|
| correct | 16 | 2 |
| instruction text | 6 | 17 |
| skill too generic | 1 | 2 |
| mentions topic but doesn't ask for the skill | 14 | 5 |
| other | 4 | 12 |
| total | 41 | 38 |

## Precision per skill (skills with >= 3 tagged rows)

| skill | tagged_rows | correct | precision |
|---|---|---|---|
| Management of Personnel Resources | 6 | 4 | 67% |
| Equipment Selection | 5 | 1 | 20% |
| Quality Control Analysis | 4 | 2 | 50% |
| Systems Analysis | 4 | 1 | 25% |
| Operations Analysis | 4 | 0 | 0% |
| Installation | 3 | 1 | 33% |
| Service Orientation | 3 | 1 | 33% |

Skills with fewer than 3 tagged rows: Complex Problem Solving (1), Instructing (1), Judgment and Decision Making (1), Learning Strategies (1), Management of Financial Resources (2), Monitoring (1), Negotiation (1), Operations Monitoring (1), Reading Comprehension (1), Repairing (1), Speaking (1).
