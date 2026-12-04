# Sprint 6 step 3: Section B topics per task, judged (variant A vs B)

- Pairs judged: the union of each variant's top 5 topics per task, 323 pairs, blind (no variant, score or rank shown; row ids assigned after a seeded shuffle).
- Question: "Is this skill topic genuinely needed to do this task?" (y/n, reason of at most 15 words). Judge: Claude in the Claude Code session (an LLM judge, not a pipeline API call), shown the task name, description and 3 example statements, and the topic name and description. Rules (Vish's, given with the human labels and applied by the judge): broad soft skills count only if central; boilerplate tasks need no specific topic.
- **Human check:** 13/20 agreement (65%), Cohen's kappa 0.38; 20 random pairs (seed 11), labelled by Vish before any judging. **Caveat:** the labels came first, so the judge had seen them before judging; this agreement is not a fully independent check.
- **Read the precision below as a conservative lower bound.** The judge is stricter than the human: every disagreement is human y / judge n (7 of 20), so by the human's standard precision would be higher. **The A vs B comparison is unaffected:** one judge scored both variants on the same pairs with the same standard.

Human and judge disagreed on:

| row_id | needed_human | needed_judge | task_id | sb_topic | judge reason |
|---|---|---|---|---|---|
| s040 | y | n | 040 | 50 | Meeting monthly deadlines is not central to the task. |
| s041 | y | n | 006 | 104 | Training crews does not require operating vehicles or forklifts. |
| s154 | y | n | 058 | 23 | Building plan review is not technology solution architecture. |
| s173 | y | n | 069 | 115 | Seller-side product and pricing management, not procurement policy. |
| s186 | y | n | 016 | 57 | Legal and accounting interpretation, not data analysis. |
| s201 | y | n | 056 | 23 | Troubleshooting is not architecting technology solutions. |
| s242 | y | n | 045 | 30 | Supervision is not an HR or recruiting function. |

## Precision@5

| variant | precision@5 | keep | low_specificity | mixed_unresolved |
|---|---|---|---|---|
| A | 81/230 = 35% (95% Wilson 29-42%) | 47/131 = 36% (95% Wilson 28-44%) | 34/75 = 45% (95% Wilson 35-57%) | 0/24 = 0% (95% Wilson 0-14%) |
| B | 65/230 = 28% (95% Wilson 23-34%) | 40/137 = 29% (95% Wilson 22-37%) | 25/62 = 40% (95% Wilson 29-53%) | 0/31 = 0% (95% Wilson 0-11%) |

- Pairs in both variants: 50/137 = 36% (95% Wilson 29-45%); only in A: 31/93 = 33% (95% Wilson 25-43%); only in B: 15/93 = 16% (95% Wilson 10-25%).
- **B - A = -7.0 points** (95% bootstrap over tasks -11.7 to -2.2).
- **Decision rule (fixed before judging):** adopt B only if its precision@5 beats A's by >= 5 points; otherwise A. **Result: A.**

## Follow-up (post-hoc): A without mixed_unresolved topics

- **Exclusion:** `mapping.sectionb.exclude_status: ['mixed_unresolved']` leaves Section B's 7 topics with that status out of the ranking. Justification: Section B's own status label for topics they could not resolve, and **0 of 55** judged top-5 slots with that status were needed (24 in A, 31 in B; 34 distinct pairs). **Chosen after seeing these results, so it is a post-hoc follow-up**; the precision below is optimistic relative to a pre-registered choice.
- **Judging:** the exclusion brings 24 pairs into A's top 5. 7 had already been judged blind in the main round (they were in B's top 5) and are reused; the other 17 were judged blind in a fresh copy (same question and rules, seed 43): 5/17 needed. No human labels for this round.

| ranking | precision@5 | keep | low_specificity | mixed_unresolved |
|---|---|---|---|---|
| A (plain) | 81/230 = 35% (95% Wilson 29-42%) | 47/131 = 36% (95% Wilson 28-44%) | 34/75 = 45% (95% Wilson 35-57%) | 0/24 = 0% (95% Wilson 0-14%) |
| A without mixed_unresolved | 88/230 = 38% (95% Wilson 32-45%) | 50/145 = 34% (95% Wilson 27-43%) | 38/85 = 45% (95% Wilson 35-55%) | n/a |

Same judge and standard as the main round, so the two rows are comparable; as there, the absolute level is a conservative lower bound.
