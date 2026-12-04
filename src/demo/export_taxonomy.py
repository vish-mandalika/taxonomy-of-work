"""Snapshot the final task taxonomy for the demo app: demo/data/taxonomy.json.

  python -m src.demo.export_taxonomy

Reads data/taxonomy.duckdb (read-only) and the Sprint 4 report CSVs. The JSON is committed, so
the demo runs on any laptop without the database. Re-run if the taxonomy changes.
Per leaf: names and descriptions, L2/L3 parents, size, postings/agencies, statements per job
family, example statements, O*NET comparison, and the centroid of its member embeddings
(normalized, used for the demo's free-text search).
"""
import json
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from src.config import load_config
from src.initiatives import common as c

OUT = Path("demo/data/taxonomy.json")
STATEMENTS = Path("demo/data/statements.csv.gz")     # every leaf statement + its posting title
STATEMENT_EMB = Path("demo/data/statement_emb.npy")  # float16, same row order as STATEMENTS
PARENTS = Path("reports/sprint4_parent_labels.csv")
N_EXAMPLES = 8


def main():
    cfg = load_config()
    run = cfg["topics"]["labels"]["run"]
    model = cfg["topics"]["model"]
    leaves = c.load_leaves()
    parents = c.read_csv(PARENTS)
    parents = parents[parents.level.isin(["2", "3"])]

    con = duckdb.connect("data/taxonomy.duckdb", read_only=True)
    topics = con.execute("select topic_id, name, description from topics where run_id = ?",
                         [run]).df()
    topics["leaf"] = topics.topic_id.str[-3:]
    members = con.execute("""
        select h.topic_id, h.statement_id, h.membership, h.strength, s.text, s.posting_id,
               p.company as agency, p.title as posting_title, o.family_name as job_family, e.embedding
        from hierarchy_leaf_membership h
        join statements s using (statement_id)
        join postings p using (posting_id)
        left join usajobs_occ_series o on o.code = p.occ_series_code
        join statement_embeddings e on e.statement_id = h.statement_id and e.model = ?
        where h.run_id = ?""", [model, run]).df()
    members["leaf"] = members.topic_id.str[-3:]
    members["job_family"] = members.job_family.fillna("Unknown")

    out_leaves = []
    for r in leaves.itertuples():
        t = topics[topics.leaf == r.leaf].iloc[0]
        m = members[members.leaf == r.leaf]
        emb = np.vstack(m.embedding.map(np.asarray))
        emb /= np.linalg.norm(emb, axis=1, keepdims=True)
        cen = emb.mean(axis=0)
        cen /= np.linalg.norm(cen)
        # examples: closest to the centroid, one per distinct text
        m = m.assign(sim=emb @ cen).sort_values("sim", ascending=False)
        examples = m.drop_duplicates("text").text.head(N_EXAMPLES).tolist()
        out_leaves.append({
            "id": r.leaf, "name": t["name"], "description": t.description,
            "l2": r.l2_id, "l3": r.l3_id, "provisional": r.provisional == "True",
            "statements": int(len(m)), "postings": int(m.posting_id.nunique()),
            "agencies": int(m.agency.nunique()),
            "families": {k: int(v) for k, v in sorted(m.job_family.value_counts().items(),
                                                      key=lambda kv: (-kv[1], kv[0]))},   # ties by name
            "examples": examples,
            "onet": {"top_gwa": r.topic_gwa_all, "purity": round(float(r.purity_all), 3),
                     "nearest_task": r.centroid_nn_task,
                     "nearest_sim": round(float(r.centroid_nn_sim), 3)},
            "centroid": [round(float(x), 5) for x in cen],
        })

    def node(p):
        return {"id": p.short_id, "name": p.human_name or p.proposed_name,
                "description": p.proposed_description, "size": int(p.size),
                "children": [x.strip() for x in p.children.split(",")]}

    data = {
        "run_id": run, "embedding_model": model,
        "l3": [node(p) for p in parents[parents.level == "3"].itertuples()],
        "l2": [node(p) for p in parents[parents.level == "2"].itertuples()],
        "leaves": out_leaves,
        "job_families": sorted(members.job_family.unique().tolist()),
        "totals": {"statements": int(len(members)),
                   "postings": int(members.posting_id.nunique())},
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    st = members.sort_values(["leaf", "statement_id"]).reset_index(drop=True)
    st[["statement_id", "leaf", "membership", "text", "posting_id", "posting_title", "agency",
        "job_family"]].to_csv(STATEMENTS, index=False, compression="gzip")
    emb = np.vstack(st.embedding.map(np.asarray)).astype(np.float32)
    emb /= np.linalg.norm(emb, axis=1, keepdims=True)
    np.save(STATEMENT_EMB, emb.astype(np.float16))
    OUT.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {OUT}: {len(out_leaves)} leaves, {len(data['l2'])} L2, {len(data['l3'])} L3, "
          f"{data['totals']['statements']} statements, {OUT.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
