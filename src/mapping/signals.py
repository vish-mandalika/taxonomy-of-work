"""Sprint 5 mapping, step 2: per (leaf, O*NET skill) signals for the task-skill affinity.

  python -m src.mapping.signals --dry-run   # compute + check report; DB opened read-only
  python -m src.mapping.signals             # also (re)write the task_skill_signals table

Skills: the 35 ONET_SKILLS (src.initiatives.common, read-only import).

semantic = cosine(leaf centroid, skill text). The skill text is "<name>: <definition>" from the
Content Model Reference file, embedded with topics.model (normalized). The leaf centroid is the
unit-length mean of the stored embeddings of all the leaf's statements in
hierarchy_leaf_membership (core, fallback and provisional members).

prior = O*NET importance of the skill in the occupations the leaf's statements match
(statement_onet_match, step 1):
  - IM ratings from onet_skills (scale_id = 'IM'), excluding recommend_suppress = 'Y' and
    not_relevant = 'Y'; each skill centred on its mean IM across all rated occupations;
  - each statement's match weighs w = max(0, cosine - mapping.min_sim); an occupation's weight
    W_o is the sum of w over the leaf's statements matched to it;
  - prior = sum(W_o * centred IM) / sum(W_o) over the occupations rated on the skill;
  - prior_weight_rated = that sum(W_o) (the gate); prior_weight_total = sum of w over all the
    leaf's statements (including occupations without ratings);
  - prior is NULL when prior_weight_rated < mapping.prior_min_weight (not enough O*NET evidence).
prior_evidence: the top 2 rated occupations by weight, with their share of the leaf's total weight.
cooc is NULL until the co-occurrence step.
"""
import argparse
from datetime import datetime, timezone

import duckdb
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from src.config import load_config
from src.db import connect, ensure_task_skill_signals_table
from src.initiatives.common import ONET_SKILLS
from src.reference import reference_file
from src.topics.common import ROOT
from src.topics.hierarchy import md_table

FIVE = ["050", "020", "042", "011", "069"]
COLS = ["leaf", "hierarchy_id", "skill", "element_id", "semantic", "prior", "prior_weight_rated",
        "prior_weight_total", "cooc", "prior_evidence", "created_at"]


def current_hierarchy(con):
    rows = con.execute("SELECT DISTINCT hierarchy_id FROM topic_nodes WHERE level = 1").fetchall()
    if len(rows) != 1:
        raise SystemExit(f"expected exactly one hierarchy in topic_nodes, found {len(rows)}")
    hid = rows[0][0]
    leaves = con.execute("""SELECT n.topic_id, n.name, t.centroid AS stored_centroid FROM topic_nodes n
                            LEFT JOIN topics t ON t.topic_id = n.topic_id
                            WHERE n.level = 1 AND n.hierarchy_id = ?""", [hid]).df()
    leaves["leaf"] = leaves.topic_id.str.rsplit(":", n=1).str[1]
    return hid, leaves.sort_values("leaf").reset_index(drop=True)


def skill_vectors(cfg, model_name):
    cm = pd.read_excel(reference_file(cfg, "onet", cfg["mapping"]["signals"]["content_model"]), dtype=str).set_index("Element ID")
    missing = [e for e in ONET_SKILLS if e not in cm.index]
    if missing:
        raise SystemExit(f"skills missing from the Content Model Reference: {missing}")
    bad = [e for e, n in ONET_SKILLS.items() if cm.loc[e, "Element Name"].strip() != n]
    if bad:
        raise SystemExit(f"skill names differ from the Content Model Reference: {bad}")
    ids = list(ONET_SKILLS)
    texts = [f"{ONET_SKILLS[e]}: {cm.loc[e, 'Description'].strip()}" for e in ids]
    from sentence_transformers import SentenceTransformer
    V = SentenceTransformer(model_name).encode(texts, normalize_embeddings=True, show_progress_bar=False)
    return ids, np.asarray(V, dtype=np.float64)


def centred_importance(con, ids):
    flags = con.execute("""SELECT count(*) FROM onet_skills WHERE scale_id = 'IM'
                           AND (recommend_suppress = 'Y' OR not_relevant = 'Y')""").fetchone()[0]
    im = con.execute("""SELECT onet_soc_code, element_id, data_value FROM onet_skills
                        WHERE scale_id = 'IM' AND coalesce(recommend_suppress, '') <> 'Y'
                          AND coalesce(not_relevant, '') <> 'Y'""").df()
    M = im.pivot(index="onet_soc_code", columns="element_id", values="data_value").reindex(columns=ids)
    return M - M.mean(axis=0), int(flags)      # NaN where an occupation has no usable rating


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="compute and write the check report; no DB writes")
    args = ap.parse_args()
    cfg = load_config()
    mp = cfg["mapping"]
    model_name, min_sim, gate = cfg["topics"]["model"], float(mp["min_sim"]), float(mp["prior_min_weight"])

    con = duckdb.connect(cfg["db_path"], read_only=True) if args.dry_run else connect(cfg)
    hid, leaves = current_hierarchy(con)
    match_hids = {r[0] for r in con.execute("SELECT DISTINCT hierarchy_id FROM statement_onet_match").fetchall()}
    if match_hids != {hid}:
        raise SystemExit(f"statement_onet_match is for {match_hids}, not {hid}; rerun src.mapping.onet_match")
    ids, V = skill_vectors(cfg, model_name)
    names = [ONET_SKILLS[e] for e in ids]

    # ---- semantic: leaf centroid (all view members) vs skill text
    mem = con.execute("""SELECT m.statement_id, m.topic_id, m.membership, e.embedding FROM hierarchy_leaf_membership m
                         LEFT JOIN statement_embeddings e ON e.statement_id = m.statement_id AND e.model = ?""",
                      [model_name]).df()
    if mem.embedding.isna().any():
        raise SystemExit(f"{int(mem.embedding.isna().sum())} leaf statements have no {model_name} embedding")
    mem["leaf"] = mem.topic_id.str.rsplit(":", n=1).str[1]
    X = np.vstack(mem.embedding.to_numpy()).astype(np.float64)
    X /= np.linalg.norm(X, axis=1, keepdims=True)
    L = leaves.leaf.tolist()
    C = np.vstack([X[(mem.leaf == lf).to_numpy()].mean(axis=0) for lf in L])
    C /= np.linalg.norm(C, axis=1, keepdims=True)
    SEM = C @ V.T                                                        # (46, 35)
    stored = np.vstack(leaves.stored_centroid.to_numpy()).astype(np.float64)
    stored /= np.linalg.norm(stored, axis=1, keepdims=True)
    cen_cos = (C * stored).sum(axis=1)

    # ---- prior: weighted mean centred IM over matched occupations
    CI, n_flagged = centred_importance(con, ids)
    sm = con.execute("SELECT statement_id, leaf, onet_soc_code, cosine FROM statement_onet_match").df()
    sm["w"] = np.maximum(sm.cosine - min_sim, 0.0)
    occ = dict(con.execute("SELECT onet_soc_code, title FROM onet_occupations").fetchall())
    PRIOR = np.full((len(L), len(ids)), np.nan)
    RATED = np.zeros((len(L), len(ids)))
    wrows, evidence = [], {}
    for i, lf in enumerate(L):
        g = sm[sm.leaf == lf]
        W = g.groupby("onet_soc_code").w.sum()
        W = W[W > 0]
        total = float(g.w.sum())
        R = CI.reindex(W.index)                                          # occupations x skills, NaN = unrated
        rated_w = (R.notna().to_numpy() * W.to_numpy()[:, None]).sum(axis=0)
        RATED[i] = rated_w
        num = (R.fillna(0).to_numpy() * W.to_numpy()[:, None]).sum(axis=0)
        ok = rated_w >= gate
        PRIOR[i, ok] = num[ok] / rated_w[ok]
        rated_occ = W[R.notna().any(axis=1)].sort_values(ascending=False)
        evidence[lf] = "; ".join(f"{occ.get(s, s)} {100 * v / total:.0f}%" for s, v in rated_occ.head(2).items())
        wrows.append({"leaf": lf, "name": leaves.name[i], "statements": len(g),
                      "matches_above_min_sim": int((g.cosine > min_sim).sum()),
                      "weight_total": round(total, 3), "weight_rated": round(float(rated_w.max()), 3),
                      "rated_share": round(float(rated_w.max()) / total, 3) if total else None,
                      "mean_w_per_statement": round(total / len(g), 4),
                      "gate_total": total >= gate, "gate_rated": bool(ok.all()),
                      "rated_differs_by_skill": bool(np.ptp(rated_w) > 1e-12)})
    wt = pd.DataFrame(wrows)
    crossed = wt[wt.gate_total != wt.gate_rated]
    null_leaves = wt[~wt.gate_rated]

    # ---- table rows
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    rows = []
    for i, lf in enumerate(L):
        tot = float(wt.weight_total[i])
        ev = (evidence[lf] if not np.isnan(PRIOR[i]).all() else
              f"prior NULL: rated O*NET match weight {RATED[i].max():.3f} < {gate:g}"
              + (f" (top: {evidence[lf]})" if evidence[lf] else ""))
        for k, e in enumerate(ids):
            rows.append({"leaf": lf, "hierarchy_id": hid, "skill": names[k], "element_id": e,
                         "semantic": float(SEM[i, k]), "prior": None if np.isnan(PRIOR[i, k]) else float(PRIOR[i, k]),
                         "prior_weight_rated": float(RATED[i, k]), "prior_weight_total": tot, "cooc": None,
                         "prior_evidence": ev, "created_at": now})
    sig = pd.DataFrame(rows, columns=COLS)

    # ---- report
    def stats(v):
        v = v[~np.isnan(v)]
        return {"min": round(float(v.min()), 4), "median": round(float(np.median(v)), 4), "max": round(float(v.max()), 4)}
    has_prior = ~np.isnan(PRIOR).all(axis=1)
    sem_sd = SEM.std(axis=1)
    pri_sd = np.full(len(L), np.nan)
    pri_sd[has_prior] = PRIOR[has_prior].std(axis=1)
    sem_cut = 0.5 * float(np.median(sem_sd))
    summ = pd.DataFrame([
        {"signal": "semantic", **stats(SEM.ravel()), "leaf_std_min": round(float(sem_sd.min()), 4),
         "leaf_std_median": round(float(np.median(sem_sd)), 4), "leaf_std_max": round(float(sem_sd.max()), 4),
         "non_null_rows": int(SEM.size)},
        {"signal": "prior", **stats(PRIOR.ravel()), "leaf_std_min": round(float(np.nanmin(pri_sd)), 4),
         "leaf_std_median": round(float(np.nanmedian(pri_sd)), 4), "leaf_std_max": round(float(np.nanmax(pri_sd)), 4),
         "non_null_rows": int((~np.isnan(PRIOR)).sum())},
        {"signal": "cooc", "min": None, "median": None, "max": None, "leaf_std_min": None, "leaf_std_median": None,
         "leaf_std_max": None, "non_null_rows": 0}])
    small = pd.DataFrame({"leaf": L, "name": leaves.name, "semantic_std": sem_sd.round(4)})[sem_sd < sem_cut]

    ok = ~np.isnan(PRIOR)
    rho_all = spearmanr(SEM[ok], PRIOR[ok]).statistic
    rho_leaf = pd.DataFrame([{"leaf": lf, "name": leaves.name[i],
                              "spearman": round(float(spearmanr(SEM[i], PRIOR[i]).statistic), 3)}
                             for i, lf in enumerate(L) if ok[i].all()])
    leaf_centred = SEM - SEM.mean(axis=1, keepdims=True)
    rho_within = spearmanr(leaf_centred[ok], PRIOR[ok]).statistic

    def top5(i, M):
        o = np.argsort(-M[i])[:5]
        return ", ".join(f"{names[k]} ({M[i, k]:.3f})" for k in o) if not np.isnan(M[i]).all() else "NULL prior"
    tops = pd.DataFrame([{"leaf": lf, "name": leaves.name[L.index(lf)], "top 5 by semantic": top5(L.index(lf), SEM),
                          "top 5 by prior": top5(L.index(lf), PRIOR)} for lf in FIVE])
    cen = pd.DataFrame({"leaf": L, "cosine_with_stored_centroid": cen_cos.round(4)})

    md = ["# Sprint 5: task-skill signals (check)", "",
          f"- Hierarchy `{hid}`: {len(L)} leaves x {len(ids)} O*NET skills = {len(sig):,} rows. "
          f"Model `{model_name}`.",
          f"- Skill texts: `<name>: <definition>` from `{mp['signals']['content_model']}` (all 35 found, names match).",
          f"- IM exclusion filter (recommend_suppress = 'Y' or not_relevant = 'Y') removed {n_flagged} rows; "
          f"{CI.shape[0]} occupations rated. Each skill is centred on its mean IM across them.",
          f"- Prior weight per statement w = max(0, cosine - {min_sim:g}). The gate uses the **rated** weight "
          f"(occupations with IM ratings): prior is NULL below `prior_min_weight` = {gate:g}.",
          "- `prior_min_weight` = 0.5 sits in the gap between leaf 000 (0.29) and leaf 015 (0.74), the two lowest "
          "total weights. The gate measures the **amount** of O*NET evidence (a sum, so it grows with leaf size); "
          "`mean_w_per_statement` is shown alongside as a measure of match **quality**.",
          f"- Leaf centroid: unit-length mean of all `hierarchy_leaf_membership` members (core, fallback, provisional). "
          f"Cosine with the stored core-only `topics.centroid`: min {cen_cos.min():.4f}, median {np.median(cen_cos):.4f}.",
          "", "## Signals", "", md_table(summ), "",
          f"Small semantic spread (leaf std across the 35 skills < half the median leaf std, {sem_cut:.4f}): "
          + (", ".join(f"{r.leaf} ({r.semantic_std})" for r in small.itertuples()) or "none") + ".", "",
          "## Prior evidence weight per leaf", "",
          f"Leaves with NULL prior: " + (", ".join(f"{r.leaf} (rated {r.weight_rated})" for r in null_leaves.itertuples())
                                       or "none") + ". "
          + ("Leaves moved across the cut-off by gating on rated instead of total weight: "
             + ", ".join(crossed.leaf) if len(crossed) else "Gating on rated weight moved no leaf across the cut-off")
          + ". " + ("Rated weight differs between skills for some leaves." if wt.rated_differs_by_skill.any()
                    else "Rated weight is the same for all 35 skills in every leaf (every rated occupation has all 35 IM ratings)."),
          "", md_table(wt.sort_values("weight_total").drop(columns=["rated_differs_by_skill"])), "",
          "## Spearman: semantic vs prior", "",
          f"- Overall (pooled over {int(ok.sum())} non-NULL rows): {rho_all:.3f}. With semantic centred per leaf "
          f"(removes between-leaf level differences): {rho_within:.3f}.",
          f"- Per leaf (35 skills each, {len(rho_leaf)} leaves): median {rho_leaf.spearman.median():.3f}, "
          f"min {rho_leaf.spearman.min():.3f}, max {rho_leaf.spearman.max():.3f}, "
          f"negative in {int((rho_leaf.spearman < 0).sum())}.", "",
          md_table(rho_leaf.sort_values("spearman")), "",
          "## Top 5 skills by each signal", "", md_table(tops), "",
          "## Leaf centroid vs stored topics.centroid", "", md_table(cen.sort_values("cosine_with_stored_centroid")), ""]
    out = ROOT / mp["signals"]["check_report"]
    out.write_text("\n".join(md), encoding="utf-8")

    print(summ.to_string(index=False))
    print(f"NULL prior: {', '.join(null_leaves.leaf) or 'none'}; crossed by rated gate: {', '.join(crossed.leaf) or 'none'}")
    print(f"small semantic spread: {', '.join(small.leaf) or 'none'}")
    print(f"spearman overall {rho_all:.3f} (within-leaf {rho_within:.3f}); per-leaf median {rho_leaf.spearman.median():.3f}")
    print(f"centroid vs stored: min {cen_cos.min():.4f}, median {np.median(cen_cos):.4f}")
    print(f"check report -> {mp['signals']['check_report']}")
    if len(sig) != len(L) * len(ids):
        raise SystemExit("row count is not leaves x skills; nothing written")
    if args.dry_run:
        print("--dry-run: no DB writes")
        return

    con.execute("BEGIN")
    ensure_task_skill_signals_table(con)
    con.execute("DELETE FROM task_skill_signals")
    con.register("_s", sig)
    con.execute(f"INSERT INTO task_skill_signals ({', '.join(COLS)}) SELECT {', '.join(COLS)} FROM _s")
    con.unregister("_s")
    con.execute("COMMIT")
    print(f"wrote task_skill_signals: {len(sig):,} rows ({hid})")


if __name__ == "__main__":
    main()
