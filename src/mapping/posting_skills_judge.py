"""Sprint 5 mapping, step 4a: blind judging of the posting_skills hand-check sample.

  python -m src.mapping.posting_skills_judge make-copy    # blind judging copy + key
  python -m src.mapping.posting_skills_judge pick-human   # rows for the human check
  python -m src.mapping.posting_skills_judge merge        # merge answers, write merged CSV + summary

Paths, seeds and the stop rule: config mapping.judge (current round); the sample is
mapping.cooc.sample_report. The judging itself (writing mapping.judge.judged) and the human labels
(mapping.judge.human_labels) are done outside this module. make-copy and pick-human produce files
that are final once judging has started: if they exist, the command only checks that a
regeneration is identical, and overwrites them only with --force.
"""
import argparse
import json
import math
import os
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

from src.config import load_config
from src.initiatives.common import ONET_SKILLS
from src.mapping.posting_skills import cooc_settings_hash
from src.reference import reference_file
from src.topics.common import ROOT
from src.topics.hierarchy import md_table

NOTES = ["correct", "instruction text", "skill too generic", "mentions topic but doesn't ask for the skill", "other"]
PATH_KEYS = ["judging_copy", "judging_key", "judged", "human_ids", "human_labels", "judge_validation", "merged",
             "summary"]


def paths(cfg):
    jd = cfg["mapping"]["judge"]
    return jd, {k: (ROOT / jd[k]) if jd.get(k) else None for k in PATH_KEYS}


def read(path):
    return pd.read_csv(path, encoding="utf-8-sig")


def load_sample(cfg):
    return read(ROOT / cfg["mapping"]["cooc"]["sample_report"])


def write_or_verify(df, path, force):
    """Write df as UTF-8-with-BOM CSV. If path exists and not force: compare the parsed contents of a
    regeneration (all cells as text; BOM ignored) and stop if they differ."""
    path = Path(path)
    if force or not path.exists():
        df.to_csv(path, index=False, encoding="utf-8-sig")
        return "written"
    fd, tmp = tempfile.mkstemp(suffix=".csv")
    os.close(fd)
    as_text = lambda f: pd.read_csv(f, encoding="utf-8-sig", dtype=str, keep_default_na=False)
    try:
        df.to_csv(tmp, index=False, encoding="utf-8-sig")
        same = as_text(tmp).equals(as_text(path))
    finally:
        os.remove(tmp)
    if not same:
        raise SystemExit(f"{path.relative_to(ROOT)} exists and a regeneration differs; use --force to overwrite")
    return "identical (not rewritten)"


def make_copy(cfg, force):
    """Shuffle the sample (shuffle_seed), assign row ids after the shuffle, write the judging copy
    (row_id, skill, O*NET definition, best_sentence: no tagged / cosine / posting_id) and the key
    (row_id -> posting_id, skill). Prints nothing about the hidden columns."""
    jd, p = paths(cfg)
    s = load_sample(cfg)
    if s.duplicated(["posting_id", "skill"]).any():
        raise SystemExit("sample has duplicate (posting_id, skill) rows")
    cm = pd.read_excel(reference_file(cfg, "onet", cfg["mapping"]["signals"]["content_model"]), dtype=str).set_index("Element ID")
    definition = {n: cm.loc[e, "Description"].strip() for e, n in ONET_SKILLS.items()}
    sh = s.iloc[np.random.default_rng(int(jd["shuffle_seed"])).permutation(len(s))].reset_index(drop=True)
    sh.insert(0, "row_id", [f"r{i + 1:03d}" for i in range(len(sh))])
    copy = pd.DataFrame({"row_id": sh.row_id, "skill": sh.skill, "definition": sh.skill.map(definition),
                         "best_sentence": sh.best_sentence})
    print(f"judging copy ({len(copy)} rows): {write_or_verify(copy, p['judging_copy'], force)}")
    print(f"judging key: {write_or_verify(sh[['row_id', 'posting_id', 'skill']], p['judging_key'], force)}")


def pick_human(cfg, force):
    """Pick human_n row ids (human_seed), half from tagged rows and half from untagged ones, and write
    them. Prints row id, skill and sentence only, sorted by row id so the strata are not visible;
    prints nothing if the ids file already exists and matches."""
    jd, p = paths(cfg)
    if p["human_ids"] is None:
        raise SystemExit("mapping.judge.human_ids is null: no human check this round")
    key = read(p["judging_key"])
    k = key.merge(load_sample(cfg)[["posting_id", "skill", "tagged"]], on=["posting_id", "skill"],
                  how="left", validate="1:1")
    if k.tagged.isna().any():
        raise SystemExit("judging key does not match the sample")
    rng = np.random.default_rng(int(jd["human_seed"]))
    half = int(jd["human_n"]) // 2
    ids = []
    for t in ["y", "n"]:
        ids += list(rng.choice(sorted(k.loc[k.tagged == t, "row_id"]), size=half, replace=False))
    status = write_or_verify(pd.Series(sorted(ids), name="row_id").to_frame(), p["human_ids"], force)
    print(f"human ids ({len(ids)}): {status}")
    if status == "written":
        copy = read(p["judging_copy"])
        for r in copy[copy.row_id.isin(ids)].sort_values("row_id").itertuples():
            print(f"{r.row_id} | {r.skill} | {r.best_sentence}")


def wilson(k, n, z=1.96):
    if n == 0:
        return float("nan"), float("nan")
    q = k / n
    c = (q + z * z / (2 * n)) / (1 + z * z / n)
    h = z * math.sqrt(q * (1 - q) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return c - h, c + h


def pct(k, n):
    lo, hi = wilson(k, n)
    lo = max(lo, 0.0)
    return f"{k}/{n} = {100 * k / n:.0f}% (95% Wilson {100 * lo:.0f}-{100 * hi:.0f}%)" if n else "n/a"


def agreement(a, b):
    """Share agreeing and Cohen's kappa for two y/n Series."""
    po = float((a == b).mean())
    pa, pb = (a == "y").mean(), (b == "y").mean()
    pe = pa * pb + (1 - pa) * (1 - pb)
    return int((a == b).sum()), len(a), po, ((po - pe) / (1 - pe) if pe < 1 else float("nan"))


def merge(cfg):
    """Merge the judge's answers with the key, the sample and (if any) the human labels into the merged
    CSV (the sample file is not touched), and write the summary: precision on tagged rows, near-miss
    rate on untagged rows, cosine bands, note categories, per-skill precision, human agreement or the
    earlier judge validation, and the stop rule (precision at tau + median tags per group from
    mapping.cooc.stats_report, which must carry the current settings hash)."""
    jd, p = paths(cfg)
    cc = cfg["mapping"]["cooc"]
    sample, key, judged = load_sample(cfg), read(p["judging_key"]), read(p["judged"])
    m = (key.merge(judged, on="row_id", how="inner", validate="1:1")
            .merge(sample.drop(columns="correct"), on=["posting_id", "skill"], how="inner", validate="1:1"))
    if p["human_labels"] is not None:
        m = m.merge(read(p["human_labels"])[["row_id", "human"]], on="row_id", how="left", validate="1:1")
    else:
        m["human"] = np.nan
    if not len(m) == len(sample) == len(judged) == len(key):
        raise SystemExit(f"row counts differ: merged {len(m)}, sample {len(sample)}, judged {len(judged)}, key {len(key)}")
    m = m.rename(columns={"correct": "llm_correct", "note": "llm_note", "reason": "llm_reason", "human": "human_correct"})
    m = m[["row_id", "posting_id", "skill", "cosine", "tagged", "best_sentence", "llm_correct", "llm_note",
           "llm_reason", "human_correct"]].sort_values(["posting_id", "cosine"], ascending=[True, False])
    m.to_csv(p["merged"], index=False, encoding="utf-8-sig")

    T, U = m[m.tagged == "y"], m[m.tagged == "n"]
    kt, ku = int((T.llm_correct == "y").sum()), int((U.llm_correct == "y").sum())
    notes = pd.DataFrame({"tagged": T.llm_note.value_counts(), "untagged": U.llm_note.value_counts()})
    notes = notes.reindex(NOTES).fillna(0).astype(int)
    notes.loc["total"] = notes.sum()
    ps = (T.groupby("skill").llm_correct.agg(tagged_rows="size", correct=lambda s: int((s == "y").sum()))
          .query("tagged_rows >= 3").reset_index().sort_values(["tagged_rows", "correct"], ascending=False))
    ps["precision"] = (100 * ps.correct / ps.tagged_rows).round(0).astype(int).astype(str) + "%"
    few = T.groupby("skill").size().pipe(lambda s: s[s < 3])

    edges = [float(e) for e in jd["cosine_edges"]]
    labels = [f"< {edges[0]:.2f}"] + [f"{a:.2f}-{b:.2f}" for a, b in zip(edges, edges[1:])] + [f">= {edges[-1]:.2f}"]
    m["band"] = pd.cut(m.cosine, [-np.inf] + edges + [np.inf], right=False, labels=labels)
    bands = []
    for b, d in m.groupby("band", observed=False):
        if d.empty:
            continue
        k, n = int((d.llm_correct == "y").sum()), len(d)
        tg = sorted(d.tagged.unique())
        bands.append({"cosine band": b, "rows": n, "tagged": "/".join(tg), "LLM y": pct(k, n),
                      "measures": "precision" if tg == ["y"] else ("near-miss rate" if tg == ["n"] else "mixed"),
                      "cosine range": f"{d.cosine.min():.3f}-{d.cosine.max():.3f}"})
    bands = pd.DataFrame(bands)

    h = m.dropna(subset=["human_correct"])
    if len(h):
        agree, n, po, kappa = agreement(h.human_correct, h.llm_correct)
        dis = h[h.human_correct != h.llm_correct].sort_values("row_id")
        ht = h.tagged.value_counts()
        human_line = (f"- **Human check:** {agree}/{n} agreement ({100 * po:.0f}%), Cohen's kappa {kappa:.2f}; the "
                      f"human labelled {n} rows ({ht.get('y', 0)} tagged / {ht.get('n', 0)} untagged, random, seed "
                      f"{jd['human_seed']}) before the LLM answers were shown. Disagreements: "
                      + (", ".join(f"{r.row_id} {r.skill} (human {r.human_correct} / LLM {r.llm_correct})"
                                   for r in dis.itertuples()) or "none") + ".")
    else:
        v = read(p["judge_validation"])
        agree, n, po, kappa = agreement(v.human, v.claude)
        human_line = (f"- **Judge validation:** no human re-check this round. The same judge and procedure were "
                      f"validated in round 1: {agree}/{n} agreement ({100 * po:.0f}%), Cohen's kappa {kappa:.2f} "
                      f"(`{jd['judge_validation']}`).")

    stats = json.loads((ROOT / cc["stats_report"]).read_text(encoding="utf-8"))
    if stats["settings_hash"] != cooc_settings_hash(cc):
        raise SystemExit(f"{cc['stats_report']} is from settings {stats['settings_hash']}, not the current "
                         f"{cooc_settings_hash(cc)}; re-run python -m src.mapping.posting_skills --dry-run")
    sr = jd["stop_rule"]
    if abs(float(sr["tau"]) - float(cc["sample_tau"])) > 1e-9:
        raise SystemExit("stop_rule.tau must equal mapping.cooc.sample_tau (precision is measured at sample_tau)")
    med = stats["after"][f"{float(sr['tau']):.2f}"]["median_tags"]
    prec = kt / len(T) if len(T) else float("nan")
    ok_p, ok_m = prec >= float(sr["min_precision"]), med >= float(sr["min_median_tags"])
    verdict = "PROCEED to step 4b" if ok_p and ok_m else "DROP cooc"
    stop = pd.DataFrame([
        {"criterion": f"precision at tau {float(sr['tau']):.2f}", "threshold": f">= {100 * float(sr['min_precision']):.0f}%",
         "value": pct(kt, len(T)), "met": "yes" if ok_p else "no"},
        {"criterion": f"median tags per posting group at tau {float(sr['tau']):.2f} (all {stats['groups']} groups)",
         "threshold": f">= {sr['min_median_tags']}", "value": f"{med:g}", "met": "yes" if ok_m else "no"}])

    md = [f"# Sprint 5: posting-skills sample, LLM-judged (step 4a, round {jd.get('round', 1)})", "",
          f"- Sample `{cc['sample_report']}`: {len(m)} rows from {m.posting_id.nunique()} posting groups (seed "
          f"{cc['seed']}), tau {cc['sample_tau']}, at most {cc['sample_max_tagged']} tagged skills per group plus "
          f"the {cc['sample_untagged']} highest-cosine untagged ones. Settings frozen: `mapping.cooc` hash "
          f"`{cooc_settings_hash(cc)}`.",
          "- Judge: Claude (in the Claude Code session, not a pipeline LLM call), blind to tagged / cosine / posting: "
          "it saw only row id, skill, O*NET definition and best sentence, shuffled "
          f"(seed {jd['shuffle_seed']}). Question: does the sentence genuinely ask for this skill as O*NET defines "
          "it? Judged on the sentence alone.",
          f"- Merged rows: `{jd['merged']}` (the sample file is unchanged).", "",
          "## Headline", "",
          f"- **LLM-judged precision on tagged rows: {pct(kt, len(T))}**.",
          f"- **Near-miss rate on untagged rows** (judged y although below tau): {pct(ku, len(U))}.",
          human_line, "",
          f"## Stop rule: **{verdict}**", "",
          f"Precision >= {100 * float(sr['min_precision']):.0f}% and median tags per group >= {sr['min_median_tags']} "
          "-> proceed to 4b; otherwise drop cooc.", "", md_table(stop), "",
          "## By cosine band", "",
          f"Tagged rows are those with cosine >= tau ({cc['sample_tau']}), so the bands above tau measure "
          "precision and the bands below it the near-miss rate. Untagged rows are the 2 highest-cosine untagged "
          "skills per group, so their bands are context, not a random draw of untagged pairs.", "",
          md_table(bands), "",
          "## Note categories", "", md_table(notes.reset_index(names="note")), "",
          "## Precision per skill (skills with >= 3 tagged rows)", "", md_table(ps) if len(ps) else "none", "",
          f"Skills with fewer than 3 tagged rows: {', '.join(f'{s} ({n})' for s, n in few.items()) or 'none'}.", ""]
    p["summary"].write_text("\n".join(md), encoding="utf-8")
    print(f"merged {len(m)} rows -> {jd['merged']}; summary -> {jd['summary']}")
    print(f"precision {pct(kt, len(T))}; near-miss {pct(ku, len(U))}; median tags {med:g}; stop rule: {verdict}")
    print(bands.to_string(index=False))
    print(notes.to_string())


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("command", choices=["make-copy", "pick-human", "merge"])
    ap.add_argument("--force", action="store_true", help="make-copy / pick-human: overwrite existing files")
    args = ap.parse_args()
    cfg = load_config()
    if args.command == "make-copy":
        make_copy(cfg, args.force)
    elif args.command == "pick-human":
        pick_human(cfg, args.force)
    else:
        merge(cfg)


if __name__ == "__main__":
    main()
