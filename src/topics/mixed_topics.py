"""List the most mixed topics (lowest O*NET purity) with example statements, for hand review.

    python -m src.topics.mixed_topics                    # K-means, 15 lowest-purity topics
    python -m src.topics.mixed_topics --method hdbscan --n 20 --min-size 10

Reads reports/sprint4_onet_topics_<method>.csv (from src.topics.onet_eval) and the
database read-only. Writes reports/sprint4_mixed_topics_<method>.csv.
"""
import argparse
from pathlib import Path

import duckdb
import pandas as pd

from ..config import load_config
from .plots import chosen_runs, load_embeddings, load_primary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--method", choices=["kmeans", "hdbscan"], default="kmeans")
    ap.add_argument("--n", type=int, default=15, help="how many topics to list")
    ap.add_argument("--min-size", type=int, default=15, help="skip very small topics")
    ap.add_argument("--examples", type=int, default=5, help="example statements per topic")
    args = ap.parse_args()

    topics = pd.read_csv(f"reports/sprint4_onet_topics_{args.method}.csv")
    worst = topics[topics["size"] >= args.min_size].sort_values("purity").head(args.n)

    cfg = load_config(args.config)
    con = duckdb.connect(cfg["db_path"], read_only=True)
    run_id = chosen_runs()[args.method]
    sids, _ = load_embeddings(con)                      # one row per unique statement text
    prim = load_primary(con, run_id)
    texts = con.sql("SELECT statement_id, text FROM statements").df().set_index("statement_id")["text"]
    con.close()

    unique = pd.DataFrame({"statement_id": sids})
    unique["topic_id"] = unique["statement_id"].map(prim)
    unique["text"] = unique["statement_id"].map(texts)

    rows = []
    for _, t in worst.iterrows():
        members = unique[unique["topic_id"] == t["topic_id"]].dropna(subset=["text"])
        sample = members.sample(min(args.examples, len(members)), random_state=42)["text"].tolist()
        rows.append({
            "topic_id": t["topic_id"],
            "name": t.get("name", ""),
            "size": t["size"],
            "purity": round(t["purity"], 2),
            "topic_gwa": t["topic_gwa"],
            "second_gwa": t["second_gwa"],
            "nn_agrees": t["nn_agrees"],
            **{f"example_{i+1}": s for i, s in enumerate(sample)},
            "verdict (clean / mixed / vague)": "",
            "note": "",
        })
    out = Path(f"reports/sprint4_mixed_topics_{args.method}.csv")
    pd.DataFrame(rows).to_csv(out, index=False, encoding="utf-8-sig")  # utf-8-sig opens cleanly in Excel
    print(f"Wrote {len(rows)} topics -> {out}")


if __name__ == "__main__":
    main()