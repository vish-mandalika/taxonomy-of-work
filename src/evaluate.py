"""Score an extractor against the hand-labeled gold set (precision / recall / F1).

  python -m src.evaluate --extractor rules --prompt-version rules-v1
  python -m src.evaluate --extractor llm --prompt-version v1
  python -m src.evaluate --extractor llm --prompt-version v1 --sim embed
  python -m src.evaluate --agreement          # labeler agreement on overlap postings

Gold labels: data/gold/labels.csv with columns posting_id, labeler, text.
For overlap postings, add the agreed version under labeler = "final".
"""
import argparse
import csv
import re
from collections import defaultdict
from difflib import SequenceMatcher
from pathlib import Path


def norm(s):
    s = re.sub(r"[^a-z0-9+#. ]", " ", s.lower())
    return " ".join(s.split())


def fuzzy_sim(a, b):
    a, b = norm(a), norm(b)
    ta, tb = set(a.split()), set(b.split())
    jac = len(ta & tb) / len(ta | tb) if ta | tb else 0.0
    return max(jac, SequenceMatcher(None, a, b).ratio())


def make_embed_sim(texts):
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer("all-MiniLM-L6-v2")
    uniq = list(set(texts))
    vecs = dict(zip(uniq, model.encode(uniq, normalize_embeddings=True)))
    return lambda a, b: float(vecs[a] @ vecs[b])


def match(pred, gold, sim, thr):
    """Greedy one-to-one matching, best pairs first."""
    pairs = sorted(((sim(p, g), i, j) for i, p in enumerate(pred) for j, g in enumerate(gold)),
                   reverse=True)
    used_p, used_g, matches = set(), set(), []
    for score, i, j in pairs:
        if score < thr:
            break
        if i not in used_p and j not in used_g:
            used_p.add(i)
            used_g.add(j)
            matches.append((pred[i], gold[j], score))
    fps = [p for i, p in enumerate(pred) if i not in used_p]
    fns = [g for j, g in enumerate(gold) if j not in used_g]
    return matches, fps, fns


def prf(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return p, r, f


def load_labels(path):
    by_post = defaultdict(lambda: defaultdict(list))
    with open(path, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["text"].strip():
                by_post[row["posting_id"]][row["labeler"].strip()].append(row["text"].strip())
    return by_post


def gold_set(by_post):
    gold = {}
    for pid, labelers in by_post.items():
        if "final" in labelers:
            gold[pid] = labelers["final"]
        else:
            if len(labelers) > 1:
                print(f"  warning: {pid} has several labelers and no 'final'; using {sorted(labelers)[0]}")
            gold[pid] = labelers[sorted(labelers)[0]]
    return gold


def load_predictions(args, cfg, posting_ids):
    preds = defaultdict(list)
    if args.pred_csv:
        with open(args.pred_csv, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                preds[row["posting_id"]].append(row["text"])
        return preds
    from .db import connect
    con = connect(cfg)
    rows = con.execute(
        """SELECT posting_id, text FROM statements
           WHERE kind = ? AND extractor = ? AND prompt_version = ? AND list_contains(?, posting_id)""",
        [cfg["kind"], args.extractor, args.prompt_version, list(posting_ids)]).fetchall()
    for pid, text in rows:
        preds[pid].append(text)
    return preds


def run_agreement(by_post, sim, thr):
    scores = []
    for pid, labelers in by_post.items():
        names = sorted(n for n in labelers if n != "final")
        for a in range(len(names)):
            for b in range(a + 1, len(names)):
                m, fp, fn = match(labelers[names[a]], labelers[names[b]], sim, thr)
                scores.append(prf(len(m), len(fp), len(fn))[2])
    if not scores:
        print("No postings labeled by 2+ people yet.")
        return
    print(f"Labeler agreement (mean pairwise F1) over {len(scores)} pairs: {sum(scores)/len(scores):.3f}")


def main():
    from .config import load_config

    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--labels", default="data/gold/labels.csv")
    ap.add_argument("--extractor", default="llm")
    ap.add_argument("--prompt-version")
    ap.add_argument("--pred-csv", help="score predictions from a CSV instead of the database")
    ap.add_argument("--sim", choices=["fuzzy", "embed"], default="fuzzy")
    ap.add_argument("--agreement", action="store_true")
    args = ap.parse_args()

    cfg = load_config(args.config)
    by_post = load_labels(args.labels)
    thr = cfg["eval"]["embed_threshold" if args.sim == "embed" else "fuzzy_threshold"]
    all_texts = [t for labs in by_post.values() for ts in labs.values() for t in ts]

    if args.agreement:
        sim = make_embed_sim(all_texts) if args.sim == "embed" else fuzzy_sim
        run_agreement(by_post, sim, thr)
        return

    args.prompt_version = args.prompt_version or cfg["prompt_version"]
    gold = gold_set(by_post)
    preds = load_predictions(args, cfg, gold.keys())
    sim = (make_embed_sim(all_texts + [t for ts in preds.values() for t in ts])
           if args.sim == "embed" else fuzzy_sim)

    tp = fp = fn = 0
    detail = []
    for pid, g in gold.items():
        m, fps, fns = match(preds.get(pid, []), g, sim, thr)
        tp, fp, fn = tp + len(m), fp + len(fps), fn + len(fns)
        detail += [(pid, "TP", p, gg, f"{s:.2f}") for p, gg, s in m]
        detail += [(pid, "FP", p, "", "") for p in fps]
        detail += [(pid, "FN", "", gg, "") for gg in fns]

    p, r, f = prf(tp, fp, fn)
    label = f"{args.extractor}/{args.prompt_version}"
    print(f"{label}: postings={len(gold)}  TP={tp} FP={fp} FN={fn}")
    print(f"precision={p:.3f}  recall={r:.3f}  F1={f:.3f}  (sim={args.sim}, threshold={thr})")

    out = Path("reports") / f"eval_{args.extractor}_{args.prompt_version}_{args.sim}.csv"
    out.parent.mkdir(exist_ok=True)
    with open(out, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["posting_id", "type", "predicted", "gold", "score"])
        w.writerows(detail)
    print(f"Match details for error analysis -> {out}")


if __name__ == "__main__":
    main()
