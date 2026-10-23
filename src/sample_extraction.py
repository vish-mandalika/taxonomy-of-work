"""Draw the extraction sample: eligible postings, one per duties_hash, stratified by series.

  python -m src.sample_extraction
Settings in config.yaml (extraction_sample:). Eligibility is db.eligible_sql(cfg).
Reposts are dropped BEFORE stratifying: each duties_hash keeps its earliest posting
(ties by posting_id). Each series gets size // n_series, and a seeded random set of
series gets one extra so the total is `size`. Short series give everything they have.
"""
import csv
import random
from collections import defaultdict
from pathlib import Path

from .config import load_config
from .db import connect, eligible_sql

FIELDS = ["posting_id", "source", "occ_series_code", "duties_source", "duties_hash"]


def main():
    cfg = load_config()
    s = cfg["extraction_sample"]
    rng = random.Random(s["seed"])
    con = connect(cfg)

    rows = con.execute(f"""
        SELECT posting_id, source, occ_series_code, duties_source, duties_hash
        FROM (SELECT *, row_number() OVER (PARTITION BY duties_hash
                                           ORDER BY posted_date, posting_id) AS rn
              FROM postings
              WHERE {eligible_sql(cfg)} AND duties_hash IS NOT NULL)
        WHERE rn = 1
        ORDER BY occ_series_code, posting_id""").fetchall()
    pools = defaultdict(list)
    for r in rows:
        pools[r[2]].append(dict(zip(FIELDS, r)))

    series = sorted(pools)
    base, extra = divmod(s["size"], len(series))
    bonus = set(rng.sample(series, extra))
    picked, short = [], []
    print(f"{len(rows):,} eligible postings after dedup, {len(series)} series; "
          f"quota {base} (+1 for {extra} series)\n")
    print(f"{'series':<8}{'pool':>6}{'quota':>7}{'picked':>8}")
    for code in series:
        quota = base + (code in bonus)
        chosen = rng.sample(pools[code], min(quota, len(pools[code])))
        picked += chosen
        if len(chosen) < quota:
            short.append((code, quota - len(chosen)))
        print(f"{code:<8}{len(pools[code]):>6}{quota:>7}{len(chosen):>8}")

    out = Path(s["out"])
    out.parent.mkdir(parents=True, exist_ok=True)
    picked.sort(key=lambda p: (p["occ_series_code"], p["posting_id"]))
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(picked)
    print(f"\n{len(picked)} postings -> {out}")
    print("shortfall: " + (", ".join(f"{c} short by {n}" for c, n in short) if short else "none"))


if __name__ == "__main__":
    main()
