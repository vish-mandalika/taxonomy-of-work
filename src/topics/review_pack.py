"""Sprint 4: cluster review pack + source-diversity table (read-only; DuckDB opened read_only).

  python -m src.topics.review_pack                       # flagged 043 034 044 + contrast topics
  python -m src.topics.review_pack --topics 043 018 --out reports/x.md

Writes reports/sprint4_cluster_review_pack.md and reports/sprint4_topic_diversity.csv.

Source diversity (every persistent topic, over its CORE statements): n_postings, n_agencies
(postings.company), top_posting_share (share of statements from the single most frequent
posting), top_text_share (share from the most repeated normalized text). Low diversity:
n_postings <= 3 or top_text_share >= 0.3.

Contrast rule v1: persistent topics, excluding the flagged ones and any topic with fallback
growth > --max-growth %; highest persistence, ties -> highest own-centroid p10.
Contrast rule v2: v1 plus n_postings >= --min-postings and n_agencies >= --min-agencies.
v1 picks that fail the v2 filter are shown under "Persistent, low source diversity".

Low-margin partners: from topic_fallback, pool statements with margin < topics.fallback.min_margin
whose (top1, top2) pair includes the topic; up to 3 partners by statement count.
"""
import argparse
from collections import Counter

import duckdb
import numpy as np
import pandas as pd

from src.config import load_config
from src.topics.common import ROOT, ctfidf_keywords, load_units

SEED = 42
LOW_POSTINGS, LOW_TEXT_SHARE = 3, 0.3


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--topics", nargs="+", default=["043", "034", "044"], help="flagged topic numbers")
    ap.add_argument("--n-contrast", type=int, default=2)
    ap.add_argument("--max-growth", type=float, default=50.0, help="contrast: max fallback growth %%")
    ap.add_argument("--min-postings", type=int, default=5, help="contrast v2: min distinct postings")
    ap.add_argument("--min-agencies", type=int, default=3, help="contrast v2: min distinct hiring agencies")
    ap.add_argument("--out", default="reports/sprint4_cluster_review_pack.md")
    ap.add_argument("--diversity-out", default="reports/sprint4_topic_diversity.csv")
    args = ap.parse_args()
    cfg = load_config()
    fb = cfg["topics"]["fallback"]
    run, MM = fb["run"], fb["min_margin"]
    tid = lambda n: f"{run}:{n}"
    num = lambda x: x.rsplit(":", 1)[1]

    con = duckdb.connect(cfg["db_path"], read_only=True)
    units = load_units(con, cfg)
    sid2u = {s: i for i, cs in enumerate(units.copies) for s in cs}

    # ---- reference-seed labels (all topics, as for the stored names) -> c-TF-IDF top 10
    labels = np.full(len(units.copies), -1)
    for sid, x in con.execute("SELECT statement_id, topic_id FROM topic_membership WHERE run_id = ? AND is_primary",
                              [run]).fetchall():
        labels[sid2u[sid]] = int(num(x))
    kw = ctfidf_keywords(units.texts, labels, 10)

    pt = con.execute("""SELECT topic_id, name, size, persistence, centroid FROM persistent_topics
                        WHERE run_id = ? ORDER BY topic_id""", [run]).df()
    for r in pt.itertuples():   # stored names must be the first 5 recomputed keywords
        if ", ".join(kw[int(num(r.topic_id))][:5]) != r.name:
            raise SystemExit(f"recomputed keywords do not match stored name for {r.topic_id}")
    mem = con.execute("SELECT statement_id, topic_id, membership FROM persistent_membership WHERE run_id = ?",
                      [run]).df()
    fbk = con.execute("""SELECT statement_id, top1_topic_id AS topic_id, top1_cosine, source
                         FROM topic_fallback WHERE run_id = ? AND assigned""", [run]).df()
    lowm = con.execute("""SELECT statement_id, top1_topic_id, top2_topic_id FROM topic_fallback
                          WHERE run_id = ? AND margin < ?""", [run, MM]).df()
    post = {s: (p, c, ti) for s, p, c, ti in con.execute(
        """SELECT s.statement_id, s.posting_id, p.company, p.title FROM statements s JOIN postings p USING (posting_id)
           WHERE list_contains(?, s.statement_id)""", [mem["statement_id"].tolist()]).fetchall()}

    # ---- per-topic stats
    pt["fallback"] = pt["topic_id"].map(fbk.groupby("topic_id").size()).fillna(0).astype(int)
    pt["growth_pct"] = 100 * pt["fallback"] / pt["size"]
    core_sids = {x: g["statement_id"].tolist() for x, g in mem[mem["membership"] == "core"].groupby("topic_id")}
    core_units = {x: sorted({sid2u[s] for s in v}) for x, v in core_sids.items()}
    pt["p10"] = [float(np.percentile(units.X[core_units[r.topic_id]] @ np.asarray(r.centroid, dtype=np.float32), 10))
                 for r in pt.itertuples()]

    div = []
    for r in pt.itertuples():
        sids = core_sids[r.topic_id]
        posts = Counter(post[s][0] for s in sids)
        texts = Counter(sid2u[s] for s in sids)
        div.append({"topic_id": r.topic_id, "name": r.name, "persistence": round(r.persistence, 4),
                    "core_statements": len(sids), "n_postings": len(posts),
                    "n_agencies": len({post[s][1] for s in sids if post[s][1]}),
                    "top_posting_share": round(max(posts.values()) / len(sids), 4),
                    "top_text_share": round(max(texts.values()) / len(sids), 4)})
    div = pd.DataFrame(div)
    div["low_diversity"] = (div["n_postings"] <= LOW_POSTINGS) | (div["top_text_share"] >= LOW_TEXT_SHARE)
    (ROOT / args.diversity_out).parent.mkdir(parents=True, exist_ok=True)
    div.insert(0, "run_id", run)
    div.to_csv(ROOT / args.diversity_out, index=False)
    pt = pt.merge(div.drop(columns=["run_id", "name", "persistence"]), on="topic_id")
    show = ["topic", "persistence", "core_statements", "n_postings", "n_agencies", "top_posting_share", "top_text_share"]
    low = div[div["low_diversity"]].assign(topic=lambda d: d["topic_id"].map(num))
    print(f"source diversity -> {args.diversity_out} ({len(div)} topics, core statements)")
    print(f"low diversity (n_postings <= {LOW_POSTINGS} or top_text_share >= {LOW_TEXT_SHARE}): {len(low)} topics")
    print(low[show + ["name"]].assign(name=lambda d: d["name"].str.slice(0, 50)).to_string(index=False))

    # ---- contrast picks
    flagged = [tid(x) for x in args.topics]
    missing = [x for x in flagged if x not in set(pt["topic_id"])]
    if missing:
        raise SystemExit(f"not persistent topics of {run}: {missing}")
    rank = lambda d: d.sort_values(["persistence", "p10"], ascending=False).head(args.n_contrast)
    v1 = pt[~pt["topic_id"].isin(flagged) & (pt["growth_pct"] <= args.max_growth)]
    diverse = (v1["n_postings"] >= args.min_postings) & (v1["n_agencies"] >= args.min_agencies)
    pick1, pick2 = rank(v1), rank(v1[diverse])
    lowdiv = pick1[~pick1["topic_id"].isin(pick2["topic_id"])]
    rule1 = (f"persistent topics, excluding {', '.join(args.topics)} and any topic with fallback growth > "
             f"{args.max_growth:g}%; highest persistence, ties -> highest own-centroid p10")
    rule2 = f"rule v1 plus n_postings >= {args.min_postings} and n_agencies >= {args.min_agencies}"
    print(f"\ncontrast rule v1: {rule1}\n  picks: {', '.join(map(num, pick1['topic_id']))}")
    print(f"contrast rule v2: {rule2}\n  candidates {int(diverse.sum())} of {len(v1)}")
    for r in pick2.itertuples():
        print(f"  pick {num(r.topic_id)}: persistence {r.persistence:.3f}, p10 {r.p10:.4f}, growth {r.growth_pct:.1f}%, "
              f"{r.n_postings} postings, {r.n_agencies} agencies  ({r.name})")

    # ---- markdown
    def section(x):
        r = pt.set_index("topic_id").loc[x]
        n = num(x)
        rng = np.random.default_rng(SEED)
        out = [f"### {n} — {r['name']}", "", "| | |", "|---|---|",
               f"| topic_id | `{x}` |",
               f"| top 10 keywords | {', '.join(kw[int(n)])} |",
               f"| core size | {int(r['size'])} statements ({len(core_units[x])} unique texts) |",
               f"| fallback size | {int(r['fallback'])} statements (growth {r['growth_pct']:.1f}%) |",
               f"| persistence | {r['persistence']:.3f} |",
               f"| own-centroid p10 | {r['p10']:.4f} |",
               f"| source diversity (core) | {int(r['n_postings'])} postings, {int(r['n_agencies'])} agencies; "
               f"top posting {100 * r['top_posting_share']:.0f}%, top text {100 * r['top_text_share']:.0f}% of statements |",
               ""]
        cu = core_units[x]
        out += [f"#### Core statements (10 random of {len(cu)} unique texts)", ""]
        for i in sorted(rng.choice(cu, min(10, len(cu)), replace=False)):
            k = len(units.copies[i])
            out.append(f"- {units.texts[i]}" + (f" (×{k})" if k > 1 else ""))

        f = fbk[fbk["topic_id"] == x].assign(u=lambda d: d["statement_id"].map(sid2u)).drop_duplicates("u")
        out += ["", f"#### Fallback statements ({min(5, len(f))} random of {len(f)} unique texts)", ""]
        if f.empty:
            out.append("- none")
        else:
            for _, row in f.iloc[sorted(rng.choice(len(f), min(5, len(f)), replace=False))].iterrows():
                k = len(units.copies[row["u"]])
                out.append(f"- [{row['top1_cosine']:.3f}, {row['source']}] {units.texts[row['u']]}"
                           + (f" (×{k})" if k > 1 else ""))

        lm = lowm[(lowm["top1_topic_id"] == x) | (lowm["top2_topic_id"] == x)]
        partner = np.where(lm["top1_topic_id"] == x, lm["top2_topic_id"], lm["top1_topic_id"])
        g = (pd.DataFrame({"partner": partner, "u": lm["statement_id"].map(sid2u).to_numpy()})
             .groupby("partner").agg(statements=("u", "size"), texts=("u", "nunique"))
             .sort_values(["statements", "texts"], ascending=False))
        out += ["", f"#### Top low-margin partners ({len(lm)} pool statements with margin < {MM} involve this topic)", ""]
        if g.empty:
            out.append("- none")
        for p, row in g.head(3).iterrows():
            out.append(f"- **{num(p)}** {pt.set_index('topic_id').loc[p, 'name']}: "
                       f"{row['statements']} statements ({row['texts']} texts)")

        sids = mem.loc[mem["topic_id"] == x, "statement_id"]
        tc = Counter(post[s][2] or "(no title)" for s in sids).most_common(5)
        out += ["", f"#### Most common posting titles ({len(sids)} statements, core + fallback)", ""]
        out += [f"{j}. {title}: {c}" for j, (title, c) in enumerate(tc, 1)] + [""]
        return out

    md = ["# Sprint 4 cluster review pack", "",
          f"Run `{run}` (reference seed topics). Read-only: built from `persistent_topics`, "
          f"`persistent_membership`, `topic_fallback`, `statements` and `postings`.", "",
          f"- Fallback setting: global p{fb['core_percentile']} threshold, min_margin {MM}.",
          f"- Contrast rule v1: {rule1}. Picks: {', '.join(map(num, pick1['topic_id']))}.",
          f"- **Contrast rule v2** (used): {rule2}. Picks: "
          + ", ".join(f"**{num(x)}**" for x in pick2["topic_id"]) + ".",
          f"- Source diversity is over core statements; every persistent topic is in `{args.diversity_out}`. "
          f"Low diversity = n_postings ≤ {LOW_POSTINGS} or top-text share ≥ {LOW_TEXT_SHARE} "
          f"({len(low)} of {len(div)} topics).",
          f"- Samples are random unique texts (seed {SEED}, reset per topic), not nearest-to-centroid; "
          f"`(×n)` = the text occurs in n statements.",
          f"- Low-margin partners are computed from `topic_fallback` (pool statements with margin < {MM}).",
          "- Posting titles count statements (core + fallback) per title.", ""]
    md += ["## Flagged by the fallback step", ""]
    for x in flagged:
        md += section(x)
    md += ["## Contrast topics (rule v2)", ""]
    for x in pick2["topic_id"]:
        md += section(x)
    md += ["## Persistent, low source diversity", "",
           f"Rule v1 picks that fail the v2 diversity filter: persistence alone rewards topics built from one "
           f"posting, one agency or one repeated template.", ""]
    for x in lowdiv["topic_id"]:
        md += section(x)

    (ROOT / args.out).parent.mkdir(parents=True, exist_ok=True)
    (ROOT / args.out).write_text("\n".join(md), encoding="utf-8")
    print(f"\nreview pack -> {args.out} ({len(flagged) + len(pick2) + len(lowdiv)} topics)")


if __name__ == "__main__":
    main()
