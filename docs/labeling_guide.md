# Labeling Guide: Task Statements (Section A)

Owner: Abhishek · Version 1 · Used for the Sprint 2 gold set

## Goal

For each gold posting, write down every **task** the job involves, one short statement per task.
These hand-written labels are the answer key used to score both extractors.

## What counts as a task

An activity the worker **does** on the job. Tasks usually appear in the job description or duties section.

## What to skip

- **Requirements and qualifications:** years of experience, degrees, certifications, "proficient in Excel"
- **Personal traits:** "team player", "detail-oriented", "strong communicator"
- **Company descriptions, benefits, salary, application instructions**
- **Vague catch-alls:** "other duties as assigned", "support the team"

## How to write each statement

1. **One action per statement.** "Analyze data and prepare reports" becomes two statements.
2. **Start with a base-form verb.** "Prepare", not "Prepares" or "Preparing".
3. **Drop filler.** Remove "You will be responsible for…", "The candidate will…", "Ability to…".
4. **Keep the object and key context.** "Prepare monthly financial reports", not just "Prepare reports". Aim for 12 words or fewer.
5. **Shared objects stay together** unless they are clearly different work.
   "Process invoices and receipts" stays as one. "Manage budgets and hire staff" becomes two.
6. **Each task once per posting**, even if the posting repeats it.

## Tricky cases

| Posting text | Label | Why |
|---|---|---|
| "Experience managing teams" | *(skip)* | A requirement, not a task |
| "Manage a team of five engineers" | Manage a team of five engineers | A task the worker performs |
| "Knowledge of SQL" | *(skip)* | A requirement |
| "Write SQL queries to extract sales data" | Write SQL queries to extract sales data | A task that uses a tool |
| "Prepare and present quarterly reports to management" | Prepare quarterly reports for management; Present quarterly reports to management | Two actions |

If unsure, write the statement anyway and put `yes` in the `unsure` column. We discuss these together.

## Worked example

> *Responsibilities: You will be responsible for maintaining the company website and updating product pages. Respond to customer emails within 24 hours. Other duties as assigned.*
> *Requirements: 2+ years of HTML/CSS experience.*

| statement |
|---|
| Maintain the company website |
| Update product pages |
| Respond to customer emails within 24 hours |

Skipped: "Other duties as assigned" (vague), the HTML/CSS line (requirement).

## Workflow

1. **Overlap set:** all three labelers label the **same 5 postings** first, without looking at each other's labels.
2. **Agreement check:** we compare the overlap labels. If agreement is low, we fix this guide before going on.
3. **Main set:** the remaining gold postings are split evenly between the three labelers.
4. **Format:** one row per statement in `labels.csv` (see the template). Use the exact `posting_id` from the database.

## Rules for a fair test

- Label from the posting text only. Do **not** look at either extractor's output first.
- Gold postings are never used to tune the extractor prompt. Tuning uses the dev set only.
