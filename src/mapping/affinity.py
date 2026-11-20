"""Sprint 5 mapping, step 3: task-skill affinity table (leaf x O*NET skill -> score + evidence).

  python -m src.mapping.affinity --dry-run   # score + check report only; DB opened read-only
  python -m src.mapping.affinity             # also write demo/data/task_skill_map.csv and table task_skill_map

From task_skill_signals (step 2):
  1. semantic_c = semantic minus that skill's mean semantic over the leaves
     (mapping.semantic_center: per_skill | none). Raw semantic stays in task_skill_signals.
  2. Normalise each signal (semantic_c, prior, cooc) to [0, 1] (mapping.normalize):
     global   = percentile rank across all its non-NULL rows (all leaves x skills; ties averaged),
                so a weak task keeps low scores;
     per_leaf = min-max within each leaf across its skills (a constant signal becomes 0.5); every
                leaf's best skill is near 1. Kept for the ablation.
     Both are computed every run for the check report; the configured one is written.
  3. score = sum(weight * norm) over the signals that are present and have weight > 0, with the
     weights renormalised to sum to 1 (mapping.weights; untuned). A missing signal is noted in
     the evidence.
Evidence per row: raw / centred semantic and its percentile (global) or per-leaf norm, the prior in centred-IM units with the leaf's
top 2 rated occupations by match weight (title, SOC, contributing statements), and cooc.

Asserts before anything is written: exactly leaves x 35 rows; unique (task_id, skill); task_id a
3-character id of a current leaf; skill exactly in ONET_SKILLS; score numeric and finite.
"""
import argparse
from datetime import datetime, timezone

import duckdb
import numpy as np
import pandas as pd

from src.config import load_config
from src.db import connect, ensure_task_skill_map_table
from src.initiatives.common import ONET_SKILLS
from src.topics.common import ROOT
from src.topics.hierarchy import md_table

FIVE = ["050", "020", "042", "011", "069"]
SIGNALS = ["semantic", "prior", "cooc"]
NORMALIZE = ("global", "per_leaf")
SIGNAL_COL = {"semantic": "semantic_c", "prior": "prior", "cooc": "cooc"}
OUT_COLS = ["task_id", "skill", "score", "evidence"]


def current_hierarchy(con):
    rows = con.execute("SELECT DISTINCT hierarchy_id FROM topic_nodes WHERE level = 1").fetchall()
    if len(rows) != 1:
        raise SystemExit(f"expected exactly one hierarchy in topic_nodes, found {len(rows)}")
    hid = rows[0][0]
    leaves = con.execute("SELECT topic_id, name FROM topic_nodes WHERE level = 1 AND hierarchy_id = ?", [hid]).df()
    leaves["leaf"] = leaves.topic_id.str.rsplit(":", n=1).str[1]
    return hid, dict(zip(leaves.leaf, leaves.name))


def minmax(s):
    lo, hi = s.min(), s.max()
    if pd.isna(lo):
        return s
    return (s - lo) / (hi - lo) if hi > lo else s * 0 + 0.5


def centre_semantic(sig, center):
    """semantic minus that skill's mean over the leaves (per_skill), or raw semantic (none)."""
    return sig.semantic - (sig.groupby("element_id").semantic.transform("mean") if center == "per_skill" else 0.0)


def score_table(sig, weights, normalize, center):
    """task_id, skill, score (rounded to 4 decimals, as written to the CSV) for one setting; used by
    src.mapping.tune. sig = task_skill_signals rows."""
    s = sig.copy()
    s["semantic_c"] = centre_semantic(s, center)
    _, score = combine(s, weights, normalize)
    return pd.DataFrame({"task_id": s.leaf, "skill": s.skill, "score": score.round(4)})


def combine(sig, weights, normalize):
    """Normalised signals (columns semantic/prior/cooc) and the weighted score, renormalised over
    the signals present in each row."""
    norm = pd.DataFrame(index=sig.index)
    for k, col in SIGNAL_COL.items():
        norm[k] = (sig[col].rank(pct=True, method="average") if normalize == "global"
                   else sig.groupby("leaf")[col].transform(minmax))
    score = np.zeros(len(sig))
    wsum = np.zeros(len(sig))
    for k in SIGNALS:
        if weights[k] <= 0:
            continue
        v = norm[k].to_numpy(dtype=float)
        ok = ~np.isnan(v)
        score[ok] += weights[k] * v[ok]
        wsum[ok] += weights[k]
    return norm, pd.Series(np.where(wsum > 0, score / np.where(wsum > 0, wsum, 1), np.nan), index=sig.index)


def top_occupations(con, min_sim):
    """Per leaf: the top 2 rated occupations by match weight, as 'Title SOC (n stmts)'."""
    m = con.execute("""SELECT m.leaf, m.onet_soc_code, o.title, greatest(m.cosine - ?, 0) AS w
                       FROM statement_onet_match m JOIN onet_occupations o USING (onet_soc_code)
                       WHERE m.onet_soc_code IN (SELECT onet_soc_code FROM onet_skills WHERE scale_id = 'IM')""",
                    [min_sim]).df()
    m = m[m.w > 0]
    g = m.groupby(["leaf", "onet_soc_code", "title"]).agg(w=("w", "sum"), n=("w", "size")).reset_index()
    out = {}
    for leaf, d in g.sort_values(["leaf", "w"], ascending=[True, False]).groupby("leaf"):
        out[leaf] = ", ".join(f"{r.title} {r.onet_soc_code[:7]} ({r.n} stmts)" for r in d.head(2).itertuples())
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="score and write the check report; no CSV, no DB writes")
    args = ap.parse_args()
    cfg = load_config()
    mp = cfg["mapping"]
    weights = {k: float(mp["weights"].get(k, 0.0)) for k in SIGNALS}
    center = mp.get("semantic_center", "per_skill")
    if center not in ("per_skill", "none"):
        raise SystemExit("mapping.semantic_center must be per_skill or none")
    normalize = mp.get("normalize", "global")
    if normalize not in NORMALIZE:
        raise SystemExit("mapping.normalize must be global or per_leaf")
    version = (f"{mp.get('weights_label', 'unlabelled')}|"
               + ",".join(f"{k}={weights[k]:g}" for k in SIGNALS) + f"|center={center}|normalize={normalize}")

    con = duckdb.connect(cfg["db_path"], read_only=True) if args.dry_run else connect(cfg)
    hid, names = current_hierarchy(con)
    sig = con.execute("SELECT * FROM task_skill_signals").df()
    if set(sig.hierarchy_id) != {hid}:
        raise SystemExit(f"task_skill_signals is for {set(sig.hierarchy_id)}, not {hid}; rerun src.mapping.signals")
    evid_occ = top_occupations(con, float(mp["min_sim"]))

    # ---- centre, normalise, combine
    sig["semantic_c"] = centre_semantic(sig, center)
    for nm in NORMALIZE:                 # both for the report; the configured one is written
        norm, sig[f"score_{nm}"] = combine(sig, weights, nm)
        if nm == normalize:
            for k in SIGNALS:
                sig[f"{k}_norm"] = norm[k]
    sig["score"] = sig[f"score_{normalize}"]
    nlab = "pct" if normalize == "global" else "norm"

    def evidence(r):
        parts = [f"semantic {r.semantic:.2f} (centred {r.semantic_c:+.2f}, {nlab} {r.semantic_norm:.2f})"]
        if pd.isna(r.prior):
            parts.append(f"prior n/a ({r.prior_evidence.removeprefix('prior NULL: ').split(' (top')[0]})")
        else:
            parts.append(f"prior {r.prior:+.2f} IM via {evid_occ.get(r.leaf, 'n/a')} ({nlab} {r.prior_norm:.2f})")
        parts.append("cooc n/a" if pd.isna(r.cooc) else f"cooc {r.cooc:.2f} ({nlab} {r.cooc_norm:.2f})")
        missing = [k for k in SIGNALS if weights[k] > 0 and pd.isna(getattr(r, f"{k}_norm"))]
        if missing:
            avail = [k for k in SIGNALS if weights[k] > 0 and k not in missing]
            tot = sum(weights[k] for k in avail)
            parts.append("weights renormalised: " + ", ".join(f"{k} {weights[k] / tot:.2f}" for k in avail))
        return "; ".join(parts)
    sig["evidence"] = [evidence(r) for r in sig.itertuples()]
    out = pd.DataFrame({"task_id": sig.leaf, "skill": sig.skill, "score": sig.score.round(4), "evidence": sig.evidence})

    # ---- asserts (fail loudly before writing anything)
    leaf_ids, skills = set(names), set(ONET_SKILLS.values())
    checks = [
        (f"exactly {len(leaf_ids)} x {len(skills)} rows", len(out) == len(leaf_ids) * len(skills), f"{len(out):,} rows"),
        ("unique (task_id, skill)", not out.duplicated(["task_id", "skill"]).any(), ""),
        ("task_id: 3 characters, a current leaf id",
         bool(out.task_id.map(lambda t: isinstance(t, str) and len(t) == 3 and t in leaf_ids).all()),
         f"{out.task_id.nunique()} distinct"),
        ("skill exactly in ONET_SKILLS", bool(out.skill.isin(skills).all()) and set(out.skill) == skills,
         f"{out.skill.nunique()} distinct"),
        ("score numeric and finite", pd.api.types.is_numeric_dtype(out.score) and bool(np.isfinite(out.score).all()),
         f"range {out.score.min():.4f} to {out.score.max():.4f}"),
    ]
    failed = [c for c in checks if not c[1]]

    # ---- report: global vs per_leaf side by side
    def top(lf, col, k=5):
        d = sig[sig.leaf == lf]
        if d[col].isna().all():
            return "NULL"
        d = d.sort_values(col, ascending=False).head(k)
        return ", ".join(f"{r.skill} ({getattr(r, col):.3f})" for r in d.itertuples())
    six = FIVE + ["000"]
    sc = {nm: f"score_{nm}" for nm in NORMALIZE}
    six_scores = pd.DataFrame([{"task_id": lf, "name": names[lf],
                                **{f"score ({nm})": top(lf, sc[nm]) for nm in NORMALIZE}} for lf in six])
    six_signals = pd.DataFrame([{"task_id": lf, "raw semantic": top(lf, "semantic"),
                                 "centred semantic": top(lf, "semantic_c"), "prior": top(lf, "prior")} for lf in six])
    rank = lambda col: sig.groupby("leaf")[col].rank(ascending=False, method="first")
    in_top = lambda col: sig[rank(col) <= 5].skill.value_counts()
    hub = pd.DataFrame({"raw semantic": in_top("semantic"), "centred semantic": in_top("semantic_c"),
                        **{f"score ({nm})": in_top(sc[nm]) for nm in NORMALIZE}}).reindex(
        list(ONET_SKILLS.values())).fillna(0).astype(int)
    hub["global - per_leaf"] = hub["score (global)"] - hub["score (per_leaf)"]
    hub = hub.reset_index(names="skill").sort_values(["score (global)", "raw semantic"], ascending=False)
    leafmax = pd.DataFrame({nm: sig.groupby("leaf")[sc[nm]].max() for nm in NORMALIZE})
    best000 = lambda nm: sig.loc[sig[sig.leaf == "000"][sc[nm]].idxmax(), "skill"]
    dist = pd.DataFrame([{"normalize": nm, "min": f"{leafmax[nm].min():.3f} ({leafmax[nm].idxmin()})",
                          "median": f"{leafmax[nm].median():.3f}",
                          "max": f"{leafmax[nm].max():.3f} ({leafmax[nm].idxmax()})",
                          "leaf 000 max": f"{leafmax.loc['000', nm]:.3f} ({best000(nm)})"}
                         for nm in NORMALIZE])
    low = leafmax.sort_values("global").head(8).reset_index(names="task_id")
    low.insert(1, "name", low.task_id.map(names))
    low = low.round(3)
    prog = []
    for lf in ["020", "042"]:
        sel = (sig.leaf == lf) & (sig.skill == "Programming")
        for nm in NORMALIZE:
            r = int(rank(sc[nm])[sel].iloc[0])
            prog.append({"task_id": lf, "normalize": nm, "Programming rank": r,
                         "score": round(float(sig.loc[sel, sc[nm]].iloc[0]), 3), "in top 5": "yes" if r <= 5 else "no"})
    prog = pd.DataFrame(prog)
    every = pd.DataFrame([{"task_id": lf, "name": names[lf],
                           **{f"top 5 ({nm})": top(lf, sc[nm]) for nm in NORMALIZE}} for lf in sorted(names)])
    renorm = sorted(sig[sig.evidence.str.contains("renormalised")].leaf.unique())

    md = ["# Sprint 5: task-skill affinity (check)", "",
          f"- Hierarchy `{hid}`. `weights_version`: `{version}` (**untuned, provisional**).",
          f"- Semantic is {'centred per skill (minus its mean over the leaves)' if center == 'per_skill' else 'raw'} "
          "before normalising.",
          "- `global`: each signal is percentile-ranked across all its non-NULL rows (all leaves x 35 skills, "
          "ties averaged). `per_leaf`: min-max within each leaf across its 35 skills. Weights, renormalisation "
          "and evidence are otherwise the same.",
          f"- **Written (CSV + DB): `normalize: {normalize}`.** The other column is the ablation, computed in the same run.",
          f"- Leaves scored without a signal (weights renormalised): {', '.join(renorm) or 'none'}. cooc is NULL "
          "everywhere with weight 0, so it never triggers renormalisation.", "",
          f"## Asserts (`normalize: {normalize}`)", "",
          md_table(pd.DataFrame(checks, columns=["assert", "pass", "detail"])), "",
          "## Leaves 050, 020, 042, 011, 069, 000: top 5 by score", "", md_table(six_scores), "",
          "Signals for the same leaves (the normalisation only rescales them):", "",
          md_table(six_signals), "",
          "## Each leaf's max score", "",
          f"Distribution over the {len(names)} leaves (leaf in parentheses).", "", md_table(dist), "",
          "Lowest 8 leaves by max score under `global`:", "", md_table(low), "",
          "## Programming in 020 and 042", "", md_table(prog), "",
          "## Hub skills: leaves with the skill in their top 5", "",
          f"Across {len(names)} leaves (each leaf contributes 5). Sorted by `score (global)`.", "", md_table(hub), "",
          "## Every leaf: top 5 skills by score", "", md_table(every), ""]
    rep = ROOT / mp["affinity"]["check_report"]
    rep.write_text("\n".join(md), encoding="utf-8")

    for name, ok, detail in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}  {detail}")
    print(f"weights_version: {version}; renormalised leaves: {', '.join(renorm) or 'none'}")
    print(dist.to_string(index=False))
    print(prog.to_string(index=False))
    print(f"check report -> {mp['affinity']['check_report']}")
    if failed:
        raise SystemExit("asserts failed; nothing written: " + "; ".join(c[0] for c in failed))
    if args.dry_run:
        print("--dry-run: no CSV, no DB writes")
        return

    # ---- write: DB table, then the hand-off CSV, then read the CSV back as the consumers do
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    db = out.assign(hierarchy_id=hid, weights_version=version, created_at=now)
    cols = OUT_COLS + ["hierarchy_id", "weights_version", "created_at"]
    con.execute("BEGIN")
    ensure_task_skill_map_table(con)
    con.execute("DELETE FROM task_skill_map")
    con.register("_m", db)
    con.execute(f"INSERT INTO task_skill_map ({', '.join(cols)}) SELECT {', '.join(cols)} FROM _m")
    con.unregister("_m")
    con.execute("COMMIT")
    path = ROOT / mp["affinity"]["map_csv"]
    path.parent.mkdir(parents=True, exist_ok=True)
    out.sort_values(["task_id", "score"], ascending=[True, False]).to_csv(path, index=False, encoding="utf-8")
    back = pd.read_csv(path, dtype={"task_id": str})
    ok = (len(back) == len(out) and list(back.columns) == OUT_COLS and set(back.task_id) == leaf_ids
          and pd.api.types.is_numeric_dtype(back.score) and back.groupby("skill").score.sum().notna().all())
    if not ok:
        raise SystemExit(f"{path} did not read back cleanly")
    print(f"wrote task_skill_map ({len(db):,} rows) and {mp['affinity']['map_csv']}; CSV read-back OK")


if __name__ == "__main__":
    main()
