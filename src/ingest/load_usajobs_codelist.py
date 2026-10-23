"""Load the USAJobs occupational series codelist into data/taxonomy.duckdb.

Run: python -m src.ingest.load_usajobs_codelist
The raw response is cached in data/cache/; re-runs read the cache instead of the API.
Table usajobs_occ_series is replaced on every run.
"""
import json
from pathlib import Path

import duckdb
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[2]
DB_PATH = ROOT / "data" / "taxonomy.duckdb"
CACHE = ROOT / "data" / "cache" / "usajobs_codelist_occupationalseries.json"
URL = "https://data.usajobs.gov/api/codelist/occupationalseries"  # no API key needed

# The codelist only gives a JobFamily code. Names are from OPM's Handbook of
# Occupational Groups and Families: 0000-2200 are GS (white-collar) groups,
# 2500-9000 are FWS (trades/labor) families. 2300 (USPS) and 9900 (vessel jobs)
# are USAJobs-only buckets outside the OPM handbook.
FAMILIES = {
    "0000": "Miscellaneous Occupations",
    "0100": "Social Science, Psychology, and Welfare",
    "0200": "Human Resources Management",
    "0300": "General Administrative, Clerical, and Office Services",
    "0400": "Natural Resources Management and Biological Sciences",
    "0500": "Accounting and Budget",
    "0600": "Medical, Hospital, Dental, and Public Health",
    "0700": "Veterinary Medical Science",
    "0800": "Engineering and Architecture",
    "0900": "Legal and Kindred",
    "1000": "Information and Arts",
    "1100": "Business and Industry",
    "1200": "Copyright, Patent, and Trademark",
    "1300": "Physical Sciences",
    "1400": "Library and Archives",
    "1500": "Mathematical Sciences",
    "1600": "Equipment, Facilities, and Services",
    "1700": "Education",
    "1800": "Investigation",
    "1900": "Quality Assurance, Inspection, and Grading",
    "2000": "Supply",
    "2100": "Transportation",
    "2200": "Information Technology",
    "2300": "Postal Service",
    "2500": "Wire Communications Equipment Installation and Maintenance",
    "2600": "Electronic Equipment Installation and Maintenance",
    "2800": "Electrical Installation and Maintenance",
    "3100": "Fabric and Leather Work",
    "3300": "Instrument Work",
    "3400": "Machine Tool Work",
    "3500": "General Services and Support Work",
    "3600": "Structural and Finishing Work",
    "3700": "Metal Processing",
    "3800": "Metal Work",
    "3900": "Motion Picture, Radio, Television, and Sound Equipment Operation",
    "4000": "Lens and Crystal Work",
    "4100": "Painting and Paperhanging",
    "4200": "Plumbing and Pipefitting",
    "4300": "Pliable Materials Work",
    "4400": "Printing",
    "4600": "Wood Work",
    "4700": "General Maintenance and Operations Work",
    "4800": "General Equipment Maintenance",
    "5000": "Plant and Animal Work",
    "5200": "Miscellaneous Occupations (Trades)",
    "5300": "Industrial Equipment Maintenance",
    "5400": "Industrial Equipment Operation",
    "5700": "Transportation/Mobile Equipment Operation",
    "5800": "Transportation/Mobile Equipment Maintenance",
    "6500": "Ammunition, Explosives, and Toxic Materials Work",
    "6600": "Armament Work",
    "6900": "Warehousing and Stock Handling",
    "7000": "Packing and Processing",
    "7300": "Laundry, Dry Cleaning, and Pressing",
    "7400": "Food Preparation and Serving",
    "7600": "Personal Services",
    "8200": "Fluid Systems Maintenance",
    "8600": "Engine Overhaul",
    "8800": "Aircraft Overhaul",
    "9000": "Film Processing",
    "9900": "Vessel Jobs",
}


def family_type(code: str) -> str:
    if code == "2300":
        return "Postal"
    if code == "9900":
        return "Vessel"
    return "GS group" if code < "2500" else "FWS family"


def fetch() -> dict:
    if CACHE.exists():
        return json.loads(CACHE.read_text(encoding="utf-8"))
    r = requests.get(URL, timeout=30)
    r.raise_for_status()
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(json.dumps(r.json(), indent=2), encoding="utf-8")
    return r.json()


def main() -> None:
    values = fetch()["CodeList"][0]["ValidValue"]
    df = pd.DataFrame({
        "code": [v["Code"] for v in values],
        "name": [v["Value"].strip() for v in values],
        "family_code": [v["JobFamily"] for v in values],
        "is_disabled": [v["IsDisabled"] == "Yes" for v in values],
    })
    missing = sorted(set(df.family_code) - set(FAMILIES))
    if missing:
        raise ValueError(f"no family name for JobFamily codes: {missing}")
    df["family_name"] = df.family_code.map(FAMILIES)
    df["family_type"] = df.family_code.map(family_type)
    df = df[["code", "name", "family_code", "family_name", "family_type", "is_disabled"]]

    with duckdb.connect(str(DB_PATH)) as con:
        con.register("_df", df)
        con.execute("CREATE OR REPLACE TABLE usajobs_occ_series AS SELECT * FROM _df")
        con.unregister("_df")
        print(f"loaded usajobs_occ_series: {len(df)} series "
              f"({int(df.is_disabled.sum())} disabled), {df.family_code.nunique()} families\n")

        rows = con.execute("""
            SELECT family_code, family_type, family_name,
                   count(*) FILTER (WHERE NOT is_disabled) AS active, count(*) AS total
            FROM usajobs_occ_series GROUP BY ALL ORDER BY family_code""").fetchall()
    print(f"{'family':<7}{'type':<12}{'active':>7}{'total':>7}  name")
    for fam, typ, name, active, total in rows:
        print(f"{fam:<7}{typ:<12}{active:>7}{total:>7}  {name}")


if __name__ == "__main__":
    main()
