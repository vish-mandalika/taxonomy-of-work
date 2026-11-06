"""Sprint 4: seed-stability refit of the chosen HDBSCAN run.

  python -m src.topics.seed_stability --dry-run          # fit + reports, no DB writes (DB opened read-only)
  python -m src.topics.seed_stability                    # also write topics / topic_membership / topic_persistence
  python -m src.topics.seed_stability --agency-stoplist  # topic names without stoplist terms (run_id ..._stop)
  ... --n-seeds N                                        # override topics.stability.n_seeds

The chosen Sprint 3 HDBSCAN run (topics.chosen.hdbscan) is refit with its UMAP + HDBSCAN
parameters unchanged; only the UMAP random_state varies: [topics.random_state] + 0..N-2, so
the Sprint 3 fit (seed 42) is one of the N and must reproduce the stored labels exactly.

Topics are matched across seeds by Jaccard overlap of statement IDs (HDBSCAN noise is in no
topic). The reference run is the seed whose topics best match the other seeds (mean over its
topics of the best-match Jaccard, averaged over the other seeds). A reference topic's
persistence is the share of the other N-1 seeds where its best match has Jaccard >=
topics.stability.min_jaccard; it is persistent when that share >= topics.stability.min_frac.
The reference seed maximizes the mean best-match Jaccard of its topics against the other seeds,
averaged per topic either unweighted or weighted by topic size (topics.stability.reference_rule,
default size_weighted; the unweighted rule favors the coarsest run). Both scores are reported.

Writes a NEW run_id ({base}_seeds{N}[_stop]); the Sprint 3 rows are never touched. Seed labels
and the reference seed's soft-membership matrix are cached in data/cache/topics/seed_stability/
for the noise-fallback step.
"""
import argparse
import hashlib
import json
from datetime import datetime, timezone

import duckdb
import numpy as np
import pandas as pd

from src.config import load_config
from src.db import connect, ensure_topic_persistence_table, ensure_topic_tables
from src.topics.common import ROOT, centroids, ctfidf_keywords, load_units, main_labels, spec_params
from src.topics.finalize import chosen_runs

SENS_JACCARD = [0.3, 0.5, 0.7]
SENS_FRAC = [0.5, 0.7, 0.9]
EPS = 1e-9


def seed_list(random_state, n):
    return [random_state] + [s for s in range(n + 1) if s != random_state][:n - 1]


# ---------- fitting + cache ----------

def cache_key(units, cfg, spec):
    blob = units.X.tobytes() + json.dumps(spec_params(cfg, spec), sort_keys=True, default=str).encode()
    return hashlib.sha256(blob).hexdigest()[:16]


def fit_seeds(spec, units, cfg, seeds, cache):
    """Unit-level labels per seed, from the cache when present. Fitted models are kept for
    seeds fit in this call (needed for the reference seed's soft membership)."""
    labels, models = {}, {}
    for s in seeds:
        path = cache / f"seed{s}_labels.npy"
        if path.exists():
            labels[s] = np.load(path)
            src = "cache"
        else:
            lab, model, _ = main_labels(spec, units.X, cfg, umap_seed=s)
            labels[s], models[s] = np.asarray(lab), model
            np.save(path, labels[s])
            src = "fit"
        print(f"  seed {s:>3}: {labels[s].max() + 1:>3} topics  ({src})")
    return labels, models


def soft_membership(spec, units, cfg, seed, models, cache):
    path = cache / f"seed{seed}_membership.npy"
    if path.exists():
        return np.load(path)
    import hdbscan
    model = models[seed] if seed in models else main_labels(spec, units.X, cfg, umap_seed=seed)[1]
    M = np.asarray(hdbscan.all_points_membership_vectors(model), dtype=np.float32)
    if M.ndim == 1:
        M = M[:, None]
    np.save(path, M)
    return M


# ---------- matching ----------

def topic_sizes(lab, w):
    return np.bincount(lab[lab >= 0], weights=w[lab >= 0], minlength=lab.max() + 1)


def jaccard(la, lb, w):
    """Topic x topic Jaccard of statement-ID sets (unit labels weighted by copies)."""
    Ka, Kb = la.max() + 1, lb.max() + 1
    both = (la >= 0) & (lb >= 0)
    inter = np.zeros((Ka, Kb))
    np.add.at(inter, (la[both], lb[both]), w[both])
    union = topic_sizes(la, w)[:, None] + topic_sizes(lb, w)[None, :] - inter
    return inter / np.where(union > 0, union, 1)


def check_sprint3(con, units, base_run, lab42):
    """Seed random_state must reproduce the stored Sprint 3 primary labels exactly."""
    from sklearn.metrics import adjusted_rand_score
    rows = con.execute("SELECT statement_id, topic_id FROM topic_membership WHERE run_id = ? AND is_primary",
                       [base_run]).fetchall()
    if not rows:
        raise SystemExit(f"no stored topic_membership rows for {base_run}; run python -m src.topics.finalize first")
    sid2u = {s: i for i, cs in enumerate(units.copies) for s in cs}
    stored = np.full(len(units.copies), -1)
    for sid, tid in rows:
        stored[sid2u[sid]] = int(tid.rsplit(":", 1)[1])
    ari = adjusted_rand_score(stored, lab42)
    same_noise = bool(((stored < 0) == (lab42 < 0)).all())
    print(f"  check vs stored {base_run}: ARI = {ari:.6f}, same noise set = {same_noise}")
    if ari < 1 - EPS or not same_noise:
        raise SystemExit("seed refit does not reproduce the Sprint 3 labels; parameters or inputs changed")


# ---------- reports ----------

def sensitivity(B, sizes, w_all, w_assigned, min_j, min_f):
    rows = []
    for mj in SENS_JACCARD:
        for mf in SENS_FRAC:
            pers = (B >= mj).mean(axis=1) + EPS >= mf
            stm = int(sizes[pers].sum())
            rows.append({"min_jaccard": mj, "min_frac": mf, "persistent_topics": int(pers.sum()),
                         "topics": len(sizes), "statements": stm,
                         "pct_all_statements": round(100 * stm / w_all, 1),
                         "pct_assigned_statements": round(100 * stm / w_assigned, 1),
                         "configured": abs(mj - min_j) < EPS and abs(mf - min_f) < EPS})
    return pd.DataFrame(rows)


def plot_persistence(per_topic, n_other, min_j, min_f, run_id, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    blue, gray, ink, ink2, grid = "#2a78d6", "#b9b8b2", "#0b0b0b", "#52514e", "#e6e5e1"
    k = np.rint(per_topic["persistence"].to_numpy() * n_other).astype(int)
    counts = np.bincount(k, minlength=n_other + 1)
    need = int(np.ceil(min_f * n_other - EPS))
    x = np.arange(n_other + 1)
    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    fig.patch.set_facecolor("#fcfcfb"); ax.set_facecolor("#fcfcfb")
    colors = [blue if xi >= need else gray for xi in x]
    ax.bar(x, counts, width=0.45, color=colors, zorder=2)
    for xi, c in zip(x, counts):
        if c:
            ax.text(xi, c, f"{c}", ha="center", va="bottom", fontsize=9, color=ink, zorder=3,
                    transform=ax.transData)
    ax.set_xticks(x, [f"{xi}/{n_other}" for xi in x])
    ax.set_xlabel(f"Other seeds with a matching topic (best-match Jaccard ≥ {min_j:g})", color=ink2)
    ax.set_ylabel("Reference topics", color=ink2)
    ax.yaxis.grid(True, color=grid, linewidth=1, zorder=0)
    ax.set_axisbelow(True)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(grid)
    ax.tick_params(colors=ink2, length=0)
    ax.set_ylim(0, counts.max() * 1.15 + 0.5)
    n_pers = int(per_topic["persistent"].sum())
    ax.set_title(f"{n_pers} of {len(per_topic)} reference topics persist across UMAP seeds", loc="left",
                 color=ink, fontsize=12, pad=34)
    ax.text(0, 1.03, f"{run_id}\nblue = persistent: matched in ≥ {need} of {n_other} other seeds "
            f"(min_frac {min_f:g})", transform=ax.transAxes, fontsize=8.5, color=ink2, va="bottom",
            linespacing=1.4)
    fig.tight_layout()
    fig.savefig(path, dpi=150, facecolor=fig.get_facecolor())
    plt.close(fig)


# ---------- main ----------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="fit and write reports/cache; no DB writes")
    ap.add_argument("--agency-stoplist", action="store_true", help="drop stoplist terms from topic names")
    ap.add_argument("--n-seeds", type=int)
    args = ap.parse_args()
    cfg = load_config()
    t = cfg["topics"]
    st = t["stability"]
    n_seeds = args.n_seeds or st.get("n_seeds", 10)
    min_j, min_f = st.get("min_jaccard", 0.5), st.get("min_frac", 0.7)
    rule = st.get("reference_rule", "size_weighted")
    if rule not in ("size_weighted", "unweighted"):
        raise SystemExit("topics.stability.reference_rule must be size_weighted or unweighted")
    rationale = " ".join(str(st.get("reference_rationale") or "").split())
    stop_cfg = t.get("agency_stoplist") or {}
    use_stop = args.agency_stoplist or bool(stop_cfg.get("enabled", False))
    terms = list(stop_cfg.get("terms") or []) if use_stop else []
    if use_stop and not terms:
        raise SystemExit("agency stoplist enabled but topics.agency_stoplist.terms is empty")
    if n_seeds < 2:
        raise SystemExit("--n-seeds must be at least 2")

    spec = chosen_runs(cfg, None)["hdbscan"]
    base = spec["run_id"]
    run_id = f"{base}_seeds{n_seeds}" + ("_stop" if use_stop else "")
    if run_id in (t.get("chosen") or {}).values():
        raise SystemExit(f"refusing to write {run_id}: it is a Sprint 3 chosen run")
    seeds = seed_list(t["random_state"], n_seeds)

    con = duckdb.connect(cfg["db_path"], read_only=True) if args.dry_run else connect(cfg)
    units = load_units(con, cfg)
    w = units.weights
    key = cache_key(units, cfg, spec)
    cache = ROOT / t["cache_dir"] / "seed_stability" / key
    cache.mkdir(parents=True, exist_ok=True)
    print(f"{base}: {len(units.texts):,} unique texts / {int(w.sum()):,} statements; "
          f"seeds {seeds}\ncache {cache.relative_to(ROOT)}")

    labels, models = fit_seeds(spec, units, cfg, seeds, cache)
    check_sprint3(con, units, base, labels[t["random_state"]])

    # best-match Jaccard of every run's topics against every other run
    best = {(a, b): jaccard(labels[a], labels[b], w).max(axis=1)
            for a in seeds for b in seeds if a != b}
    seed_sizes = {s: topic_sizes(labels[s], w) for s in seeds}
    scores = {
        "unweighted": {a: float(np.mean([best[(a, b)].mean() for b in seeds if b != a])) for a in seeds},
        "size_weighted": {a: float(np.mean([np.average(best[(a, b)], weights=seed_sizes[a])
                                            for b in seeds if b != a])) for a in seeds}}
    ref_score = scores[rule]
    ref = max(seeds, key=lambda s: ref_score[s])  # max() keeps the first seed on ties
    others = [s for s in seeds if s != ref]
    B = np.column_stack([best[(ref, b)] for b in others])          # (K_ref, N-1)

    lab = labels[ref]
    K = lab.max() + 1
    sizes = topic_sizes(lab, w)
    assigned = lab >= 0
    w_all, w_assigned = float(w.sum()), float(w[assigned].sum())

    print("\nPer-seed runs (noise = HDBSCAN -1; ref scores = mean best-match Jaccard vs the other seeds, "
          "topics averaged unweighted / by size)")
    seed_tab = pd.DataFrame([{
        "seed": s, "topics": int(labels[s].max() + 1),
        "noise_pct_texts": round(100 * (labels[s] < 0).mean(), 1),
        "noise_pct_statements": round(100 * w[labels[s] < 0].sum() / w_all, 1),
        "ref_score_unweighted": round(scores["unweighted"][s], 4),
        "ref_score_size_weighted": round(scores["size_weighted"][s], 4),
        "note": ("REFERENCE" if s == ref else "") + (" sprint3" if s == t["random_state"] else ""),
    } for s in seeds])
    print(seed_tab.to_string(index=False))
    print(f"\nreference_rule: {rule}\nReference run: seed {ref} ({rule} score {ref_score[ref]:.4f}); {K} topics")
    if rationale:
        print(f"rationale: {rationale}")

    persistence = (B >= min_j).mean(axis=1)
    persistent = persistence + EPS >= min_f
    names = ctfidf_keywords(units.texts, lab, t["top_keywords"], exclude=terms or None)
    tid = lambda c: f"{run_id}:{c:03d}"
    per_topic = pd.DataFrame({
        "topic_id": [tid(c) for c in range(K)], "size": sizes.astype(int),
        "n_texts": np.bincount(lab[assigned], minlength=K), "name": [", ".join(n) for n in names],
        "persistence": persistence.round(4), "persistent": persistent,
        "mean_best_jaccard": B.mean(axis=1).round(4), "min_best_jaccard": B.min(axis=1).round(4),
        **{f"jaccard_seed{b}": B[:, j].round(4) for j, b in enumerate(others)}})
    n_need = int(np.ceil(min_f * len(others) - EPS))
    print(f"Persistent (Jaccard >= {min_j} in >= {n_need} of {len(others)} other seeds): "
          f"{int(persistent.sum())} of {K} topics, {int(sizes[persistent].sum()):,} statements "
          f"({100 * sizes[persistent].sum() / w_all:.1f}% of all, {100 * sizes[persistent].sum() / w_assigned:.1f}% of assigned)")

    sens = sensitivity(B, sizes, w_all, w_assigned, min_j, min_f)
    print("\nSensitivity (from the same best-match Jaccards; no extra fits)")
    print(sens.to_string(index=False))

    for p in (st.get("report", "reports/sprint4_seed_stability.csv"),
              st.get("sensitivity_report", "reports/sprint4_seed_sensitivity.csv"),
              st.get("figure", "reports/figures/seed_persistence.png")):
        (ROOT / p).parent.mkdir(parents=True, exist_ok=True)
    per_topic.insert(0, "run_id", run_id)
    header = [f"run_id: {run_id}", f"base_run_id: {base}", f"umap_seeds: {seeds}",
              f"reference_rule: {rule}", f"reference_seed: {ref}",
              f"min_jaccard: {min_j}  min_frac: {min_f}  agency_stoplist: {bool(terms)}"]
    header += [f"rationale: {rationale}"] if rationale else []
    header += ["per-seed reference scores (seed, topics, unweighted, size_weighted):"]
    header += [f"  seed {r.seed}, {r.topics}, {r.ref_score_unweighted}, {r.ref_score_size_weighted}"
               f"{'  <- reference' if r.seed == ref else ''}" for r in seed_tab.itertuples()]
    header += ["read with pandas.read_csv(path, comment='#')"]
    with open(ROOT / st.get("report", "reports/sprint4_seed_stability.csv"), "w", newline="", encoding="utf-8") as fh:
        fh.write("".join(f"# {h}\n" for h in header))
        per_topic.to_csv(fh, index=False)
    sens.insert(0, "run_id", run_id)
    sens.to_csv(ROOT / st.get("sensitivity_report", "reports/sprint4_seed_sensitivity.csv"), index=False)
    plot_persistence(per_topic, len(others), min_j, min_f, run_id,
                     ROOT / st.get("figure", "reports/figures/seed_persistence.png"))

    M = soft_membership(spec, units, cfg, ref, models, cache)
    (cache / "units.json").write_text(json.dumps(units.hashes), encoding="utf-8")
    (cache / "meta.json").write_text(json.dumps({
        "base_run_id": base, "run_id": run_id, "seeds": seeds, "reference_seed": ref,
        "labels": {str(s): f"seed{s}_labels.npy" for s in seeds},
        "membership": f"seed{ref}_membership.npy", "units": "units.json (text_hash per row)"}, indent=2),
        encoding="utf-8")
    print(f"\nreports -> {st.get('report')}, {st.get('sensitivity_report')}, {st.get('figure')}")

    if args.dry_run:
        print("--dry-run: no DB writes")
        return

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    C = centroids(units.X, lab)
    params = {**spec_params(cfg, spec), "base_run_id": base, "umap_seeds": seeds, "reference_seed": ref,
              "reference_rule": rule, "reference_rationale": rationale or None,
              "reference_scores": {str(s): {"unweighted": round(scores["unweighted"][s], 4),
                                            "size_weighted": round(scores["size_weighted"][s], 4)} for s in seeds},
              "min_jaccard": min_j, "min_frac": min_f, "match": "best-match Jaccard of statement IDs",
              "agency_stoplist": terms or False}
    params["random_state"] = ref
    topics = pd.DataFrame({
        "topic_id": per_topic["topic_id"], "run_id": run_id, "method": "hdbscan",
        "params": json.dumps(params), "name": per_topic["name"], "description": None,
        "size": per_topic["size"], "centroid": [C[c].tolist() for c in range(K)], "created_at": now})
    mem = pd.DataFrame([(sid, tid(lab[i]), run_id, float(M[i, lab[i]]), True)
                        for i in np.where(assigned)[0] for sid in units.copies[i]],
                       columns=["statement_id", "topic_id", "run_id", "strength", "is_primary"])
    pers = pd.DataFrame({
        "topic_id": per_topic["topic_id"], "run_id": run_id, "persistence": persistence,
        "persistent": persistent, "mean_best_jaccard": B.mean(axis=1), "min_best_jaccard": B.min(axis=1),
        "n_other_runs": len(others), "created_at": now})

    con.execute("BEGIN")
    ensure_topic_tables(con)
    ensure_topic_persistence_table(con)
    for table in ("topic_persistence", "topic_membership", "topics"):
        con.execute(f"DELETE FROM {table} WHERE run_id = ?", [run_id])
    for name, df in (("_t", topics), ("_m", mem), ("_p", pers)):
        con.register(name, df)
    con.execute("""INSERT INTO topics SELECT topic_id, run_id, method, params::JSON, name, description,
                   size, centroid::FLOAT[], created_at FROM _t""")
    con.execute("INSERT INTO topic_membership SELECT * FROM _m")
    con.execute("""INSERT INTO topic_persistence SELECT topic_id, run_id, persistence, persistent,
                   mean_best_jaccard, min_best_jaccard, n_other_runs, created_at FROM _p""")
    for name in ("_t", "_m", "_p"):
        con.unregister(name)
    con.execute("COMMIT")
    print(f"wrote {run_id}: {len(topics)} topics, {len(mem):,} membership rows, "
          f"{int(persistent.sum())} persistent; view persistent_topics refreshed")


if __name__ == "__main__":
    main()
