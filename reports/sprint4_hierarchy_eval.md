# Sprint 4 hierarchy evaluation

- Run `rules-v2_hdbscan_u10n30_mcs10_ms1_seeds10`. **Leaves: 46 (43 persistent + 3 provisional: 031, 032, 056)**, 2,034 leaf statements (15 fallback rows excluded because those statements belong to provisional leaves).
- Provisional rule: non-persistent, ≥ 25 statements, ≤ 20% assigned by the fallback.
- Methods: average linkage on cosine distance (primary); Ward on unit centroids (comparison). L2 and L3 are cuts of the same tree. Cophenetic correlation is against each method's own distance (cosine / Euclidean) and against cosine.
- Low-margin pairs: top 30 unordered (top1, top2) pairs from `topic_fallback` with margin < 0.05, by statements. Chance = share of random leaf pairs that share a parent.
- Configured choice: **ward, L2 = 12, L3 = 5** (`rules-v2_hdbscan_u10n30_mcs10_ms1_seeds10_ward_L2-12_L3-5`).

## Summary across methods × cut sizes

| method | l2 | l3 | coph_native | coph_cosine | lowmargin_L2_pct | chance_L2_pct | lowmargin_L3_pct | chance_L3_pct | max_L2_share_pct | L2_over_25pct | L2_single_child | max_L3_share_pct | chosen |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| average | 10 | 4 | 0.7532 | 0.7532 | 63.3 | 14.9 | 83.3 | 34.3 | 26.2 | 1 | 3 | 49.2 | False |
| average | 10 | 5 | 0.7532 | 0.7532 | 63.3 | 14.9 | 83.3 | 33.6 | 26.2 | 1 | 3 | 49.2 | False |
| average | 10 | 6 | 0.7532 | 0.7532 | 63.3 | 14.9 | 83.3 | 33.3 | 26.2 | 1 | 3 | 49.2 | False |
| average | 12 | 4 | 0.7532 | 0.7532 | 63.3 | 14.2 | 83.3 | 34.3 | 26.2 | 1 | 5 | 49.2 | False |
| average | 12 | 5 | 0.7532 | 0.7532 | 63.3 | 14.2 | 83.3 | 33.6 | 26.2 | 1 | 5 | 49.2 | False |
| average | 12 | 6 | 0.7532 | 0.7532 | 63.3 | 14.2 | 83.3 | 33.3 | 26.2 | 1 | 5 | 49.2 | False |
| average | 15 | 4 | 0.7532 | 0.7532 | 60.0 | 9.6 | 83.3 | 34.3 | 17.5 | 0 | 6 | 49.2 | False |
| average | 15 | 5 | 0.7532 | 0.7532 | 60.0 | 9.6 | 83.3 | 33.6 | 17.5 | 0 | 6 | 49.2 | False |
| average | 15 | 6 | 0.7532 | 0.7532 | 60.0 | 9.6 | 83.3 | 33.3 | 17.5 | 0 | 6 | 49.2 | False |
| ward | 10 | 4 | 0.6553 | 0.6401 | 53.3 | 9.4 | 73.3 | 25.1 | 20.1 | 0 | 0 | 33.6 | False |
| ward | 10 | 5 | 0.6553 | 0.6401 | 53.3 | 9.4 | 73.3 | 21.6 | 20.1 | 0 | 0 | 28.4 | False |
| ward | 10 | 6 | 0.6553 | 0.6401 | 53.3 | 9.4 | 60.0 | 18.2 | 20.1 | 0 | 0 | 26.2 | False |
| ward | 12 | 4 | 0.6553 | 0.6401 | 50.0 | 7.1 | 73.3 | 25.1 | 14.0 | 0 | 0 | 33.6 | False |
| ward | 12 | 5 | 0.6553 | 0.6401 | 50.0 | 7.1 | 73.3 | 21.6 | 14.0 | 0 | 0 | 28.4 | True |
| ward | 12 | 6 | 0.6553 | 0.6401 | 50.0 | 7.1 | 60.0 | 18.2 | 14.0 | 0 | 0 | 26.2 | False |
| ward | 15 | 4 | 0.6553 | 0.6401 | 50.0 | 6.1 | 73.3 | 25.1 | 14.0 | 0 | 2 | 33.6 | False |
| ward | 15 | 5 | 0.6553 | 0.6401 | 50.0 | 6.1 | 73.3 | 21.6 | 14.0 | 0 | 2 | 28.4 | False |
| ward | 15 | 6 | 0.6553 | 0.6401 | 50.0 | 6.1 | 60.0 | 18.2 | 14.0 | 0 | 2 | 26.2 | False |

## Review pairs: lowest level at which they share a parent

| method | l2 | l3 | 043-045 | 044-068 | 004-008 | 004-010 | 000-032 | 053-056 | 068-072 | 034-060 |
|---|---|---|---|---|---|---|---|---|---|---|
| average | 10 | 4 | L2 | L2 | L2 | L2 | L3 | L2 | L2 | L3 |
| average | 10 | 5 | L2 | L2 | L2 | L2 | L3 | L2 | L2 | L3 |
| average | 10 | 6 | L2 | L2 | L2 | L2 | root | L2 | L2 | L3 |
| average | 12 | 4 | L2 | L2 | L2 | L2 | L3 | L2 | L2 | L3 |
| average | 12 | 5 | L2 | L2 | L2 | L2 | L3 | L2 | L2 | L3 |
| average | 12 | 6 | L2 | L2 | L2 | L2 | root | L2 | L2 | L3 |
| average | 15 | 4 | L2 | L2 | L2 | L3 | L3 | L2 | L2 | L3 |
| average | 15 | 5 | L2 | L2 | L2 | L3 | L3 | L2 | L2 | L3 |
| average | 15 | 6 | L2 | L2 | L2 | L3 | root | L2 | L2 | L3 |
| ward | 10 | 4 | L3 | L2 | L2 | L2 | L2 | L2 | L3 | L3 |
| ward | 10 | 5 | L3 | L2 | L2 | L2 | L2 | L2 | L3 | L3 |
| ward | 10 | 6 | L3 | L2 | L2 | L2 | L2 | L2 | L3 | root |
| ward | 12 | 4 | L3 | L2 | L2 | L2 | L2 | L2 | L3 | L3 |
| ward | 12 | 5 | L3 | L2 | L2 | L2 | L2 | L2 | L3 | L3 |
| ward | 12 | 6 | L3 | L2 | L2 | L2 | L2 | L2 | L3 | root |
| ward | 15 | 4 | L3 | L2 | L2 | L3 | L3 | L2 | L3 | L3 |
| ward | 15 | 5 | L3 | L2 | L2 | L3 | L3 | L2 | L3 | L3 |
| ward | 15 | 6 | L3 | L2 | L2 | L3 | L3 | L2 | L3 | root |

## L2 balance for the configured choice

| L2 | L3 | children | statements | share_pct | merge_distance | name | flag |
|---|---|---|---|---|---|---|---|
| L2-01 | L3-1 | 5 | 201 | 9.9 | 1.0629 | treatment, care, patient, therapy, physical |  |
| L2-02 | L3-1 | 3 | 207 | 10.2 | 1.0721 | nutrition, food, section, care, medical |  |
| L2-03 | L3-2 | 6 | 218 | 10.7 | 0.957 | participate, management, provide, human, hr |  |
| L2-04 | L3-2 | 4 | 133 | 6.5 | 0.7897 | performance, employees, actions, employee, management |  |
| L2-05 | L3-2 | 4 | 182 | 8.9 | 0.9622 | training, work, schedules, plan, develop |  |
| L2-06 | L3-3 | 3 | 284 | 14.0 | 0.8806 | equipment, systems, electrical, repair, maintenance |  |
| L2-07 | L3-3 | 6 | 125 | 6.1 | 1.0207 | systems, technical, information, software, support |  |
| L2-08 | L3-4 | 3 | 106 | 5.2 | 1.0726 | criminal, legal, investigations, polygraph, investigative |  |
| L2-09 | L3-5 | 3 | 48 | 2.4 | 0.8219 | reports, prepare, data, report, monthly |  |
| L2-10 | L3-5 | 3 | 191 | 9.4 | 1.0278 | safety, compliance, policies, regulations, construction |  |
| L2-11 | L3-5 | 3 | 226 | 11.1 | 0.8281 | accounting, financial, audit, internal, provide |  |
| L2-12 | L3-5 | 3 | 113 | 5.6 | 0.9657 | program, procurement, cost, contracting, programs |  |

Tree: `reports/sprint4_hierarchy_tree.txt`. Dendrogram: `reports/figures/hierarchy_dendrogram.png` (average-linkage comparison: `reports/figures/hierarchy_dendrogram_average.png`).

## Manual review

Chosen hierarchy: **Ward, L2 = 12, L3 = 5**
(`rules-v2_hdbscan_u10n30_mcs10_ms1_seeds10_ward_L2-12_L3-5`). Parent names are still
c-TF-IDF placeholders. Abhi names them.

### Method choice
- Ward was chosen over average linkage for balance and lift over chance.
  - At L2 = 12, about 50.0% of the top 30 low-margin pairs share an L2 parent against 7.1%
    by chance, **about 7×**.
  - Average linkage gets 63.3% against 14.2%, **about 4.5×**.
- This is despite Ward's lower cophenetic correlation: **0.655 vs 0.753**.
- Average linkage over-merged into one 14-child L2 parent holding 26.2% of leaf statements,
  above the 25% flag. It also left 5 one-child L2 parents: anesthesia, food, IHSC, polygraph
  and accidents. Ward at 12 / 5 has no one-child parents, and its largest L2 holds 14.0%.

### Over-merges
- **L2-02**: food/nutrition (001), detainee medical (002) and anesthesia (003). Ward merged
  them late (merge distance 1.07), so this is a leftover group with a loose care theme.
- **L2-10**: safety/compliance (018, 034) with construction (058). This also puts safety
  under the financial L3 (L3-5).

### Under-merges
- **043–045** (oversight / supervisory) and **068–072** (HR / position classification) are
  split across L2-03 and L2-04 and meet only at L3.
- **058 construction** is separated from L2-06 equipment/maintenance.
- **003 anesthesia** and **002 detainee medical** are separated from L2-01 clinical care.
- **034–060** (compliance / program operations) meet only at L3.

### Placements to confirm
- **044 army/military** sits under L2-03 with HR. It is an agency-vocabulary leaf, so its
  placement may reflect the employer rather than the work.
- **000 polygraph** sits with provisional leaves **031** (legal/litigation) and **032**
  (criminal investigations) in L2-08.

### Observation
The upper levels group by **field** (healthcare, IT, finance, investigations) rather than by
**activity type**, as O*NET GWAs do. The likely reason is that the sentence embeddings weight
field vocabulary more than the activity verb.
