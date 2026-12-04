"""Package our task taxonomy for the Section B skills team.

  python -m src.section_b.export_for_section_b

Writes exports/section_a_tasks/ (zip it and send):
  task_taxonomy.csv       one row per task (46), in a layout close to Section B's
                          hierarchy_k100_reviewed.csv: id, name, description, status, size, l2, l3,
                          postings, agencies, job families, O*NET comparison, 3 example statements
  task_statements.csv     every statement behind a task: task, text, posting id/title, agency,
                          job family (2,034 rows)
  posting_tasks.csv       posting_id -> task_id with statement counts, for co-occurrence if their
                          postings overlap ours
  README.md               what the files are and how they were built
Only derived, public data (USAJobs postings); nothing from the initiative gold set.
"""
import json
from pathlib import Path

import pandas as pd

TAXONOMY = Path("demo/data/taxonomy.json")
STATEMENTS = Path("demo/data/statements.csv.gz")
OUT = Path("exports/section_a_tasks")

README = """# Section A (Team 2) task taxonomy: hand-off for Section B

A taxonomy of **work tasks** learned from federal job postings (USAJobs).
{statements:,} task statements from {postings:,} postings, grouped into **{n_tasks} tasks**,
**{n_l2} groups** (L2) and **{n_l3} areas** (L3).

## How it was built
1. Postings: a USAJobs sample covering 11 job families.
2. Task statements: duty sentences extracted from each posting.
3. Embeddings: `sentence-transformers/all-MiniLM-L6-v2`.
4. Clustering: HDBSCAN; only topics that are stable across 10 random seeds are kept (`status =
   persistent`). Three are less stable (`provisional`).
5. Hierarchy: Ward clustering of the task centroids into groups and areas; names proposed by an LLM and
   reviewed by the team.
6. Check: every task is compared with its closest O*NET task and work activity (GWA).

## Files
| File | Rows | What |
|---|---|---|
| `task_taxonomy.csv` | {n_tasks} | One row per task: id, name, description, status, size, group, area, postings, agencies, job families, O*NET comparison, 3 examples |
| `task_statements.csv` | {statements:,} | Every statement behind a task, with posting id, title, agency and job family |
| `posting_tasks.csv` | {n_pt:,} | posting_id → task_id with the number of statements. Lets you measure which of your skills appear in the same postings as our tasks, if your corpus includes these USAJobs postings |

## How we use your skills
We map each of our tasks to your skill topics (`branch = skill`; requirement and generic topics
left out). We use meaning similarity between our task and your topic, plus co-occurrence in the
same postings if you can share posting → topic assignments.

Questions: Abhisek (Section A, Team 2).
"""


def main():
    d = json.loads(TAXONOMY.read_text(encoding="utf-8"))
    l2 = {n["id"]: n for n in d["l2"]}
    l3 = {n["id"]: n for n in d["l3"]}
    st = pd.read_csv(STATEMENTS, dtype={"leaf": str})
    OUT.mkdir(parents=True, exist_ok=True)

    rows = []
    for x in d["leaves"]:
        fams = sorted(x["families"].items(), key=lambda kv: -kv[1])
        rows.append({
            "task_id": x["id"], "name": x["name"], "description": x["description"],
            "status": "provisional" if x["provisional"] else "persistent",
            "size": x["statements"], "postings": x["postings"], "agencies": x["agencies"],
            "l2_id": x["l2"], "l2_name": l2[x["l2"]]["name"],
            "l3_id": x["l3"], "l3_name": l3[x["l3"]]["name"],
            "job_families": "; ".join(f"{k} ({v})" for k, v in fams),
            "onet_nearest_task": x["onet"]["nearest_task"],
            "onet_nearest_sim": round(x["onet"]["nearest_sim"], 3),
            "onet_top_work_activity": x["onet"]["top_gwa"],
            "example_1": x["examples"][0] if len(x["examples"]) > 0 else "",
            "example_2": x["examples"][2] if len(x["examples"]) > 2 else "",
            "example_3": x["examples"][4] if len(x["examples"]) > 4 else "",
        })
    tax = pd.DataFrame(rows).sort_values(["l3_id", "l2_id", "task_id"])
    tax.to_csv(OUT / "task_taxonomy.csv", index=False)

    stm = st.rename(columns={"leaf": "task_id", "agency": "agency"})[
        ["task_id", "statement_id", "text", "membership", "posting_id", "posting_title", "agency",
         "job_family"]].sort_values(["task_id", "posting_id"])
    stm.to_csv(OUT / "task_statements.csv", index=False)

    pt = (st.groupby(["posting_id", "leaf"]).size().rename("statements").reset_index()
          .rename(columns={"leaf": "task_id"}))
    pt.to_csv(OUT / "posting_tasks.csv", index=False)

    (OUT / "README.md").write_text(README.format(
        statements=d["totals"]["statements"], postings=d["totals"]["postings"],
        n_tasks=len(tax), n_l2=len(l2), n_l3=len(l3), n_pt=len(pt)), encoding="utf-8")
    print(f"wrote {OUT}/: {len(tax)} tasks, {len(stm)} statements, {len(pt)} posting-task rows")


if __name__ == "__main__":
    main()
