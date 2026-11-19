# Sprint 4 hierarchy review (naming and merges)

Hierarchy `rules-v2_hdbscan_u10n30_mcs10_ms1_seeds10_ward_L2-12_L3-5` (Ward, 12 L2 / 5 L3,
46 leaves). Complements Vish's manual review in `reports/sprint4_hierarchy_eval.md`.
Proposed parent names: `reports/sprint4_parent_labels.csv` (applied with
`python -m src.topics.label_topics --apply` once confirmed).

**Status:** drafted with Claude from the tree, leaf names and examples; accepted by Abhi on 2026-11-06.

## Parent naming approach
- L3 parents name the **field**, because that is what the tree groups by (Vish's observation):
  healthcare, management/HR, equipment/IT, legal/investigative, finance/compliance.
- L2 parents name the **shared activity** of their children, verb-first like the leaves.
- Names avoid employer words (stoplist). The 044 leaf name keeps "military", per Vish's cluster review.

## 044 under HR: confirmed, with a caveat
- **Keep 044 under L2-03, with 068 (HR advisory).** Its largest strand (5 of 10 sampled) is
  military HR administration and advice to commanders, which is the same work as 068's military
  HR statements (cluster review, PR #9).
- **Caveat:** 044 is employer-grouped. Its legal, testing and safety statements belong
  elsewhere (L2-08, L2-10). Its placement reflects the majority strand, not the whole leaf.
  Masked re-embedding is the follow-up test.

## Over-merges (in addition to Vish's L2-02 and L2-10)
- **L2-05 includes 049 "perform other duties as assigned".** This is boilerplate, not work. It
  sits with training and scheduling only because of shared wording. Recommend flagging 049 for
  exclusion from the taxonomy, or as a non-work leaf.
- **L2-03 mixes leadership with generic participation.** 021 (participate in meetings) and 037
  (lead initiatives) are generic management wording, not a distinct activity like 068 HR
  advisory or 036 liaison.
- **L2-11 includes 016 (securities law guidance).** The work is legal and regulatory
  interpretation, closer to L2-08 legal or 034 compliance than to accounting.
- **L2-07 includes 015 (networking and communications portfolio).** It is built around one
  program (employer-specific), so it is not really a type of IT work.

## Under-merges (in addition to Vish's 043–045, 068–072, 058, 002/003, 034–060)
- **006 (line crew assignment and training)** sits in L2-05 (work planning), away from **050
  electrical line work** (L2-06). By field it belongs with 050, by activity with 057. This is a
  field-vs-activity split.
- **056 (technical troubleshooting, provisional)** and **053 (technical support)** are both in
  L2-07, but statements about resolving technical problems also appear in 051. Check the
  boundary between 051, 053 and 056 at leaf level.
- **040 / 041 (reports)** are in L2-09, apart from **033 survey reports**, which is in the
  same parent: fine. But all three are generic reporting, the same pattern as 021/037.

## Summary for the report
- The tree groups by **field**, not by **activity type**. Parent names therefore read as fields
  at L3 and as activity bundles at L2.
- About 6 leaves are generic or boilerplate wording (021, 037, 040, 041, 049, plus 015
  employer-specific). They distort their parents and should be flagged in the final taxonomy.
