# Sprint 6: skill quality (Vish)

How the skills behind each initiative are chosen and checked. This covers the shared skill
selection (`src/mapping/selection.py`, `reports/sprint6_selection.md`) and the Section B topic
table (`src/mapping/sectionb.py`, `reports/sprint6_sectionb_eval.md`). Decisions and verbatim
prompts are in `docs/prompt_log.md`, #24–#25 and #32.

## Co-occurrence: blocked

**Status:** blocked, waiting on Section B's data. Both skill tables are built without it:
- the O\*NET table has semantic + prior, with `cooc` NULL;
- the Section B table is meaning similarity only.

**Why it's blocked:** Section B has shared only its topic list
(`data/section_b/hierarchy_k100_reviewed.csv`: names, descriptions, statuses and sizes). It has
not sent the **statement → topic assignments**. Without them we can't tell which postings
contain which Section B topics, so there is nothing to count co-occurrence on.

**What we need from Section B:** one row per statement, with:
- **statement → topic:** the statement text and its topic ID (as in their reviewed hierarchy);
- **posting ID:** to group the statements of one posting;
- **posting source:** the job board or dataset, so we can tell whether a posting overlaps with
  our USAJobs corpus;
- **the posting's duties text:** so their postings can be placed in our 46 tasks with the same
  matcher we use for ours.

A topic and a task then co-occur when one posting has a statement in each.

**What Sprint 5 found:** we tried to build co-occurrence from our own postings instead, by tagging
each posting's qualifications text with O\*NET skills. The method is
`src/mapping/posting_skills.py` plus the blind-judging procedure in
`src/mapping/posting_skills_judge.py`. Judged precision on tagged rows:
- **39%** in round 1 (16/41, 95% interval 26–54%);
- **24%** in round 2 after a fix round (8/33, 13–41%).

The pre-registered stop rule needed ≥ 60%, so co-occurrence was dropped for Sprint 5. The main
failure was that sentence similarity confuses mentioning a topic with requiring a skill. Details
are in `reports/sprint5_cooc_decision.md`.

**Ready to rerun once the data arrives:**
- The sentence splitting, filters and frozen settings are in `src/mapping/posting_skills.py`
  (`mapping.cooc`, settings hashes `a4ec88b9d70f` and `1d7ee7122f0c`).
- The blind-judging and stop-rule procedure is in `posting_skills_judge.py`
  (`make-copy` / `pick-human` / `merge`).
- With Section B's assignments, the topic side no longer needs our tagging step (the part that
  failed). The remaining piece is the co-occurrence count itself (Sprint 5's step 4b, never
  built). It should go through the same procedure: freeze the settings, judge a blind sample,
  and apply the stop rule before the signal enters the score.
