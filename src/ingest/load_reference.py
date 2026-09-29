"""Load O*NET 31.0 and ESCO v1.2.1 reference files into data/taxonomy.duckdb.

Run: python -m src.ingest.load_reference
Tables are replaced on every run.
"""
import re
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
ONET = ROOT / "data" / "raw" / "onet"
ESCO = ROOT / "data" / "raw" / "esco"
DB_PATH = ROOT / "data" / "taxonomy.duckdb"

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


def read_onet(filename: str) -> pd.DataFrame:
    df = pd.read_excel(ONET / filename, engine="openpyxl")
    return df.rename(columns=snake)


def read_esco(filename: str) -> pd.DataFrame:
    # dtype=str keeps codes like ISCO '2654.1.7' from being parsed as numbers
    df = pd.read_csv(ESCO / filename, dtype=str, encoding="utf-8-sig")
    return df.rename(columns=snake)


def write(con: duckdb.DuckDBPyConnection, table: str, df: pd.DataFrame) -> None:
    con.register("_df", df)
    con.execute(f"CREATE OR REPLACE TABLE {table} AS SELECT * FROM _df")
    con.unregister("_df")
    print(f"loaded {table}")


def main() -> None:
    frames = {table: read_onet(f) for table, f in ONET_TABLES.items()}
    frames["onet_skills"] = pd.concat(
        [read_onet(f).assign(skill_group=group) for group, f in ONET_SKILL_FILES.items()],
        ignore_index=True,
    )
    frames.update({table: read_esco(f) for table, f in ESCO_TABLES.items()})

    with duckdb.connect(str(DB_PATH)) as con:
        con.execute("BEGIN")
        for table, df in frames.items():
            write(con, table, df)
        con.execute("COMMIT")

        print("\nrow counts:")
        for table in frames:
            n = con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
            print(f"  {table:<26} {n:>8,}")


if __name__ == "__main__":
    main()
