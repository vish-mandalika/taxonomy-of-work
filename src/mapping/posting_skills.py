"""Sprint 5 mapping, step 4a: posting-group -> O*NET skill tags from the qualifications text.

  python -m src.mapping.posting_skills --dry-run   # reports only; DB opened read-only
  (without --dry-run it exits: no DB table until step 4b)

Postings: those with statements in hierarchy_leaf_membership. Postings with identical
(duties, qualifications) form one posting group (posting_id = the group's first posting_id).
  1. Split qualifications into sentences: line breaks, then . ! ? followed by whitespace and a
     capital letter or "(" (common abbreviations protected); then split each sentence on ";"
     into clauses (the units used from here on). Drop units under mapping.cooc.min_words words.
  2. Normalise (lowercase, whitespace collapsed). Drop boilerplate: normalised sentences found in
     >= mapping.cooc.boilerplate_min_postings posting groups.
  3. Embed the unique remaining normalised sentences with topics.model (MiniLM is uncased, so
     lowercasing changes nothing); cached in mapping.onet_match.cache_dir. Skill vectors:
     signals.skill_vectors ("Name: definition").
  4. Drop application-instruction sentences matching any of mapping.cooc.instruction_patterns
     (regex, case-insensitive), unless they also match mapping.cooc.instruction_keep_patterns.
     Applied after embedding, so changing the patterns never re-embeds.
  5. Each sentence counts only for its top mapping.cooc.max_skills_per_sentence skills (null = all).
     A group has skill S if any of its sentences counts for S with cosine >= tau. Reported for each
     of mapping.cooc.taus; hand-check sample at mapping.cooc.sample_tau.
The report also shows the "before" variant (no instruction filter, all skills per sentence).
"""
import argparse
import hashlib
import json
import re
from collections import Counter

import duckdb
import numpy as np
import pandas as pd

from src.config import load_config
from src.initiatives.common import ONET_SKILLS
from src.mapping.signals import skill_vectors
from src.topics.common import ROOT
from src.topics.hierarchy import md_table

ABBR = ["e.g.", "i.e.", "U.S.", "etc.", "No.", "Nos.", "Dr.", "Mr.", "Mrs.", "Ms.", "Jr.", "Sr.", "St.",
        "Ph.D.", "vs.", "approx.", "Inc.", "Co.", "Dept.", "Gov.", "Jan.", "Feb.", "Aug.", "Sept.", "Oct.",
        "Nov.", "Dec."]
ABBR_RE = re.compile("|".join(re.escape(a) for a in sorted(ABBR, key=len, reverse=True)), re.IGNORECASE)
SPLIT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z(\"'])")
NOSPACE_RE = re.compile(r"(?<=\.)(?=[A-Z][a-z])")   # "(USC).This" -> split; "requirements.GS-09" -> not
BULLET_RE = re.compile(r"^[\s\-*•·▪–]+")
DOT = "\x00"
SAMPLE_COLS = ["posting_id", "skill", "cosine", "best_sentence", "tagged", "correct"]


def cooc_settings_hash(cc):
    """Fingerprint of the frozen mapping.cooc settings (all keys except the *_report paths)."""
    frozen = {k: v for k, v in cc.items() if not k.endswith("_report")}
    return hashlib.sha256(json.dumps(frozen, sort_keys=True).encode("utf-8")).hexdigest()[:12]


def split_sentences(text, stats=None):
    """Sentences: line breaks, then . ! ? + whitespace + capital/"(", then a period directly followed
    by an uppercase + lowercase letter (missing space). Abbreviations in ABBR are masked first."""
    text = ABBR_RE.sub(lambda m: m.group(0).replace(".", DOT), text or "")
    out = []
    for line in re.split(r"[\r\n]+", text):
        for part in SPLIT_RE.split(line):
            pieces = NOSPACE_RE.split(part)
            if stats is not None:
                stats["nospace"] += len(pieces) - 1
            for s in pieces:
                s = BULLET_RE.sub("", s.replace(DOT, ".")).strip()
                if s:
                    out.append(s)
    return out


def normalise(s):
    return " ".join(s.lower().split())


def load_groups(con):
    p = con.execute("""SELECT posting_id, coalesce(duties, '') AS duties, coalesce(qualifications, '') AS quals
                       FROM postings
                       WHERE posting_id IN (SELECT DISTINCT s.posting_id FROM hierarchy_leaf_membership h
                                            JOIN statements s USING (statement_id))""").df()
    g = (p.sort_values("posting_id").groupby(["duties", "quals"], sort=False)
         .agg(posting_id=("posting_id", "first"), n_postings=("posting_id", "size")).reset_index())
    return len(p), g.sort_values("posting_id").reset_index(drop=True)


def embed_sentences(model, sents, cfg):
    key = hashlib.sha256((cfg["topics"]["model"] + "\n" + "\n".join(sents)).encode("utf-8")).hexdigest()[:16]
    path = ROOT / cfg["mapping"]["onet_match"]["cache_dir"] / f"qual_sentences_{key}.npy"
    if path.exists():
        return np.load(path), f"cached {path.name}"
    path.parent.mkdir(parents=True, exist_ok=True)
    E = np.asarray(model.encode(sents, batch_size=cfg["topics"]["batch_size"], normalize_embeddings=True,
                                show_progress_bar=False), dtype=np.float32)
    np.save(path, E)
    return E, f"encoded {len(sents):,} -> {path.name}"


def score_groups(group_sents, E, idx, V, k):
    """Best counted cosine per (group, skill) and the index of the sentence giving it. With k, a
    sentence counts only for its top-k skills; skills no sentence counts for stay NaN."""
    G = np.full((len(group_sents), V.shape[0]), np.nan)
    B = np.full(G.shape, -1, dtype=int)
    for i, gs in enumerate(group_sents):
        if not gs:
            continue
        S = E[[idx[s] for s in gs]].astype(np.float64) @ V.T
        if k:
            keep = np.zeros_like(S, dtype=bool)
            np.put_along_axis(keep, np.argsort(-S, axis=1)[:, :k], True, axis=1)
            S = np.where(keep, S, -np.inf)
        best = S.max(axis=0)
        G[i] = np.where(np.isfinite(best), best, np.nan)
        B[i] = np.where(np.isfinite(best), S.argmax(axis=0), -1)
    return G, B


def tau_summary(G, skills, taus):
    rows, prev = [], {}
    for t in taus:
        T = np.nan_to_num(G, nan=-1) >= t
        n = T.sum(axis=1)
        p = T.mean(axis=0)
        prev[t] = p
        rows.append({"tau": t, "mmm": f"{int(n.min())} / {np.median(n):g} / {int(n.max())}",
                     "mean": f"{n.mean():.1f}", "zero": f"{int((n == 0).sum())} ({100 * (n == 0).mean():.1f}%)",
                     "over80": ", ".join(s for s, v in zip(skills, p) if v > 0.8) or "none",
                     "never": ", ".join(s for s, v in zip(skills, p) if v == 0) or "none"})
    return rows, prev


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="write the check report and hand-check sample only")
    args = ap.parse_args()
    if not args.dry_run:
        raise SystemExit("step 4a is reports only: run with --dry-run (no DB table until step 4b)")
    cfg = load_config()
    cc = cfg["mapping"]["cooc"]
    min_words, bp_min = int(cc["min_words"]), int(cc["boilerplate_min_postings"])
    taus = [float(t) for t in cc["taus"]]
    k = cc.get("max_skills_per_sentence")
    k = int(k) if k else None
    # heading patterns cannot be overridden by instruction_keep_patterns; instruction patterns can
    patterns = ([(p, re.compile(p, re.IGNORECASE), False) for p in cc.get("heading_patterns") or []]
                + [(p, re.compile(p, re.IGNORECASE), True) for p in cc.get("instruction_patterns") or []])
    rng = np.random.default_rng(int(cc["seed"]))
    con = duckdb.connect(cfg["db_path"], read_only=True)
    n_postings, g = load_groups(con)
    con.close()

    # ---- split, drop short fragments, find boilerplate
    sstats = Counter()
    raw_sents = [split_sentences(t, sstats) for t in g.quals]
    n_joined_upper = sum(len(re.findall(r"[a-z)]\.(?=[A-Z][A-Z0-9-])", t)) for t in g.quals)
    settings_hash = cooc_settings_hash(cc)
    n_raw = sum(map(len, raw_sents))
    clauses = lambda s: [c.strip() for c in s.split(";") if c.strip()]
    n_split = sum(len(clauses(s)) > 1 for ss in raw_sents for s in ss)
    raw = [[c for s in ss for c in clauses(s)] for ss in raw_sents]       # units = clauses
    n_units = sum(map(len, raw))
    kept = [[s for s in ss if len(s.split()) >= min_words] for ss in raw]
    n_short = n_units - sum(map(len, kept))
    prev_min = int(cc.get("min_words_report_from") or min_words)       # report units newly dropped by min_words
    newly, newly_orig = Counter(), {}
    for ss in raw:
        short = [x for x in ss if prev_min <= len(x.split()) < min_words]
        for x in short:
            newly_orig.setdefault(normalise(x), x)
        for n in {normalise(x) for x in short}:
            newly[n] += 1
    newly_inst = sum(1 for ss in raw for x in ss if prev_min <= len(x.split()) < min_words)
    newly_scored = sorted(n for n, c in newly.items() if c < bp_min)   # would not have been boilerplate
    norm = [[normalise(s) for s in ss] for ss in kept]
    df_groups = Counter(n for ns in norm for n in set(ns))
    inst = Counter(n for ns in norm for n in ns)
    boiler = {n for n, c in df_groups.items() if c >= bp_min}
    n_inst = sum(inst.values())
    n_inst_drop = sum(inst[n] for n in boiler)
    orig, first_orig = {}, {}                 # normalised -> original spelling (per group / first seen)
    for i, (ss, ns) in enumerate(zip(kept, norm)):
        for s, n in zip(ss, ns):
            orig.setdefault((i, n), s)
            first_orig.setdefault(n, s)
    before_sents = [sorted({n for n in ns if n not in boiler}) for ns in norm]
    sents = sorted({n for gs in before_sents for n in gs})
    idx = {s: i for i, s in enumerate(sents)}

    # ---- instruction filter (on the post-boilerplate unique sentences)
    keep_pats = [(p, re.compile(p, re.IGNORECASE)) for p in cc.get("instruction_keep_patterns") or []]
    match = {p: [s for s in sents if rx.search(s)] for p, rx, _ in patterns}
    first_hit, saved = {}, {}                 # dropped -> first pattern; kept by a keep pattern -> first pattern
    for s in sents:
        hit = next(((p, ov) for p, rx, ov in patterns if rx.search(s)), None)
        if hit is None:
            continue
        hit, overridable = hit
        if overridable and any(rx.search(s) for _, rx in keep_pats):
            saved[s] = hit
        else:
            first_hit[s] = hit
    instr = set(first_hit)
    after_sents = [[s for s in gs if s not in instr] for gs in before_sents]
    clip = lambda s, n=180: first_orig[s][:n].replace("|", "/")
    pat_rows = []
    for p, _, ov in patterns:
        m = match[p]
        d = [s for s in m if first_hit.get(s) == p]
        ex = [d[j] for j in sorted(rng.choice(len(d), size=min(3, len(d)), replace=False))] if d else []
        pat_rows.append({"pattern": f"`{p}`", "keep can override": "yes" if ov else "no", "sentences matched": len(m), "dropped (first match)": len(d),
                         "kept by keep pattern": sum(saved.get(s) == p for s in m),
                         "occurrences in groups (dropped)": sum(df_groups[s] for s in d),
                         "3 dropped examples": " • ".join(clip(s) for s in ex)})
    pat_rows = pd.DataFrame(pat_rows)
    n_instr_occ = sum(df_groups[s] for s in instr)
    long_drop = sorted(((first_hit[s], len(s.split()), s) for s in instr if len(s.split()) > 25),
                       key=lambda r: (-r[1], r[2]))
    long_tbl = pd.DataFrame([{"pattern": f"`{p}`", "words": w, "sentence": clip(s, 10_000)}
                             for p, w, s in long_drop[:40]], columns=["pattern", "words", "sentence"])
    sv = sorted(saved)
    saved_ex = [sv[j] for j in sorted(rng.choice(len(sv), size=min(5, len(sv)), replace=False))] if sv else []
    newly_ex = ([newly_scored[j] for j in sorted(rng.choice(len(newly_scored), size=min(20, len(newly_scored)),
                                                            replace=False))] if newly_scored else [])

    # ---- embed, score (before = no instruction filter, all skills; after = filter + top-k)
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer(cfg["topics"]["model"])
    E, how = embed_sentences(model, sents, cfg)
    max_len = model.max_seq_length
    n_long = sum(len(ids) > max_len for ids in model.tokenizer(sents, add_special_tokens=True)["input_ids"])
    eids, V = skill_vectors(cfg, cfg["topics"]["model"])
    skills = [ONET_SKILLS[e] for e in eids]
    G0, _ = score_groups(before_sents, E, idx, V, None)
    G1, B1 = score_groups(after_sents, E, idx, V, k)
    no_sent = int(sum(not gs for gs in after_sents))

    sum0, prev0 = tau_summary(G0, skills, taus)
    sum1, prev1 = tau_summary(G1, skills, taus)
    tags = pd.DataFrame([{"tau": f"{a['tau']:.2f}",
                          "min / median / max (before)": a["mmm"], "min / median / max (after)": b["mmm"],
                          "mean (before)": a["mean"], "mean (after)": b["mean"],
                          "0 tags (before)": a["zero"], "0 tags (after)": b["zero"],
                          "> 80% (before / after)": f"{a['over80']} / {b['over80']}",
                          "never tagged (before)": a["never"], "never tagged (after)": b["never"]}
                         for a, b in zip(sum0, sum1)])
    pct = lambda v: f"**{100 * v:.1f}%** !" if v > 0.8 else f"{100 * v:.1f}%"
    prev = pd.DataFrame({"skill": skills})
    for t in taus:
        prev[f"{t:.2f} before"] = [pct(v) for v in prev0[t]]
        prev[f"{t:.2f} after"] = [pct(v) for v in prev1[t]]
    prev = prev.iloc[np.lexsort((-prev0[taus[0]], -prev1[taus[0]]))]
    never_top = [s for s, v in zip(skills, np.all(np.isnan(G1), axis=0)) if v]
    best1 = pd.Series(np.nanmax(np.where(np.isnan(G1), -np.inf, G1), axis=0), index=skills)
    best_cos = pd.DataFrame({"skill": skills,
                             "max cosine (before)": np.nanmax(G0, axis=0).round(3),
                             "max counted cosine (after)": [f"{v:.3f}" if np.isfinite(v) else "never a top skill"
                                                            for v in best1]}).sort_values("max cosine (before)").head(10)

    # ---- hand-check sample (after variant)
    st = float(cc["sample_tau"])
    cap, n_untag = int(cc["sample_max_tagged"]), int(cc["sample_untagged"])
    srng = np.random.default_rng(int(cc["seed"]))
    pick = np.sort(srng.choice(len(g), size=min(int(cc["sample_n"]), len(g)), replace=False))
    rows, uncapped, short_untag = [], 0, 0
    for i in pick:
        if not after_sents[i]:
            continue
        order = [j for j in np.argsort(-np.nan_to_num(G1[i], nan=-9)) if not np.isnan(G1[i, j])]
        tagged = [j for j in order if G1[i, j] >= st]
        uncapped += len(tagged)
        keep_t = sorted(srng.choice(tagged, size=cap, replace=False)) if len(tagged) > cap else tagged
        untag = [j for j in order if G1[i, j] < st][:n_untag]
        short_untag += len(untag) < n_untag
        for j in list(keep_t) + untag:
            rows.append({"posting_id": g.posting_id[i], "skill": skills[j], "cosine": round(float(G1[i, j]), 4),
                         "best_sentence": orig[(i, after_sents[i][B1[i, j]])],
                         "tagged": "y" if G1[i, j] >= st else "n", "correct": ""})
    sample = pd.DataFrame(rows, columns=SAMPLE_COLS).sort_values(["posting_id", "cosine"], ascending=[True, False])
    sample.to_csv(ROOT / cc["sample_report"], index=False, encoding="utf-8-sig")   # BOM so Excel opens it as UTF-8

    # ---- report
    top_drop = pd.DataFrame([{"groups": df_groups[n], "instances": inst[n],
                              "sentence": (n[:160] + "...") if len(n) > 160 else n}
                             for n in sorted(boiler, key=lambda n: (-df_groups[n], n))[:25]])
    nb = len(df_groups)
    spg = list(map(len, after_sents))
    counts = pd.DataFrame([
        ("postings (with statements in hierarchy_leaf_membership)", f"{n_postings:,}"),
        ("posting groups (identical duties + qualifications)", f"{len(g):,}"),
        ("groups with more than one posting", f"{int((g.n_postings > 1).sum()):,}"),
        ("sentences after splitting", f"{n_raw:,}"),
        ("  of which from a split at a missing space ('.This')", f"{sstats['nospace']:,}"),
        ("  period + two uppercase left joined (e.g. 'requirements.GS-09')", f"{n_joined_upper:,}"),
        ("sentences split on ';' into clauses", f"{n_split:,} ({100 * n_split / n_raw:.1f}%)"),
        ("units after the clause split", f"{n_units:,}"),
        (f"units under {min_words} words dropped", f"{n_short:,} ({100 * n_short / n_units:.1f}%)"),
        (f"  of which newly dropped ({prev_min}-{min_words - 1} words)",
         f"{newly_inst:,} instances; {len(newly):,} unique, {len(newly_scored):,} of them in < {bp_min} groups "
         "(would have reached the scorer)"),
        ("unique normalised sentences", f"{nb:,}"),
        (f"boilerplate (in >= {bp_min} groups): unique", f"{len(boiler):,} ({100 * len(boiler) / nb:.1f}%)"),
        ("boilerplate: sentence instances dropped", f"{n_inst_drop:,} of {n_inst:,} ({100 * n_inst_drop / n_inst:.1f}%)"),
        ("unique sentences embedded (after boilerplate)", f"{len(sents):,} ({how})"),
        (f"embedded sentences over {max_len} tokens (truncated)", f"{n_long:,} ({100 * n_long / len(sents):.1f}%)"),
        ("instruction filter: kept by a keep pattern", f"{len(saved):,}"),
        ("instruction filter: unique sentences dropped",
         f"{len(instr):,} of {len(sents):,} ({100 * len(instr) / len(sents):.1f}%); {n_instr_occ:,} group occurrences"),
        ("unique sentences scored (after)", f"{len(sents) - len(instr):,}"),
        ("max skills per sentence (after)", str(k or "all")),
        ("groups with no sentence left (after)", f"{no_sent:,}"),
        ("sentences per group (after): min / median / max", f"{min(spg)} / {np.median(spg):.0f} / {max(spg)}"),
    ], columns=["item", "value"])
    md = ["# Sprint 5: posting-group skill tags from qualifications (step 4a check)", "",
          f"- Model `{cfg['topics']['model']}`; skill texts `Name: definition` (as `src.mapping.signals`).",
          "- **before**: every kept sentence counts for every skill; a group has S if any sentence's cosine to S >= tau.",
          "- **after**: headings dropped (`mapping.cooc.heading_patterns`, never rescued by a keep pattern) and "
          f"instruction sentences dropped (`mapping.cooc.instruction_patterns`), and each sentence counts "
          f"only for its top {k or 'all'} skill(s) (`max_skills_per_sentence`); a group has S if a sentence counts "
          "for S with cosine >= tau.",
          "- Dry run only: no DB table written.",
          f"- **Settings frozen** after this run: `mapping.cooc` settings hash `{settings_hash}` "
          "(all keys except the `*_report` paths). No filter changes before the hand check.", "",
          "## Counts", "", md_table(counts), "",
          f"## Units newly dropped by min_words ({prev_min}-{min_words - 1} words)", "",
          f"{len(newly):,} unique units ({newly_inst:,} instances). {len(newly_scored):,} of them are in fewer than "
          f"{bp_min} groups, so they would not have been boilerplate; 20 random examples of those (seed), original "
          "spelling:", "",
          md_table(pd.DataFrame({"words": [len(n.split()) for n in newly_ex],
                                 "unit": [newly_orig[n].replace("|", "/") for n in newly_ex]})) if newly_ex else "none",
          "",
          f"## Most frequent boilerplate sentences (top {len(top_drop)} of {len(boiler):,})", "",
          "`groups` = posting groups containing it; `instances` = total occurrences.", "", md_table(top_drop), "",
          "## Instruction filter", "",
          "Regexes, case-insensitive, on the normalised post-boilerplate sentences. `sentences matched` counts unique "
          "sentences (one can match several patterns); `dropped (first match)` attributes each to the first pattern "
          "it matches. A sentence that also matches a keep pattern "
          f"(`mapping.cooc.instruction_keep_patterns`: {', '.join(f'`{p}`' for p, _ in keep_pats) or 'none'}) is kept. "
          "Examples: 3 random dropped sentences (seed), original spelling, truncated to 180 characters.", "",
          md_table(pat_rows), "",
          f"Kept by a keep pattern: {len(saved):,}. Examples: " + (" • ".join(clip(s) for s in saved_ex) or "none"), "",
          f"### Dropped sentences longer than 25 words ({len(long_drop):,}; "
          f"{'showing the longest 40' if len(long_drop) > 40 else 'all'})", "",
          md_table(long_tbl) if len(long_tbl) else "none", "",
          "**Residual loss (round 1 manual review, 2026-11-20):** about 3 of the 40 longest dropped units contained skill "
          "content (an electrical screen-out element, a contracting-support experience requirement, a legal "
          "experience requirement). The rest are eligibility requirements (degrees, GPA, licensure, bar membership, "
          "time in grade, residency) or application instructions. No extra keep patterns were added.", "",
          "## Tags per posting group, before vs after", "", md_table(tags), "",
          "## Skill prevalence (share of posting groups tagged), before vs after", "",
          f"Sorted by `after` at tau {taus[0]:.2f}. **Bold !** = more than 80% of groups.", "", md_table(prev), "",
          "## Lowest max cosine over all groups (skills that are hard to tag)", "",
          f"Under `after`, a skill counts only where it is a sentence's top skill. Never a top skill: "
          f"{', '.join(never_top) or 'none'}.", "", md_table(best_cos), "",
          f"## Hand-check sample (after, tau {st:.2f})", "",
          f"- `{cc['sample_report']}`: {len(pick)} groups (seed {cc['seed']}), at most {cap} tagged skills per group "
          f"(random, same seed) plus the {n_untag} highest-cosine untagged skills that some sentence counts for.",
          f"- Rows: {len(sample)} ({int((sample.tagged == 'y').sum())} tagged, {int((sample.tagged == 'n').sum())} "
          f"untagged). Tagged rows before the cap: {uncapped}. Groups with fewer than {n_untag} untagged "
          f"candidates: {short_untag}.", ""]
    (ROOT / cc["check_report"]).write_text("\n".join(md), encoding="utf-8")
    if cc.get("stats_report"):                # machine-readable summary for src.mapping.posting_skills_judge
        n_t = {t: (np.nan_to_num(G1, nan=-1) >= t).sum(axis=1) for t in taus}
        stats = {"settings_hash": settings_hash, "groups": len(g),
                 "after": {f"{t:.2f}": {"median_tags": float(np.median(n)), "mean_tags": float(n.mean()),
                                        "zero_tag_groups": int((n == 0).sum())} for t, n in n_t.items()}}
        (ROOT / cc["stats_report"]).write_text(json.dumps(stats, indent=2), encoding="utf-8")

    print(counts.to_string(index=False))
    print(pat_rows.drop(columns="3 dropped examples").to_string(index=False))
    print(f"dropped sentences > 25 words: {len(long_drop)}")
    print(tags.drop(columns=["never tagged (before)", "never tagged (after)"]).to_string(index=False))
    print(f"sample: {len(sample)} rows ({int((sample.tagged == 'y').sum())} tagged; {uncapped} tagged before the cap)")
    print(f"settings hash {settings_hash}; check report -> {cc['check_report']}; sample -> {cc['sample_report']}")
    print("--dry-run: no DB writes")


if __name__ == "__main__":
    main()
