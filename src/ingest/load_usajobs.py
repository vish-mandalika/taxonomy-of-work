"""Load USAJobs Historic JOA postings into the postings table.

Run: python -m src.ingest.load_usajobs
Window, series, per-series cap and seed come from config.yaml (usajobs:).
Every API response is cached under data/raw/usajobs/; re-runs read the cache.
Rows with source='usajobs' are replaced on every run; other sources are untouched.

Steps: pull all metadata pages per series -> sample up to max_per_series per
series (smallest pools pick first, so a multi-series posting goes to the rarer
series) -> fetch announcement text per posting -> clean, mask, write.
"""
import hashlib
import html
import json
import random
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import pandas as pd
import requests

from src.config import load_config
from src.db import ensure_postings_table

ROOT = Path(__file__).resolve().parents[2]
DB_PATH = ROOT / "data" / "taxonomy.duckdb"
BASE = "https://data.usajobs.gov"
SOURCE = "usajobs"

# Departments too generic to serve as industry; fall back to the agency name.
VAGUE_DEPARTMENTS = {"Other Agencies and Independent Organizations"}
VIEWING_ONLY = re.compile(
    r"for (?:viewing|informational) purposes only|"
    r"this (?:announcement|posting|vacancy) is for information(?:al purposes)? only", re.I)
# Public notice flyers advertise anticipated vacancies and take no applications.
# They have real duties text, so they get their own reason in case we want them back.
PUBLIC_NOTICE = re.compile(
    r"public notice (?:flyer|announcement)|applications will not be accepted (?:through|via|from) this", re.I)
NOTICE_FIELDS = ("howToApply", "summary", "otherInformation")

EMAIL = re.compile(r"[\w.+'-]+@[\w-]+(?:\.[\w-]+)+")
# (555) 555-5555, 555-555-5555, 555.555.5555, 1-800-555-5555, +1 555 555 5555
PHONE = re.compile(r"(?<![\w$])(?:\+?1[ .-]?)?(?:\(\d{3}\)|\d{3})[ .-]?\d{3}[ .-]\d{4}(?!\d)")
# On a line that mentions a phone, any digit run with 7+ digits is a number.
PHONE_LINE = re.compile(r"(?i)\b(?:tel|telephone|phone|fax|tdd|tty)\b[^\n]*")
DIGIT_RUN = re.compile(r"\+?\(?\d[\d ()./-]*\d")

BLOCK_TAG = re.compile(r"(?i)<\s*/?\s*(?:br|p|li|ul|ol|div|tr|h[1-6])\b[^>]*>")
TAG = re.compile(r"<[^>]+>")


# ---------- fetching ----------

def get_json(session, url, params, path, cfg):
    """GET with retries; cache {fetched_at, url, response} at path. Cached files are never re-fetched."""
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    retries = cfg["max_retries"]
    for attempt in range(retries):
        wait = 2 ** attempt * 2
        try:
            r = session.get(url, params=params, timeout=120)
        except (requests.ConnectionError, requests.Timeout) as e:
            print(f"    network error ({e.__class__.__name__}), retry in {wait}s")
            time.sleep(wait)
            continue
        if r.status_code == 429 or r.status_code >= 500:
            retry_after = r.headers.get("Retry-After", "")
            wait = int(retry_after) if retry_after.isdigit() else wait
            print(f"    HTTP {r.status_code}, retry in {wait}s")
            time.sleep(wait)
            continue
        r.raise_for_status()
        payload = {"fetched_at": datetime.now(timezone.utc).isoformat(), "url": r.url,
                   "response": r.json()}
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload), encoding="utf-8")
        tmp.replace(path)  # no half-written cache files if the run is interrupted
        time.sleep(cfg["request_delay_s"])
        return payload
    raise RuntimeError(f"gave up after {retries} attempts: {url} {params}")


def fetch_metadata(session, series, cfg):
    """All postings opened in the window for one series, following continuation tokens."""
    start, end = cfg["open_date_start"], cfg["open_date_end"]
    meta_dir = ROOT / cfg["raw_dir"] / "historicjoa"
    url = BASE + "/api/historicjoa"
    params = {"PositionSeries": series, "StartPositionOpenDate": start, "EndPositionOpenDate": end}
    items, page = [], 1
    while True:
        path = meta_dir / f"{series}_{start}_{end}_p{page:03d}.json"
        resp = get_json(session, url, params, path, cfg)["response"]
        items += resp["data"]
        nxt = (resp.get("paging") or {}).get("next")
        if not nxt or not resp["data"]:
            return items
        url, params, page = BASE + nxt, None, page + 1


_local = threading.local()


def thread_session():
    """One requests.Session per worker thread (Session isn't guaranteed thread-safe)."""
    if not hasattr(_local, "session"):
        _local.session = requests.Session()
    return _local.session


def fetch_text(session, control_number, cfg):
    path = ROOT / cfg["raw_dir"] / "announcementtext" / f"{control_number}.json"
    payload = get_json(session, BASE + "/api/historicjoa/announcementtext",
                       {"USAJOBSControlNumbers": control_number}, path, cfg)
    data = payload["response"]["data"]
    return (data[0] if data else None), payload["fetched_at"]


def select(pools, cfg):
    """Up to max_per_series per series; smallest pools choose first so shared postings go to rarer series."""
    rng = random.Random(cfg["seed"])
    taken, picked = set(), []
    for series in sorted(pools, key=lambda s: (len(pools[s]), s)):
        available = sorted(cn for cn in pools[series] if cn not in taken)
        chosen = rng.sample(available, min(cfg["max_per_series"], len(available)))
        taken.update(chosen)
        picked += [(series, pools[series][cn]) for cn in chosen]
        print(f"  {series}: pool {len(pools[series]):>6,}  available {len(available):>6,}  picked {len(chosen)}")
    return picked


# ---------- cleaning ----------

def html_to_text(s):
    if not s:
        return None
    s = BLOCK_TAG.sub("\n", s)
    s = html.unescape(TAG.sub("", s)).replace("\xa0", " ")
    lines = (" ".join(line.split()) for line in s.splitlines())
    return "\n".join(line for line in lines if line) or None


def duties_text(t):
    """majorDutiesList split on '|' (one duty per line), else the duties HTML."""
    parts = [" ".join(html.unescape(p).split()) for p in (t.get("majorDutiesList") or "").split("|")]
    text = "\n".join(p for p in parts if p)
    if text:
        return text, "majorDutiesList"
    text = html_to_text(t.get("duties"))
    return (text, "duties") if text else (None, None)


def scrub(text):
    if not text:
        return text
    text = EMAIL.sub("[EMAIL]", text)
    text = PHONE_LINE.sub(lambda line: DIGIT_RUN.sub(
        lambda m: "[PHONE]" if sum(c.isdigit() for c in m.group()) >= 7 else m.group(),
        line.group()), text)
    return PHONE.sub("[PHONE]", text)


def duties_hash(duties):
    if not duties:
        return None
    norm = " ".join(re.sub(r"[^a-z0-9]+", " ", duties.lower()).split())
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()[:16]


def posting_id(control_number):
    return "usaj_" + hashlib.sha256(str(control_number).encode("utf-8")).hexdigest()[:16]


def location(locs):
    if not locs:
        return None
    first = ", ".join(x for x in (locs[0].get("positionLocationCity"), locs[0].get("positionLocationState")) if x)
    if locs[0].get("positionLocationCountry") not in (None, "United States"):
        first = f"{first}, {locs[0]['positionLocationCountry']}"
    return first + (f" (+{len(locs) - 1} more)" if len(locs) > 1 else "")


def industry(meta):
    dept = meta.get("hiringDepartmentName")
    return meta.get("hiringAgencyName") if not dept or dept in VAGUE_DEPARTMENTS else dept


def build_row(series, series_names, meta, text, fetched_at, min_chars):
    t = text or {}
    duties, source_field = duties_text(t)
    duties = scrub(duties)
    quals = scrub(html_to_text(t.get("requirementsQualifications")))
    sections = [("Summary", scrub(html_to_text(t.get("summary")))), ("Duties", duties),
                ("Qualifications", quals), ("Education", scrub(html_to_text(t.get("requirementsEducation"))))]
    raw_text = "\n\n".join(f"{label}:\n{body}" for label, body in sections if body) or None

    if text is None:
        reason = "no_text"
    elif not duties:
        reason = "no_duties"
    elif len(duties) < min_chars:
        reason = "short_duties"
    elif any(VIEWING_ONLY.search(t.get(f) or "") for f in NOTICE_FIELDS):
        reason = "viewing_only"
    elif any(PUBLIC_NOTICE.search(t.get(f) or "") for f in NOTICE_FIELDS):
        reason = "public_notice"
    else:
        reason = None

    return {
        "posting_id": posting_id(meta["usajobsControlNumber"]),
        "source": SOURCE,
        "title": meta.get("positionTitle"),
        "raw_text": raw_text,
        "industry": industry(meta),
        "location": location(meta.get("positionlocations")),
        "posted_date": meta.get("positionOpenDate"),
        "fetched_at": datetime.fromisoformat(fetched_at).replace(tzinfo=None),
        "company": meta.get("hiringAgencyName"),
        "duties": duties,
        "qualifications": quals,
        "duties_hash": duties_hash(duties),
        "is_usable": reason is None,
        "unusable_reason": reason,
        "source_id": str(meta["usajobsControlNumber"]),
        "occ_series_code": series,
        "occ_series_name": series_names.get(series),
        "job_categories": json.dumps([j["series"] for j in meta.get("jobcategories") or []]),
        "duties_source": source_field,
        "position_status": meta.get("positionOpeningStatus"),
        "apply_online_disabled": meta.get("disableAppyOnline") == "Y",
    }


# ---------- main ----------

def summarize(con):
    q = lambda sql: con.execute(sql).fetchall()
    total, usable = q("SELECT count(*), count(*) FILTER (WHERE is_usable) FROM postings WHERE source = 'usajobs'")[0]
    print(f"\n=== usajobs postings: {total:,} loaded, {usable:,} usable ({total - usable} flagged) ===")
    for reason, n in q("""SELECT unusable_reason, count(*) FROM postings
                          WHERE source = 'usajobs' AND NOT is_usable GROUP BY 1 ORDER BY 2 DESC"""):
        print(f"  flagged {reason}: {n}")

    empty, med = q("""SELECT 100.0 * count(*) FILTER (WHERE duties IS NULL) / count(*),
                             median(length(duties)) FROM postings WHERE source = 'usajobs'""")[0]
    print(f"\nduties empty: {empty:.1f}%   median duties length: {med:,.0f} chars")
    for src, n in q("SELECT coalesce(duties_source, '(none)'), count(*) FROM postings WHERE source = 'usajobs' GROUP BY 1 ORDER BY 2 DESC"):
        print(f"  duties_source {src}: {n}")

    n_hashed, n_distinct, n_dup_rows = q("""
        WITH h AS (SELECT duties_hash, count(*) AS n FROM postings
                   WHERE source = 'usajobs' AND duties_hash IS NOT NULL GROUP BY 1)
        SELECT sum(n), count(*), sum(n) FILTER (WHERE n > 1) FROM h""")[0]
    n_dup_rows = n_dup_rows or 0
    print(f"\nduplicates by duties_hash: {n_hashed - n_distinct} redundant rows "
          f"({100 * (n_hashed - n_distinct) / n_hashed:.1f}% of {n_hashed:,} with duties); "
          f"{n_dup_rows} rows share a hash with another row")

    print("\nposition_status:", q("SELECT position_status, count(*) FROM postings WHERE source = 'usajobs' GROUP BY 1 ORDER BY 2 DESC"))
    print("apply_online_disabled:", q("SELECT count(*) FILTER (WHERE apply_online_disabled) FROM postings WHERE source = 'usajobs'")[0][0])
    print("multi-series postings:", q("SELECT count(*) FILTER (WHERE json_array_length(job_categories) > 1) FROM postings WHERE source = 'usajobs'")[0][0])

    print(f"\n{'series':<7}{'name':<44}{'n':>5}{'usable':>8}{'uniq_duties':>13}{'med_duties':>12}")
    for row in q("""SELECT occ_series_code, occ_series_name, count(*), count(*) FILTER (WHERE is_usable),
                           count(DISTINCT duties_hash), median(length(duties))
                    FROM postings WHERE source = 'usajobs' GROUP BY 1, 2 ORDER BY 3 DESC, 1"""):
        code, name, n, u, uniq, md = row
        print(f"{code:<7}{(name or '')[:43]:<44}{n:>5}{u:>8}{uniq:>13}{(md or 0):>12,.0f}")


def main():
    cfg = load_config()["usajobs"]
    session = requests.Session()

    print(f"metadata {cfg['open_date_start']}..{cfg['open_date_end']}, {len(cfg['series'])} series")
    pools = {}
    for series in cfg["series"]:
        items = fetch_metadata(session, series, cfg)
        pools[series] = {x["usajobsControlNumber"]: x for x in items}
        print(f"  {series}: {len(pools[series]):,} postings")

    print(f"\nselecting up to {cfg['max_per_series']} per series (seed {cfg['seed']})")
    picked = select(pools, cfg)

    workers = cfg.get("text_workers", 1)
    print(f"\nfetching announcement text for {len(picked):,} postings ({workers} workers)")
    with duckdb.connect(str(DB_PATH)) as con:
        series_names = dict(con.execute("SELECT code, name FROM usajobs_occ_series").fetchall())

    def fetch_row(item):
        series, meta = item
        text, fetched_at = fetch_text(thread_session(), meta["usajobsControlNumber"], cfg)
        return build_row(series, series_names, meta, text, fetched_at, cfg["min_duties_chars"])

    rows = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for i, row in enumerate(pool.map(fetch_row, picked), 1):  # map keeps input order
            rows.append(row)
            if i % 100 == 0:
                print(f"  {i:,}/{len(picked):,}")
    df = pd.DataFrame(rows)
    df["posted_date"] = pd.to_datetime(df["posted_date"]).dt.date

    with duckdb.connect(str(DB_PATH)) as con:
        con.execute("BEGIN")
        ensure_postings_table(con)
        con.execute("DELETE FROM postings WHERE source = ?", [SOURCE])
        con.register("_df", df)
        con.execute("INSERT INTO postings BY NAME SELECT * FROM _df")
        con.unregister("_df")
        con.execute("COMMIT")
        summarize(con)


if __name__ == "__main__":
    main()
