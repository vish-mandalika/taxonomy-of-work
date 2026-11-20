"""Score labeler agreement on the initiative gold set and draft the adjudication list.

  python -m src.initiatives.agreement

Reads the filled data/initiatives/labeling/<name>.xlsx for every name in common.LABELERS (2 or
more). For each initiative and each pair of labelers: task-set F1 and Jaccard, skill-set F1; the
initiative's score is the mean over pairs, and every pair also gets its own column. Writes
  reports/sprint5_label_agreement.csv   one row per initiative
  data/initiatives/adjudicate.csv       labels by vote: unanimous, majority (> half) and split
                                        (who chose what)
  data/initiatives/adjudicate.xlsx      the meeting sheet: each initiative with its text, the
                                        labels everyone chose and each labeler's extras (with task
                                        names), hardest first; fill final_tasks / final_skills,
                                        then python -m src.initiatives.make_gold
The meeting sheet is never overwritten once any final_* cell is filled in.
Initiatives with fewer than two filled sheets are reported as pending.
"""
from itertools import combinations

import pandas as pd

from src.initiatives import common as c

OUT = "reports/sprint5_label_agreement.csv"
ADJ = c.DIR / "adjudicate.csv"
MEETING = c.DIR / "adjudicate.xlsx"
FINAL = ["final_tasks", "final_skills", "decision_notes"]


def f1(a, b):
    a, b = set(a), set(b)
    if not a and not b:
        return 1.0
    return 2 * len(a & b) / (len(a) + len(b))


def jaccard(a, b):
    a, b = set(a), set(b)
    return len(a & b) / len(a | b) if a | b else 1.0


def votes(sets, kind):
    """Split labels by how many labelers chose them: all, more than half, or fewer."""
    n = len(sets)
    count = {}
    for name, chosen in sets.items():
        for x in chosen:
            count.setdefault(x, []).append(name)
    pick = lambda test: ";".join(sorted(x for x, who in count.items() if test(len(who))))
    return {f"unanimous_{kind}": pick(lambda k: k == n),
            f"majority_{kind}": pick(lambda k: n / 2 < k < n),
            f"split_{kind}": ";".join(f"{x} ({','.join(who)})" for x, who in sorted(count.items())
                                       if len(who) <= n / 2)}


def meeting_sheet(labels, res, inits):
    """One row per initiative for the adjudication meeting, lowest task agreement first."""
    if MEETING.exists():
        old = pd.read_excel(MEETING, sheet_name="Adjudicate", dtype=str).fillna("")
        if (old[FINAL[:2]].apply(lambda col: col.str.strip() != "")).any().any():
            print(f"kept {MEETING}: final labels already being filled in")
            return
    leaves = c.load_leaves()
    name = dict(zip(leaves.leaf, leaves.leaf_name))
    show = lambda ids: "\n".join(f"{t} {name.get(t, '?')}" for t in sorted(ids))
    rows = []
    for r in res[res.status == "done"].sort_values(["task_f1", "initiative_id"]).itertuples():
        grp = labels[(labels.initiative_id == r.initiative_id) & (labels.tasks.str.strip() != "")]
        tasks = {g.labeler: set(c.task_ids(g.tasks)) for g in grp.itertuples()}
        skills = {g.labeler: set(c.split_list(g.skills)) for g in grp.itertuples()}
        all_t, all_s = set.intersection(*tasks.values()), set.intersection(*skills.values())
        row = {"initiative_id": r.initiative_id, "split": r.split,
               "title": inits.loc[r.initiative_id, "title"],
               "description": inits.loc[r.initiative_id, "description"],
               "task_f1": r.task_f1, "tasks_all_chose": show(all_t)}
        for who, t in tasks.items():
            row[f"tasks_only_{who}"] = show(t - all_t)
        row["skills_all_chose"] = "; ".join(sorted(all_s))
        for who, sk in skills.items():
            row[f"skills_only_{who}"] = "; ".join(sorted(sk - all_s))
        for g in grp.itertuples():
            row[f"notes_{g.labeler}"] = g.notes
        rows.append({**row, **{f: "" for f in FINAL}})
    df = pd.DataFrame(rows)
    ref = pd.read_excel(c.LABEL_DIR / f"{c.LABELERS[0]}.xlsx", sheet_name=None, dtype=str)
    guide = pd.DataFrame({"how to adjudicate": [
        "Go row by row (lowest agreement first). Read the initiative, then the labels.",
        "final_tasks: task ids separated by ';' (e.g. 004;013). Usually keep tasks_all_chose, "
        "then decide each labeler's extras: keep it if a reasonable team would really do that work.",
        "final_skills: skill names from the Skills sheet, spelled exactly, separated by ';' (3-5).",
        "decision_notes: one line on any non-obvious call (useful for the report).",
        "When every row has final_tasks and final_skills: python -m src.initiatives.make_gold"]})
    with pd.ExcelWriter(MEETING, engine="openpyxl") as xw:
        df.to_excel(xw, sheet_name="Adjudicate", index=False)
        for sheet in ("Tasks", "Skills"):
            if sheet in ref:
                ref[sheet].to_excel(xw, sheet_name=sheet, index=False)
        guide.to_excel(xw, sheet_name="How to", index=False)
        style(xw.book["Adjudicate"], df)
    print(f"wrote {MEETING}")


def style(ws, df):
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    widths = {"initiative_id": 9, "split": 6, "title": 26, "description": 60, "task_f1": 8}
    for i, col in enumerate(df.columns, 1):
        ws.column_dimensions[get_column_letter(i)].width = widths.get(
            col, 34 if col.startswith(("tasks", "final")) else 28)
        head = ws.cell(row=1, column=i)
        head.font = Font(bold=True, color="FFFFFF")
        head.fill = PatternFill("solid", fgColor="B45309" if col in FINAL else "0B6E7F")
        for row in range(2, len(df) + 2):
            cell = ws.cell(row=row, column=i)
            cell.alignment = Alignment(wrap_text=True, vertical="top")
            if col in FINAL:
                cell.fill = PatternFill("solid", fgColor="FEF3C7")
    ws.freeze_panes = "C2"


def load_sheets(leaf_ids):
    rows, errors = [], []
    for name in c.LABELERS:
        path = c.LABEL_DIR / f"{name}.xlsx"
        if not path.exists():
            continue
        df = pd.read_excel(path, sheet_name="Label", dtype=str).fillna("")
        errors += c.check_labels(df, "tasks", "skills", leaf_ids, name)
        df["labeler"] = name
        rows.append(df)
    return pd.concat(rows, ignore_index=True), errors


def main():
    leaf_ids = set(c.load_leaves().leaf)
    labels, errors = load_sheets(leaf_ids)
    for e in errors:
        print("WARN", e)
    inits = c.load_initiatives().set_index("initiative_id")

    out, adj = [], []
    for iid, grp in labels.groupby("initiative_id"):
        done = grp[grp.tasks.str.strip() != ""]
        base = {"initiative_id": iid, "split": inits.loc[iid, "split"],
                "labelers": " & ".join(done.labeler)}
        if len(done) < 2:
            out.append({**base, "status": "pending"})
            continue
        tasks = {r.labeler: set(c.task_ids(r.tasks)) for r in done.itertuples()}
        skills = {r.labeler: set(c.split_list(r.skills)) for r in done.itertuples()}
        row = {**base, "status": "done"}
        pairs = list(combinations(tasks, 2))
        for a, b in pairs:
            row[f"task_f1_{a}_{b}"] = round(f1(tasks[a], tasks[b]), 3)
            row[f"skill_f1_{a}_{b}"] = round(f1(skills[a], skills[b]), 3)
        row["task_f1"] = round(sum(f1(tasks[a], tasks[b]) for a, b in pairs) / len(pairs), 3)
        row["task_jaccard"] = round(sum(jaccard(tasks[a], tasks[b]) for a, b in pairs) / len(pairs), 3)
        row["skill_f1"] = round(sum(f1(skills[a], skills[b]) for a, b in pairs) / len(pairs), 3)
        out.append(row)
        adj.append({"initiative_id": iid, "labelers": base["labelers"],
                    **votes(tasks, "tasks"), **votes(skills, "skills"),
                    "final_tasks": "", "final_skills": ""})

    res = pd.DataFrame(out)
    res.to_csv(OUT, index=False)
    if adj:
        pd.DataFrame(adj).to_csv(ADJ, index=False)
        meeting_sheet(labels, res, inits)
    done = res[res.status == "done"]
    print(f"{len(done)}/{len(res)} initiatives double-labeled")
    if len(done):
        cols = ["task_f1", "task_jaccard", "skill_f1"] + sorted(
            c_ for c_ in done if c_.startswith(("task_f1_", "skill_f1_")))
        print(done[cols].mean().round(3).to_string())
    print(f"wrote {OUT}" + (f" and {ADJ}" if adj else ""))


if __name__ == "__main__":
    main()
