"""Check the initiative gold set and write one blind labeling workbook per labeler.

  python -m src.initiatives.make_label_sheets

Each initiative goes to two labelers (with two labelers: both label all 30), so every
initiative gets two independent labels for agreement. Labelers see the initiative text, the
46 task leaves and the skill list, never data/initiatives/author_key.csv.
Writes data/initiatives/label_assignment.csv and data/initiatives/labeling/<name>.xlsx.
Re-running overwrites the workbooks, so don't re-run after people start filling them in.
"""
import itertools
import sys

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from src.initiatives import common as c

PAIRS = list(itertools.combinations(c.LABELERS, 2))   # (A,V) (A,S) (V,S)


def assign(ids):
    """Round-robin over the three pairs so dev and test are spread across all of them."""
    rows = []
    for i, iid in enumerate(ids):
        for name in PAIRS[i % len(PAIRS)]:
            rows.append({"initiative_id": iid, "labeler": name})
    return pd.DataFrame(rows)


def task_sheet(leaves, topics):
    desc = dict(zip(topics.topic_id.str[-3:], topics.human_description.where(
        topics.human_description != "", topics.llm_description)))
    ex = dict(zip(topics.topic_id.str[-3:], topics.example_1))
    return pd.DataFrame({
        "task_id": leaves.leaf,
        "task_name": leaves.leaf_name,
        "group_L2": leaves.l2_name,
        "area_L3": leaves.l3_name,
        "description": leaves.leaf.map(desc).fillna(""),
        "example_statement": leaves.leaf.map(ex).fillna(""),
    })


def style(ws, widths, wrap_cols=()):
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="0B6E7F")
    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(wrap_text=cell.column in wrap_cols, vertical="top")
    ws.freeze_panes = "A2"


INSTRUCTIONS = [
    "Label each initiative on the Label sheet, on your own; don't compare with teammates until the agreement step.",
    "tasks: the task_ids (from the Tasks sheet) the initiative would need, separated by ';', e.g. 004;013;011. "
    "Pick every leaf a reasonable team would actually do for this initiative, usually 2-5. Leave out 049 'Perform other duties as assigned'.",
    "skills: the skill names (from the Skills sheet, spelled exactly) that matter most, separated by ';', usually 3-5.",
    "If part of the initiative has no matching task in our taxonomy, say so in notes; don't force a weak match.",
    "confidence: high / medium / low for your task labels.",
    "Save the file with the same name and commit it (data/initiatives/labeling/<your name>.xlsx).",
]


def main():
    inits = c.load_initiatives()
    leaves = c.load_leaves()
    topics = c.read_csv(c.TOPIC_LABELS)
    leaf_ids = set(leaves.leaf)

    errors = []
    if len(inits) != 30 or inits.initiative_id.duplicated().any():
        errors.append(f"expected 30 unique initiatives, got {len(inits)}")
    if c.AUTHOR_KEY.exists():
        key = c.read_csv(c.AUTHOR_KEY)
        errors += c.check_labels(key, "expected_tasks", "expected_skills", leaf_ids, "author_key")
        missing = set(inits.initiative_id) - set(key.initiative_id)
        if missing:
            errors.append(f"author_key missing {sorted(missing)}")
    if errors:
        print("\n".join(errors))
        sys.exit(1)

    assignment = assign(list(inits.initiative_id))
    assignment.to_csv(c.ASSIGNMENT, index=False)
    c.LABEL_DIR.mkdir(parents=True, exist_ok=True)
    tasks = task_sheet(leaves, topics)
    skills = pd.DataFrame({"skill": list(c.ONET_SKILLS.values()),
                           "onet_element_id": list(c.ONET_SKILLS)})

    for name in c.LABELERS:
        mine = assignment[assignment.labeler == name].initiative_id
        label = inits[inits.initiative_id.isin(mine)][["initiative_id", "title", "description"]].copy()
        for col in ["tasks", "skills", "confidence", "notes"]:
            label[col] = ""
        path = c.LABEL_DIR / f"{name}.xlsx"
        with pd.ExcelWriter(path, engine="openpyxl") as xw:
            label.to_excel(xw, sheet_name="Label", index=False)
            tasks.to_excel(xw, sheet_name="Tasks", index=False)
            skills.to_excel(xw, sheet_name="Skills", index=False)
            pd.DataFrame({"instructions": INSTRUCTIONS}).to_excel(xw, sheet_name="Instructions", index=False)
            style(xw.sheets["Label"], [8, 30, 70, 22, 40, 11, 40], wrap_cols=(2, 3, 7))
            style(xw.sheets["Tasks"], [8, 45, 40, 32, 60, 70], wrap_cols=(5, 6))
            style(xw.sheets["Skills"], [34, 16])
            style(xw.sheets["Instructions"], [120], wrap_cols=(1,))
        print(f"{path}: {len(label)} initiatives")
    print(assignment.groupby("labeler").size().to_string())


if __name__ == "__main__":
    main()
