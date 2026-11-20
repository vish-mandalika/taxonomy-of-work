# Sprint 5 demo script: initiative → tasks → skills

About 8 minutes live, plus questions. Presenter: Abhisek. Vish covers the skill-affinity part
once his mapping table is in (Part 4).

The numbers below are from the **provisional** gold set (author key). Update them from
`reports/evaluation.xlsx` → `S5_Task_Eval` after the labels are adjudicated.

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
   > "One goal crosses three kinds of work. Matching the whole sentence at once misses that.
   > Splitting it into activities finds all three."

**T09 · Cost out a new aircraft maintenance program** (the biggest improvement)
- > "Matching the whole text at once grabs the word *maintenance* and returns inventory,
  > construction review and scheduling: F1 0.29. Split into activities, it finds cost
  > estimating, program analysis and monthly reporting: all three expected tasks, F1 1.0."

**T20 · Social-media recruiting campaign** (the honest limit)
- > "Our postings have no marketing work, so there's no right task to find. The system still
  > forces matches, mostly to HR position classification. Next sprint: a 'no good match'
  > option, so it says *not in our taxonomy* instead of guessing."

## Part 4 — Tasks → skills (1.5 min) · same page, scroll to **Skills** · Vish presents

Until Vish's `demo/data/task_skill_map.csv` lands, this section shows a **sample** table
(yellow "Sample data" banner; meaning similarity only, from `python -m src.demo.sample_skill_map`).
His table replaces it automatically, and the co-occurrence and O*NET prior bars appear.
**Don't present the sample numbers as results.**

- Show T17's top skills. Explain the three signals for one skill:
  **meaning similarity**, **co-occurrence** in the same postings, and the **O*NET prior**.
- Open one skill under **Why this skill?**: the tasks it comes from, each signal's value,
  and a real posting statement (with posting title and agency) as evidence.
- > "Every skill comes with its evidence. You can see *why* it was suggested."

## Part 5 — How good is it? (1 min) · tab **How good is it?** (backup: `reports/evaluation.xlsx`)

- **Gold set:** 30 initiatives written for our federal job families. 10 were used for tuning, 20 held out for testing,
  and each one is labeled by two people.
- **Result on the 20 test initiatives (tasks):**

  | Method | Precision | Recall | F1 |
  |---|---|---|---|
  | Match the whole initiative at once | 0.54 | 0.58 | 0.56 |
  | Split into activities + AI pick (Groq gpt-oss-120b) | 0.64 | 0.77 | 0.70 |
  | **Split into activities + AI pick (Claude Opus 5.5)** | **0.77** | **0.80** | **0.78** |

  > "We picked the method on the 10 dev initiatives and only then scored it on the 20 test ones.
  > The first version we tried did *not* beat the baseline on test, so we report all variants
  > honestly in the notebook."
- Same pipeline, two LLMs: switching from the open Groq model to Claude Opus 5.5 raised F1 from
  0.70 to 0.78. Cost: 60 Claude calls for all 30 initiatives, about $0.74, cached.

## Part 6 — Try one live (30 s, optional)

Type into **…or write your own**: *"Modernize patient scheduling at VA hospitals"*.
- > "Typed text uses the fast offline matcher, so the demo never waits on an API."

---

## Likely questions

| Question | Answer |
|---|---|
| Where do the tasks come from? | 2,983 task statements extracted from 475 USAJobs postings (sampled from a 2,600-posting corpus), embedded and clustered (HDBSCAN, kept only topics stable across 10 seeds), then arranged in a Ward hierarchy. |
| Isn't the gold set biased if you wrote it? | The initiatives were written before running the pipeline. Two people label each one independently, and we report their agreement. The test split was never used for tuning. |
| Why an LLM for matching? | Matching to one averaged point per task blurred related tasks. Letting the LLM choose among the top 5 candidates raised F1 from 0.68 to 0.78 on test (Claude). |
| Which LLM? | Claude Opus 5.5 (course key), with the open Groq model as a comparison: 0.78 vs 0.70 test F1, same prompts and the same dev-only tuning. |
| What about the skills team (Section B)? | Until their skill taxonomy is joined, skills use the O*NET Skills list; the pipeline swaps in theirs without code changes. |
| What would you do next? | A "no good match" option (T20), gold labels adjudicated, Section B skills, and initiatives outside federal work. |

## Rehearsal log

| Date | Who | Time | Notes |
|---|---|---|---|
| | | | |
| | | | |
