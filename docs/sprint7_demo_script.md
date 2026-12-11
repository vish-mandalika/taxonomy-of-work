# Sprint 7 demo script: final presentation (15 min)

Format from the brief: **problem overview 2 min, solution walkthrough 8 min, live demo 5 min.**
Presenters are suggestions; agree them as a team. Abhisek owns the live demo (Part 3) and the
initiative steps in Part 2.

All numbers are from the `final-demo` tag (e164b6c) and the reports named next to them. The demo
runs on that tag; **don't regenerate `taxonomy.json` or the LLM cache** before presenting.

---

## Before the demo (15 minutes before)

- [ ] Stop any app that is already running (Ctrl+C in its terminal). An app left running for
      days can mix old and new code after a pull.
- [ ] `cd taxonomy-of-work && source .venv/bin/activate` (the code is the `final-demo` tag; this
      branch adds only docs and `demo/requirements.txt`)
- [ ] `HF_HUB_OFFLINE=1 streamlit run demo/app.py`. Offline mode stops the embedding model from
      calling the internet.
- [ ] Open `http://localhost:8501/?view=Initiatives&initiative=T17` (shareable link straight to T17).
- [ ] Warm up: click each Quick pick once (T17, T09, T20, X01) and type one line into **Find
      tasks**, so the models are loaded before the audience watches.
- [ ] Have `docs/sprint7_demo_upload.csv` ready to drag in (4 rows, all cached: maps with no key).
- [ ] Browser zoom 125%, light theme, other tabs closed, notifications off.
- [ ] Backup: open `docs/demo_screens/` (taken 2026-12-11 from `final-demo`: explorer, T17, T09,
      T20, X01, scores) in an image viewer, ready to switch to.

**Why it can't break:** the 30 gold initiatives, T17/T09/T20 and X01 are in the committed LLM
cache, so they map with **no API call and no key**. New typed text needs `ANTHROPIC_API_KEY` in
`.env`; without it the app says so and offers the offline baseline.

**Known cosmetic gap:** the leaf renames from PR #20 are in the database but not in
`taxonomy.json`, so the app shows the older task names. Don't call attention to it; if asked, see
the questions table.

---

## Part 1 — The problem (2 min, slides or no screen) · suggested: Vish

> "A manager says: *we need to investigate fraud in a benefits program.* Which work does that
> involve, and which skills? Today someone guesses, or hires a consultant. HR platforms want to
> answer this from data, to plan hiring, training and internal moves."

> "Two sections built the two halves. Section A, us, built a **taxonomy of tasks** from federal job
> postings. Section B built a **taxonomy of skills**. Together they answer: initiative → tasks →
> skills, with evidence."

- **Data:** 2,600 USAJobs postings; task statements extracted from the duties text.
- **Reference standards:** O*NET 31.0 for tasks and skills; Section B's skill topics.
- **Scope, stated up front:** federal postings only. That's a strength for evidence (official
  duty statements, many occupations: investigators, engineers, nurses, IT, HR) and a limit for
  private-sector work like marketing. T20 in the live demo shows that limit honestly.

## Part 2 — Solution walkthrough (8 min)

### 2a. Building the taxonomy (2.5 min) · tab **Explore the taxonomy** · suggested: Sid

1. Sunburst: **5 areas → 12 groups → 46 tasks**, learned from **2,034 task statements** in
   **451 postings**.
   > "Nobody hand-wrote these categories; they come from clustering what postings actually say."
2. Pipeline in one line each: extract statements (rules) → embed (MiniLM) → cluster (HDBSCAN,
   kept only topics stable across 10 seeds) → name them → Ward hierarchy.
3. Click **Equipment, systems and IT** → **Install, maintain and repair…** → task **050**.
   > "Every task is backed by real statements, and lines up with an O*NET task (open *How it
   > compares with O*NET*)."
4. Change **Job family** to *Medical, Hospital, Dental, and Public Health*: the picture changes.

### 2b. Initiative → tasks (3 min) · tab **Initiatives** · Abhisek

Point at the strip at the top first: **Initiative → Activities → Tasks → Skills**.

**T17 · Investigate benefits fraud** (Quick pick "Main example")
1. Read the initiative out loud.
2. **Step 1, activities:** "Claude (Opus 5.5) breaks the goal into 8 concrete activities, written
   like job-posting duties."
3. **Step 2, tasks:** three task cards: **criminal investigations (032)**, **legal support
   (031)**, **audit (019)**. Point at "activities 1, 3, 4, 5, 6, 7, 8" on 032:
   > "Most of the work is investigation, and you can see which activities chose each task."
4. **Supporting postings** under the 032 card:
   > "And here's why we believe it: real duty lines from three different postings. *Advise
   > federal prosecutors… Conduct interviews of victims and witnesses…* with the agency for each."
5. > "Matching the whole sentence at once returns polygraph exams and record-keeping, F1 0.17.
   > Splitting it into activities finds all three kinds of work, F1 0.70."

**T09 · Cost out aircraft maintenance** (Quick pick "Biggest gain"), 20 seconds:
> "The whole-text match grabs the word *maintenance*: F1 0.33. Split into activities it finds cost
> estimating, monthly reports and program analysis: F1 0.83."

### 2c. Tasks → skills (1.5 min) · same page, **Step 3 Skills** · suggested: Vish

- Back on T17: top 7 skills (Judgment and Decision Making, Critical Thinking, Reading
  Comprehension, Persuasion, Writing…).
- **Why this skill?** panel: the tasks a skill comes from, its meaning similarity and its O*NET
  prior. > "Every skill comes with its evidence."
- Scroll to **Section B's skill taxonomy** for the same tasks: the cross-section link (their topics matched
  to our tasks by meaning).
- Be honest: skill test F1 **0.28**; the two human labelers agree with each other at only **0.36**.
  Section B topic precision@5 **35%** (LLM judge, conservative).

### 2d. How good is it? (1 min) · tab **How good is it?** · Abhisek

| Method (20 held-out test initiatives, tasks) | P | R | F1 |
|---|---|---|---|
| Whole initiative at once (baseline) | 0.46 | 0.47 | 0.46 |
| Split into activities, nearest task | 0.62 | 0.56 | 0.59 |
| **Split into activities, Claude picks the task** | **0.60** | **0.78** | **0.67** |
| *Two human labelers agree with each other* | | | *0.52* |

> "+0.21 over the baseline, and it agrees with each labeler better than the labelers agree with
> each other. Method chosen on 10 dev initiatives; the 20 test ones were scored once."

Source: `reports/sprint5_eval_summary.csv`; skills: `reports/sprint5_tuning.md`.

## Part 3 — Live demo (5 min) · Abhisek

**1. "No match" (1 min).** Quick pick **T20 · Social-media recruiting campaign**.
- Status label: **Partly outside our taxonomy**. The unmatched activity is listed: *produce short
  promotional videos…*
  > "Federal postings have no marketing work. Instead of forcing it onto a task, the system says
  > so, and keeps the HR side it can support: recruiting and HR advisory."

**2. Something new (1.5 min).** Quick pick **X01 · TA example: adopt AI**.
- *"A company wants more of its people to adopt AI."* → training programs, IT policies, compliance,
  project planning, technical support.
  > "A one-line goal outside our gold set still breaks down into concrete work."
- **Optional, only with a key in `.env`:** type a goal from the audience into **…or describe your
  own** and press **Map it with the full pipeline (Claude)**. About 10 s, 2 Claude calls,
  about $0.02; the call count and cost appear next to the status.
  Suggested if nobody offers one: *"Modernize patient scheduling at VA hospitals."*

**3. Many at once (1.5 min).** Scroll to **Many initiatives at once**, drop in
`docs/sprint7_demo_upload.csv`, press **Map all 4 with the full pipeline**.
- 4 of 4 mapped, **0 new API calls, $0.00** (all cached), status markers 🟢 🟢 🟠 🟢.
- Point at the downloads: summary, tasks, skills, activities, postings.
  > "Same pipeline from the command line: `python -m src.run --csv file.csv`. Every run is logged
  > with calls, tokens and cost, and a bad row doesn't stop the batch."

**4. Close (1 min).**
> "Type a goal, get the work it involves, the skills it needs, and real postings as evidence,
> measured against human labels. A new initiative costs about two cents; repeats are free."

---

## If something fails

| Problem | Do this |
|---|---|
| App won't start or freezes | Switch to `docs/demo_screens/` screenshots and keep talking. |
| "No API key" when typing new text | Expected without `.env`. Say "new text needs the key; everything cached works", use X01 instead. |
| API error / slow network | Same: stick to the Quick picks and the CSV upload, which never call the API. |
| Upload says a row failed | That's the error handling: the other rows still map. Point at the error column. |

## Likely questions

| Question | Answer |
|---|---|
| Why only federal jobs? | USAJobs has an official API and structured duty statements, so tasks are clean and traceable. The cost is scope: T20 shows how the system flags work outside it instead of guessing. |
| Where do the tasks come from? | Task statements extracted from USAJobs duties, embedded with MiniLM, clustered with HDBSCAN (only topics stable across 10 seeds kept), named, and arranged in a Ward hierarchy, compared against O*NET. |
| Why not co-occurrence for skills? | We tested it: tagging our postings' qualifications with O*NET skills was 39% and then 24% precise against a 60% stop rule we set in advance, so we dropped it (`reports/sprint5_cooc_decision.md`). Section B's postings are a different set, so no posting is shared between sections. Next step: extract skills from the same postings, with an LLM rather than embeddings. |
| Isn't the gold set biased if you wrote it? | The initiatives were written before running the pipeline and the author did not label. Two other people labeled all 30 independently and blind; their agreement (0.52) is reported next to our score. |
| Why an LLM for the task pick? | Matching to one averaged point per task blurred related tasks. Letting Claude choose among the top 5 candidates raised test F1 from 0.59 to 0.67. |
| Is it reproducible? | Every LLM answer is cached on disk; `--cache-only` reproduces the Sprint 5 results exactly (110/110 initiative–task pairs, 0 API calls). 40 automated tests run without a key. |
| What does it cost? | About 3,600 tokens and $0.02 per new initiative (2 Claude calls). Sprint 6 total: $0.02. |
| Why are some task names different from the report? | The improved names are in the database; the demo still uses the previous export so its cached results stay exactly reproducible. |
| What next? | Skills from the same postings (LLM tagging), a broader corpus beyond federal jobs, and Section B's task list mapped to ours. |

## Rehearsal log

| Date | Who | Time | Notes |
|---|---|---|---|
| | | | |
| | | | |
