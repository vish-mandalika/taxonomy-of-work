"""Score labeler agreement on the initiative gold set and draft the adjudication list.

  python -m src.initiatives.agreement

Reads the filled data/initiatives/labeling/<name>.xlsx. For each initiative's two labelers:
task-set F1 and Jaccard, skill-set F1. Writes
  reports/sprint5_label_agreement.csv   one row per initiative
  data/initiatives/adjudicate.csv       agreed labels + the ones only one labeler chose,
                                        with an empty final_* column to settle together
Initiatives that a labeler hasn't filled in yet are reported as pending.
"""
import pandas as pd

from src.initiatives import common as c

OUT = "reports/sprint5_label_agreement.csv"
ADJ = c.DIR / "adjudicate.csv"


def f1(a, b):
    a, b = set(a), set(b)
    if not a and not b:
        return 1.0
    return 2 * len(a & b) / (len(a) + len(b))


def jaccard(a, b):
    a, b = set(a), set(b)
    return len(a & b) / len(a | b) if a | b else 1.0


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
                "labelers": " & ".join(grp.labeler)}
        if len(done) < 2:
            out.append({**base, "status": "pending"})
            continue
        (a_name, a), (b_name, b) = [(r.labeler, r) for r in done.itertuples()][:2]
        ta, tb = c.task_ids(a.tasks), c.task_ids(b.tasks)
        sa, sb = c.split_list(a.skills), c.split_list(b.skills)
        out.append({**base, "status": "done", "task_f1": round(f1(ta, tb), 3),
                    "task_jaccard": round(jaccard(ta, tb), 3), "skill_f1": round(f1(sa, sb), 3),
                    "n_tasks_a": len(ta), "n_tasks_b": len(tb)})
        adj.append({"initiative_id": iid, "agreed_tasks": ";".join(sorted(set(ta) & set(tb))),
                    "labeler_a": a_name, "only_a": ";".join(sorted(set(ta) - set(tb))),
                    "labeler_b": b_name, "only_b": ";".join(sorted(set(tb) - set(ta))),
                    "agreed_skills": ";".join(sorted(set(sa) & set(sb))),
                    "disputed_skills": ";".join(sorted(set(sa) ^ set(sb))),
                    "final_tasks": "", "final_skills": ""})

    res = pd.DataFrame(out)
    res.to_csv(OUT, index=False)
    if adj:
        pd.DataFrame(adj).to_csv(ADJ, index=False)
    done = res[res.status == "done"]
    print(f"{len(done)}/{len(res)} initiatives double-labeled")
    if len(done):
        print(done[["task_f1", "task_jaccard", "skill_f1"]].mean().round(3).to_string())
    print(f"wrote {OUT}" + (f" and {ADJ}" if adj else ""))


if __name__ == "__main__":
    main()
