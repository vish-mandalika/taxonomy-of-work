"""DuckDB helpers: read postings, write statements idempotently."""
import hashlib
from datetime import datetime, timezone

import duckdb

# Which posting field each section extracts from (falls back to raw_text).
FIELD_FOR_KIND = {"task": "job_description", "skill": "job_requirements"}

EXTRA_COLUMNS = [
    ("extractor", "VARCHAR"),       # rules | llm
    ("model", "VARCHAR"),
    ("prompt_version", "VARCHAR"),
    ("source_field", "VARCHAR"),    # which posting field the statement came from
    ("evidence", "VARCHAR"),        # short source phrase, for error analysis
    ("created_at", "TIMESTAMP"),
]


def connect(cfg):
    return duckdb.connect(cfg["db_path"])


def ensure_statements_table(con):
    con.execute("""
        CREATE TABLE IF NOT EXISTS statements (
            statement_id VARCHAR PRIMARY KEY,
            posting_id   VARCHAR NOT NULL,
            text         VARCHAR NOT NULL,
            kind         VARCHAR NOT NULL
        )""")
    for col, typ in EXTRA_COLUMNS:
        con.execute(f"ALTER TABLE statements ADD COLUMN IF NOT EXISTS {col} {typ}")


def fetch_postings(con, kind, limit=None, posting_ids=None, source=None, min_chars=0):
    field = FIELD_FOR_KIND[kind]
    sql = f"""
        SELECT posting_id, source, title,
               COALESCE({field}, raw_text) AS text,
               CASE WHEN {field} IS NOT NULL THEN '{field}' ELSE 'raw_text' END AS source_field
        FROM postings
        WHERE COALESCE({field}, raw_text) IS NOT NULL
          AND length(COALESCE({field}, raw_text)) >= ?"""
    params = [min_chars]
    if source:
        sql += " AND source = ?"
        params.append(source)
    if posting_ids is not None:
        sql += " AND list_contains(?, posting_id)"
        params.append(list(posting_ids))
    sql += " ORDER BY posting_id"
    if limit:
        sql += f" LIMIT {int(limit)}"
    cols = ["posting_id", "source", "title", "text", "source_field"]
    return [dict(zip(cols, r)) for r in con.execute(sql, params).fetchall()]


def _statement_id(posting_id, kind, extractor, prompt_version, text):
    key = f"{posting_id}|{kind}|{extractor}|{prompt_version}|{text.lower()}"
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]


def write_statements(con, rows, kind, extractor, model, prompt_version, posting_ids):
    """Replace this extractor/version's rows for these postings, then insert.
    Re-running gives the same table (idempotent)."""
    ensure_statements_table(con)
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    con.execute("BEGIN")
    con.executemany(
        "DELETE FROM statements WHERE posting_id = ? AND kind = ? AND extractor = ? AND prompt_version = ?",
        [(pid, kind, extractor, prompt_version) for pid in posting_ids],
    )
    seen, values = set(), []
    for r in rows:
        text = " ".join(r["text"].split())
        if not text:
            continue
        sid = _statement_id(r["posting_id"], kind, extractor, prompt_version, text)
        if sid in seen:  # drop exact duplicates within a posting
            continue
        seen.add(sid)
        values.append((sid, r["posting_id"], text, kind, extractor, model,
                       prompt_version, r.get("source_field"), r.get("evidence"), now))
    con.executemany(
        """INSERT INTO statements (statement_id, posting_id, text, kind, extractor, model,
                                   prompt_version, source_field, evidence, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        values,
    )
    con.execute("COMMIT")
    return len(values)


def read_ids(csv_path):
    import csv
    with open(csv_path, encoding="utf-8") as f:
        return [row["posting_id"] for row in csv.DictReader(f)]
