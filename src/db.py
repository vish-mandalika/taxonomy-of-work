"""DuckDB helpers: read postings, write statements idempotently."""
import hashlib
from datetime import datetime, timezone

import duckdb

# Which posting field each section extracts from (falls back to raw_text).
FIELD_FOR_KIND = {"task": "duties", "skill": "qualifications"}

# postings columns, per docs/data_contract.md. Loaders insert BY NAME, so a source
# leaves columns it doesn't have as NULL.
POSTINGS_COLUMNS = [
    # contract core
    ("posting_id", "VARCHAR"),          # source-prefixed hash, e.g. usaj_1a2b...
    ("source", "VARCHAR"),
    ("title", "VARCHAR"),
    ("raw_text", "VARCHAR"),
    ("industry", "VARCHAR"),
    ("location", "VARCHAR"),
    ("posted_date", "DATE"),
    ("fetched_at", "TIMESTAMP"),        # UTC, when the source response was fetched
    # shared section columns
    ("company", "VARCHAR"),             # hiring organization
    ("duties", "VARCHAR"),              # task-side text
    ("qualifications", "VARCHAR"),      # skill-side text
    ("duties_hash", "VARCHAR"),         # hash of normalized duties, for repost dedup
    ("is_usable", "BOOLEAN"),
    ("unusable_reason", "VARCHAR"),
    # source-specific (USAJobs)
    ("source_id", "VARCHAR"),           # USAJobs control number
    ("occ_series_code", "VARCHAR"),     # series the posting was sampled under
    ("occ_series_name", "VARCHAR"),
    ("job_categories", "JSON"),         # every series on the posting
    ("duties_source", "VARCHAR"),       # majorDutiesList | duties
    ("position_status", "VARCHAR"),
    ("apply_online_disabled", "BOOLEAN"),
]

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


def ensure_postings_table(con):
    """Create postings if missing and add any contract columns it lacks. Never drops columns."""
    con.execute("CREATE TABLE IF NOT EXISTS postings (posting_id VARCHAR)")
    for col, typ in POSTINGS_COLUMNS:
        con.execute(f"ALTER TABLE postings ADD COLUMN IF NOT EXISTS {col} {typ}")


def ensure_embeddings_table(con):
    con.execute("""
        CREATE TABLE IF NOT EXISTS statement_embeddings (
            statement_id VARCHAR NOT NULL,
            model        VARCHAR NOT NULL,
            text_hash    VARCHAR NOT NULL,
            embedding    FLOAT[] NOT NULL,
            created_at   TIMESTAMP,
            PRIMARY KEY (statement_id, model)
        )""")


def ensure_topic_tables(con):
    """topics + topic_membership, per docs/data_contract.md."""
    con.execute("""
        CREATE TABLE IF NOT EXISTS topics (
            topic_id    VARCHAR PRIMARY KEY,
            run_id      VARCHAR NOT NULL,
            method      VARCHAR NOT NULL,
            params      JSON,
            name        VARCHAR,
            description VARCHAR,
            size        INTEGER,
            centroid    FLOAT[],
            created_at  TIMESTAMP
        )""")
    con.execute("""
        CREATE TABLE IF NOT EXISTS topic_membership (
            statement_id VARCHAR NOT NULL,
            topic_id     VARCHAR NOT NULL,
            run_id       VARCHAR NOT NULL,
            strength     DOUBLE,
            is_primary   BOOLEAN NOT NULL,
            PRIMARY KEY (statement_id, topic_id, run_id)
        )""")


def ensure_topic_persistence_table(con):
    """Per-topic persistence across UMAP seeds (src/topics/seed_stability.py), plus the
    persistent_topics view that downstream evaluation and naming read from."""
    con.execute("""
        CREATE TABLE IF NOT EXISTS topic_persistence (
            topic_id          VARCHAR PRIMARY KEY,
            run_id            VARCHAR NOT NULL,
            persistence       DOUBLE NOT NULL,
            persistent        BOOLEAN NOT NULL,
            mean_best_jaccard DOUBLE,
            min_best_jaccard  DOUBLE,
            n_other_runs      INTEGER NOT NULL,
            created_at        TIMESTAMP
        )""")
    con.execute("""
        CREATE OR REPLACE VIEW persistent_topics AS
        SELECT t.*, p.persistence, p.mean_best_jaccard, p.min_best_jaccard, p.n_other_runs
        FROM topics t JOIN topic_persistence p USING (topic_id)
        WHERE p.persistent""")


def ensure_topic_fallback_table(con):
    """Noise-fallback decisions (src/topics/fallback.py) for every pool statement, plus the
    persistent_membership view: core rows from topic_membership + assigned fallback rows.
    Needs ensure_topic_tables and ensure_topic_persistence_table first."""
    con.execute("""
        CREATE TABLE IF NOT EXISTS topic_fallback (
            statement_id      VARCHAR NOT NULL,
            run_id            VARCHAR NOT NULL,
            source            VARCHAR NOT NULL,   -- noise | non_persistent
            original_topic_id VARCHAR,
            top1_topic_id     VARCHAR NOT NULL,
            top1_cosine       DOUBLE NOT NULL,
            top2_topic_id     VARCHAR,
            top2_cosine       DOUBLE,
            margin            DOUBLE,
            threshold         DOUBLE NOT NULL,
            min_margin        DOUBLE NOT NULL,
            core_percentile   DOUBLE NOT NULL,
            assigned          BOOLEAN NOT NULL,
            soft_topic_id     VARCHAR,
            soft_prob         DOUBLE,
            params            JSON,               -- settings + rationale for this write
            created_at        TIMESTAMP,
            PRIMARY KEY (statement_id, run_id)
        )""")
    con.execute("""
        CREATE OR REPLACE VIEW persistent_membership AS
        SELECT m.statement_id, m.topic_id, m.run_id, m.strength,
               'core' AS membership, 'hdbscan_soft' AS strength_kind
        FROM topic_membership m JOIN persistent_topics p ON p.topic_id = m.topic_id
        WHERE m.is_primary
        UNION ALL
        SELECT statement_id, top1_topic_id, run_id, top1_cosine, 'fallback', 'cosine'
        FROM topic_fallback WHERE assigned""")


def ensure_hierarchy_tables(con):
    """topic_nodes + topic_hierarchy (src/topics/hierarchy.py) and the hierarchy_leaf_membership
    view (final Sprint 4 leaf membership). Needs ensure_topic_fallback_table first."""
    con.execute("""
        CREATE TABLE IF NOT EXISTS topic_nodes (
            node_id      VARCHAR PRIMARY KEY,   -- leaves: topics.topic_id; parents: {hierarchy_id}:L{level}-{nn}
            hierarchy_id VARCHAR NOT NULL,
            run_id       VARCHAR NOT NULL,
            method       VARCHAR NOT NULL,
            level        INTEGER NOT NULL,      -- 1 = leaf, 2, 3
            topic_id     VARCHAR,               -- leaves only
            provisional  BOOLEAN NOT NULL,
            name         VARCHAR,
            size         INTEGER,
            n_children   INTEGER,
            centroid     FLOAT[],
            params       JSON,
            created_at   TIMESTAMP
        )""")
    con.execute("""
        CREATE TABLE IF NOT EXISTS topic_hierarchy (
            parent_id      VARCHAR NOT NULL,
            child_id       VARCHAR NOT NULL,
            level          INTEGER NOT NULL,    -- the parent's level
            method         VARCHAR NOT NULL,
            merge_distance DOUBLE,
            run_id         VARCHAR NOT NULL,
            hierarchy_id   VARCHAR NOT NULL,
            PRIMARY KEY (hierarchy_id, child_id)
        )""")
    con.execute("""
        CREATE OR REPLACE VIEW hierarchy_leaf_membership AS
        WITH prov AS (SELECT DISTINCT run_id, topic_id FROM topic_nodes WHERE level = 1 AND provisional),
        prov_members AS (
            SELECT m.statement_id, m.topic_id, m.run_id, m.strength FROM topic_membership m
            JOIN prov p ON p.topic_id = m.topic_id AND p.run_id = m.run_id WHERE m.is_primary)
        SELECT pm.statement_id, pm.topic_id, pm.run_id, pm.strength, pm.membership, pm.strength_kind
        FROM persistent_membership pm
        WHERE NOT (pm.membership = 'fallback' AND EXISTS (
            SELECT 1 FROM prov_members x WHERE x.statement_id = pm.statement_id AND x.run_id = pm.run_id))
        UNION ALL
        SELECT statement_id, topic_id, run_id, strength, 'provisional', 'hdbscan_soft' FROM prov_members""")


def ensure_statement_onet_match_table(con):
    """Top-1 O*NET task per leaf statement (src/mapping/onet_match.py)."""
    con.execute("""
        CREATE TABLE IF NOT EXISTS statement_onet_match (
            statement_id  VARCHAR PRIMARY KEY,
            leaf          VARCHAR NOT NULL,     -- 3-digit leaf id, e.g. '004'
            hierarchy_id  VARCHAR NOT NULL,     -- the topic_nodes hierarchy the leaf belongs to
            onet_task_id  BIGINT NOT NULL,      -- onet_tasks.task_id
            onet_soc_code VARCHAR NOT NULL,
            cosine        DOUBLE NOT NULL,
            model         VARCHAR NOT NULL,
            created_at    TIMESTAMP
        )""")


def ensure_task_skill_signals_table(con):
    """Per (leaf, O*NET skill) signals for the task-skill affinity (src/mapping/signals.py)."""
    con.execute("""
        CREATE TABLE IF NOT EXISTS task_skill_signals (
            leaf               VARCHAR NOT NULL,     -- 3-digit leaf id, e.g. '004'
            hierarchy_id       VARCHAR NOT NULL,
            skill              VARCHAR NOT NULL,     -- O*NET skill name, as in ONET_SKILLS
            element_id         VARCHAR NOT NULL,     -- O*NET element id, e.g. '2.A.2.a'
            semantic           DOUBLE NOT NULL,      -- cosine(leaf centroid, skill text)
            prior              DOUBLE,               -- weighted mean centred IM; NULL below the evidence gate
            prior_weight_rated DOUBLE NOT NULL,      -- match weight on occupations rated on this skill (gate)
            prior_weight_total DOUBLE NOT NULL,      -- match weight on all matched occupations
            cooc               DOUBLE,               -- co-occurrence signal (NULL until computed)
            prior_evidence     VARCHAR,
            created_at         TIMESTAMP,
            PRIMARY KEY (leaf, element_id)
        )""")


def ensure_task_skill_map_table(con):
    """Task-skill affinity (src/mapping/affinity.py); same columns as demo/data/task_skill_map.csv
    plus hierarchy_id, weights_version and created_at."""
    con.execute("""
        CREATE TABLE IF NOT EXISTS task_skill_map (
            task_id         VARCHAR NOT NULL,   -- 3-digit leaf id, same value as `leaf` elsewhere
            skill           VARCHAR NOT NULL,   -- O*NET skill name, as in ONET_SKILLS
            score           DOUBLE NOT NULL,    -- weighted sum of per-leaf min-max signals, in [0, 1]
            evidence        VARCHAR NOT NULL,
            hierarchy_id    VARCHAR NOT NULL,
            weights_version VARCHAR NOT NULL,
            created_at      TIMESTAMP,
            PRIMARY KEY (task_id, skill)
        )""")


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


def eligible_sql(cfg):
    """SQL predicate for postings eligible for extraction sampling (docs/data_contract.md).
    public_notice postings stay flagged but count as eligible when usajobs.include_public_notice is true."""
    if cfg.get("usajobs", {}).get("include_public_notice", False):
        return "(is_usable OR unusable_reason = 'public_notice')"
    return "is_usable"


def fetch_postings(con, kind, limit=None, posting_ids=None, source=None, min_chars=0, eligible=None):
    """eligible: an extra predicate from eligible_sql(cfg) for sampling; None returns every posting."""
    field = FIELD_FOR_KIND[kind]
    sql = f"""
        SELECT posting_id, source, title,
               COALESCE({field}, raw_text) AS text,
               CASE WHEN {field} IS NOT NULL THEN '{field}' ELSE 'raw_text' END AS source_field,
               duties_source
        FROM postings
        WHERE COALESCE({field}, raw_text) IS NOT NULL
          AND length(COALESCE({field}, raw_text)) >= ?"""
    params = [min_chars]
    if eligible:
        sql += f" AND {eligible}"
    if source:
        sql += " AND source = ?"
        params.append(source)
    if posting_ids is not None:
        sql += " AND list_contains(?, posting_id)"
        params.append(list(posting_ids))
    sql += " ORDER BY posting_id"
    if limit:
        sql += f" LIMIT {int(limit)}"
    cols = ["posting_id", "source", "title", "text", "source_field", "duties_source"]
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
