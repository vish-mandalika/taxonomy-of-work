# Sprint 4: O*NET evaluation of the final taxonomy

Hierarchy `rules-v2_hdbscan_u10n30_mcs10_ms1_seeds10_ward_L2-12_L3-5`: 46 leaves (43 persistent +
3 provisional), 12 L2 and 5 L3 parents, 2,034 leaf statements (`hierarchy_leaf_membership`).

Method: unchanged from `src/topics/onet_eval.py` (Sprint 4 run evaluation). Each statement is
matched to its nearest O*NET 31.0 task by MiniLM cosine; each task carries its most common GWA via
Tasks to DWAs. A topic's GWA is the most common GWA among its statements.
Run with `python -m src.topics.onet_eval_final`.

## Results

| Level | Units | Statements | GWA coverage | Purity (weighted) | Chance purity | Lift | NN agreement |
|---|---|---|---|---|---|---|---|
| Leaves, core only | 46 | 1,678 | 20 / 41 (49%) | **0.34** | 0.14 | 2.4× | 0.61 |
| Leaves, core + fallback | 46 | 2,034 | 20 / 41 (49%) | **0.32** | 0.14 | 2.3× | 0.57 |
| L2 parents | 12 | 2,034 | 8 / 41 | 0.24 | 0.12 | 2.0× | 0.42 |
| L3 parents | 5 | 2,034 | 5 / 41 | 0.19 | 0.11 | 1.7× | 0.20 |

**Recognised share:** 96.2% of all clustered statements have a nearest O*NET task with cosine ≥ 0.5,
so they read like real O*NET work. **Median leaf purity:** 0.31 core only, 0.29 core + fallback.

**Chance baseline.** Purity with leaf labels shuffled across the same statements (same leaf sizes,
50 permutations). It is about 0.14, not 1/41 ≈ 0.02, because O*NET GWAs are very unevenly used:
the most common matched GWA ("Guiding, Directing, and Motivating Subordinates") alone covers 10.7%
of statements. **Lift over chance is about 2.3×.** Earlier notes that compared purity with 0.02
overstate it.

## Findings

1. **Leaves agree with O*NET well above chance**, about 2.3×, comparable to the Sprint 3 runs (purity
   0.31–0.33 on 76–80 topics). Persistence filtering kept quality while halving the topic count.
2. **The noise fallback adds some noise.** Purity drops from 0.34 to 0.32 overall. 13 leaves lose
   more than 0.05, 2 gain more than 0.05. Clearest cases from the cluster review:
   - 043 supervise staff: 0.48 → 0.33
   - 034 policy and compliance: 0.37 → 0.25
   - 044 military personnel: 0.32 → 0.29

   This matches the cluster review, where 2 of 5 fallback statements in 043 were off-theme and
   0 of 5 in 044 fit.
3. **Parents agree less with O*NET than leaves** (L2 0.24, L3 0.19). This is expected: the hierarchy
   groups by **field** (healthcare, IT, finance), while GWAs group by **activity type**. A field
   parent mixes many activity types.
4. **The purest leaves are activity-specific:**
   - 045 direct and evaluate subordinates: 0.96
   - 011 document medical records: 0.88
   - 004 patient care: 0.64
   - 032 criminal investigations: 0.63

   The least pure are domain bundles that O*NET splits across activities:
   - 047 shipboard systems: 0.11
   - 052 cybersecurity programs: 0.13
   - 051 IT policy: 0.17
   - 072 position classification: 0.17
5. **Purity alone can mislead.**
   - 049 "perform other duties as assigned" scores 0.78, because it is one boilerplate sentence
     repeated, not because it is a good topic. It is still flagged vague and should be excluded.
   - 000 polygraph comes from a single posting (see `n_postings`), so report its purity together
     with source diversity.
6. **GWA coverage is 20 of 41.** As in Sprint 3, management and documentation GWAs dominate:
   - "Guiding, Directing, and Motivating Subordinates": 9 leaves
   - "Documenting/Recording Information": 8 leaves

   Federal postings in 18 series rarely involve GWAs such as operating vehicles.

## Outputs
- `reports/sprint4_onet_final_summary.csv`: the table above (plus median purity and recognised share).
- `reports/sprint4_onet_final_leaves.csv`: one row per leaf, with name, L2/L3 parents, purity core and
  core+fallback, GWA, nearest O*NET task, NN agreement and source diversity.
- `reports/figures/onet_final_purity.png`: leaf purity, core vs core+fallback, with the chance line.
