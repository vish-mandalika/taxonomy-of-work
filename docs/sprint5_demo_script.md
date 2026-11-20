# Sprint 5 demo script: initiative → tasks → skills

About 8 minutes live, plus questions. Presenter: Abhisek. Vish covers the skill-affinity part
once his mapping table is in (Part 4).

The numbers below are **final for Sprint 5**. Two people (Labeler A, Labeler B) labeled all 30
initiatives independently. We did not adjudicate, so every score is computed against each
labeler separately and averaged. Source: `reports/evaluation.xlsx` → `S5_Task_Eval` and
`S5_Eval_By_Gold`, or the notebook.

---

## Before the demo (10 minutes before)

- [ ] `cd taxonomy-of-work && source .venv/bin/activate`
- [ ] `HF_HUB_OFFLINE=1 streamlit run demo/app.py`. Offline mode stops the embedding model from calling the internet.
- [ ] Warm it up: on **Find tasks**, type anything once, so the model is loaded before the audience watches.
- [ ] Click the three **Quick picks** once each (T17, T09, T20).
- [ ] Browser zoom 125%, light theme, close other tabs.
- [ ] Backup: screenshots of each step in `docs/demo_screens/`, in case the laptop fails.

**Why it can't break:** the 30 gold-set initiatives are pre-computed (`demo/data/initiative_*.csv`),
so the live demo makes **no API calls**. Text typed live uses the local embedding baseline. That
also needs no API.

---

## Part 1 — The problem (30 s, no screen)

> "A manager says: *we need to investigate fraud in a benefits program.* Which tasks does that
> take, and which skills? Today someone guesses. We built a taxonomy of work from federal job
> postings: about 3,000 task statements pulled from USAJobs, grouped into 46 tasks. So the system
> answers from real job data."

## Part 2 — The taxonomy (1.5 min) · tab **Explore the taxonomy**

1. Point at the sunburst: **5 areas → 12 groups → 46 tasks**, learned from 2,034 task statements.
   > "Nobody hand-wrote these categories; they come from clustering what job postings actually say."
2. Click **Equipment, systems and IT**, then the group **Install, maintain and repair…**. It zooms in.
3. In **Task details**, pick **050 Install, repair, and maintain electrical distribution systems**.
   > "Every task is backed by real statements: here 206 statements from 74 postings at 36 agencies.
   > It lines up with O*NET's own task 'Install, maintain, and repair electrical distribution and
   > transmission systems' (open *How it compares with O*NET*)."
4. Change **Job family** to *Medical, Hospital, Dental, and Public Health*.
   > "Filter by job family and the picture changes: healthcare work dominates."

## Part 3 — Initiative → tasks (3 min) · tab **Initiatives**

**T17 · Investigate benefits fraud** (the main example)
1. Click **T17 · Main example** under Quick picks. Read the initiative out loud (blue box).
2. Point at the **activities table**:
   > "The AI (Claude) first breaks the goal into 8 concrete activities, written like job-posting duties.
   > Then each activity is matched to our taxonomy, with its path: area › group › task."
3. Call out the mix: **audit (019) + criminal investigations (032) + legal support (031)**.
   > "One goal crosses three kinds of work. Matching the whole sentence at once returns
   > polygraph exams and record-keeping (F1 0.17). Splitting it into activities finds all three,
   > exactly what one of our labelers chose (F1 0.70 averaged over both labelers)."
4. Open **What the two labelers said**: Labeler A chose investigations + legal + audit,
   Labeler B chose audit + accounting.
   > "Even two people only partly agree on this one. That's why we score against both."

**T09 · Cost out a new aircraft maintenance program** (the biggest improvement)
- > "Matching the whole text at once grabs the word *maintenance* and returns inventory and
  > scheduling: F1 0.33. Split into activities, it finds cost estimating, program analysis and
  > monthly reporting. Both labelers chose cost estimating and monthly reports: F1 0.83."

**T20 · Social-media recruiting campaign** (the honest limit)
- > "Our federal postings have no marketing work, so the best anyone can do is the HR side.
  > Both labelers fell back to HR and events tasks too, and only partly agree (0.40). The system
  > returns HR classification and HR advisory, F1 0.48. Next sprint: a 'no good match' option,
  > so it can say *not in our taxonomy* instead of stretching."

## Part 4 — Tasks → skills (1.5 min) · same page, scroll to **Skills** · Vish presents

Until Vish's `sprint5-affinity` PR is merged, this section shows a **sample** table (yellow
"Sample data" banner; meaning similarity only). Once it is merged, his table replaces it and the
O*NET prior bar appears. **Don't present the sample numbers as results.** Below it are
**Section B's skills** for the same tasks: the cross-section link.

- Show T17's top skills. Explain the three signals for one skill:
  **meaning similarity**, **co-occurrence** in the same postings, and the **O*NET prior**.
- Open one skill under **Why this skill?**: the tasks it comes from, each signal's value,
  and a real posting statement (with posting title and agency) as evidence.
- > "Every skill comes with its evidence. You can see *why* it was suggested."
- Skill accuracy (be honest): test F1 **0.28**, while the two labelers agree with each other at
  only **0.36**. Skills are hard to agree on even for people. The table is v0 and untuned;
  tuning the weights on the dev labels is next.
- Section B: their 87 skill topics are matched to our tasks by meaning. Gaps show where
  federal work has no skill on their side: polygraph, criminal investigations.

## Part 5 — How good is it? (1 min) · tab **How good is it?** (backup: `reports/evaluation.xlsx`)

- **Gold set:** 30 initiatives written for our federal job families: 10 for tuning, 20 held
  out for testing. Two people labeled every one independently and blind.
- **Result on the 20 test initiatives (tasks), averaged over the two labelers:**

  | Method | Precision | Recall | F1 |
  |---|---|---|---|
  | Match the whole initiative at once (baseline) | 0.46 | 0.47 | 0.46 |
  | Split into activities, nearest task | 0.62 | 0.56 | 0.59 |
  | **Split into activities, AI picks the task (Claude Opus 5.5)** | **0.60** | **0.78** | **0.67** |
  | *Two people agree with each other* | | | *0.52* |

  > "Our pipeline beats the baseline by 0.21, and it matches each labeler better than the two
  > labelers match each other. We picked the method on the 10 dev initiatives and only then
  > scored the 20 test ones."
- Point at the dashed line on the chart: that's human agreement.
- Same pipeline, two LLMs (on the earlier draft key): Groq gpt-oss-120b 0.70 → Claude Opus 5.5
  0.78. Cost: 60 Claude calls for all 30 initiatives, about $0.74, cached.

## Part 6 — Try one live (30 s, optional)

Type into **…or write your own**: *"Modernize patient scheduling at VA hospitals"*.
- > "Typed text uses the fast offline matcher, so the demo never waits on an API."

---

## Likely questions

| Question | Answer |
|---|---|
| Where do the tasks come from? | 2,983 task statements extracted from 475 USAJobs postings (sampled from a 2,600-posting corpus), embedded and clustered (HDBSCAN, kept only topics stable across 10 seeds), then arranged in a Ward hierarchy. |
| Isn't the gold set biased if you wrote it? | The initiatives were written before running the pipeline, and the author did **not** label. Two other people labeled all 30 independently and blind. Their agreement is 0.53 task F1, and we report it next to our scores. The test split was never used for tuning. |
| Why not one agreed answer key? | We scored against each labeler separately, plus strict (both chose) and lenient (either chose) brackets: 0.56 and 0.76. That shows the range without one person settling the disputes. |
| Why does it agree more with Labeler A (0.82) than Labeler B (0.52)? | Labeler A picks more tasks per initiative (3.3 vs 2.6). The pipeline also returns about 3.7 and leans to recall. The average is the fair headline. |
| Why an LLM for matching? | Matching to one averaged point per task blurred related tasks. Letting the LLM choose among the top 5 candidates raised test F1 from 0.59 to 0.67. |
| Which LLM? | Claude Opus 5.5 (course key), with the open Groq model as a comparison: 0.78 vs 0.70 test F1 on the draft key, same prompts and the same dev-only tuning. |
| What about the skills team (Section B)? | Until their skill taxonomy is joined, skills use the O*NET Skills list; the pipeline swaps in theirs without code changes. |
| What would you do next? | A "no good match" option (T20); tune the skill weights on the dev labels and add co-occurrence (needs Section B's posting data); more initiatives, including outside federal work. |

## Rehearsal log

| Date | Who | Time | Notes |
|---|---|---|---|
| | | | |
| | | | |
