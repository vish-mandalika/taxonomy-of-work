"""SAMPLE task -> skill table so the demo's skills view can be built before Vish's real one.

  HF_HUB_OFFLINE=1 python -m src.demo.sample_skill_map

Writes demo/data/task_skill_map_sample.csv in the same format as the real table
(demo/data/task_skill_map.csv: task_id, skill, score, evidence, semantic, cooccurrence,
onet_prior). Only the semantic signal is computed here (cosine between the skill name and the
task's centroid). cooccurrence and onet_prior are left empty on purpose: those are Vish's
affinity signals and are not faked. The app labels this file as sample data, and
evaluate_mapping ignores it.

Evidence = the task statement closest to the skill name, with its posting title.
"""
from pathlib import Path

import numpy as np
import pandas as pd

from src.initiatives import common as c
from src.initiatives import map_tasks as mt

OUT = Path("demo/data/task_skill_map_sample.csv")
TOP = 8   # skills kept per task


def run():
    d, leaves, cen = mt.load_taxonomy()
    st = pd.read_csv(mt.STATEMENTS, dtype={"leaf": str})
    st_emb = np.load(mt.STATEMENT_EMB).astype(np.float32)
    skills = sorted(c.SKILL_NAMES)
    sk_emb = mt.embed(skills, d["embedding_model"])
    sem = cen @ sk_emb.T                                   # leaves x skills
    rows = []
    for i, leaf in enumerate(leaves.id):
        idx = np.where(st.leaf.to_numpy() == leaf)[0]
        for j in np.argsort(-sem[i])[:TOP]:
            k = idx[np.argmax(st_emb[idx] @ sk_emb[j])]
            ev = st.iloc[k]
            rows.append({"task_id": leaf, "skill": skills[j], "score": round(float(sem[i, j]), 4),
                         "evidence": f"{ev.text} ({ev.posting_title}, {ev.agency})",
                         "semantic": round(float(sem[i, j]), 4),
                         "cooccurrence": None, "onet_prior": None})
    pd.DataFrame(rows).to_csv(OUT, index=False)
    print(f"wrote {OUT}: {len(rows)} rows ({len(leaves)} tasks x top {TOP} skills), SAMPLE only")


if __name__ == "__main__":
    run()
