"""Shared helpers for the Sprint 5 initiative gold set (data/initiatives/)."""
from pathlib import Path

import pandas as pd

DIR = Path("data/initiatives")
INITIATIVES = DIR / "initiatives.csv"        # blind: id, split, family, title, description
AUTHOR_KEY = DIR / "author_key.csv"          # author's expected tasks/skills; don't show labelers
ASSIGNMENT = DIR / "label_assignment.csv"
LABEL_DIR = DIR / "labeling"                 # one xlsx per labeler, filled in by hand
LEAVES = Path("reports/sprint4_onet_final_leaves.csv")   # the 46 leaves of the final taxonomy
TOPIC_LABELS = Path("reports/sprint4_topic_labels.csv")

LABELERS = ["Labeler_A", "Labeler_B"]   # two independent, blind labelers (names kept out of reports); the initiatives' author did not label

# O*NET 31.0 Skills (2.A basic + 2.B cross-functional), the provisional skill vocabulary
# until Section B's skill taxonomy is confirmed. Same element_ids as onet_skills.
ONET_SKILLS = {
    "2.A.1.a": "Reading Comprehension", "2.A.1.b": "Active Listening", "2.A.1.c": "Writing",
    "2.A.1.d": "Speaking", "2.A.1.e": "Mathematics", "2.A.1.f": "Science",
    "2.A.2.a": "Critical Thinking", "2.A.2.b": "Active Learning", "2.A.2.c": "Learning Strategies",
    "2.A.2.d": "Monitoring", "2.B.1.a": "Social Perceptiveness", "2.B.1.b": "Coordination",
    "2.B.1.c": "Persuasion", "2.B.1.d": "Negotiation", "2.B.1.e": "Instructing",
    "2.B.1.f": "Service Orientation", "2.B.2.i": "Complex Problem Solving",
    "2.B.3.a": "Operations Analysis", "2.B.3.b": "Technology Design",
    "2.B.3.c": "Equipment Selection", "2.B.3.d": "Installation", "2.B.3.e": "Programming",
    "2.B.3.g": "Operations Monitoring", "2.B.3.h": "Operation and Control",
    "2.B.3.j": "Equipment Maintenance", "2.B.3.k": "Troubleshooting", "2.B.3.l": "Repairing",
    "2.B.3.m": "Quality Control Analysis", "2.B.4.e": "Judgment and Decision Making",
    "2.B.4.g": "Systems Analysis", "2.B.4.h": "Systems Evaluation", "2.B.5.a": "Time Management",
    "2.B.5.b": "Management of Financial Resources",
    "2.B.5.c": "Management of Material Resources",
    "2.B.5.d": "Management of Personnel Resources",
}
SKILL_NAMES = set(ONET_SKILLS.values())


def read_csv(path, **kw):
    return pd.read_csv(path, encoding="utf-8-sig", dtype=str, keep_default_na=False, **kw)


def load_initiatives():
    return read_csv(INITIATIVES)


def load_leaves():
    """46 leaves: leaf (3-digit id), leaf_name, l2_name, l3_name, statements, provisional."""
    df = read_csv(LEAVES)
    df["leaf"] = df["leaf"].str.zfill(3)
    return df.sort_values(["l3_id", "l2_id", "leaf"]).reset_index(drop=True)


def split_list(value):
    """'004; 13;011' -> ['004', '013', '011'] for task ids; skill names are kept as typed."""
    items = [x.strip() for x in str(value).replace(",", ";").split(";")]
    return [x for x in items if x]


def task_ids(value):
    return [x.zfill(3) if x.isdigit() else x for x in split_list(value)]


def check_labels(df, task_col, skill_col, leaf_ids, where):
    """Return a list of error strings for unknown task ids or skill names."""
    errors = []
    for _, row in df.iterrows():
        bad_t = [t for t in task_ids(row[task_col]) if t not in leaf_ids]
        bad_s = [s for s in split_list(row[skill_col]) if s not in SKILL_NAMES]
        if bad_t:
            errors.append(f"{where} {row['initiative_id']}: unknown task ids {bad_t}")
        if bad_s:
            errors.append(f"{where} {row['initiative_id']}: unknown skills {bad_s}")
    return errors


def load_label_sets():
    """{labeler: {initiative_id: (set(task_ids), set(skills))}} for every labeler whose sheet has
    all 30 initiatives labeled; partly filled sheets are skipped."""
    inits = set(load_initiatives().initiative_id)
    out = {}
    for name in LABELERS:
        path = LABEL_DIR / f"{name}.xlsx"
        if not path.exists():
            continue
        df = pd.read_excel(path, sheet_name="Label", dtype=str).fillna("")
        done = df[df.tasks.str.strip() != ""]
        if set(done.initiative_id) >= inits:
            out[name] = {r.initiative_id: (set(task_ids(r.tasks)), set(split_list(r.skills)))
                         for r in done.itertuples()}
    return out
