"""Initiative -> tasks: the LLM splits an initiative into activities, each matched to a leaf.

  python -m src.initiatives.map_tasks            # all 30 initiatives (LLM calls cached)
  python -m src.initiatives.map_tasks --tune     # also re-tune the threshold on the dev split

Steps:
  1. Decompose: the LLM (config.yaml llm:, cached in data/llm_cache) rewrites the initiative as
     4-8 activities phrased like job-posting task statements.
  2. Match: each activity is embedded with the taxonomy's model (all-MiniLM-L6-v2) and scored
     against the 46 leaves by one of three matchers:
       centroid    cosine to the leaf centroid (demo/data/taxonomy.json)
       statements  mean cosine of the 3 most similar real statements of each leaf
                   (demo/data/statement_emb.npy), so a leaf's sub-themes are not averaged away
       llm_pick    the statements matcher's top 5 leaves, then the LLM picks the 0-2 that
                   describe the same work (one cached call per initiative)
     For the two embedding matchers, the best leaf is kept if its score >= threshold, and the
     runner-up too if within `second_margin` of the best.
  3. An initiative's tasks = the union of its activities' leaves, scored by the best match.
     049 ("Perform other duties as assigned") is never returned.

Each matcher's threshold/margin is tuned on the 10 dev initiatives only, and the matcher with
the best dev F1 is used (`--tune`). Gold labels, in order of preference: data/initiatives/gold.csv
(adjudicated); else each labeler's sheet separately (F1 averaged over labelers); else the draft
author_key.csv. Choices are stored in reports/sprint5_task_params.json; the
test initiatives are never used for tuning or for choosing the matcher.

Writes demo/data/initiative_activities.csv (the chosen matcher: every activity with its top-5
leaves and whether each was picked), demo/data/initiative_tasks.csv (initiative_id, task_id,
score, activities) and reports/sprint5_task_variants.csv (all matchers' predictions, for the
evaluation).
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from src.config import load_config
from src.initiatives import common as c

TAXONOMY = Path("demo/data/taxonomy.json")
ACTIVITIES = Path("demo/data/initiative_activities.csv")
TASKS = Path("demo/data/initiative_tasks.csv")
VARIANTS = Path("reports/sprint5_task_variants.csv")
STATEMENT_EMB = Path("demo/data/statement_emb.npy")
STATEMENTS = Path("demo/data/statements.csv.gz")
MATCHERS = ["centroid", "statements", "llm_pick"]
TOP_STATEMENTS = 3
PARAMS = Path("reports/sprint5_task_params.json")
GOLD = c.DIR / "gold.csv"          # adjudicated: initiative_id, tasks, skills
EXCLUDE = {"049"}
PROMPT_VERSION = "initiative-decompose-v1"
PICK_VERSION = "task-pick-v1"

SYSTEM = """You help map business initiatives of US federal agencies to a taxonomy of work tasks.
Break the initiative into the concrete work activities that staff would perform to deliver it.

Rules:
- Return 4 to 8 activities. Cover every part of the initiative; don't invent work it doesn't imply.
- Write each activity like a duty statement in a federal job posting: start with a verb, 6-20 words,
  one activity per item, e.g. "Install and maintain overhead electrical distribution lines".
- Describe the work, not the goal or outcome ("reduce readmissions" is a goal, "develop discharge
  plans for patients" is work).
- Use generic wording: no agency names, acronyms, places or numbers."""

SCHEMA = {
    "type": "object",
    "properties": {"activities": {"type": "array", "items": {"type": "string"},
                                  "minItems": 4, "maxItems": 8}},
    "required": ["activities"],
}


# ---------- taxonomy + embeddings ----------

def load_taxonomy():
    d = json.loads(TAXONOMY.read_text(encoding="utf-8"))
    leaves = pd.DataFrame(d["leaves"])
    cen = np.array(leaves.centroid.tolist(), dtype=np.float32)
    return d, leaves, cen


def load_statements():
    meta = pd.read_csv(STATEMENTS, dtype={"leaf": str})
    return meta, np.load(STATEMENT_EMB).astype(np.float32)


_MODEL = {}


def embed(texts, model_name):
    if model_name not in _MODEL:
        from sentence_transformers import SentenceTransformer
        _MODEL[model_name] = SentenceTransformer(model_name)
    return _MODEL[model_name].encode(list(texts), normalize_embeddings=True)


# ---------- step 1: decompose ----------

def make_client(cfg):
    from src.llm_client import LLMClient
    return LLMClient({**cfg, "sprint": "sprint5"})


def decompose(client, text):
    user = f"Prompt version: {PROMPT_VERSION}\n\nInitiative:\n{text.strip()}"
    out = client.extract_json(SYSTEM, user, "activities", SCHEMA)
    acts = [a.strip() for a in out.get("activities", []) if a and a.strip()]
    return acts[:8]


# ---------- step 2-3: match ----------

def leaf_scores(act_emb, matcher, leaves, cen, stmts):
    """(n_activities, 46) score matrix."""
    if matcher == "centroid":
        return act_emb @ cen.T
    meta, emb = stmts
    sims = act_emb @ emb.T
    out = np.full((len(act_emb), len(leaves)), -1.0, dtype=np.float32)
    for j, lid in enumerate(leaves.id):
        cols = np.flatnonzero(meta.leaf.to_numpy() == lid)
        top = np.sort(sims[:, cols], axis=1)[:, -TOP_STATEMENTS:]
        out[:, j] = top.mean(axis=1)
    return out


def match_activities(acts, leaves, cen, stmts, model_name, matcher, top=5):
    """One row per (activity, rank) with the top leaves by score, excluding EXCLUDE."""
    sims = leaf_scores(embed(acts, model_name), matcher, leaves, cen, stmts)
    ok = ~leaves.id.isin(EXCLUDE).to_numpy()
    rows = []
    for i, act in enumerate(acts):
        s = np.where(ok, sims[i], -1)
        for rank, j in enumerate(np.argsort(-s)[:top], 1):
            rows.append({"activity_no": i + 1, "activity": act, "rank": rank,
                         "task_id": leaves.id[j], "similarity": round(float(s[j]), 4)})
    return pd.DataFrame(rows)


PICK_SYSTEM = """You map work activities to a fixed taxonomy of job tasks.
For each activity you get up to 5 candidate tasks (id: name - description). Pick the candidates
that describe the same kind of work as the activity: usually 1, at most 2. Pick none if no
candidate is a good fit; a weak or generic match is worse than none. Use only the given ids."""

PICK_SCHEMA = {
    "type": "object",
    "properties": {"picks": {"type": "array", "items": {
        "type": "object",
        "properties": {"activity_no": {"type": "integer"},
                       "task_ids": {"type": "array", "items": {"type": "string"}}},
        "required": ["activity_no", "task_ids"]}}},
    "required": ["picks"],
}


def llm_pick(client, initiative, matches, leaves):
    """Mark each candidate row picked=True/False using one LLM call for the initiative."""
    info = leaves.set_index("id")
    blocks = []
    for no, g in matches.groupby("activity_no"):
        cands = "\n".join(f"  {t}: {info.loc[t, 'name']} - {info.loc[t, 'description']}"
                           for t in g.sort_values("rank").task_id)
        blocks.append(f"Activity {no}: {g.activity.iloc[0]}\n{cands}")
    user = (f"Prompt version: {PICK_VERSION}\n\nInitiative: {initiative.strip()}\n\n"
            + "\n\n".join(blocks))
    out = client.extract_json(PICK_SYSTEM, user, "picks", PICK_SCHEMA)
    chosen = {(int(p["activity_no"]), str(t).strip().zfill(3))
              for p in out.get("picks", []) for t in p.get("task_ids", [])[:2]}
    return matches.assign(picked=[(r.activity_no, r.task_id) in chosen
                                  for r in matches.itertuples()])


def select_tasks(matches, threshold, second_margin=None):
    """Initiative tasks from its activity matches: {task_id: (score, [activity_no])}.
    Rows with a `picked` column (llm_pick) are taken as picked; the params are ignored."""
    picked = {}
    if "picked" in matches:
        for r in matches[matches.picked].itertuples():
            score, acts = picked.get(r.task_id, (0.0, []))
            picked[r.task_id] = (max(score, r.similarity), acts + [int(r.activity_no)])
        return picked
    for _, g in matches.groupby("activity_no"):
        g = g.sort_values("rank")
        best = g.iloc[0]
        keep = [best] if best.similarity >= threshold else []
        if keep and second_margin is not None and len(g) > 1:
            nxt = g.iloc[1]
            if best.similarity - nxt.similarity <= second_margin and nxt.similarity >= threshold:
                keep.append(nxt)
        for r in keep:
            score, acts = picked.get(r.task_id, (0.0, []))
            picked[r.task_id] = (max(score, r.similarity), acts + [int(r.activity_no)])
    return picked


def tasks_table(all_matches, params):
    rows = []
    for iid, m in all_matches.groupby("initiative_id"):
        for tid, (score, acts) in select_tasks(m, **params).items():
            rows.append({"initiative_id": iid, "task_id": tid, "score": round(score, 4),
                         "activities": ";".join(map(str, acts))})
    return pd.DataFrame(rows, columns=["initiative_id", "task_id", "score", "activities"])


# ---------- gold + tuning ----------

def load_golds(level="tasks"):
    """({gold_name: {initiative_id: set}}, description). Adjudicated gold.csv wins; else every
    fully labeled sheet is its own gold (scores are averaged over them); else the draft key."""
    col = {"tasks": 0, "skills": 1}[level]
    if GOLD.exists():
        g = c.read_csv(GOLD)
        parse = c.task_ids if level == "tasks" else c.split_list
        return {"adjudicated": {r.initiative_id: set(parse(getattr(r, level)))
                                for r in g.itertuples()}}, str(GOLD)
    labels = c.load_label_sets()
    if len(labels) >= 2:
        names = " & ".join(n.replace("_", " ") for n in labels)
        return ({n: {i: v[col] for i, v in d.items()} for n, d in labels.items()},
                f"labelers {names}, scored separately and averaged (not adjudicated)")
    k = c.read_csv(c.AUTHOR_KEY)
    key = "expected_tasks" if level == "tasks" else "expected_skills"
    parse = c.task_ids if level == "tasks" else c.split_list
    return ({"draft key": {r.initiative_id: set(parse(getattr(r, key))) for r in k.itertuples()}},
            f"{c.AUTHOR_KEY} (provisional: draft key)")


def load_gold():
    """Back-compat: the first gold set and the description."""
    golds, source = load_golds()
    return next(iter(golds.values())), source


def micro_prf(pred, gold, ids):
    tp = sum(len(pred.get(i, set()) & gold[i]) for i in ids)
    n_pred = sum(len(pred.get(i, set())) for i in ids)
    n_gold = sum(len(gold[i]) for i in ids)
    p = tp / n_pred if n_pred else 0.0
    r = tp / n_gold if n_gold else 0.0
    return p, r, (2 * p * r / (p + r) if p + r else 0.0)


def mean_prf(pred, golds, ids):
    """micro P/R/F1 against each gold set, averaged over the gold sets."""
    scores = [micro_prf(pred, g, ids) for g in golds.values()]
    return tuple(float(np.mean([x[k] for x in scores])) for k in range(3))


def as_sets(table):
    return {i: set(g.task_id) for i, g in table.groupby("initiative_id")}


def tune(all_matches, golds, dev_ids):
    grid = []
    for th in np.arange(0.25, 0.601, 0.025):
        for margin in [None, 0.02, 0.04, 0.06]:
            params = {"threshold": round(float(th), 3), "second_margin": margin}
            p, r, f = mean_prf(as_sets(tasks_table(all_matches, params)), golds, dev_ids)
            grid.append({**params, "precision": p, "recall": r, "f1": f})
    grid = pd.DataFrame(grid)
    # best F1; ties -> fewer extra picks (no margin), then higher threshold (more precise)
    grid["_m"] = grid.second_margin.fillna(-1)
    best = grid.sort_values(["f1", "_m", "threshold"], ascending=[False, True, False]).iloc[0]
    margin = None if pd.isna(best.second_margin) else float(best.second_margin)
    return {"threshold": float(best.threshold), "second_margin": margin}, grid.drop(columns="_m")


# ---------- main ----------

def map_initiative(client, text, d, leaves, cen, stmts, matcher):
    """Activities + candidate rows for one initiative (used by run() and the demo app)."""
    acts = decompose(client, text)
    base = "centroid" if matcher == "centroid" else "statements"
    m = match_activities(acts, leaves, cen, stmts, d["embedding_model"], base)
    if matcher == "llm_pick":
        m = llm_pick(client, text, m, leaves)
    return m


def run(tune_params=False):
    cfg = load_config()
    d, leaves, cen = load_taxonomy()
    stmts = load_statements()
    inits = c.load_initiatives()
    client = make_client(cfg)

    by_matcher = {}
    for matcher in MATCHERS:
        parts = []
        for r in inits.itertuples():
            m = map_initiative(client, r.description, d, leaves, cen, stmts, matcher)
            m.insert(0, "initiative_id", r.initiative_id)
            parts.append(m)
        by_matcher[matcher] = pd.concat(parts, ignore_index=True)
    print(f"LLM: {client.api_calls} API calls, {client.cache_hits} cached "
          f"({cfg['llm']['provider']} {cfg['llm']['model']})")

    if tune_params or not PARAMS.exists():
        golds, source = load_golds()
        dev_ids = list(inits[inits.split == "dev"].initiative_id)
        tuned, grids = {}, []
        for matcher, m in by_matcher.items():
            if matcher == "llm_pick":
                params = {"threshold": None, "second_margin": None}
                p, r, f = mean_prf(as_sets(tasks_table(m, params)), golds, dev_ids)
                grid = pd.DataFrame([{**params, "precision": p, "recall": r, "f1": f}])
            else:
                params, grid = tune(m, golds, dev_ids)
            grids.append(grid.assign(matcher=matcher))
            best = grid.sort_values("f1", ascending=False).iloc[0]
            tuned[matcher] = {**params, "dev_f1": round(float(best.f1), 4)}
        pd.concat(grids).to_csv("reports/sprint5_task_tuning.csv", index=False)
        chosen = max(MATCHERS, key=lambda k: tuned[k]["dev_f1"])
        PARAMS.write_text(json.dumps({
            "matcher": chosen, "matchers": tuned, "tuned_on": "dev (10 initiatives)",
            "gold": source, "prompt_versions": [PROMPT_VERSION, PICK_VERSION],
            "llm": f"{cfg['llm']['provider']}:{cfg['llm']['model']}"}, indent=2))
        print(f"tuned on dev against {source}:")
        for k, v in tuned.items():
            print(f"  {k:<11} dev F1 {v['dev_f1']:.3f}  {v}")
        print(f"chosen matcher: {chosen}")
    saved = json.loads(PARAMS.read_text(encoding="utf-8"))

    variants = []
    for matcher, m in by_matcher.items():
        p = saved["matchers"][matcher]
        t = tasks_table(m, {"threshold": p["threshold"], "second_margin": p["second_margin"]})
        variants.append(t.assign(matcher=matcher))
    variants = pd.concat(variants, ignore_index=True)
    variants.to_csv(VARIANTS, index=False)

    chosen = saved["matcher"]
    by_matcher[chosen].to_csv(ACTIVITIES, index=False)
    table = variants[variants.matcher == chosen].drop(columns="matcher")
    table.to_csv(TASKS, index=False)
    print(f"wrote {ACTIVITIES}, {TASKS} ({len(table)} initiative-task links, {chosen}) "
          f"and {VARIANTS}")
    return by_matcher, table


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--tune", action="store_true")
    run(ap.parse_args().tune)
