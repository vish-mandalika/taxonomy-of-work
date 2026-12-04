"""Map our 46 tasks to Section B's skill taxonomy, plus an O*NET <-> Section B crosswalk.

  HF_HUB_OFFLINE=1 python -m src.section_b.map_skills

Superseded for demo/data/task_sectionb_map.csv by src.mapping.sectionb (Sprint 6: dense, every
task x topic, judged variant). Kept for reference and for the crosswalk/coverage reports; it skips writing
task_sectionb_map.csv if that file was written by src.mapping.sectionb (has a `variant` column).

Input: data/section_b/hierarchy_k100_reviewed.csv (from the Section B team; 98 topics, of which
the 87 with branch = skill are used; requirement and generic topics are left out).

Signal: meaning similarity only, for now. Section B's file has no posting ids, so
co-occurrence can't be computed until they share posting -> topic assignments.
  semantic           cosine between the task centroid and the topic text "name: description"
                     (same MiniLM model the taxonomy was built with)
  semantic_centred   semantic minus the topic's mean over all 46 tasks, so broad topics that are
                     close to everything ("General Data Handling") don't top every list (the same
                     centring Vish uses for the O*NET semantic signal)
Ranking uses semantic_centred; each task keeps its top 8 topics.
  evidence           our statement in that task closest to the topic, with its posting

Writes
  demo/data/task_sectionb_map.csv             task_id, rank, topic, name, l2, l3, status, scores,
                                              evidence (read by the demo app)
  reports/sprint5_sectionb_crosswalk.csv      each O*NET skill -> its 3 closest Section B topics
  reports/sprint5_sectionb_coverage.md        how well Section B's skills cover our tasks, and gaps
"""
from pathlib import Path

import numpy as np
import pandas as pd

from src.config import load_config
from src.initiatives import common as c
from src.initiatives import map_tasks as mt
from src.reference import reference_file

SECTION_B = Path("data/section_b/hierarchy_k100_reviewed.csv")
OUT = Path("demo/data/task_sectionb_map.csv")
CROSSWALK = Path("reports/sprint5_sectionb_crosswalk.csv")
COVERAGE = Path("reports/sprint5_sectionb_coverage.md")
ONET_REF = "Content Model Reference.xlsx"   # in config reference.onet_dir (src/reference.py)
TOP = 8
WEAK = 0.40   # best raw cosine below this = no Section B skill really describes the task


def load_section_b():
    b = pd.read_csv(SECTION_B)
    b = b[b.branch == "skill"].reset_index(drop=True)
    b["text"] = b.name + ": " + b.description
    return b


def main():
    d, leaves, cen = mt.load_taxonomy()
    st, st_emb = mt.load_statements()
    b = load_section_b()
    model = d["embedding_model"]
    b_emb = mt.embed(b.text, model)

    sem = cen @ b_emb.T                        # tasks x topics
    centred = sem - sem.mean(axis=0, keepdims=True)
    rows = []
    for i, task in enumerate(leaves.id):
        idx = np.where(st.leaf.to_numpy() == task)[0]
        for rank, j in enumerate(np.argsort(-centred[i])[:TOP], 1):
            k = idx[np.argmax(st_emb[idx] @ b_emb[j])]
            ev = st.iloc[k]
            rows.append({"task_id": task, "rank": rank, "sb_topic": int(b.topic[j]),
                         "sb_name": b.name[j], "sb_l2": b.l2_name[j], "sb_l3": b.l3_name[j],
                         "sb_status": b.status[j],
                         "semantic": round(float(sem[i, j]), 4),
                         "semantic_centred": round(float(centred[i, j]), 4),
                         "evidence": f"{ev.text} ({ev.posting_title}, {ev.agency})"})
    m = pd.DataFrame(rows)
    if OUT.exists() and "variant" in pd.read_csv(OUT, nrows=0).columns:
        print(f"{OUT} was written by src.mapping.sectionb (supersedes this script): not overwritten")
    else:
        m.to_csv(OUT, index=False)

    # O*NET skill -> closest Section B topics
    ref = pd.read_excel(reference_file(load_config(), "onet", ONET_REF), dtype=str)
    ref = ref[ref["Element ID"].isin(c.ONET_SKILLS)]
    o_emb = mt.embed(ref["Element Name"] + ": " + ref["Description"], model)
    cw = o_emb @ b_emb.T
    cross = []
    for i, name in enumerate(ref["Element Name"]):
        for rank, j in enumerate(np.argsort(-cw[i])[:3], 1):
            cross.append({"onet_skill": name, "rank": rank, "sb_topic": int(b.topic[j]),
                          "sb_name": b.name[j], "sb_l2": b.l2_name[j],
                          "similarity": round(float(cw[i, j]), 4)})
    pd.DataFrame(cross).to_csv(CROSSWALK, index=False)

    # coverage
    best = sem.max(axis=1)
    best_name = b.name.to_numpy()[sem.argmax(axis=1)]
    cov = leaves[["id", "name", "l2"]].assign(best=best, best_topic=best_name)
    l2 = {n["id"]: n["name"] for n in d["l2"]}
    by_l2 = cov.groupby("l2").best.mean().sort_values()
    weak = cov[cov.best < WEAK].sort_values("best")
    used = m.sb_topic.nunique()
    lines = [
        "# Sprint 5: how well Section B's skills cover our tasks", "",
        f"Section B taxonomy: `{SECTION_B}` ({len(b)} skill topics used; requirement and generic "
        "topics left out). Signal: meaning similarity (MiniLM) between each task centroid and "
        "each topic's name + description. No co-occurrence yet: their file has no posting ids.", "",
        f"- Best match per task: median **{np.median(best):.2f}**, min {best.min():.2f}, "
        f"max {best.max():.2f}.",
        f"- **{len(weak)} of {len(cov)} tasks** have no topic above {WEAK:.2f} (weak coverage).",
        f"- {used} of {len(b)} Section B topics appear in some task's top {TOP}.", "",
        "## Coverage by task group (mean best match)", "",
        "| Group | Mean best match |", "|---|---|",
        *[f"| {l2[k]} | {v:.2f} |" for k, v in by_l2.items()], "",
        f"## Weakly covered tasks (best match < {WEAK:.2f})", "",
        "| Task | Best Section B topic | Similarity |", "|---|---|---|",
        *[f"| {r.id} {r.name} | {r.best_topic} | {r.best:.2f} |" for r in weak.itertuples()], "",
        "Reading: Section B's corpus looks private-sector (banking, SaaS, retail), ours is federal "
        "(USAJobs). Gaps are where federal work has no matching skill topic on their side.",
    ]
    COVERAGE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {OUT} ({len(m)} rows), {CROSSWALK}, {COVERAGE}")
    print(f"best match median {np.median(best):.2f}; weak tasks: {len(weak)}; topics used {used}/{len(b)}")


if __name__ == "__main__":
    main()
