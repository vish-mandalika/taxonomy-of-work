"""Turn the filled adjudication sheet into the final gold labels.

  python -m src.initiatives.make_gold

Reads data/initiatives/adjudicate.xlsx (written by src.initiatives.agreement, final_tasks and
final_skills filled in by the labelers at the adjudication meeting) and writes
data/initiatives/gold.csv: initiative_id, split, tasks, skills, decision_notes.

Refuses to write anything while any initiative is missing a final label or uses an unknown task
id or skill name, so a half-finished meeting can't become the gold set. Once gold.csv exists,
map_tasks / evaluate_mapping / build_eval_xlsx use it instead of the provisional author key.
"""
import sys

import pandas as pd

from src.initiatives import agreement as ag
from src.initiatives import common as c
from src.initiatives import map_tasks as mt


def main():
    if not ag.MEETING.exists():
        sys.exit(f"{ag.MEETING} not found: run python -m src.initiatives.agreement first")
    df = pd.read_excel(ag.MEETING, sheet_name="Adjudicate", dtype=str).fillna("")
    inits = c.load_initiatives()
    missing_ids = sorted(set(inits.initiative_id) - set(df.initiative_id))
    empty = df[(df.final_tasks.str.strip() == "") | (df.final_skills.str.strip() == "")]
    leaf_ids = set(c.load_leaves().leaf)
    errors = c.check_labels(df, "final_tasks", "final_skills", leaf_ids, "adjudicate")
    if missing_ids:
        errors.append(f"initiatives not in the sheet: {missing_ids}")
    if len(empty):
        errors.append(f"{len(empty)} initiatives still need final labels: "
                      + ", ".join(empty.initiative_id))
    if errors:
        print("\n".join(errors))
        sys.exit("gold.csv NOT written")

    split = dict(zip(inits.initiative_id, inits.split))
    gold = pd.DataFrame({
        "initiative_id": df.initiative_id,
        "split": df.initiative_id.map(split),
        "tasks": df.final_tasks.map(lambda v: ";".join(c.task_ids(v))),
        "skills": df.final_skills.map(lambda v: ";".join(c.split_list(v))),
        "decision_notes": df.decision_notes,
    }).sort_values("initiative_id")
    gold.to_csv(mt.GOLD, index=False)
    n_t = gold.tasks.str.count(";").add(1).mean()
    n_s = gold.skills.str.count(";").add(1).mean()
    print(f"wrote {mt.GOLD}: {len(gold)} initiatives, {n_t:.1f} tasks and {n_s:.1f} skills on average")
    print("next: python -m src.initiatives.evaluate_mapping && python -m src.report.build_eval_xlsx")


if __name__ == "__main__":
    main()
