"""Load O*NET 31.0 and ESCO v1.2.1 reference files into the DuckDB file (config db_path).

  python -m src.ingest.load_reference --dry-run   # read every file, compare with the DB; no writes
  python -m src.ingest.load_reference             # replace the 9 reference tables (one transaction)

Files come from config `reference:` (default data/raw/onet, data/raw/esco; overrides
TAXONOMY_ONET_DIR / TAXONOMY_ESCO_DIR) through src/reference.py. Every required file is checked
before anything is read; a missing one stops the run with the download link. Only the 9 reference
tables below are touched (CREATE OR REPLACE); postings, statements and topic tables never are.
"""
import argparse
import hashlib
import re

import duckdb
import pandas as pd

from src.config import load_config
from src.reference import require

ONET_TABLES = {
    "onet_occupations": "Occupation Data.xlsx",
    "onet_tasks": "Task Statements.xlsx",
    "onet_work_activities": "Work Activities.xlsx",
    "onet_task_dwa": "Tasks to DWAs.xlsx",
    "onet_skill_activity_link": "Transferable Skills to Work Activities.xlsx",
}
ONET_SKILL_FILES = {
    "essential": "Essential Skills.xlsx",
    "transferable": "Transferable Skills.xlsx",
}
ESCO_TABLES = {
    "esco_skills": "skills_en.csv",
    "esco_occupations": "occupations_en.csv",
    "esco_occupation_skill": "occupationSkillRelations_en.csv",
}


def snake(name: str) -> str:
    """'O*NET-SOC Code' -> 'onet_soc_code', 'conceptUri' -> 'concept_uri'."""
    name = name.replace("O*NET", "onet")
    name = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name)
    return re.sub(r"[^0-9A-Za-z]+", "_", name).strip("_").lower()


def read_frames(cfg) -> dict:
    onet = require(cfg, "onet", list(ONET_TABLES.values()) + list(ONET_SKILL_FILES.values()))
    esco = require(cfg, "esco", list(ESCO_TABLES.values()))
    read_onet = lambda f: pd.read_excel(onet / f, engine="openpyxl").rename(columns=snake)
    # dtype=str keeps codes like ISCO '2654.1.7' from being parsed as numbers
    read_esco = lambda f: pd.read_csv(esco / f, dtype=str, encoding="utf-8-sig").rename(columns=snake)
    frames = {table: read_onet(f) for table, f in ONET_TABLES.items()}
    frames["onet_skills"] = pd.concat(
        [read_onet(f).assign(skill_group=group) for group, f in ONET_SKILL_FILES.items()], ignore_index=True)
    frames.update({table: read_esco(f) for table, f in ESCO_TABLES.items()})
    return frames


def column_digests(df: pd.DataFrame) -> dict:
    """Order-independent md5 per column over the text form of its values (NULL -> '')."""
    out = {}
    for c in df.columns:
        s = df[c].astype(object).where(df[c].notna(), "").astype(str)
        out[c] = hashlib.md5("\n".join(sorted(s)).encode("utf-8")).hexdigest()[:12]
    return out


def compare(con, frames) -> bool:
    """Row count, columns and per-column digests of each file-read table vs the DB table."""
    ok = True
    for table, df in frames.items():
        db = con.execute(f"SELECT * FROM {table}").df()
        same_cols = list(db.columns) == list(df.columns)
        diff_cols = []
        if same_cols:
            a, b = column_digests(df), column_digests(db)
            diff_cols = [c for c in df.columns if a[c] != b[c]]
        status = "identical" if (len(db) == len(df) and same_cols and not diff_cols) else "DIFFERS"
        ok &= status == "identical"
        print(f"  {table:<26} file {len(df):>8,}  db {len(db):>8,}  {status}"
              + ("" if same_cols else f"  columns differ: file-only {sorted(set(df.columns) - set(db.columns))}, "
                                      f"db-only {sorted(set(db.columns) - set(df.columns))}")
              + (f"  differing columns: {diff_cols}" if diff_cols else ""))
    return ok


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="read all files and compare with the DB; no writes")
    args = ap.parse_args()
    cfg = load_config()
    frames = read_frames(cfg)

    if args.dry_run:
        con = duckdb.connect(cfg["db_path"], read_only=True)
        print("dry run: files vs current DB tables (no writes)")
        ok = compare(con, frames)
        con.close()
        print("all 9 tables identical" if ok else "some tables differ (see above); nothing written")
        return

    with duckdb.connect(cfg["db_path"]) as con:
        con.execute("BEGIN")
        for table, df in frames.items():
            con.register("_df", df)
            con.execute(f"CREATE OR REPLACE TABLE {table} AS SELECT * FROM _df")
            con.unregister("_df")
            print(f"loaded {table}")
        con.execute("COMMIT")
        print("\nrow counts:")
        for table in frames:
            n = con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
            print(f"  {table:<26} {n:>8,}")


if __name__ == "__main__":
    main()
