# Sprint 5: co-occurrence signal (cooc) dropped

**Decision (2026-11-20): the cooc signal is not built in Sprint 5.** `task_skill_signals.cooc`
stays NULL and `mapping.weights.cooc` stays 0, so `task_skill_map` is unchanged. Step 4b (a
posting–skill table) is not built.

The decision follows a stop rule fixed before the round-2 sample was drawn: build cooc only if
posting-skill tags are at least **60% precise at tau 0.40** *and* the **median posting group has at
least 2 tags**. Precision failed in both rounds.

## What was tested

cooc would count how often a skill appears in postings that contain a given task. That needs
reliable skill tags per posting. Tags came from `python -m src.mapping.posting_skills`:

- **Input:** the `qualifications` text of the 451 postings with statements in
  `hierarchy_leaf_membership`. These form 451 posting groups; no two share the same duties and
  qualifications.
- **Units:** the text is split into sentences, then into clauses at ";". Short units and
  boilerplate (units found in 10 or more groups) are dropped, then instruction text is dropped by
  pattern.
- **Matching:** each unit is embedded with MiniLM and compared with the 35 O*NET skill texts
  ("Name: definition").
- **Tagging:** each unit counts only for its single best skill. A group has skill S if one of its
  units has S as its best skill with cosine ≥ tau.

Each round's settings were frozen (with a settings hash) before its sample was judged.

**How the samples were judged.** Each round drew 20 random posting groups. From each it kept up to 3
tagged skills (chosen at random) plus the 2 highest-cosine untagged skills. **An LLM, Claude in the
Claude Code session, judged each row blind.** It saw only the skill, its O*NET definition and the
sentence, in shuffled order, with no cosine, tagged flag or posting. The question was: *does this
sentence genuinely ask for this skill as O*NET defines it?* The judge was checked against a human
in round 1.

## Results

| | Round 1 | Round 2 |
|---|---|---|
| Settings hash | `a4ec88b9d70f` | `1d7ee7122f0c` |
| Sample (seed) | 79 rows, 20 groups (42) | 67 rows, 20 groups (43) |
| **Precision on tagged rows (tau 0.40)** | **16/41 = 39%** (95% Wilson 26–54%) | **8/33 = 24%** (95% Wilson 13–41%) |
| Near-miss rate on untagged rows | 2/38 = 5% (1–17%) | 4/34 = 12% (5–27%) |
| Median tags per group at tau 0.40 (all 451 groups) | 2 | 2 |
| Stop rule | – (rule set after round 1) | **fail** (precision) |

**Human check (round 1):** a human labelled 20 rows (10 tagged, 10 untagged, random with seed 7)
before seeing the LLM's answers. They agreed on **18/20 (90%), Cohen's kappa 0.62**. In both
disagreements the human said y and the LLM said n, so the LLM judge is, if anything, slightly
strict.

The two rounds don't differ significantly: the intervals overlap and the samples are different.
Neither comes near 60%.

### By cosine band

Tagged rows (cosine ≥ 0.40) measure precision. Untagged rows are each group's two best untagged
skills, so they show only whether there are near misses just below tau.

| Cosine band | Round 1 | Round 2 |
|---|---|---|
| < 0.30 (untagged) | 0/11 | 0/9 |
| 0.30–0.35 (untagged) | 0/9 | 0/11 |
| 0.35–0.40 (untagged) | 2/18 | 4/14 |
| 0.40–0.45 | 7/22 = 32% | 2/17 = 12% |
| 0.45–0.50 | 5/14 = 36% | 2/8 = 25% |
| ≥ 0.50 | 4/5 = 80% | 4/8 = 50% |

No threshold rescues the signal. Raising tau buys some precision, but at 0.50 most groups get no
tag at all (52–55% of groups have zero tags), and the ≥ 0.50 band holds only 5–8 rows per sample.

### Main error type

| Judge's note (tagged rows) | Round 1 | Round 2 |
|---|---|---|
| correct | 16 | 8 |
| **mentions topic but doesn't ask for the skill** | **14** | **13** |
| instruction text | 6 | 3 |
| other | 4 | 8 |
| skill too generic | 1 | 1 |

The dominant error is a sentence that is *about* a skill's subject without asking for the skill.
Examples:
- "Use and Maintain Hand Tools" and "care of tools" tagged as *Equipment Selection*;
- "Monitoring the annual execution requirements of the … Portfolio" tagged as *Operations Monitoring*;
- "Knowledge of material properties" tagged as *Management of Material Resources*;
- occupational series names ("Computer Science Series, 1550") tagged as *Programming*.

Equipment Selection was right in 1 of 5 tagged rows in round 1 and 0 of 7 in round 2.

## The fix round (round 1 → round 2)

All of these were general rules, not edits for particular sentences:

1. **Headings:** units ending in ":" are always dropped, even when a keep pattern matches.
2. **Series names:** `\bseries,?\s*\d{4}\b` is dropped.
3. **Short units:** `min_words` went from 3 to 6. This dropped 1,080 more unit instances; about
   4 of 20 sampled examples carried real content (e.g. "conducting interviews and interrogations").
4. **Conditions of employment and eligibility:** added patterns `subject to`, `tour of duty`,
   `nights, weekends`, `may have been gained`, `volunteer`, `i have a`, `combination of`,
   `certification` and `license`. Together they dropped 257 units.

Earlier fixes in round 1 were:
- clause split at ";";
- a missing-space sentence split (".This");
- the instruction filter, with `specialized experience` as a keep pattern;
- one best skill per sentence.

The fix round cut instruction-text errors (from 6 tagged rows to 3), but the main error type
stayed the same (14 → 13) and precision did not improve.

## Why this is structural, not a tuning problem

- **Qualifications describe O*NET Knowledge more than Skills.** The text lists subject knowledge
  ("knowledge of the body of laws…", "physics and chemistry", "nature and properties of materials"),
  credentials, education and years of experience. O*NET's 35 skills (2.A, 2.B) are general
  capacities such as Monitoring or Equipment Selection, and qualifications rarely ask for them in
  so many words. A sentence about the subject matter lands near a skill's text in embedding space
  without asking for the skill, which is exactly the main error above. *This is a reading of the
  errors, not a measured result: tagging against O*NET Knowledge domains was not tested.*
- **451 postings are too few.** At tau 0.40 the median group has 2 tags (mean 2.6), and 62 groups
  (13.7%) have none. At the measured precision, that is about one correct tag per posting or fewer
  (2.9 × 39% ≈ 1.1 in round 1, 2.6 × 24% ≈ 0.6 in round 2). Co-occurrence counts per (task, skill) pair across 46 tasks would be very sparse and
  mostly noise.

## What this means

- `task_skill_map` keeps scoring from the semantic signal and the O*NET prior only
  (`weights_version` `untuned-v0|semantic=0.5,prior=0.5,cooc=0|center=per_skill|normalize=global`).
- The tagging code and both rounds' evidence stay in the repo for reference:
  - `src/mapping/posting_skills.py`, `src/mapping/posting_skills_judge.py`;
  - round 1 files: `reports/sprint5_posting_skills_*`;
  - round 2 files: `reports/sprint5_posting_skills_r2_*`.
- If cooc is revisited, two options would test the structural reasons directly:
  - tag O*NET Knowledge domains instead of Skills;
  - use a larger posting set.

  Either should go through the same frozen-settings, blind-judging procedure.
