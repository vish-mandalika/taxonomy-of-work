"""Embed the statements selected by topics.input into statement_embeddings.

  python -m src.topics.embed             # embed statements that have no current row
  python -m src.topics.embed --refresh   # drop this model's rows for the input and redo them
Statements are grouped into units by normalized text (topics.common.text_key). Each unit
gets one vector: the embedding of the ORIGINAL text of its lowest statement_id, so every
copy shares an identical vector. Vectors are unit length. A unit already embedded is
reused (copied) for new statements; rows whose text_hash no longer matches the current
normalization are redone.
"""
import argparse
from datetime import datetime, timezone

import pandas as pd

from src.config import load_config
from src.db import connect, ensure_embeddings_table
from src.topics.common import input_filter, text_hash


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true", help="re-embed every selected statement")
    args = ap.parse_args()
    cfg = load_config()
    t = cfg["topics"]
    con = connect(cfg)
    ensure_embeddings_table(con)
    where, params = input_filter(cfg)
    selected = con.execute(f"SELECT s.statement_id, s.text FROM statements s WHERE {where} ORDER BY 1",
                           params).fetchall()
    rep = {}  # text_hash -> original text of the unit's lowest statement_id
    for sid, txt in selected:
        rep.setdefault(text_hash(txt), txt)

    existing = con.execute(f"""
        SELECT s.statement_id, s.text, e.text_hash FROM statements s
        JOIN statement_embeddings e ON e.statement_id = s.statement_id AND e.model = ?
        WHERE {where}""", [t["model"], *params]).fetchall()
    drop = [sid for sid, txt, h in existing if args.refresh or h != text_hash(txt)]
    if drop:
        con.executemany("DELETE FROM statement_embeddings WHERE statement_id = ? AND model = ?",
                        [(sid, t["model"]) for sid in drop])
        print(f"dropped {len(drop):,} embeddings ({'--refresh' if args.refresh else 'older text normalization'})")

    have = {r[0] for r in con.execute("SELECT statement_id FROM statement_embeddings WHERE model = ?",
                                      [t["model"]]).fetchall()}
    todo = [(sid, txt) for sid, txt in selected if sid not in have]
    print(f"{len(selected):,} statements selected ({len(rep):,} units), "
          f"{len(todo):,} without a {t['model']} embedding")
    if not todo:
        return

    known = dict(con.execute("SELECT text_hash, any_value(embedding) FROM statement_embeddings "
                             "WHERE model = ? GROUP BY 1", [t["model"]]).fetchall())
    new = sorted({text_hash(txt) for _, txt in todo} - set(known))
    if new:
        from sentence_transformers import SentenceTransformer
        model = SentenceTransformer(t["model"])
        vecs = model.encode([rep[h] for h in new], batch_size=t["batch_size"], normalize_embeddings=True,
                            convert_to_numpy=True, show_progress_bar=False)
        known.update({h: v.tolist() for h, v in zip(new, vecs)})
    print(f"encoded {len(new):,} units for {len(todo):,} statements "
          f"({len(todo) - len(new):,} share a unit vector)")

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    df = pd.DataFrame({"statement_id": [sid for sid, _ in todo],
                       "text_hash": [text_hash(txt) for _, txt in todo]})
    df["embedding"] = df["text_hash"].map(known)
    df["model"], df["created_at"] = t["model"], now
    con.register("_df", df)
    con.execute("""INSERT INTO statement_embeddings
                   SELECT statement_id, model, text_hash, embedding::FLOAT[], created_at FROM _df""")
    con.unregister("_df")
    n, dims = con.execute("SELECT count(*), min(len(embedding)) FROM statement_embeddings WHERE model = ?",
                          [t["model"]]).fetchone()
    print(f"statement_embeddings: {n:,} rows for {t['model']} (dim {dims})")


if __name__ == "__main__":
    main()
