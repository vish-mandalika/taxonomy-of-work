"""Load the Kaggle Armenian CareerCenter job posts into the postings table.

Run: python -m src.ingest.load_kaggle_armenia
The postings table is replaced on every run. ApplicationP, Notes and Attach are
never loaded (contact details), and emails/phone numbers are masked in the text.
"""
import hashlib
import re
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
CSV_PATH = ROOT / "data" / "raw" / "kaggle_armenia" / "data_job_posts_armenia.csv"
DB_PATH = ROOT / "data" / "taxonomy.duckdb"

SOURCE = "kaggle_armenia"
SOURCE_COLUMNS = {
    "Title": "title",
    "Company": "company",
    "jobpost": "raw_text",
    "JobDescription": "job_description",
    "JobRequirment": "job_requirements",
    "RequiredQual": "required_qual",
    "Location": "location",
    "date": "posted_date",
    "Year": "year",
    "IT": "is_it",
}
SCRUB_COLUMNS = ["raw_text", "job_description", "job_requirements", "required_qual"]

# The source already masks most domains ("hr@...."), but local parts are often
# personal names, so drop everything from the local part through the domain.
EMAIL = re.compile(r"[\w.+'-]+@[\w.-]*")
PHONE_FORMATS = [
    # +374 10 541061, (374 10) 56 76 81, (+374 10) 210323, +374.1.560328
    re.compile(r"\(?\+?\s?374\)?[ .-]*(?:\(?0?\d{1,3}\)?[ .-]*)?\d{2,3}[ .-]?\d{2}[ .-]?\d{2}(?!\d)"),
    # (010) 59 26 34, (10) 294939, (093) 710 720, (37410) 545 708, (010)500-951
    re.compile(r"\(\+?\d{2,5}(?: \d{1,3})?\)[ .-]*\d{2,3}(?:[ .-]?\d{2,3}){1,2}(?!\d)"),
    # 091 123456, 093-12-34-56, 010 52 52 52 (area/mobile codes never start
    # with 00, which keeps salaries like "120 000-200 000" out)
    re.compile(r"(?<![\w.,])0[1-9]\d(?:[ .-]?\d){6}(?!\d)"),
    # 93 51 08, 26-69-36, 09-34-75-93; one separator throughout so hours like
    # "10.00-18.00" don't match. Dots are left out because "05.10.04" is
    # usually a date; dotted phones ("Tel: 27.62.27") are caught by PHONE_LINE.
    re.compile(r"(?<![\w.,/-])\d{2,3}([ -])\d{2}(?:\1\d{2}){1,2}(?![\w/-]|[.,]\d|[ .-]\d)"),
    # 703-276-0432
    re.compile(r"(?<!\d)\d{3}-\d{3}-\d{4}(?!\d)"),
]
# On a line that mentions a phone, any digit run with 5+ digits is a number
# ("Tel. 749525, 748047"); elsewhere such runs are often salaries or dates.
PHONE_LINE = re.compile(r"(?i)\b(?:tel|telephone|phone|fax|mob)\b[^\n]*")
DIGIT_RUN = re.compile(r"\+?\(?\d[\d ()./-]*\d")


def _mask_digit_runs(line: re.Match) -> str:
    return DIGIT_RUN.sub(
        lambda m: "[PHONE]" if sum(c.isdigit() for c in m.group()) >= 5 else m.group(),
        line.group(),
    )


def scrub(text: str | float) -> str | float:
    if not isinstance(text, str):
        return text
    text = EMAIL.sub("[EMAIL]", text)
    text = PHONE_LINE.sub(_mask_digit_runs, text)
    for pattern in PHONE_FORMATS:
        text = pattern.sub("[PHONE]", text)
    return text


def posting_id(jobpost: str) -> str:
    # Hash the original text so ids don't change if the scrub rules change.
    return "arm_" + hashlib.sha256(jobpost.encode("utf-8")).hexdigest()[:16]


def parse_posted_date(date: pd.Series, year: pd.Series) -> pd.Series:
    # Most rows look like "Jan 5, 2004"; ~12% look like "Jun 1 10:13 PM" or
    # "Jan 8" with no year, so borrow it from the Year column (which matches
    # on every row that has both).
    parsed = pd.to_datetime(date, format="%b %d, %Y", errors="coerce")
    no_year = parsed.isna()
    month_day = date[no_year].str.extract(r"^(\w{3} \d{1,2})(?: \d{1,2}:\d{2} [AP]M)?$")[0]
    parsed[no_year] = pd.to_datetime(month_day + ", " + year[no_year], format="%b %d, %Y")
    if parsed.isna().any():
        raise ValueError(f"unparsed dates: {date[parsed.isna()].unique()[:5]}")
    return parsed.dt.date


def build() -> pd.DataFrame:
    raw = pd.read_csv(CSV_PATH, dtype=str, usecols=list(SOURCE_COLUMNS))
    df = raw.rename(columns=SOURCE_COLUMNS)

    df["posted_date"] = parse_posted_date(df["posted_date"], df["year"])
    df["year"] = df["year"].astype(int)
    df["is_it"] = df["is_it"].map({"TRUE": True, "FALSE": False})

    # Identical text means an identical id; keep the earliest repost.
    df["posting_id"] = df["raw_text"].map(posting_id)
    before = len(df)
    df = df.sort_values("posted_date", kind="stable").drop_duplicates("posting_id")
    print(f"dropped {before - len(df)} duplicate posts (identical jobpost text)")

    for col in SCRUB_COLUMNS:
        df[col] = df[col].map(scrub)

    df["source"] = SOURCE
    return df[["posting_id", "source", *SOURCE_COLUMNS.values()]]


def main() -> None:
    df = build()
    with duckdb.connect(str(DB_PATH)) as con:
        con.register("_df", df)
        con.execute("CREATE OR REPLACE TABLE postings AS SELECT * FROM _df")
        con.unregister("_df")

        n = con.execute("SELECT count(*) FROM postings").fetchone()[0]
        print(f"\npostings: {n:,} rows\n\nmissing values:")
        for col in df.columns:
            pct = con.execute(
                f"SELECT 100.0 * count(*) FILTER (WHERE {col} IS NULL) / count(*) FROM postings"
            ).fetchone()[0]
            print(f"  {col:<17} {pct:5.1f}%")


if __name__ == "__main__":
    main()
