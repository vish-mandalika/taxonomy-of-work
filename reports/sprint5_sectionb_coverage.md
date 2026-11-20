# Sprint 5: how well Section B's skills cover our tasks

Section B taxonomy: `data/section_b/hierarchy_k100_reviewed.csv` (87 skill topics used; requirement and generic topics left out). Signal: meaning similarity (MiniLM) between each task centroid and each topic's name + description. No co-occurrence yet: their file has no posting ids.

- Best match per task: median **0.53**, min 0.32, max 0.72.
- **3 of 46 tasks** have no topic above 0.40 (weak coverage).
- 83 of 87 Section B topics appear in some task's top 8.

## Coverage by task group (mean best match)

| Group | Mean best match |
|---|---|
| Conduct investigations and legal work | 0.45 |
| Provide clinical treatment and patient care | 0.47 |
| Prepare reports and maintain records | 0.49 |
| Provide specialized medical and nutrition services | 0.50 |
| Analyze programs, costs and procurement | 0.50 |
| Perform accounting, audit and financial advisory work | 0.52 |
| Develop, secure and support IT systems | 0.53 |
| Install, maintain and repair equipment and systems | 0.55 |
| Plan work and train the workforce | 0.56 |
| Lead, coordinate and advise on organizational work | 0.57 |
| Manage employees and personnel actions | 0.59 |
| Ensure safety, regulatory and building compliance | 0.65 |

## Weakly covered tasks (best match < 0.40)

| Task | Best Section B topic | Similarity |
|---|---|---|
| 000 Administer and review polygraph examinations | General Data Handling & Analysis | 0.32 |
| 032 Conduct criminal investigations | Regulatory Compliance & Standards | 0.38 |
| 013 Develop and implement treatment plans | Healthcare Settings & Patient Care | 0.40 |

Reading: Section B's corpus looks private-sector (banking, SaaS, retail), ours is federal (USAJobs). Gaps are where federal work has no matching skill topic on their side.
