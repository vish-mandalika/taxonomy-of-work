"""Draw the hand-labeling sets: 100 gold postings (test) + 20 dev postings (prompt tuning).
Stratified by source and text length so the sample isn't all one kind of posting.

  python -m src.sample_gold
Outputs in data/gold/: gold_postings.csv, dev_postings.csv, labels_template.csv
"""
import csv
import random
from collections import defaultdict
from pathlib import Path

from .config import load_config
from .db import connect, eligible_sql, fetch_postings


def stratified_sample(postings, n, rng):
    lengths = sorted(len(p["text"]) for p in postings)
    cut1, cut2 = lengths[len(lengths) // 3], lengths[2 * len(lengths) // 3]
    strata = defaultdict(list)
    for p in postings:
        band = "short" if len(p["text"]) < cut1 else "medium" if len(p["text"]) < cut2 else "long"
        strata[(p["source"], band)].append(p)
    total = len(postings)
    picked = []
    for key in sorted(strata):
        group = strata[key]
        k = max(1, round(len(group) * n / total))
        picked += rng.sample(group, min(k, len(group)))
    if len(picked) < n:  # rounding can leave a few short; top up at random
        chosen = {p["posting_id"] for p in picked}
        rest = [p for p in postings if p["posting_id"] not in chosen]
        picked += rng.sample(rest, min(n - len(picked), len(rest)))
    rng.shuffle(picked)
    return picked[:n]


def write_csv(path, rows, fields):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def main():
    cfg = load_config()
    g = cfg["gold"]
    out = Path(g["dir"])
    out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(g["seed"])

    con = connect(cfg)
    postings = fetch_postings(con, cfg["kind"], min_chars=200,  # skip near-empty postings
                              eligible=eligible_sql(cfg))
    sample = stratified_sample(postings, g["sample_size"] + g["dev_size"], rng)
    dev, gold = sample[:g["dev_size"]], sample[g["dev_size"]:]
    for i, p in enumerate(gold):
        p["overlap"] = 1 if i < g["overlap"] else 0  # everyone labels these

    fields = ["posting_id", "source", "title", "source_field", "overlap", "text"]
    write_csv(out / "gold_postings.csv", gold, fields)
    write_csv(out / "dev_postings.csv", dev, fields)
    write_csv(out / "labels_template.csv", [], ["posting_id", "labeler", "text"])
    print(f"gold={len(gold)} (overlap={g['overlap']}), dev={len(dev)} -> {out}/")


if __name__ == "__main__":
    main()
