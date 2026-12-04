"""Sprint 6 step 3: blind judging of Section B topics per task (variant A vs B).

  python -m src.mapping.sectionb_judge make-copy    # union of A's and B's top-k pairs -> blind copy + key
  python -m src.mapping.sectionb_judge pick-human   # human_n random pairs (human_seed) for the human check
  python -m src.mapping.sectionb_judge merge        # judge + human labels -> precision@k, agreement, decision

Config: mapping.sectionb.judge; input reports/sprint6_sectionb_signals.csv (src.mapping.sectionb).
The judging copy shows only the task (name, description, example statements) and the topic (name,
description): no variant, score or rank. Row ids are assigned after the shuffle. The judging itself
(mapping.sectionb.judge.judged: row_id, needed y/n, reason) and the human labels (human_labels:
row_id, needed) are written outside this module. Question: "Is this skill topic genuinely needed to
do this task?" Existing copy / ids files are only verified against a regeneration (use --force to
overwrite), as in src.mapping.posting_skills_judge.
"""
import argparse
import json

import numpy as np
import pandas as pd

from src.config import load_config
from src.mapping.posting_skills_judge import agreement, pct, read, write_or_verify
from src.topics.common import ROOT
from src.topics.hierarchy import md_table

QUESTION = "Is this skill topic genuinely needed to do this task?"
RULES = "broad soft skills count only if central; boilerplate tasks need no specific topic"   # set by Vish
KEYS = ["judging_copy", "judging_key", "judged", "human_ids", "human_labels", "merged", "report"]
STATUSES = ["keep", "low_specificity", "mixed_unresolved"]


def paths(cfg):
    jd = cfg["mapping"]["sectionb"]["judge"]
    return jd, {k: ROOT / jd[k] for k in KEYS}


def union_pairs(cfg):
    sb, jd = cfg["mapping"]["sectionb"], cfg["mapping"]["sectionb"]["judge"]
    s = pd.read_csv(ROOT / sb["signals_csv"], dtype={"task_id": str})
    k = int(jd["top_k"])
    u = s[(s.rank_A <= k) | (s.rank_B <= k)].copy()
    u["in_A"], u["in_B"] = (u.rank_A <= k).map({True: "y", False: "n"}), (u.rank_B <= k).map({True: "y", False: "n"})
    return u.sort_values(["task_id", "sb_topic"]).reset_index(drop=True)


def blind_copy(cfg, pairs, seed, prefix):
    """Shuffle pairs (seed), assign row ids after the shuffle; returns (shuffled pairs, judging copy)."""
    jd = cfg["mapping"]["sectionb"]["judge"]
    tax = json.loads((ROOT / "demo/data/taxonomy.json").read_text(encoding="utf-8"))
    leaf = {l["id"]: l for l in tax["leaves"]}
    topics = pd.read_csv(ROOT / cfg["mapping"]["sectionb"]["topics"], encoding="utf-8").set_index("topic")
    sh = pairs.iloc[np.random.default_rng(int(seed)).permutation(len(pairs))].reset_index(drop=True)
    sh.insert(0, "row_id", [f"{prefix}{i + 1:03d}" for i in range(len(sh))])
    n_ex = int(jd["examples"])
    copy = pd.DataFrame({
        "row_id": sh.row_id,
        "task_name": sh.task_id.map(lambda t: leaf[t]["name"]),
        "task_description": sh.task_id.map(lambda t: leaf[t]["description"]),
        "task_examples": sh.task_id.map(lambda t: " | ".join(leaf[t]["examples"][:n_ex])),
        "topic_name": sh.sb_topic.map(lambda t: topics.loc[t, "name"]),
        "topic_description": sh.sb_topic.map(lambda t: topics.loc[t, "description"])})
    return sh, copy


def make_copy(cfg, force):
    jd, p = paths(cfg)
    u = union_pairs(cfg)
    sh, copy = blind_copy(cfg, u, jd["shuffle_seed"], "s")
    key = sh[["row_id", "task_id", "sb_topic", "sb_status", "in_A", "in_B", "rank_A", "rank_B"]]
    print(f"union of top-{jd['top_k']} pairs: {len(u)} ({(u.in_A == 'y').sum()} A, {(u.in_B == 'y').sum()} B, "
          f"{((u.in_A == 'y') & (u.in_B == 'y')).sum()} both)")
    print(f"judging copy: {write_or_verify(copy, p['judging_copy'], force)}")
    print(f"judging key:  {write_or_verify(key, p['judging_key'], force)}")


def excl_pairs(cfg):
    """A's top-k with exclude_status topics left out, and the pairs it brings in that were never judged."""
    sb, jd = cfg["mapping"]["sectionb"], cfg["mapping"]["sectionb"]["judge"]
    s = pd.read_csv(ROOT / sb["signals_csv"], dtype={"task_id": str})
    k = int(jd["top_k"])
    ax = s[s.rank_A_excl.notna() & (s.rank_A_excl <= k)]
    key = read(ROOT / jd["judging_key"])
    judged = set(zip(key.task_id.astype(str).str.zfill(3), key.sb_topic))
    new = ax[~ax.apply(lambda r: (r.task_id, r.sb_topic) in judged, axis=1)]
    return ax, new.sort_values(["task_id", "sb_topic"]).reset_index(drop=True)


def make_copy_excl(cfg, force):
    """Fresh blind copy of only the never-judged pairs that exclude_status brings into A's top k."""
    ex = cfg["mapping"]["sectionb"]["judge"]["excl"]
    ax, new = excl_pairs(cfg)
    sh, copy = blind_copy(cfg, new, ex["shuffle_seed"], "x")
    print(f"A top-{len(ax) // ax.task_id.nunique()} with exclusion: {len(ax)} pairs; never judged: {len(new)}")
    print(f"judging copy: {write_or_verify(copy, ROOT / ex['judging_copy'], force)}")
    print(f"judging key:  {write_or_verify(sh[['row_id', 'task_id', 'sb_topic', 'sb_status']], ROOT / ex['judging_key'], force)}")


def excl_section(cfg, m):
    """Report lines for A with exclude_status (post-hoc follow-up), using both judging rounds."""
    sb, jd = cfg["mapping"]["sectionb"], cfg["mapping"]["sectionb"]["judge"]
    ex = jd["excl"]
    if not (ROOT / ex["judged"]).exists():
        return []
    k2, j2 = read(ROOT / ex["judging_key"]), read(ROOT / ex["judged"])
    j2["needed"] = j2.needed.str.strip().str.lower()
    if set(j2.row_id) != set(k2.row_id) or not j2.needed.isin(["y", "n"]).all():
        raise SystemExit("exclusion judged file must answer every row of its key with y/n")
    r2 = k2.merge(j2[["row_id", "needed", "reason"]], on="row_id", validate="1:1")
    r2["task_id"] = r2.task_id.astype(str).str.zfill(3)
    allj = pd.concat([m[["task_id", "sb_topic", "sb_status", "needed"]].assign(round="1"),
                      r2[["task_id", "sb_topic", "sb_status", "needed"]].assign(round="excl")])
    ax, _ = excl_pairs(cfg)
    a = ax[["task_id", "sb_topic"]].merge(allj, on=["task_id", "sb_topic"], how="left", validate="1:1")
    if a.needed.isna().any():
        raise SystemExit("some excl top-k pairs have no judgment")
    plainA = m[m.in_A == "y"]
    kept = a.merge(plainA[["task_id", "sb_topic"]], on=["task_id", "sb_topic"], how="inner")
    brought = len(a) - len(kept)
    reused = brought - len(r2)
    mixed = m[m.sb_status.isin(sb["exclude_status"])]
    slots = {v: m[m[f"in_{v}"].eq("y") & m.sb_status.isin(sb["exclude_status"])] for v in ["A", "B"]}
    n_slots = sum(len(d) for d in slots.values())
    y_slots = sum(int((d.needed == "y").sum()) for d in slots.values())
    topics = pd.read_csv(ROOT / sb["topics"], encoding="utf-8")
    n_topics = int(((topics.branch == "skill") & topics.status.isin(sb["exclude_status"])).sum())
    row = lambda label, d: {"ranking": label, f"precision@{jd['top_k']}": pct(int((d.needed == "y").sum()), len(d)),
                            **{s: pct(int((d[d.sb_status == s].needed == "y").sum()), int((d.sb_status == s).sum()))
                               for s in STATUSES}}
    k_new = int((r2.needed == "y").sum())
    return ["## Follow-up (post-hoc): A without mixed_unresolved topics", "",
            f"- **Exclusion:** `mapping.sectionb.exclude_status: {sb['exclude_status']}` leaves Section B's "
            f"{n_topics} topics with that status out of the ranking. Justification: Section B's own status label "
            f"for topics they could not resolve, and **{y_slots} of {n_slots}** judged top-5 slots with that status "
            f"were needed ({len(slots['A'])} in A, {len(slots['B'])} in B; {len(mixed)} distinct pairs). "
            "**Chosen after seeing these results, so it is a post-hoc follow-up**; "
            "the precision below is optimistic relative to a pre-registered choice.",
            f"- **Judging:** the exclusion brings {brought} pairs into A's top {jd['top_k']}. {reused} had already "
            f"been judged blind in the main round (they were in B's top {jd['top_k']}) and are reused; the other "
            f"{len(r2)} were judged blind in a fresh copy (same question and rules, seed {ex['shuffle_seed']}): "
            f"{k_new}/{len(r2)} needed. No human labels for this round.", "",
            md_table(pd.DataFrame([row("A (plain)", plainA), row("A without mixed_unresolved", a)])), "",
            "Same judge and standard as the main round, so the two rows are comparable; as there, the absolute "
            "level is a conservative lower bound.", ""]


def pick_human(cfg, force):
    """human_n random row ids (human_seed) from the whole union, unstratified; prints the pairs
    (sorted by row id) the first time only."""
    jd, p = paths(cfg)
    copy = read(p["judging_copy"])
    ids = sorted(np.random.default_rng(int(jd["human_seed"])).choice(sorted(copy.row_id), size=int(jd["human_n"]),
                                                                    replace=False))
    status = write_or_verify(pd.Series(ids, name="row_id").to_frame(), p["human_ids"], force)
    print(f"human ids ({len(ids)}): {status}")
    if status == "written":
        for r in copy[copy.row_id.isin(ids)].sort_values("row_id").itertuples():
            print(f"\n{r.row_id}\n  TASK  {r.task_name}: {r.task_description}\n  e.g.  {r.task_examples}"
                  f"\n  TOPIC {r.topic_name}: {r.topic_description}")


def precision(df, mask):
    d = df[mask]
    return int((d.needed == "y").sum()), len(d)


def bootstrap_diff(m, reps=2000, seed=0):
    """95% interval of precision(B) - precision(A), resampling tasks."""
    tasks = m.task_id.unique()
    by = {t: g for t, g in m.groupby("task_id")}
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(reps):
        g = pd.concat([by[t] for t in rng.choice(tasks, size=len(tasks), replace=True)])
        a, b = g[g.in_A == "y"], g[g.in_B == "y"]
        out.append((b.needed == "y").mean() - (a.needed == "y").mean())
    return np.percentile(out, [2.5, 97.5])


def merge(cfg):
    jd, p = paths(cfg)
    key, judged = read(p["judging_key"]), read(p["judged"])
    judged["needed"] = judged.needed.str.strip().str.lower()
    if set(judged.row_id) != set(key.row_id) or not judged.needed.isin(["y", "n"]).all():
        raise SystemExit("judged file must answer every row of the key with y/n")
    m = key.merge(judged[["row_id", "needed", "reason"]], on="row_id", validate="1:1")
    m["task_id"] = m.task_id.astype(str).str.zfill(3)
    human = read(p["human_labels"])
    human["needed"] = human.needed.str.strip().str.lower()
    h = human.merge(m[["row_id", "needed"]], on="row_id", suffixes=("_human", "_judge"), validate="1:1")
    agree, n_h, po, kappa = agreement(h.needed_human, h.needed_judge)

    rows, res = [], {}
    for v in ["A", "B"]:
        k, n = precision(m, m[f"in_{v}"] == "y")
        res[v] = k / n
        row = {"variant": v, f"precision@{jd['top_k']}": pct(k, n)}
        for s in STATUSES:
            ks, ns = precision(m, (m[f"in_{v}"] == "y") & (m.sb_status == s))
            row[s] = pct(ks, ns)
        rows.append(row)
    diff = res["B"] - res["A"]
    lo, hi = bootstrap_diff(m)
    choose = "B" if diff >= 0.05 else "A"
    only = {v: precision(m, (m[f"in_{v}"] == "y") & (m[f"in_{'B' if v == 'A' else 'A'}"] == "n")) for v in ["A", "B"]}
    both = precision(m, (m.in_A == "y") & (m.in_B == "y"))
    m.to_csv(p["merged"], index=False, encoding="utf-8-sig")

    md = ["# Sprint 6 step 3: Section B topics per task, judged (variant A vs B)", "",
          f"- Pairs judged: the union of each variant's top {jd['top_k']} topics per task, {len(m)} pairs, blind "
          "(no variant, score or rank shown; row ids assigned after a seeded shuffle).",
          f"- Question: \"{QUESTION}\" (y/n, reason of at most 15 words). Judge: Claude in the Claude Code "
          "session (an LLM judge, not a pipeline API call), shown the task name, description and "
          f"{jd['examples']} example statements, and the topic name and description. Rules (Vish's, given "
          f"with the human labels and applied by the judge): {RULES}.",
          f"- **Human check:** {agree}/{n_h} agreement ({100 * po:.0f}%), Cohen's kappa {kappa:.2f}; {n_h} random "
          f"pairs (seed {jd['human_seed']}), labelled by Vish before any judging. **Caveat:** the labels came "
          "first, so the judge had seen them before judging; this agreement is not a fully independent check.",
          f"- **Read the precision below as a conservative lower bound.** The judge is stricter than the human: "
          f"every disagreement is human y / judge n ({n_h - agree} of {n_h}), so by the human's standard "
          "precision would be higher. **The A vs B comparison is unaffected:** one judge scored both variants on "
          "the same pairs with the same standard.",
          "", "Human and judge disagreed on:", "",
          md_table(h[h.needed_human != h.needed_judge].merge(m[["row_id", "task_id", "sb_topic", "reason"]],
                                                              on="row_id")
                   .rename(columns={"reason": "judge reason"})) if (h.needed_human != h.needed_judge).any()
          else "(none)", "",
          "## Precision@5", "", md_table(pd.DataFrame(rows)), "",
          f"- Pairs in both variants: {pct(*both)}; only in A: {pct(*only['A'])}; only in B: {pct(*only['B'])}.",
          f"- **B - A = {100 * diff:+.1f} points** (95% bootstrap over tasks {100 * lo:+.1f} to {100 * hi:+.1f}).",
          f"- **Decision rule (fixed before judging):** {cfg['mapping']['sectionb']['decision_rule']}. "
          f"**Result: {choose}.**", ""]
    md += excl_section(cfg, m)
    p["report"].write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["make-copy", "pick-human", "make-copy-excl", "merge"])
    ap.add_argument("--force", action="store_true", help="overwrite an existing copy / ids file")
    a = ap.parse_args()
    cfg = load_config()
    {"make-copy": lambda: make_copy(cfg, a.force), "pick-human": lambda: pick_human(cfg, a.force),
     "make-copy-excl": lambda: make_copy_excl(cfg, a.force), "merge": lambda: merge(cfg)}[a.command]()


if __name__ == "__main__":
    main()
