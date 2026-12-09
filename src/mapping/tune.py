"""Sprint 5 mapping, step 5: tune the task-skill affinity weights on the dev initiatives.

  python -m src.mapping.tune            # dev grid + ablations + oracle diagnostic -> report (nothing else written)
  python -m src.mapping.tune --apply    # also write the tuned weights to config and regenerate task_skill_map
  python -m src.mapping.tune --test     # score the test set ONCE with the regenerated table (refuses a second run)

Evaluation is Abhi's, imported unchanged: skills are predicted with
src.initiatives.evaluate_mapping.skill_predictions (sum each skill's score over the initiative's
predicted tasks, keep the top n) from the tasks of the matcher chosen on dev, and scored with
src.initiatives.map_tasks.mean_prf: micro P/R/F1 against each labeler separately, averaged.

Dev grid: semantic weight mapping.tune.semantic_weights (prior = 1 - semantic, cooc = 0) x top-n
mapping.tune.n_range, on the dev initiatives only. Ties -> semantic weight closest to
mapping.tune.tie_semantic, then smaller n. Ablations (dev): semantic only, prior only, the tuned
combination; normalize global vs per_leaf; semantic_center per_skill vs none (each re-tuned on its
own grid, plus its F1 at the chosen cell). Oracle-task diagnostic: each labeler's own task labels
fed to skill_predictions at the chosen n, scored against the same labeler's skills, averaged; nothing
is tuned on it. Each setting's table is built in memory by src.mapping.affinity.score_table.

Sprint 6, skill selection (src.mapping.selection), on the committed tuned-v1 table:
  python -m src.mapping.tune --selection        # dev: relative alpha grid + absolute tau ablation vs top-7
  python -m src.mapping.tune --selection-test   # test ONCE with mapping.selection (refuses top_n 7 and a 2nd run)
Same tasks (matcher chosen on dev) and scoring (micro P/R/F1 per labeler, averaged); min_k / max_k fixed
from mapping.selection_tune. Writes reports only; the DB is opened read-only.
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from src.config import load_config
from src.initiatives import common as c
from src.initiatives import evaluate_mapping as em
from src.initiatives import map_tasks as mt
from src.mapping.affinity import current_hierarchy, score_table
from src.mapping.selection import rank_skills, select_skills, selection_settings
from src.topics.common import ROOT
from src.topics.hierarchy import md_table

TOL = 1e-12


class Ctx:
    """Inputs shared by every evaluation: signals, initiatives, splits, predicted tasks, gold sets."""

    def __init__(self, cfg):
        self.cfg = cfg
        con = duckdb.connect(cfg["db_path"], read_only=True)
        self.hid, _ = current_hierarchy(con)
        self.sig = con.execute("SELECT * FROM task_skill_signals").df()
        con.close()
        if set(self.sig.hierarchy_id) != {self.hid}:
            raise SystemExit("task_skill_signals is not for the current hierarchy; rerun src.mapping.signals")
        self.inits = c.load_initiatives()
        self.dev = self.inits[self.inits.split == "dev"].initiative_id.tolist()
        self.test = self.inits[self.inits.split == "test"].initiative_id.tolist()
        self.matcher = json.loads(mt.PARAMS.read_text(encoding="utf-8"))["matcher"]
        v = pd.read_csv(mt.VARIANTS, dtype={"task_id": str, "initiative_id": str})
        self.decomp = {i: set(g.task_id) for i, g in v[v.matcher == self.matcher].groupby("initiative_id")}
        self.sgolds, self.source = mt.load_golds("skills")
        self.tgolds, _ = mt.load_golds("tasks")
        self.tmp = Path(tempfile.mkdtemp(prefix="tune_"))
        self.paths = {}

    def table(self, w, normalize, center):
        """Path of a temporary task_id, skill, score CSV for one setting (built once)."""
        key = (round(w, 1), normalize, center)
        if key not in self.paths:
            t = score_table(self.sig, weights_for(w), normalize, center)
            path = self.tmp / f"t{len(self.paths)}.csv"
            t.to_csv(path, index=False)
            self.paths[key] = path
        return self.paths[key]


def weights_for(w):
    return {"semantic": round(w, 1), "prior": round(1 - w, 1), "cooc": 0.0}


def grid(ctx, normalize, center, ws, ns, ids):
    rows = []
    for w in ws:
        path = ctx.table(w, normalize, center)
        for n in ns:
            p, r, f = mt.mean_prf(em.skill_predictions(ctx.decomp, n, path), ctx.sgolds, ids)
            rows.append({"w": round(w, 1), "n": n, "precision": p, "recall": r, "f1": f})
    return pd.DataFrame(rows)


def choose(g, tie_w):
    best = g.f1.max()
    cand = g[g.f1 >= best - TOL].assign(d=lambda d: (d.w - tie_w).abs().round(6))
    return cand.sort_values(["d", "n"]).iloc[0]


def abhi_summary(ctx, preds, split, golds=None):
    """Abhi's headline path: per gold set micro F1 via evaluate_mapping.summarize, rounded to 3,
    then averaged over the labelers and rounded."""
    golds = golds or ctx.sgolds
    per = em.score_all({"m": preds}, golds, ctx.inits, "skills")
    bg = em.summarize(per, ("method", "level", "split", "gold")).round(3)
    prim = bg[bg.gold.isin(ctx.sgolds) & (bg.split == split)]
    return {k: round(float(prim[k].mean()), 3) for k in ["micro_precision", "micro_recall", "micro_f1"]}


def by_gold(ctx, preds, split, method):
    """Unrounded micro P/R/F1 per gold set (each labeler, strict, lenient) for one split."""
    golds = {**ctx.sgolds, **em.brackets(ctx.sgolds)}
    per = em.score_all({method: preds}, golds, ctx.inits, "skills")
    bg = em.summarize(per, ("method", "level", "split", "gold"))
    return bg[bg.split == split].set_index("gold")[["micro_precision", "micro_recall", "micro_f1"]]


def human_agreement(ctx, split):
    hr = em.human_rows(ctx.sgolds, ctx.inits, "skills")
    bg = em.summarize(hr, ("method", "level", "split", "gold"))
    return float(bg[bg.split == split].micro_f1.mean())


def oracle(ctx, path, n, ids):
    """Each labeler's own tasks -> skill_predictions -> scored against the same labeler's skills."""
    out = {}
    for name in ctx.sgolds:
        p = em.skill_predictions({i: ctx.tgolds[name][i] for i in ids}, n, path)
        out[name] = mt.micro_prf(p, ctx.sgolds[name], ids)
    out["average"] = tuple(float(np.mean([v[k] for v in out.values()])) for k in range(3))
    return out


def pipeline_per_labeler(ctx, path, n, ids):
    p = em.skill_predictions(ctx.decomp, n, path)
    out = {name: mt.micro_prf(p, g, ids) for name, g in ctx.sgolds.items()}
    out["average"] = mt.mean_prf(p, ctx.sgolds, ids)
    return out


def v0_reference(ctx):
    """Abhi's v0 skill row (decompose + mapping) from reports/sprint5_eval_summary.csv."""
    s = pd.read_csv(em.SUMMARY)
    s = s[(s.level == "skills") & s.method.str.startswith("decompose + mapping")]
    n = int(re.search(r"top-(\d+)", s.method.iloc[0]).group(1))
    return {"n": n, **{sp: float(s[s.split == sp].micro_f1.iloc[0]) for sp in ["dev", "test"]}}


def dev_run(ctx):
    cfg, tu = ctx.cfg, ctx.cfg["mapping"]["tune"]
    mp = cfg["mapping"]
    ws = [round(x, 1) for x in np.arange(tu["semantic_weights"]["start"],
                                         tu["semantic_weights"]["stop"] + 1e-9, tu["semantic_weights"]["step"])]
    ns = list(range(tu["n_range"][0], tu["n_range"][1] + 1))
    norm0, cent0 = mp["normalize"], mp["semantic_center"]
    main = grid(ctx, norm0, cent0, ws, ns, ctx.dev)
    ch = choose(main, tu["tie_semantic"])
    w_star, n_star = float(ch.w), int(ch.n)

    # v0 reproduction (Abhi's rounding path, v0 = semantic 0.5 with the current normalize / center)
    ref = v0_reference(ctx)
    v0_path = ctx.table(0.5, norm0, cent0)
    v0_dev = abhi_summary(ctx, em.skill_predictions(ctx.decomp, ref["n"], v0_path), "dev")
    v0_best_n = int(choose(main[main.w == 0.5], 0.5).n)
    reproduced = abs(v0_dev["micro_f1"] - ref["dev"]) < 1e-9 and v0_best_n == ref["n"]

    # ablations
    def best_of(g):
        b = choose(g, tu["tie_semantic"])
        at = g[(g.w == w_star) & (g.n == n_star)]
        return b, (float(at.f1.iloc[0]) if len(at) else float("nan"))
    abl = []
    for label, g in [("semantic only (w = 1.0)", main[main.w == 1.0]), ("prior only (w = 0.0)", main[main.w == 0.0]),
                     (f"tuned combination ({norm0}, {cent0})", main)]:
        b = choose(g, tu["tie_semantic"])
        abl.append({"variant": label, "best w": b.w, "best n": int(b.n), "dev F1 (best)": b.f1,
                    "dev F1 at chosen cell": float(g[(g.w == w_star) & (g.n == n_star)].f1.iloc[0])
                    if ((g.w == w_star) & (g.n == n_star)).any() else float("nan")})
    for norm, cent in [(n_, cent0) for n_ in ("global", "per_leaf") if n_ != norm0] + \
                      [(norm0, c_) for c_ in ("per_skill", "none") if c_ != cent0]:
        g = grid(ctx, norm, cent, ws, ns, ctx.dev)
        b, at = best_of(g)
        abl.append({"variant": f"normalize {norm}, center {cent}", "best w": b.w, "best n": int(b.n),
                    "dev F1 (best)": b.f1, "dev F1 at chosen cell": at})

    tuned_path = ctx.table(w_star, norm0, cent0)
    res = {
        "hierarchy_id": ctx.hid, "gold": ctx.source, "matcher": ctx.matcher, "dev_ids": ctx.dev,
        "normalize": norm0, "semantic_center": cent0,
        "chosen": {"semantic": w_star, "prior": round(1 - w_star, 1), "n": n_star,
                   "precision": float(ch.precision), "recall": float(ch.recall), "f1": float(ch.f1)},
        "grid": main.to_dict("records"), "ablations": abl,
        "top5": main.sort_values(["f1", "n"], ascending=[False, True]).head(5).to_dict("records"),
        "v0": {"reference": ref, "dev_abhi_path": v0_dev, "dev_best_n": v0_best_n, "reproduced": bool(reproduced)},
        "pipeline_dev": pipeline_per_labeler(ctx, tuned_path, n_star, ctx.dev),
        "oracle_dev": oracle(ctx, tuned_path, n_star, ctx.dev),
        "gold_skills_per_initiative": {
            name: {sp: float(np.mean([len(g[i]) for i in ids])) for sp, ids in [("dev", ctx.dev), ("test", ctx.test)]}
            for name, g in ctx.sgolds.items()},
        "human_agreement_dev": human_agreement(ctx, "dev"),
    }
    return res


def apply(cfg, res):
    tu = cfg["mapping"]["tune"]
    path = ROOT / "config.yaml"
    text = path.read_text(encoding="utf-8")
    w = res["chosen"]["semantic"]
    new_w = (f"  weights: {{semantic: {w:g}, prior: {round(1 - w, 1):g}, cooc: 0.0}}   "
             f"# {tu['label']}: tuned on the {len(res['dev_ids'])} dev initiatives (python -m src.mapping.tune); "
             "untuned-v0 was 0.5 / 0.5")
    text, k1 = re.subn(r"(?m)^  weights: \{[^}\n]*\}.*$", new_w, text)
    text, k2 = re.subn(r"(?m)^  weights_label: \S+(.*)$", lambda m: f"  weights_label: {tu['label']}{m.group(1)}", text)
    if (k1, k2) != (1, 1):
        raise SystemExit(f"config.yaml: expected one weights and one weights_label line, found {k1} and {k2}")
    path.write_text(text, encoding="utf-8")
    print(f"config: weights semantic {w:g} / prior {round(1 - w, 1):g}, weights_label {tu['label']}")
    subprocess.run([sys.executable, "-m", "src.mapping.affinity"], check=True, cwd=ROOT)


def check_written_table(ctx, res):
    """The written CSV and DB table must be the tuned setting."""
    cfg = load_config()
    mp, tu = cfg["mapping"], cfg["mapping"]["tune"]
    if mp["weights_label"] != tu["label"] or abs(float(mp["weights"]["semantic"]) - res["chosen"]["semantic"]) > 1e-9:
        raise SystemExit("config weights are not the tuned ones: run python -m src.mapping.tune --apply first")
    csv = ROOT / mp["affinity"]["map_csv"]
    got = pd.read_csv(csv, dtype={"task_id": str}).sort_values(["task_id", "skill"]).reset_index(drop=True)
    exp = (score_table(ctx.sig, weights_for(res["chosen"]["semantic"]), mp["normalize"], mp["semantic_center"])
           .sort_values(["task_id", "skill"]).reset_index(drop=True))
    if not (got.task_id.equals(exp.task_id) and got.skill.equals(exp.skill) and np.allclose(got.score, exp.score)):
        raise SystemExit(f"{mp['affinity']['map_csv']} is not the tuned table: run --apply")
    con = duckdb.connect(cfg["db_path"], read_only=True)
    vers = con.execute("SELECT DISTINCT weights_version FROM task_skill_map").fetchall()
    con.close()
    if len(vers) != 1 or not vers[0][0].startswith(tu["label"] + "|"):
        raise SystemExit(f"task_skill_map weights_version {vers} is not {tu['label']}")
    return csv, hashlib.sha256(csv.read_bytes()).hexdigest()[:16], vers[0][0]


def test_run(ctx, res):
    tu = ctx.cfg["mapping"]["tune"]
    out_path = ROOT / tu["test_results"]
    if out_path.exists():
        raise SystemExit(f"{tu['test_results']} exists: the test set has already been scored once")
    csv, digest, version = check_written_table(ctx, res)
    n = res["chosen"]["n"]
    preds = em.skill_predictions(ctx.decomp, n, csv)
    tuned = by_gold(ctx, preds, "test", "tuned")
    out = {"csv": csv.relative_to(ROOT).as_posix(), "csv_sha256_16": digest, "weights_version": version, "n": n,
           "tuned": {g: dict(r) for g, r in tuned.iterrows()},
           "tuned_average": {k: float(tuned.loc[list(ctx.sgolds), k].mean()) for k in tuned.columns},
           "human_agreement_test": human_agreement(ctx, "test"),
           "oracle_test": oracle(ctx, csv, n, ctx.test),
           "pipeline_test": pipeline_per_labeler(ctx, csv, n, ctx.test)}
    if res["v0"]["reproduced"]:
        out["v0"] = {"source": "reports/sprint5_eval_summary.csv (Abhi's run)", "test_f1": res["v0"]["reference"]["test"],
                     "n": res["v0"]["reference"]["n"]}
    else:                                      # fixed baseline, scored in this same single test run
        mp = ctx.cfg["mapping"]
        v0p = em.skill_predictions(ctx.decomp, res["v0"]["dev_best_n"],
                                   ctx.table(0.5, mp["normalize"], mp["semantic_center"]))
        v0 = by_gold(ctx, v0p, "test", "v0")
        out["v0"] = {"source": "scored here (v0 did not reproduce Abhi's dev figure)", "n": res["v0"]["dev_best_n"],
                     "test_f1": float(v0.loc[list(ctx.sgolds), "micro_f1"].mean())}
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    return out


def f3(x):
    return f"{x:.3f}"


def report(cfg, res, test=None):
    tu = cfg["mapping"]["tune"]
    ch = res["chosen"]
    g = pd.DataFrame(res["grid"])
    piv = g.pivot(index="w", columns="n", values="f1")
    piv_md = piv.map(f3)
    piv_md.loc[ch["semantic"], ch["n"]] = f"**{ch['f1']:.3f}**"
    piv_md = piv_md.reset_index().rename(columns={"w": "semantic w \\ n"})
    piv_md.columns = [str(x) for x in piv_md.columns]
    top5 = pd.DataFrame(res["top5"])[["w", "n", "precision", "recall", "f1"]].round(3)
    abl = pd.DataFrame(res["ablations"]).round(3).astype(object)
    abl["dev F1 at chosen cell"] = abl["dev F1 at chosen cell"].map(lambda v: "n/a (fixed w)" if pd.isna(v) else v)
    gs = res["gold_skills_per_initiative"]
    gold_tbl = pd.DataFrame([{"labeler": k.replace("_", " "), "mean gold skills / initiative (dev)": round(v["dev"], 1),
                              "(test)": round(v["test"], 1)} for k, v in gs.items()])
    names = list(gs) + ["average"]
    side = pd.DataFrame([{"gold": k.replace("_", " "),
                          "pipeline tasks P / R / F1": " / ".join(f3(x) for x in res["pipeline_dev"][k]),
                          "oracle tasks P / R / F1": " / ".join(f3(x) for x in res["oracle_dev"][k])} for k in names])
    v0 = res["v0"]
    md = ["# Sprint 5: tuning the task-skill affinity weights", "",
          f"- Hierarchy `{res['hierarchy_id']}`; signals `task_skill_signals` (semantic, centred O*NET prior; cooc NULL).",
          f"- Tasks per initiative: matcher chosen on dev (`{res['matcher']}`). Skills: Abhi's "
          "`evaluate_mapping.skill_predictions` (top n by summed affinity), scored with `map_tasks.mean_prf` "
          f"(micro F1 against each labeler separately, averaged). Gold: {res['gold']}.",
          f"- Tuned on the {len(res['dev_ids'])} dev initiatives only; the test set is scored once (`--test`).",
          f"- Setting held fixed in the grid: normalize `{res['normalize']}`, semantic_center `{res['semantic_center']}`.", "",
          "## Chosen", "",
          f"- **semantic {ch['semantic']:g} / prior {ch['prior']:g}, top-{ch['n']}**: dev F1 **{ch['f1']:.3f}** "
          f"(P {ch['precision']:.3f}, R {ch['recall']:.3f}). Ties -> semantic weight closest to {tu['tie_semantic']}, "
          "then smaller n.",
          f"- Mean gold skills per initiative next to n = {ch['n']}:", "", md_table(gold_tbl), "",
          "## v0 reproduction", "",
          f"- Abhi's v0 (reports/sprint5_eval_summary.csv): dev {v0['reference']['dev']:.3f} / test "
          f"{v0['reference']['test']:.3f} at top-{v0['reference']['n']}.",
          f"- Current table, semantic 0.5, through Abhi's rounding path: dev {v0['dev_abhi_path']['micro_f1']:.3f}; "
          f"best n on dev {v0['dev_best_n']}. **Reproduced: {'yes' if v0['reproduced'] else 'no'}** "
          f"({'test 0.282 is cited' if v0['reproduced'] else 'v0 is scored on test once, in the --test run'}).", "",
          "## Dev grid (F1)", "", "Rows: semantic weight (prior = 1 - w). Columns: top-n. Bold: chosen.", "",
          md_table(piv_md), "", "Top 5 dev cells:", "", md_table(top5), "",
          "## Ablations (dev)", "",
          "Each variant's best cell on its own grid, and its F1 at the chosen cell "
          f"(w {ch['semantic']:g}, n {ch['n']}).", "", md_table(abl), "",
          f"## Oracle-task diagnostic (dev, n = {ch['n']}, nothing tuned on it)", "",
          "Pipeline tasks = the matcher's predicted tasks. Oracle tasks = each labeler's own task labels, scored "
          "against the same labeler's skills. The gap is how much of the skill error comes from the task step.", "",
          md_table(side), "",
          f"Human agreement on skills (labeler vs labeler), dev: {res['human_agreement_dev']:.3f}.", ""]
    if test:
        t = test
        rows = [{"gold": k.replace("_", " "), "P": f3(v["micro_precision"]), "R": f3(v["micro_recall"]),
                 "F1": f3(v["micro_f1"])} for k, v in t["tuned"].items()]
        rows.insert(len(t["tuned"]) - 2, {"gold": "**average (headline)**", "P": f3(t["tuned_average"]["micro_precision"]),
                                          "R": f3(t["tuned_average"]["micro_recall"]),
                                          "F1": f"**{t['tuned_average']['micro_f1']:.3f}**"})
        tside = pd.DataFrame([{"gold": k.replace("_", " "),
                               "pipeline tasks P / R / F1": " / ".join(f3(x) for x in t["pipeline_test"][k]),
                               "oracle tasks P / R / F1": " / ".join(f3(x) for x in t["oracle_test"][k])} for k in names])
        gap = ch["f1"] - t["tuned_average"]["micro_f1"]
        md += ["## Test (scored once)", "",
               f"- Table `{t['csv'].replace(chr(92), '/')}` (sha256 {t['csv_sha256_16']}), `{t['weights_version']}`, top-{t['n']}.", "",
               md_table(pd.DataFrame(rows)), "",
               "| comparison | test F1 |", "|---|---|",
               f"| **tuned-v1** | **{t['tuned_average']['micro_f1']:.3f}** |",
               f"| v0 (untuned, top-{t['v0']['n']}; {t['v0']['source']}) | {t['v0']['test_f1']:.3f} |",
               f"| human agreement (labeler vs labeler) | {t['human_agreement_test']:.3f} |", "",
               f"- **Dev-test gap:** dev {ch['f1']:.3f} -> test {t['tuned_average']['micro_f1']:.3f} "
               f"({gap:+.3f} dev minus test).", "",
               f"Oracle-task diagnostic on test (n = {t['n']}):", "", md_table(tside), ""]
    (ROOT / tu["report"]).write_text("\n".join(md), encoding="utf-8")


# ---------- Sprint 6: skill selection (--selection, --selection-test) ----------

TOP7 = {"mode": "top_n", "n": 7}


def sel_table(ctx):
    """The committed affinity table; it must be the exact file scored on test as tuned-v1 (Sprint 5)."""
    mp = ctx.cfg["mapping"]
    path = ROOT / mp["affinity"]["map_csv"]
    digest = hashlib.sha256(path.read_bytes()).hexdigest()[:16]
    s5 = json.loads((ROOT / mp["tune"]["test_results"]).read_text(encoding="utf-8"))
    if digest != s5["csv_sha256_16"]:
        raise SystemExit(f"{mp['affinity']['map_csv']} sha256 {digest} is not the tuned-v1 table scored in "
                         f"Sprint 5 ({s5['csv_sha256_16']})")
    t = pd.read_csv(path, dtype={"task_id": str})
    t["task_id"] = t.task_id.str.zfill(3)
    return t, digest, s5


def sel_predict(ctx, table, setting):
    return {i: set(select_skills(sorted(ts), table, selection=setting).skill) for i, ts in ctx.decomp.items()}


def sel_scores(ctx, preds, ids):
    """micro (P, R, F1) per labeler, their average (the headline, as mean_prf), strict and lenient."""
    out = {g: mt.micro_prf(preds, gs, ids) for g, gs in ctx.sgolds.items()}
    out["average"] = mt.mean_prf(preds, ctx.sgolds, ids)
    out.update({g: mt.micro_prf(preds, gs, ids) for g, gs in em.brackets(ctx.sgolds).items()})
    return {k: [float(x) for x in v] for k, v in out.items()}


def count_stats(counts):
    c = np.array(counts)
    return {"mean": float(c.mean()), "median": float(np.median(c)), "min": int(c.min()), "max": int(c.max()),
            "hist": {int(k): int((c == k).sum()) for k in np.unique(c)}}


def sel_row(ctx, table, setting, ids, label, raw=None):
    preds = sel_predict(ctx, table, setting)
    counts = [len(preds.get(i, set())) for i in ids]
    row = {"label": label, "setting": setting, "scores": sel_scores(ctx, preds, ids), "counts": count_stats(counts)}
    if raw is not None:      # the same cut without bounds: how often min_k / max_k changed the count
        rp = sel_predict(ctx, table, raw)
        rc = [len(rp.get(i, set())) for i in ids]
        row["padded_to_min_k"] = int(sum(r < setting["min_k"] for r in rc))
        row["trimmed_to_max_k"] = int(sum(r > setting["max_k"] for r in rc))
    return row


FLAT_SHARE, FLAT_K = 0.75, 9      # "within 25% of the best total"; "9 or more" = more than max_k 8


def flat_top(ctx, table, ids):
    """Per dev initiative: number of skills whose summed total is >= FLAT_SHARE x the best total
    (how flat the top of the ranking is; the reason a cut relative to the best can't separate skills)."""
    rows = []
    for i in ids:
        r = rank_skills(sorted(ctx.decomp[i]), table)
        rows.append({"initiative": i, "tasks": len(ctx.decomp[i]),
                     "within": int((r.total >= FLAT_SHARE * r.total.iloc[0]).sum())})
    return {"share": FLAT_SHARE, "k": FLAT_K, "rows": rows,
            "n_at_least_k": sum(r["within"] >= FLAT_K for r in rows)}


def selection_dev(ctx):
    st, tu = ctx.cfg["mapping"]["selection_tune"], ctx.cfg["mapping"]["tune"]
    table, digest, s5 = sel_table(ctx)
    ids = ctx.dev
    bounds = {"min_k": int(st["min_k"]), "max_k": int(st["max_k"])}
    unbounded = {"min_k": 0, "max_k": 10 ** 6}

    # gates: top_n 7 through select_skills == Abhi's skill_predictions (all 30, sets only), and dev F1 as tuned-v1
    abhi = em.skill_predictions(ctx.decomp, 7, ROOT / ctx.cfg["mapping"]["affinity"]["map_csv"])
    mine = sel_predict(ctx, table, TOP7)
    same = sorted(i for i in abhi if abhi[i] == mine.get(i)) == sorted(abhi) and set(mine) == set(abhi)
    if not same:
        raise SystemExit("select_skills top_n 7 does not reproduce evaluate_mapping.skill_predictions(n=7)")
    base = sel_row(ctx, table, TOP7, ids, "top_n 7 (tuned-v1)")
    s5dev = json.loads((ROOT / tu["dev_results"]).read_text(encoding="utf-8"))["chosen"]["f1"]
    if abs(base["scores"]["average"][2] - s5dev) > 1e-9:
        raise SystemExit(f"top-7 dev F1 {base['scores']['average'][2]:.6f} != Sprint 5 tuned-v1 dev {s5dev:.6f}")

    a = st["alphas"]
    alphas = [round(x, 2) for x in np.arange(a["start"], a["stop"] + 1e-9, a["step"])]
    rel = [sel_row(ctx, table, {"mode": "relative", "alpha": al, **bounds}, ids, f"relative alpha {al:.2f}",
                   raw={"mode": "relative", "alpha": al, **unbounded}) for al in alphas]

    means = np.concatenate([rank_skills(sorted(ctx.decomp[i]), table)["mean"].to_numpy() for i in ids if i in ctx.decomp])
    p = st["tau_percentiles"]
    pcts = [int(x) for x in np.arange(p["start"], p["stop"] + 1e-9, p["step"])]
    taus = {q: float(np.percentile(means, q)) for q in pcts}
    ab = [sel_row(ctx, table, {"mode": "absolute", "tau": round(taus[q], 4), **bounds}, ids,
                  f"absolute tau {taus[q]:.3f} (p{q})", raw={"mode": "absolute", "tau": round(taus[q], 4), **unbounded})
          for q in pcts]

    best = max(r["scores"]["average"][2] for r in rel)
    cands = [r for r in rel if r["scores"]["average"][2] >= best - TOL]
    chosen = sorted(cands, key=lambda r: (r["counts"]["mean"], -r["setting"]["alpha"]))[0]
    ab_best = max(ab, key=lambda r: r["scores"]["average"][2])
    flat = flat_top(ctx, table, ids)
    return {"table": ctx.cfg["mapping"]["affinity"]["map_csv"], "table_sha256_16": digest, "flat_top": flat,
            "weights_version_s5": s5.get("weights_version"), "matcher": ctx.matcher, "gold": ctx.source,
            "dev_ids": ids, "bounds": bounds, "gate_top7_equals_skill_predictions": True,
            "sprint5_dev_f1_top7": s5dev, "baseline": base, "relative": rel, "absolute": ab,
            "absolute_pooled_means": {"n": int(len(means)), "taus": {str(q): v for q, v in taus.items()}},
            "chosen": chosen, "absolute_best": ab_best,
            "gold_counts_dev": {g: count_stats([len(gs[i]) for i in ids]) for g, gs in ctx.sgolds.items()},
            "human_agreement_dev": human_agreement(ctx, "dev")}


def selection_test(ctx, dev):
    st = ctx.cfg["mapping"]["selection_tune"]
    out_path = ROOT / st["test_results"]
    if out_path.exists():
        raise SystemExit(f"{st['test_results']} exists: this selection has already been scored on test")
    setting = selection_settings(ctx.cfg)
    setting = {k: setting[k] for k in (["mode", "n"] if setting["mode"] == "top_n" else ["mode", "alpha" if
               setting["mode"] == "relative" else "tau", "min_k", "max_k"])}
    if setting["mode"] == "top_n" and int(setting["n"]) == 7:
        raise SystemExit("mapping.selection is top_n 7, already scored on test as tuned-v1 "
                         "(reports/sprint5_tuning_test.json); set the chosen selection first")
    table, digest, s5 = sel_table(ctx)
    dev_row = sel_row(ctx, table, setting, ctx.dev, "configured (dev)")
    test_row = sel_row(ctx, table, setting, ctx.test, "configured (test)")
    top7 = sel_row(ctx, table, TOP7, ctx.test, "top_n 7 (tuned-v1, test)")
    s5f1 = s5["tuned_average"]["micro_f1"]
    out = {"setting": setting, "equals_dev_chosen": setting == dev["chosen"]["setting"],
           "table": dev["table"], "table_sha256_16": digest,
           "dev_results_sha256_16": hashlib.sha256((ROOT / st["dev_results"]).read_bytes()).hexdigest()[:16],
           "note": ("Second use of the 20 test initiatives: they were scored once already for tuned-v1 "
                    "(reports/sprint5_tuning_test.json, top-7). This is the first and only test run of the "
                    "Sprint 6 selection rule."),
           "dev": dev_row, "test": test_row, "top7_test": top7,
           "top7_test_matches_sprint5": abs(top7["scores"]["average"][2] - s5f1) < 1e-9,
           "sprint5_top7_test_f1": s5f1,
           "gold_counts_test": {g: count_stats([len(gs[i]) for i in ctx.test]) for g, gs in ctx.sgolds.items()},
           "human_agreement_test": human_agreement(ctx, "test")}
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    return out


def prf_cell(v):
    return " / ".join(f3(x) for x in v)


def sel_md_rows(rows, golds):
    out = []
    for r in rows:
        s, c = r["scores"], r["counts"]
        d = {"setting": r["label"], "avg P / R / F1": prf_cell(s["average"])}
        d.update({g.replace("_", " ") + " F1": f3(s[g][2]) for g in golds})
        d["strict F1"] = f3(s["strict (both chose)"][2])
        d["lenient F1"] = f3(s["lenient (either chose)"][2])
        d["skills mean (min-max)"] = f"{c['mean']:.1f} ({c['min']}-{c['max']})"
        d["padded / trimmed"] = (f"{r['padded_to_min_k']} / {r['trimmed_to_max_k']}"
                                 if "padded_to_min_k" in r else "n/a")
        out.append(d)
    return pd.DataFrame(out)


def flat_lines(dev):
    """Report section: how many skills sit within (1 - share) of the best total, per dev initiative."""
    f = dev.get("flat_top")
    if not f:
        return []
    pct_off = round(100 * (1 - f["share"]))
    tab = pd.DataFrame([{"initiative": r["initiative"], "tasks": r["tasks"],
                         f"skills within {pct_off}% of best": r["within"]} for r in f["rows"]])
    return ["## How flat the top is (dev)", "",
            f"Skills whose summed total is at least {f['share']:.2f} x the initiative's best total "
            f"(tasks from `{dev['matcher']}`):", "", md_table(tab), "",
            f"- **{f['n_at_least_k']} of {len(f['rows'])} dev initiatives** have {f['k']} or more skills within "
            f"{pct_off}% of the best total, so a cut relative to the best can't separate them; these are the "
            f"initiatives relative alpha {f['share']:.2f} trims to max_k {dev['bounds']['max_k']}.", ""]


def selection_report(cfg, dev, test=None):
    st = cfg["mapping"]["selection_tune"]
    golds = list(dev["gold_counts_dev"])
    ch, base = dev["chosen"], dev["baseline"]
    rel = dev["relative"]
    i = [r["label"] for r in rel].index(ch["label"])
    neigh = rel[max(0, i - 2): i + 3]
    nb = pd.DataFrame([{"alpha": f"{r['setting']['alpha']:.2f}" + (" (chosen)" if r is ch else ""),
                        "dev F1": f3(r["scores"]["average"][2]),
                        "minus chosen": f"{r['scores']['average'][2] - ch['scores']['average'][2]:+.3f}",
                        "skills mean": f"{r['counts']['mean']:.1f}"} for r in neigh])
    near = [r for r in rel if r["scores"]["average"][2] >= ch["scores"]["average"][2] - 0.01]
    gc = pd.DataFrame([{"gold": g.replace("_", " "), "mean": f"{v['mean']:.1f}", "median": f"{v['median']:g}",
                        "min-max": f"{v['min']}-{v['max']}",
                        "per-initiative counts": ", ".join(f"{k}: {n}" for k, n in v["hist"].items())}
                       for g, v in dev["gold_counts_dev"].items()])
    hist = pd.DataFrame([{"setting": r["label"],
                          **{str(k): r["counts"]["hist"].get(str(k), r["counts"]["hist"].get(k, 0))
                             for k in range(dev["bounds"]["min_k"], dev["bounds"]["max_k"] + 1)}}
                         for r in [base, ch, dev["absolute_best"]]])
    d_ch = ch["scores"]["average"][2] - base["scores"]["average"][2]
    md = ["# Sprint 6: skill selection (how many skills per initiative)", "",
          f"- Table `{dev['table']}` (sha256 {dev['table_sha256_16']}, the tuned-v1 table scored in Sprint 5); "
          f"tasks from the matcher chosen on dev (`{dev['matcher']}`); gold: {dev['gold']}.",
          "- Scoring as Sprint 5: micro P/R/F1 against each labeler, averaged (the headline); strict = skills "
          "both labelers chose, lenient = either.",
          f"- Dev only ({len(dev['dev_ids'])} initiatives). min_k {dev['bounds']['min_k']} and max_k "
          f"{dev['bounds']['max_k']} fixed; only alpha is tuned. Ties -> fewer predicted skills, then higher alpha.",
          f"- Gates passed: `select_skills` top_n 7 gives exactly `evaluate_mapping.skill_predictions(n=7)` on all "
          f"30 initiatives (sets only; nothing scored on test), and its dev F1 reproduces Sprint 5 tuned-v1 "
          f"({dev['sprint5_dev_f1_top7']:.4f}).",
          "- **With 10 dev initiatives, F1 differences of about 0.01 are noise.**", "",
          "## Chosen (relative)", "",
          f"- **{ch['label']}** (min_k {dev['bounds']['min_k']}, max_k {dev['bounds']['max_k']}): dev F1 "
          f"**{ch['scores']['average'][2]:.3f}** vs top-7 {base['scores']['average'][2]:.3f} ({d_ch:+.3f}); "
          f"{ch['counts']['mean']:.1f} skills per initiative on average vs 7.",
          f"- Neighbouring alphas ({len(near)} of {len(rel)} alphas are within 0.01 of the chosen F1):", "",
          md_table(nb), "",
          f"- **Relative {'beats' if d_ch > TOL else 'does not beat'} top-7 on dev.** Best absolute (ablation): "
          f"{dev['absolute_best']['label']}, dev F1 {dev['absolute_best']['scores']['average'][2]:.3f} "
          f"({dev['absolute_best']['scores']['average'][2] - base['scores']['average'][2]:+.3f} vs top-7).",
          "- Config still says `mapping.selection: top_n 7`; nothing switches until you choose.", "",
          *flat_lines(dev),
          "## Dev: relative (alpha), with top-7 for comparison", "",
          "padded / trimmed = initiatives whose count min_k raised / max_k cut.", "",
          md_table(sel_md_rows([base] + rel, golds)), "",
          "## Dev: absolute (tau) ablation", "",
          f"tau = percentiles of the {dev['absolute_pooled_means']['n']} dev (initiative, skill) mean scores.", "",
          md_table(sel_md_rows([base] + dev["absolute"], golds)), "",
          "## Predicted skill counts vs the labelers (dev)", "",
          "Labelers' skills per initiative:", "", md_table(gc), "",
          "Predicted skills per initiative (number of initiatives with k skills):", "", md_table(hist), "",
          f"Human agreement on skills (labeler vs labeler), dev: {dev['human_agreement_dev']:.3f}.", ""]
    if test:
        t = test
        rows = sel_md_rows([dict(t["test"], label=f"configured: {t['setting']}"), t["top7_test"]], golds)
        gct = pd.DataFrame([{"gold": g.replace("_", " "), "mean": f"{v['mean']:.1f}", "min-max": f"{v['min']}-{v['max']}"}
                            for g, v in t["gold_counts_test"].items()])
        md += ["## Test (scored once)", "",
               f"- **{t['note']}**",
               f"- Setting `{t['setting']}`; equals the dev-chosen setting: {'yes' if t['equals_dev_chosen'] else 'no'}. "
               f"Dev F1 of this setting {t['dev']['scores']['average'][2]:.3f}.",
               f"- top-7 re-scored here {t['top7_test']['scores']['average'][2]:.3f}; matches Sprint 5 "
               f"({t['sprint5_top7_test_f1']:.3f}): {'yes' if t['top7_test_matches_sprint5'] else 'NO'}.", "",
               md_table(rows), "", "Labelers' skills per initiative (test):", "", md_table(gct), "",
               f"Human agreement on skills (labeler vs labeler), test: {t['human_agreement_test']:.3f}.", ""]
    (ROOT / st["report"]).write_text("\n".join(md), encoding="utf-8")


def main_selection(cfg, test):
    st = cfg["mapping"]["selection_tune"]
    ctx = Ctx(cfg)
    dev = selection_dev(ctx)
    (ROOT / st["dev_results"]).write_text(json.dumps(dev, indent=2, default=float), encoding="utf-8")
    b, ch = dev["baseline"], dev["chosen"]
    print(f"gates ok; top-7 dev F1 {b['scores']['average'][2]:.4f}")
    print(sel_md_rows([b] + dev["relative"], list(ctx.sgolds)).to_string(index=False))
    print(sel_md_rows([b] + dev["absolute"], list(ctx.sgolds)).to_string(index=False))
    print(f"chosen: {ch['label']} dev F1 {ch['scores']['average'][2]:.4f}, mean skills {ch['counts']['mean']:.1f}")
    t = None
    if test:
        t = selection_test(ctx, dev)
        print(f"test: {t['setting']} F1 {t['test']['scores']['average'][2]:.4f} | top-7 "
              f"{t['top7_test']['scores']['average'][2]:.4f}")
    elif (ROOT / st["test_results"]).exists():
        t = json.loads((ROOT / st["test_results"]).read_text(encoding="utf-8"))
    selection_report(cfg, dev, t)
    print(f"report -> {st['report']}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="write tuned weights to config and regenerate the table")
    ap.add_argument("--test", action="store_true", help="score the test set once (after --apply)")
    ap.add_argument("--selection", action="store_true", help="Sprint 6: tune the skill selection rule on dev")
    ap.add_argument("--selection-test", action="store_true",
                    help="Sprint 6: score mapping.selection on test once (after choosing it)")
    args = ap.parse_args()
    cfg = load_config()
    if args.selection or args.selection_test:
        if args.apply or args.test:
            ap.error("--selection/--selection-test cannot be combined with --apply/--test")
        return main_selection(cfg, args.selection_test)
    tu = cfg["mapping"]["tune"]
    ctx = Ctx(cfg)
    res = dev_run(ctx)
    (ROOT / tu["dev_results"]).write_text(json.dumps(res, indent=2, default=float), encoding="utf-8")
    ch = res["chosen"]
    print(f"chosen: semantic {ch['semantic']:g} / prior {ch['prior']:g}, top-{ch['n']}: dev F1 {ch['f1']:.3f} "
          f"(P {ch['precision']:.3f}, R {ch['recall']:.3f})")
    print(f"v0 reproduced: {res['v0']['reproduced']} (dev {res['v0']['dev_abhi_path']['micro_f1']:.3f}, "
          f"best n {res['v0']['dev_best_n']})")
    print(pd.DataFrame(res["ablations"]).round(3).to_string(index=False))
    print("oracle dev average P/R/F1:", [round(x, 3) for x in res["oracle_dev"]["average"]],
          "| pipeline:", [round(x, 3) for x in res["pipeline_dev"]["average"]])
    if args.apply:
        apply(cfg, res)
    test = None
    if args.test:
        test = test_run(ctx, res)
        print("test average:", {k: round(v, 3) for k, v in test["tuned_average"].items()},
              "| human", round(test["human_agreement_test"], 3), "| v0", round(test["v0"]["test_f1"], 3))
    elif (ROOT / tu["test_results"]).exists():
        test = json.loads((ROOT / tu["test_results"]).read_text(encoding="utf-8"))
    report(cfg, res, test)
    print(f"report -> {tu['report']}")


if __name__ == "__main__":
    main()
