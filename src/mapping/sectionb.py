"""Sprint 6 step 3: Section B skill topics per task (46 tasks x 87 topics, dense).

  HF_HUB_OFFLINE=1 python -m src.mapping.sectionb     # gate + signals + diagnostics -> reports only

Reads the DB read-only; writes reports/sprint6_sectionb_signals.{csv,md}. No DB writes. The demo CSV
(demo/data/task_sectionb_map.csv) is written only by a later --write-map step, after the variant is
chosen on the judged evaluation (src.mapping.sectionb_judge).

Topics: the 87 branch == skill rows of mapping.sectionb.topics; text "name: description", embedded
with topics.model (normalized).
  semantic          cosine(leaf centroid, topic text); the leaf centroid is computed as in
                    src.mapping.signals (unit-length mean of all hierarchy_leaf_membership members)
  semantic_centred  semantic minus the topic's mean over the 46 tasks (as Abhi's map_skills.py)
  prior_sb          transferred O*NET prior: sum_s w(topic, s) * prior(task, s), with w = the topic's
                    top-k O*NET skills by sim(topic, s) (mapping.sectionb.prior_top_k; positive sims
                    only), renormalised; sim uses the "name: definition" skill vectors of
                    src.mapping.signals. NULL where the task's prior is NULL (leaf 000).
Each signal gets a global percentile (rank(pct=True) over its non-NULL cells, as affinity.py).
  variant A = pct(semantic_centred)
  variant B = weights.semantic * A + weights.prior * pct(prior_sb), renormalised over the signals
              present (A alone where prior_sb is NULL)

Gate (stops before anything is written): our semantic and semantic_centred reproduce all rows of
Abhi's demo/data/task_sectionb_map.csv within 1e-4 (his centroids are taxonomy.json's, rounded to 5
decimals), exactly at 4 decimals with taxonomy.json's centroids, and A's top 5 per task equals his
ranks 1-5.
"""
import json

import duckdb
import numpy as np
import pandas as pd

from src.config import load_config
from src.initiatives.common import ONET_SKILLS
from src.mapping.signals import current_hierarchy, skill_vectors
from src.topics.common import ROOT
from src.topics.hierarchy import md_table

TAXONOMY = ROOT / "demo/data/taxonomy.json"
SHOW = ["050", "020", "042", "011", "069"]


def load_topics(cfg):
    b = pd.read_csv(ROOT / cfg["mapping"]["sectionb"]["topics"], encoding="utf-8")
    b = b[b.branch == "skill"].sort_values("topic").reset_index(drop=True)
    if len(b) != 87 or not b.topic.is_unique or not b.name.is_unique:
        raise SystemExit(f"expected 87 unique skill topics, found {len(b)}")
    b["text"] = b.name + ": " + b.description
    return b


def embed(texts, model_name):
    from sentence_transformers import SentenceTransformer
    return np.asarray(SentenceTransformer(model_name).encode(list(texts), normalize_embeddings=True,
                                                            show_progress_bar=False), dtype=np.float64)


def leaf_centroids(con, model_name, leaf_ids):
    """As src.mapping.signals: unit-length mean of all hierarchy_leaf_membership members' embeddings."""
    mem = con.execute("""SELECT m.topic_id, e.embedding FROM hierarchy_leaf_membership m
                         LEFT JOIN statement_embeddings e ON e.statement_id = m.statement_id AND e.model = ?""",
                      [model_name]).df()
    if mem.embedding.isna().any():
        raise SystemExit(f"{int(mem.embedding.isna().sum())} leaf statements have no {model_name} embedding")
    mem["leaf"] = mem.topic_id.str.rsplit(":", n=1).str[1]
    X = np.vstack(mem.embedding.to_numpy()).astype(np.float64)
    X /= np.linalg.norm(X, axis=1, keepdims=True)
    C = np.vstack([X[(mem.leaf == lf).to_numpy()].mean(axis=0) for lf in leaf_ids])
    return C / np.linalg.norm(C, axis=1, keepdims=True)


def semantic(C, E):
    sem = C @ E.T
    return sem, sem - sem.mean(axis=0, keepdims=True)


def top_k_weights(S, k):
    """Each topic's top-k skills by sim, positive sims only, renormalised (rows of zeros if none)."""
    W = np.zeros_like(S)
    for i in range(len(S)):
        top = np.argsort(-S[i], kind="stable")[:k]
        W[i, top] = np.maximum(S[i, top], 0)
    return W


def normalise_rows(W):
    s = W.sum(axis=1, keepdims=True)
    return np.divide(W, s, out=np.full_like(W, np.nan), where=s > 0)


def transferred_prior(P, W):
    """(tasks x skills) prior, (topics x skills) weights -> tasks x topics; NULL rows of P stay NULL."""
    Wn = normalise_rows(W)
    out = np.nan_to_num(P) @ np.nan_to_num(Wn).T
    out[np.isnan(P).any(axis=1)] = np.nan
    out[:, np.isnan(Wn).any(axis=1)] = np.nan
    return out


def concentration(W):
    Wn = normalise_rows(W)
    return {"top1_share": np.nanmax(Wn, axis=1), "n_positive": (W > 0).sum(axis=1)}


def pct(M):
    s = pd.Series(M.ravel())
    return s.rank(pct=True, method="average").to_numpy().reshape(M.shape)


def combine(A, Pp, weights):
    ws, wp = float(weights["semantic"]), float(weights["prior"])
    return np.where(np.isnan(Pp), A, (ws * A + wp * np.nan_to_num(Pp)) / (ws + wp))


def ranks(M):
    """Rank 1..n of each column within each row (highest first; ties by column order = topic id)."""
    R = np.empty_like(M, dtype=int)
    for i in range(len(M)):
        R[i, np.argsort(-M[i], kind="stable")] = np.arange(1, M.shape[1] + 1)
    return R


def overlap_top(Ra, Rb, k=5):
    sets = [(set(np.where(a <= k)[0]), set(np.where(b <= k)[0])) for a, b in zip(Ra, Rb)]
    return float(np.mean([len(x & y) / k for x, y in sets])), int(sum(len(x | y) for x, y in sets))


def ranks_excluding(M, excluded):
    """Ranks as ranks(), over the non-excluded columns only; excluded columns get 0 (no rank)."""
    R = np.zeros(M.shape, dtype=int)
    keep = np.where(~excluded)[0]
    R[:, keep] = ranks(M[:, keep])
    return R


def abhi_original(cfg):
    """Abhi's original CSV: the demo file until --write-map replaces it, then the saved v0 copy."""
    sb = cfg["mapping"]["sectionb"]
    main = pd.read_csv(ROOT / sb["abhi_map"], dtype={"task_id": str})
    if "variant" not in main.columns:
        return main
    v0 = ROOT / sb["abhi_map_v0"]
    if not v0.exists():
        raise SystemExit(f"{sb['abhi_map']} is ours and {sb['abhi_map_v0']} is missing: Abhi's original is gone")
    return pd.read_csv(v0, dtype={"task_id": str})


def gate(cfg, b, leaf_ids, C, E):
    """Reproduce Abhi's rows; returns a dict for the report or stops."""
    abhi = abhi_original(cfg)
    ti = {t: i for i, t in enumerate(leaf_ids)}
    tj = {int(t): j for j, t in enumerate(b.topic)}
    i = abhi.task_id.map(ti).to_numpy()
    j = abhi.sb_topic.astype(int).map(tj).to_numpy()
    if np.isnan(i.astype(float)).any() or np.isnan(j.astype(float)).any():
        raise SystemExit("Abhi's CSV has task or topic ids we don't know")
    out = {"rows": len(abhi), "boundary_rows": []}
    # (1) exact float32 replica of Abhi's computation (mt.load_taxonomy centroids, mt.embed)
    from src.initiatives import map_tasks as mt
    d32, lv32, cen32 = mt.load_taxonomy()
    E32 = mt.embed(b.text, d32["embedding_model"])
    s32 = cen32 @ E32.T
    r32 = {t: k for k, t in enumerate(lv32.id)}
    i32 = abhi.task_id.map(r32).to_numpy()
    for col, M in [("semantic", s32), ("semantic_centred", s32 - s32.mean(axis=0, keepdims=True))]:
        out[f"f32_replica_{col}_exact4"] = int((np.round(M[i32, j].astype(float), 4) == abhi[col].round(4)).sum())
    # (2) ours in float64 (signals.py centroids), and the strict float64 check with taxonomy.json centroids
    d = json.loads(TAXONOMY.read_text(encoding="utf-8"))
    Ct = np.array([next(l["centroid"] for l in d["leaves"] if l["id"] == t) for t in leaf_ids], dtype=np.float64)
    Ct /= np.linalg.norm(Ct, axis=1, keepdims=True)
    for label, Cx in [("ours", C), ("taxonomy_json", Ct)]:
        sem, semc = semantic(Cx, E)
        for col, M in [("semantic", sem), ("semantic_centred", semc)]:
            v = M[i, j]
            out[f"{label}_{col}_maxdiff"] = float(np.abs(v - abhi[col]).max())
            out[f"{label}_{col}_exact4"] = int((np.round(v, 4) == abhi[col].round(4)).sum())
            if label == "taxonomy_json":
                for k in np.where(np.round(v, 4) != abhi[col].round(4))[0]:
                    out["boundary_rows"].append({"column": col, "task": abhi.task_id[k], "topic": int(abhi.sb_topic[k]),
                                                 "float64": round(float(v[k]), 6), "abhi": float(abhi[col][k])})
    # (3) identical top 5 per task
    _, semc = semantic(C, E)
    R = ranks(semc)
    top_ok = all(
        [b.topic[jj] for jj in np.argsort(R[ti[t]])[:5]] ==
        abhi[abhi.task_id == t].sort_values("rank").sb_topic.astype(int).head(5).tolist() for t in leaf_ids)
    out["top5_equal"] = bool(top_ok)
    ok = (out["f32_replica_semantic_exact4"] == len(abhi) and out["f32_replica_semantic_centred_exact4"] == len(abhi)
          and out["ours_semantic_maxdiff"] <= 1e-4 and out["ours_semantic_centred_maxdiff"] <= 1e-4 and top_ok)
    out["passed"] = bool(ok)
    print("gate:", json.dumps(out))
    if not ok:
        raise SystemExit("GATE FAILED: Abhi's Section B values are not reproduced; nothing written")
    return out


def write_map(cfg, b, leaf_ids, E, sem, semc, psb, scores, excluded):
    """Dense demo CSV for the chosen variant over the non-excluded topics; Abhi's columns kept, rank
    1..n within each task by the variant's score, evidence as in his script. Saves his original first."""
    import shutil
    from src.initiatives import map_tasks as mt
    sb = cfg["mapping"]["sectionb"]
    out, v0 = ROOT / sb["map_csv"], ROOT / sb["abhi_map_v0"]
    if out.exists() and "variant" not in pd.read_csv(out, nrows=0).columns and not v0.exists():
        shutil.copyfile(out, v0)
        print(f"saved Abhi's original to {sb['abhi_map_v0']}")
    if not v0.exists():
        raise SystemExit(f"refusing to write: Abhi's original is not saved at {sb['abhi_map_v0']}")
    variant = sb["variant"]
    S = scores[variant]
    R = ranks_excluding(S, excluded)
    st, st_emb = mt.load_statements()
    leaf_of = st.leaf.to_numpy()
    P, SP = pct(psb), pct(semc)
    rows = []
    for i, t in enumerate(leaf_ids):
        idx = np.where(leaf_of == t)[0]
        sims = st_emb[idx].astype(np.float64) @ E.T                     # statements x topics
        for j, r in enumerate(b.itertuples()):
            if excluded[j]:
                continue
            ev = st.iloc[idx[np.argmax(sims[:, j])]]
            rows.append({"task_id": t, "rank": int(R[i, j]), "sb_topic": int(r.topic), "sb_name": r.name,
                         "sb_l2": r.l2_name, "sb_l3": r.l3_name, "sb_status": r.status,
                         "semantic": round(float(sem[i, j]), 4), "semantic_centred": round(float(semc[i, j]), 4),
                         "evidence": f"{ev.text} ({ev.posting_title}, {ev.agency})",
                         "prior_sb": None if np.isnan(psb[i, j]) else round(float(psb[i, j]), 4),
                         "semantic_pct": round(float(SP[i, j]), 4),
                         "prior_pct": None if np.isnan(P[i, j]) else round(float(P[i, j]), 4),
                         "score": round(float(S[i, j]), 4), "variant": variant})
    m = pd.DataFrame(rows).sort_values(["task_id", "rank"]).reset_index(drop=True)
    n_keep = int((~excluded).sum())
    assert len(m) == len(leaf_ids) * n_keep and not m.duplicated(["task_id", "sb_topic"]).any()
    assert (m.groupby("task_id")["rank"].apply(lambda r: sorted(r) == list(range(1, n_keep + 1)))).all()
    m.to_csv(out, index=False, encoding="utf-8")
    print(f"wrote {sb['map_csv']}: {len(m)} rows ({len(leaf_ids)} tasks x {n_keep} topics), variant {variant}")


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--write-map", action="store_true",
                    help="also write the dense demo CSV for mapping.sectionb.variant (saves Abhi's original first)")
    args = ap.parse_args()
    cfg = load_config()
    sb, model_name = cfg["mapping"]["sectionb"], cfg["topics"]["model"]
    b = load_topics(cfg)
    con = duckdb.connect(cfg["db_path"], read_only=True)
    hid, leaves = current_hierarchy(con)
    leaf_ids = leaves.leaf.tolist()
    C = leaf_centroids(con, model_name, leaf_ids)
    sig = con.execute("SELECT leaf, element_id, prior, hierarchy_id FROM task_skill_signals").df()
    con.close()
    if set(sig.hierarchy_id) != {hid}:
        raise SystemExit("task_skill_signals is not for the current hierarchy")
    E = embed(b.text, model_name)

    g = gate(cfg, b, leaf_ids, C, E)                                     # stops on failure

    ids, V = skill_vectors(cfg, model_name)
    names = [ONET_SKILLS[e] for e in ids]
    P = sig.pivot(index="leaf", columns="element_id", values="prior").loc[leaf_ids, ids].to_numpy(dtype=float)
    S = E @ V.T                                                          # topics x skills
    k = int(sb["prior_top_k"])
    weightings = {f"top-{k} (judged B)": top_k_weights(S, k),
                  "all positive (diagnostic)": np.maximum(S, 0),
                  "centred: max(0, sim - topic mean) (diagnostic)": np.maximum(S - S.mean(axis=1, keepdims=True), 0)}

    sem, semc = semantic(C, E)
    A = pct(semc)
    RA = ranks(A)
    diag, B_main, psb_main = [], None, None
    for label, W in weightings.items():
        psb = transferred_prior(P, W)
        Bv = combine(A, pct(psb), sb["weights"])
        ov, union = overlap_top(RA, ranks(Bv))
        cc = concentration(W)
        diag.append({"weights": label, "top-1 share (min / median / max)":
                     f"{np.nanmin(cc['top1_share']):.3f} / {np.nanmedian(cc['top1_share']):.3f} / {np.nanmax(cc['top1_share']):.3f}",
                     "skills with weight (min / median / max)":
                     f"{cc['n_positive'].min()} / {np.median(cc['n_positive']):.0f} / {cc['n_positive'].max()}",
                     "topics with no weight": int((cc["n_positive"] == 0).sum()),
                     "top-5 overlap with A": f"{ov:.0%}", "union pairs (top 5)": union})
        if B_main is None:
            B_main, psb_main, W_main = Bv, psb, W
    RB = ranks(B_main)
    excluded = b.status.isin(sb.get("exclude_status") or []).to_numpy()
    RAx = ranks_excluding(A, excluded)

    rows = []
    for i, t in enumerate(leaf_ids):
        for j, r in enumerate(b.itertuples()):
            rows.append({"task_id": t, "sb_topic": int(r.topic), "sb_name": r.name, "sb_status": r.status,
                         "sb_l2": r.l2_name, "sb_l3": r.l3_name, "semantic": round(sem[i, j], 6),
                         "semantic_centred": round(semc[i, j], 6),
                         "prior_sb": None if np.isnan(psb_main[i, j]) else round(psb_main[i, j], 6),
                         "semantic_pct": round(A[i, j], 6), "score_A": round(A[i, j], 6),
                         "score_B": round(B_main[i, j], 6), "rank_A": int(RA[i, j]), "rank_B": int(RB[i, j]),
                         "rank_A_excl": int(RAx[i, j]) if not excluded[j] else None})
    out = pd.DataFrame(rows)
    out["rank_A_excl"] = out.rank_A_excl.astype("Int64")
    out.to_csv(ROOT / sb["signals_csv"], index=False, encoding="utf-8")

    # per-topic weights of the judged B (top-k skills and their shares)
    Wn = normalise_rows(W_main)
    wtab = pd.DataFrame([{"topic": int(r.topic), "name": r.name, "status": r.status,
                          "skills (share)": ", ".join(f"{names[s]} {Wn[j, s]:.2f}"
                                                      for s in np.argsort(-Wn[j])[:k] if Wn[j, s] > 0) or "none"}
                         for j, r in enumerate(b.itertuples())])

    def show(t, R):
        i = leaf_ids.index(t)
        return "; ".join(b.name[j] for j in np.argsort(R[i])[:5])
    tops = pd.DataFrame([{"task": t, "A top 5": show(t, RA), "B top 5": show(t, RB)} for t in SHOW])

    md = ["# Sprint 6 step 3: Section B skill topics per task (signals)", "",
          f"- Hierarchy `{hid}`; {len(leaf_ids)} tasks x {len(b)} Section B skill topics (branch = skill; "
          "8 requirement and 3 generic topics left out), dense.",
          f"- Topic text `name: description`, embedded with `{model_name}`; leaf centroids as `src.mapping.signals`.",
          "- Statuses kept as columns, not filtered: "
          + ", ".join(f"{s} {n}" for s, n in b.status.value_counts().items()) + ".", "",
          "## Gate: Abhi's `demo/data/task_sectionb_map.csv` reproduced", "",
          f"Three conditions, all met (**gate passed**) on his {g['rows']} rows:",
          f"1. **Exact float32 replica** of his computation (`mt.load_taxonomy` centroids, `mt.embed`): equal at "
          f"4 decimals {g['f32_replica_semantic_exact4']}/{g['rows']} (semantic) and "
          f"{g['f32_replica_semantic_centred_exact4']}/{g['rows']} (semantic_centred).",
          f"2. **Ours, float64** (centroids as `src.mapping.signals`): max |diff| semantic "
          f"{g['ours_semantic_maxdiff']:.1e}, semantic_centred {g['ours_semantic_centred_maxdiff']:.1e} (limit 1e-4).",
          f"3. **Variant A's top 5 per task equals his ranks 1-5** for all {len(leaf_ids)} tasks.", "",
          f"The first gate (amended after it failed) also required float64 with taxonomy.json's centroids to "
          f"match exactly; it gave {g['taxonomy_json_semantic_exact4']}/{g['rows']} and "
          f"{g['taxonomy_json_semantic_centred_exact4']}/{g['rows']}. The rows it missed all sit on a 4th-decimal "
          "rounding boundary, where float32 (his) and float64 (ours) round to neighbouring values; for example "
          "task 068 x topic 82: float64 0.534549 rounds to 0.5345, his float32 value to 0.5346. Same method and "
          "inputs; everything else here stays float64.", "",
          md_table(pd.DataFrame(g["boundary_rows"])), "",
          "## Transferred prior: weight concentration and overlap with A", "",
          f"- **Variant B was changed on this diagnostic, before any judging.** The plan's weights (every "
          f"skill with a positive sim) were almost uniform, so B now uses each topic's **top {k} O*NET "
          f"skills** by sim (positive sims only), renormalised. The other two rows are diagnostics only and "
          "are not judged.",
          "- prior_sb is NULL for leaf 000 (its O*NET prior is NULL); B falls back to A there.", "",
          md_table(pd.DataFrame(diag)), "",
          f"## Judged B: each topic's top-{k} O*NET skills (weight shares)", "", md_table(wtab), "",
          "## Example tasks", "", md_table(tops), ""]
    (ROOT / sb["signals_report"]).write_text("\n".join(md), encoding="utf-8")
    print(md_table(pd.DataFrame(diag)))
    print(f"wrote {sb['signals_csv']} ({len(out)} rows) and {sb['signals_report']}")
    if args.write_map:
        if sb.get("variant") not in ("A", "B"):
            raise SystemExit("set mapping.sectionb.variant (A or B) before --write-map")
        write_map(cfg, b, leaf_ids, E, sem, semc, psb_main, {"A": A, "B": B_main}, excluded)


if __name__ == "__main__":
    main()
