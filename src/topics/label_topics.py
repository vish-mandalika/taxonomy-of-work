"""Sprint 4: name and describe every persistent leaf topic (LLM draft -> human check -> database).

  python -m src.topics.label_topics            # LLM drafts for the persistent topics
  python -m src.topics.label_topics --apply    # write reviewed names into the topics table

Topics come from the persistent_topics view for topics.labels.run (the seed-stability run),
and examples from its CORE members in persistent_membership. Fallback members are counted
but not shown to the LLM, so names describe the stable core.

Step 1 (draft) reads the database read-only and writes topics.labels.report: one row per topic
with keywords (agency stoplist applied), example statements, the LLM's name, description and
quality flag (clean / mixed / vague), and empty human_* columns. Statements are shown to the
LLM with agency names replaced by "[agency]". LLM calls go through src.llm_client (cached,
tokens logged as sprint4), so re-runs are free.

Step 2 (you): fill human_verdict for every topic (clean / mixed / vague), and put a corrected
name/description in human_name / human_description only where the LLM's is wrong.
Re-running step 1 keeps everything in the human_* columns.

Step 3 (--apply): writes name = human_name or llm_name, description = human_description or
llm_description into topics (so persistent_topics shows them). If topics.labels.parent_report
exists, it also names the 3 provisional leaves and the hierarchy parents, and refreshes the
leaf names in topic_nodes (every row there needs confirmed = yes). Refuses while any human_verdict
is empty, unless --allow-unreviewed. The c-TF-IDF keywords stay in the CSV.
"""
import argparse

import numpy as np
import pandas as pd

from src.config import load_config
from src.topics.agency import agency_shares, has_agency, mask, name_keywords
from src.topics.common import ROOT, load_units

PROMPT_VERSION = "topic-labels-v1"
N_CLOSEST, N_RANDOM = 8, 4
HUMAN_COLS = ["human_verdict", "human_name", "human_description", "human_note"]
# --apply writes names/descriptions with these characters replaced (the CSVs keep the originals)
DB_TEXT_MAP = str.maketrans({"\u2010": "-", "\u2011": "-",    # hyphen, non-breaking hyphen
                             "\u00a0": " ", "\u202f": " "})   # no-break space, narrow no-break space


def db_text(s):
    return s.translate(DB_TEXT_MAP) if isinstance(s, str) else s

SYSTEM = """You label clusters of task statements extracted from U.S. federal job postings. Each cluster \
becomes a leaf in a taxonomy of work activities, at roughly the detail of O*NET Detailed Work Activities.

Given the cluster's keywords and sample statements, return:
- name: 3 to 7 words, starting with a verb, naming the shared work activity in plain language \
(e.g. "Audit financial records and accounts", "Configure and maintain network systems"). Describe WHAT is \
done, never WHO the employer is: no agency, department, military branch or program names. "[agency]" marks \
an employer name that was removed; ignore it.
- description: one sentence of 15 to 35 words on what the activity involves and its typical objects or outputs.
- quality: "clean" if the statements share one activity; "mixed" if they fall into two or more distinct \
activities; "vague" if they are generic or role-like ("serve as an expert", "perform other duties") with no \
clear shared activity.
- activities: when mixed, the 2 to 4 distinct activities as short verb phrases; otherwise an empty list.
- reason: at most 25 words explaining the quality call.
If the cluster is mixed, name its most common activity."""

SCHEMA = {
    "type": "object",
    "properties": {
        "name": {"type": "string"},
        "description": {"type": "string"},
        "quality": {"type": "string", "enum": ["clean", "mixed", "vague"]},
        "activities": {"type": "array", "items": {"type": "string"}},
        "reason": {"type": "string"},
    },
    "required": ["name", "description", "quality", "activities", "reason"],
}


def label_cfg(cfg):
    lab = cfg["topics"].get("labels") or {}
    if not lab.get("run"):
        raise SystemExit("set topics.labels.run in config.yaml (the seed-stability run to name)")
    return lab["run"], ROOT / lab.get("report", "reports/sprint4_topic_labels.csv")


def build_prompt(keywords, size, closest, others):
    lines = [f"Keywords: {', '.join(keywords)}", f"Cluster size: {size} statements", "",
             "Statements closest to the cluster centre:"]
    lines += [f"{i}. {s}" for i, s in enumerate(closest, 1)]
    if others:
        lines += ["", "Other randomly chosen members:"] + [f"- {s}" for s in others]
    return "\n".join(lines)


def clean_result(r):
    quality = str(r.get("quality", "")).strip().lower()
    return {"llm_name": " ".join(str(r.get("name", "")).split()).rstrip("."),
            "llm_description": " ".join(str(r.get("description", "")).split()),
            "llm_quality": quality if quality in ("clean", "mixed", "vague") else "vague",
            "llm_activities": "; ".join(str(a).strip() for a in r.get("activities") or [] if str(a).strip()),
            "llm_reason": " ".join(str(r.get("reason", "")).split())}


def load_topics(con, cfg, run_id):
    """Persistent topics of the run, plus per-unit core labels (-1 = not a core member)."""
    names = {r[0] for r in con.execute("SELECT table_name FROM information_schema.tables").fetchall()}
    if not {"persistent_topics", "persistent_membership"} <= names:
        raise SystemExit("persistent_topics / persistent_membership views missing: run "
                         "src.topics.seed_stability and src.topics.fallback first (or get the updated DB)")
    topics = con.execute("""SELECT topic_id, size, name, centroid, persistence FROM persistent_topics
                            WHERE run_id = ? ORDER BY topic_id""", [run_id]).df()
    if topics.empty:
        raise SystemExit(f"no persistent topics for run {run_id}")
    mem = con.execute("""SELECT statement_id, topic_id, membership FROM persistent_membership
                         WHERE run_id = ?""", [run_id]).df()
    units = load_units(con, cfg, embedded_only=True)
    idx = {t: i for i, t in enumerate(topics.topic_id)}
    core_rows = mem[mem.membership == "core"]
    core = dict(zip(core_rows.statement_id, core_rows.topic_id))
    labels = np.array([idx.get(core.get(c[0]), -1) for c in units.copies])
    count = lambda rows: rows.groupby("topic_id").size().reindex(topics.topic_id).fillna(0).astype(int).values
    topics["core_statements"] = count(core_rows)
    topics["fallback_statements"] = count(mem[mem.membership == "fallback"])
    return topics, units, labels


def topic_inputs(topics, units, labels, cfg, seed=42):
    """Per topic: stoplisted keywords, closest-to-centroid + random core texts."""
    kw = name_keywords(units.texts, labels, max(cfg["topics"]["top_keywords"], 8), cfg)
    shares = agency_shares(units.texts, labels, cfg)
    rng = np.random.default_rng(seed)
    out = []
    for c, t in enumerate(topics.itertuples()):
        members = np.where(labels == c)[0]
        C = np.asarray(t.centroid, dtype=np.float32)
        order = members[np.argsort(-(units.X[members] @ C))]
        close, rest = order[:N_CLOSEST], order[N_CLOSEST:]
        rand = rng.choice(rest, min(N_RANDOM, len(rest)), replace=False) if len(rest) else []
        out.append({"topic_id": t.topic_id, "size": int(t.size), "unique_texts": len(members),
                    "keywords": kw[c], "agency_share": round(shares.get(c, {}).get("agency_share", 0.0), 2),
                    "closest": [units.texts[i] for i in close], "random": [units.texts[i] for i in rand]})
    return out


def draft(args, cfg):
    import duckdb

    from src.llm_client import LLMClient

    run_id, out = label_cfg(cfg)
    con = duckdb.connect(cfg["db_path"], read_only=True)
    topics, units, labels = load_topics(con, cfg, run_id)
    con.close()

    # token log label, plus an optional LLM override for this step only (topics.labels.llm)
    cfg = {**cfg, "sprint": "sprint4", "llm": {**cfg["llm"], **(cfg["topics"]["labels"].get("llm") or {})}}
    print(f"LLM: {cfg['llm']['provider']} / {cfg['llm']['model']}")
    client = LLMClient(cfg)
    rows = []
    for t, info in zip(topics.itertuples(), topic_inputs(topics, units, labels, cfg)):
        # The LLM sees keywords without any agency term (built-in lists too, not just the config
        # stoplist); the CSV keeps the team-stoplist keywords.
        llm_kw = [k for k in info["keywords"] if not (has_agency(k, cfg) or has_agency(k.upper(), cfg))]
        prompt = build_prompt(llm_kw, info["size"], [mask(s, cfg, "[agency]") for s in info["closest"]],
                              [mask(s, cfg, "[agency]") for s in info["random"]])
        try:
            res = clean_result(client.extract_json(SYSTEM, prompt, "label_topic", SCHEMA))
        except Exception as e:  # keep going; the row shows the failure
            print(f"  {t.topic_id}: {type(e).__name__}: {e}")
            res = {"llm_name": "", "llm_description": "", "llm_quality": "", "llm_activities": "",
                   "llm_reason": f"LLM failed: {type(e).__name__}"}
        rows.append({"topic_id": t.topic_id, "size": int(t.size), "core_statements": int(t.core_statements),
                     "fallback_statements": int(t.fallback_statements),
                     "persistence": round(float(t.persistence), 2), "unique_texts": info["unique_texts"],
                     "keywords_sprint3": t.name,
                     "keywords": ", ".join(info["keywords"][:cfg["topics"]["top_keywords"]]), **res,
                     "name_mentions_agency": has_agency(res["llm_name"], cfg),
                     "agency_share": info["agency_share"],
                     **{f"example_{i + 1}": s for i, s in enumerate(info["closest"][:5])},
                     "prompt_version": PROMPT_VERSION, "model": cfg["llm"]["model"],
                     **{c: "" for c in HUMAN_COLS}})
        print(f"  {t.topic_id.split(':')[-1]} [{res['llm_quality']:5s}] {res['llm_name']}")
    df = pd.DataFrame(rows)

    if out.exists():  # keep the human review from an earlier run
        old = pd.read_csv(out, encoding="utf-8-sig", dtype=str, keep_default_na=False)
        keep = old.set_index("topic_id")[[c for c in HUMAN_COLS if c in old.columns]]
        for c in keep.columns:
            df[c] = df["topic_id"].map(keep[c]).fillna("")
    df.to_csv(out, index=False, encoding="utf-8-sig")
    print(f"\n{len(df)} topics: {client.api_calls} API calls, {client.cache_hits} cached. Quality: "
          + ", ".join(f"{k}={v}" for k, v in df["llm_quality"].value_counts().items())
          + f"\n-> {out}\nNext: fill human_verdict (and human_name/human_description where needed), "
            f"then python -m src.topics.label_topics --apply")


def apply(args, cfg):
    import duckdb

    run_id, path = label_cfg(cfg)
    df = pd.read_csv(path, encoding="utf-8-sig", dtype=str, keep_default_na=False)
    verdict = df["human_verdict"].str.strip().str.lower()
    bad = df[~verdict.isin(["clean", "mixed", "vague"])]
    if len(bad) and not args.allow_unreviewed:
        raise SystemExit(f"{len(bad)} of {len(df)} topics have no valid human_verdict (clean/mixed/vague), "
                         f"e.g. {', '.join(bad.topic_id.head(3))}. Review them or pass --allow-unreviewed.")
    pick = lambda h, l: np.where(df[h].str.strip() != "", df[h].str.strip(), df[l].str.strip())
    df["final_name"], df["final_description"] = pick("human_name", "llm_name"), pick("human_description", "llm_description")
    df[["final_name", "final_description"]] = df[["final_name", "final_description"]].map(db_text)
    empty = df[df.final_name == ""]
    if len(empty):
        raise SystemExit(f"{len(empty)} topics have no name at all: {', '.join(empty.topic_id.head(5))}")
    con = duckdb.connect(cfg["db_path"])
    known = {r[0] for r in con.execute("SELECT topic_id FROM persistent_topics WHERE run_id = ?", [run_id]).fetchall()}
    if set(df.topic_id) != known:
        raise SystemExit(f"CSV topics don't match persistent_topics for {run_id} (stale CSV?): "
                         f"{len(set(df.topic_id) - known)} extra, {len(known - set(df.topic_id))} missing")
    parents = load_parent_labels(cfg, args)
    con.execute("BEGIN")
    for r in df.itertuples():
        con.execute("UPDATE topics SET name = ?, description = ? WHERE topic_id = ?",
                    [r.final_name, r.final_description, r.topic_id])
    n_nodes = 0
    if parents is not None:
        has_nodes = con.execute("SELECT count(*) FROM information_schema.tables "
                                "WHERE table_name = 'topic_nodes'").fetchone()[0]
        if not has_nodes:
            raise SystemExit("parent labels given but no topic_nodes table: run src.topics.hierarchy first")
        for r in parents[parents.level == "1"].itertuples():   # provisional leaves are topics too
            con.execute("UPDATE topics SET name = ?, description = ? WHERE topic_id = ?",
                        [r.final_name, r.final_description, r.node_id])
        # leaves in the hierarchy copy topics.name; parents take the reviewed parent names
        con.execute("""UPDATE topic_nodes SET name = t.name FROM topics t
                       WHERE topic_nodes.level = 1 AND topic_nodes.topic_id = t.topic_id""")
        for r in parents[parents.level != "1"].itertuples():
            con.execute("UPDATE topic_nodes SET name = ? WHERE node_id = ?", [r.final_name, r.node_id])
        n_nodes = con.execute("SELECT count(*) FROM topic_nodes").fetchone()[0]
    con.execute("COMMIT")
    con.close()
    print(f"Wrote {len(df)} names/descriptions to topics ({len(bad)} unreviewed). Verdicts: "
          + ", ".join(f"{k}={v}" for k, v in verdict[verdict != ""].value_counts().items()))
    if parents is not None:
        print(f"Hierarchy: {len(parents)} parent/provisional names applied; {n_nodes} topic_nodes rows refreshed")


def load_parent_labels(cfg, args):
    """Reviewed names for hierarchy parents and provisional leaves (topics.labels.parent_report),
    or None if that file doesn't exist. Each row needs confirmed = yes."""
    path = ROOT / (cfg["topics"].get("labels") or {}).get("parent_report", "reports/sprint4_parent_labels.csv")
    if not path.exists():
        return None
    p = pd.read_csv(path, encoding="utf-8-sig", dtype=str, keep_default_na=False)
    unconfirmed = p[p.confirmed.str.strip().str.lower() != "yes"]
    if len(unconfirmed) and not args.allow_unreviewed:
        raise SystemExit(f"{len(unconfirmed)} of {len(p)} rows in {path.name} are not confirmed (confirmed = yes), "
                         f"e.g. {', '.join(unconfirmed.short_id.head(3))}")
    p["final_name"] = np.where(p.human_name.str.strip() != "", p.human_name.str.strip(), p.proposed_name.str.strip())
    p["final_description"] = p.proposed_description.str.strip()
    p[["final_name", "final_description"]] = p[["final_name", "final_description"]].map(db_text)
    return p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--apply", action="store_true", help="write reviewed names into the topics table")
    ap.add_argument("--allow-unreviewed", action="store_true")
    args = ap.parse_args()
    cfg = load_config(args.config)
    (apply if args.apply else draft)(args, cfg)


if __name__ == "__main__":
    main()
