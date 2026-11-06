"""Shared pieces for Sprint 3 topic clustering.

Clustering units are unique statement texts (normalized: lowercased, punctuation
stripped, whitespace collapsed). Each unit carries one embedding, computed from the
normalized text, and the statement_ids of every copy.
"""
import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parents[2]


def text_key(text):
    """'Plan work; set priorities.' and 'plan work, set priorities' -> 'plan work set priorities'"""
    return " ".join(re.sub(r"[^\w\s]", " ", text.lower()).split())


def text_hash(text):
    return hashlib.sha256(text_key(text).encode("utf-8")).hexdigest()[:16]


def input_filter(cfg):
    """WHERE clause + params selecting the statements to cluster (topics.input)."""
    inp = cfg["topics"]["input"]
    return ("s.kind = ? AND s.extractor = ? AND s.prompt_version = ?",
            [inp["kind"], inp["extractor"], inp["prompt_version"]])


@dataclass
class Units:
    hashes: list      # text_hash per unit, sorted
    texts: list       # representative text per unit
    X: np.ndarray     # (n_units, dim) unit-length embeddings
    copies: list      # statement_ids per unit

    @property
    def weights(self):
        return np.array([len(c) for c in self.copies])


def load_units(con, cfg, embedded_only=False):
    """embedded_only=True skips statements with no embedding instead of failing. Use it to
    read an existing run (e.g. rules-v2 statements added later for the gold postings, which
    were never clustered); keep the default when (re)clustering."""
    where, params = input_filter(cfg)
    rows = con.execute(f"""
        SELECT e.text_hash, s.statement_id, s.text, e.embedding
        FROM statements s
        LEFT JOIN statement_embeddings e ON e.statement_id = s.statement_id AND e.model = ?
        WHERE {where}
        ORDER BY e.text_hash, s.statement_id""", [cfg["topics"]["model"], *params]).fetchall()
    missing = sum(r[0] is None for r in rows)
    if missing and embedded_only:
        print(f"  skipping {missing} statements with no embedding (not in the clustered set)")
        rows = [r for r in rows if r[0] is not None]
    elif missing:
        raise RuntimeError(f"{missing} statements have no embedding; run python -m src.topics.embed first")
    hashes, texts, vecs, copies = [], [], [], []
    for h, sid, text, emb in rows:
        if not hashes or hashes[-1] != h:
            hashes.append(h)
            texts.append(text)
            vecs.append(emb)
            copies.append([])
        copies[-1].append(sid)
    return Units(hashes, texts, np.asarray(vecs, dtype=np.float32), copies)


# ---------- run definitions ----------

def run_specs(cfg):
    """Every run in the sweep, each with a readable run_id built from its parameters."""
    t = cfg["topics"]
    umaps = [{"n_components": nc, "n_neighbors": nn}
             for nc in t["umap"]["n_components"] for nn in t["umap"]["n_neighbors"]]
    specs = []
    for u in umaps:
        for mcs in t["hdbscan"]["min_cluster_size"]:
            for ms in t["hdbscan"]["min_samples"]:
                specs.append({"method": "hdbscan", "space": "umap", "umap": u,
                              "min_cluster_size": mcs, "min_samples": ms})
    for space in t["kmeans"]["spaces"]:
        for u in (umaps if space == "umap" else [None]):
            for k in t["kmeans"]["k"]:
                specs.append({"method": "kmeans", "space": space, "umap": u, "k": k})
    for s in specs:
        s["run_id"] = make_run_id(cfg, s)
    return specs


def make_run_id(cfg, spec):
    space = "raw" if spec["space"] == "raw" else f"u{spec['umap']['n_components']}n{spec['umap']['n_neighbors']}"
    if spec["method"] == "hdbscan":
        ms = spec["min_samples"] if spec["min_samples"] is not None else "mcs"
        tail = f"mcs{spec['min_cluster_size']}_ms{ms}"
    else:
        tail = f"k{spec['k']}"
    return f"{cfg['topics']['input']['prompt_version']}_{spec['method']}_{space}_{tail}"


def spec_params(cfg, spec):
    """JSON-able parameters stored in topics.params."""
    t = cfg["topics"]
    p = {"input": t["input"], "model": t["model"], "dedupe": "unique normalized texts",
         "random_state": t["random_state"], "space": spec["space"]}
    if spec["umap"]:
        p["umap"] = {**spec["umap"], "min_dist": t["umap"]["min_dist"], "metric": t["umap"]["metric"]}
    if spec["method"] == "hdbscan":
        p.update(min_cluster_size=spec["min_cluster_size"], min_samples=spec["min_samples"],
                 cluster_selection_method=t["hdbscan"]["cluster_selection_method"])
    else:
        p.update(k=spec["k"], n_init=t["kmeans"]["n_init"],
                 reassign_to_raw_centroids=reassign_enabled(spec, cfg))
    return p


# ---------- fitting ----------

def umap_coords(X, cfg, umap_params, seed=None):
    """UMAP coordinates, cached on disk by input vectors + settings + seed."""
    t = cfg["topics"]
    seed = t["random_state"] if seed is None else seed
    settings = {**umap_params, "min_dist": t["umap"]["min_dist"], "metric": t["umap"]["metric"], "seed": seed}
    key = hashlib.sha256(X.tobytes() + json.dumps(settings, sort_keys=True).encode()).hexdigest()[:16]
    path = ROOT / t["cache_dir"] / f"umap_{key}.npy"
    if path.exists():
        return np.load(path)
    import umap
    Z = umap.UMAP(n_components=umap_params["n_components"], n_neighbors=umap_params["n_neighbors"],
                  min_dist=t["umap"]["min_dist"], metric=t["umap"]["metric"],
                  random_state=seed).fit_transform(X).astype(np.float32)
    path.parent.mkdir(parents=True, exist_ok=True)
    np.save(path, Z)
    return Z


def space_coords(spec, X, cfg, umap_seed=None):
    return X if spec["space"] == "raw" else umap_coords(X, cfg, spec["umap"], umap_seed)


def fit_hdbscan(Z, spec, cfg, prediction_data=False):
    import hdbscan
    return hdbscan.HDBSCAN(min_cluster_size=spec["min_cluster_size"], min_samples=spec["min_samples"],
                           cluster_selection_method=cfg["topics"]["hdbscan"]["cluster_selection_method"],
                           prediction_data=prediction_data).fit(Z)


def fit_kmeans(Z, spec, cfg, seed):
    from sklearn.cluster import KMeans
    return KMeans(n_clusters=spec["k"], n_init=cfg["topics"]["kmeans"]["n_init"],
                  random_state=seed).fit_predict(Z)


def reassign_enabled(spec, cfg, reassign=None):
    """K-means on UMAP: move each text to its nearest centroid in the raw space (one step)."""
    if reassign is None:
        reassign = cfg["topics"]["kmeans"].get("reassign_to_raw_centroids", False)
    return bool(reassign) and spec["method"] == "kmeans" and spec["space"] != "raw"


def kmeans_labels(Z, X, spec, cfg, seed, reassign=None):
    """Returns (labels, n_moved). With reassignment, clusters left empty are dropped and
    the rest renumbered 0..K-1."""
    labels = fit_kmeans(Z, spec, cfg, seed)
    if not reassign_enabled(spec, cfg, reassign):
        return labels, 0
    nearest = (X @ centroids(X, labels).T).argmax(axis=1)
    moved = int((nearest != labels).sum())
    return np.unique(nearest, return_inverse=True)[1], moved


def main_labels(spec, X, cfg, umap_seed=None, reassign=None):
    """Labels of the run as stored (HDBSCAN noise = -1).
    Returns (labels, fitted HDBSCAN or None, n_moved by K-means reassignment)."""
    Z = space_coords(spec, X, cfg, umap_seed)
    if spec["method"] == "hdbscan":
        model = fit_hdbscan(Z, spec, cfg, prediction_data=True)
        return model.labels_, model, 0
    labels, moved = kmeans_labels(Z, X, spec, cfg, cfg["topics"]["random_state"], reassign)
    return labels, None, moved


def stability_runs(spec, X, cfg, reassign=None):
    """(indices, labels) per stability seed: K-means init seeds on all points, HDBSCAN
    fits on random subsamples. Feed to pairwise_ari."""
    t = cfg["topics"]
    Z, n = space_coords(spec, X, cfg), len(X)
    runs = []
    for seed in t["stability"]["seeds"]:
        if spec["method"] == "hdbscan":
            idx = np.sort(np.random.default_rng(seed).choice(n, round(t["stability"]["subsample_frac"] * n), replace=False))
            runs.append((idx.tolist(), fit_hdbscan(Z[idx], spec, cfg).labels_.tolist()))
        else:
            runs.append((list(range(n)), kmeans_labels(Z, X, spec, cfg, seed, reassign)[0].tolist()))
    return runs


def umap_seed_runs(spec, X, labels, cfg, reassign=None):
    """The stored labels plus a refit under each stability seed used as the UMAP seed."""
    full = list(range(len(X)))
    return [(full, labels.tolist())] + [
        (full, main_labels(spec, X, cfg, umap_seed=s, reassign=reassign)[0].tolist())
        for s in cfg["topics"]["stability"]["seeds"]]


# ---------- metrics ----------

def silhouette_raw(X, labels):
    """Cosine silhouette in the raw embedding space, noise excluded."""
    from sklearn.metrics import silhouette_score
    keep = labels >= 0
    if len(set(labels[keep])) < 2:
        return float("nan")
    return float(silhouette_score(X[keep], labels[keep], metric="cosine"))


def pairwise_ari(runs):
    """Mean and min ARI over pairs of (indices, labels), on shared non-noise points."""
    from sklearn.metrics import adjusted_rand_score
    scores = []
    for a in range(len(runs)):
        for b in range(a + 1, len(runs)):
            ia, la = runs[a]
            ib, lb = runs[b]
            pa, pb = dict(zip(ia, la)), dict(zip(ib, lb))
            shared = [i for i in ia if i in pb and pa[i] >= 0 and pb[i] >= 0]
            if len(shared) >= 10:
                scores.append(adjusted_rand_score([pa[i] for i in shared], [pb[i] for i in shared]))
    return (float(np.mean(scores)), float(np.min(scores))) if scores else (float("nan"), float("nan"))


# ---------- topic contents ----------

def closer_to_other(X, labels, C):
    """Assigned texts whose most similar centroid (raw space) is not their own topic's."""
    a = labels >= 0
    return int(((X[a] @ C.T).argmax(axis=1) != labels[a]).sum())


def centroids(X, labels):
    K = labels.max() + 1
    C = np.vstack([X[labels == c].mean(axis=0) for c in range(K)])
    return C / np.linalg.norm(C, axis=1, keepdims=True)


def ctfidf_keywords(texts, labels, top_n, exclude=None):
    """c-TF-IDF (BERTopic-style) top terms per cluster, from unique texts.
    exclude: terms to drop after ranking (e.g. the agency stoplist). A single word drops every
    keyword containing that token; a phrase ("air force") drops keywords containing the phrase."""
    from sklearn.feature_extraction.text import CountVectorizer
    K = labels.max() + 1
    docs = [" ".join(t for t, l in zip(texts, labels) if l == c) for c in range(K)]
    cv = CountVectorizer(stop_words="english", ngram_range=(1, 2))
    tf = cv.fit_transform(docs).toarray().astype(float)
    tf_norm = tf / np.maximum(tf.sum(axis=1, keepdims=True), 1)
    idf = np.log(1 + tf.sum(axis=1).mean() / np.maximum(tf.sum(axis=0), 1))
    scores = tf_norm * idf
    vocab = cv.get_feature_names_out()
    if not exclude:
        return [[vocab[j] for j in np.argsort(-scores[c])[:top_n]] for c in range(K)]
    words = {e.lower() for e in exclude if " " not in e.strip()}
    phrases = [" ".join(e.lower().split()) for e in exclude if " " in e.strip()]
    keep = np.array([not (words & set(v.split()) or any(p in v for p in phrases)) for v in vocab])
    return [[vocab[j] for j in np.argsort(-scores[c]) if keep[j]][:top_n] for c in range(K)]


def representatives(X, labels, C, c, n=3):
    """Indices of the n members closest to centroid c."""
    idx = np.where(labels == c)[0]
    return idx[np.argsort(-(X[idx] @ C[c]))[:n]]


# ---------- multi-verb flag (same heuristic as the rules-v2 report) ----------

def verb_count(words):
    from src.extract_rules import CONNECTORS, base_form, leading_verbs, split_punct
    lead = leading_verbs(words)
    later = 0  # coordinated clauses after the leading list: "... and develops ..."
    for i in range(max(lead) + 1 if lead else 1, len(words)):
        core = split_punct(words[i])[1]
        prev = words[i - 1]
        if (prev.lower() in CONNECTORS or prev.endswith((",", ";"))) and base_form(core) \
                and core.lower() != base_form(core):
            later += 1
    return len(lead) + later


def verb_counts_by_text(con, cfg):
    """text_key -> verb count, by re-running the rule extractor and capturing each
    statement's words before verb normalization. None if the input isn't a rules version."""
    import src.extract_rules as R
    from src.db import fetch_postings
    inp = cfg["topics"]["input"]
    if inp["extractor"] != "rules" or inp["prompt_version"] not in R.RULES:
        return None
    opts = R.RULES[inp["prompt_version"]]
    where, params = input_filter(cfg)
    ids = [r[0] for r in con.execute(f"SELECT DISTINCT posting_id FROM statements s WHERE {where}", params).fetchall()]
    seen, normalize = {}, R.normalize_verbs

    def spy(words, o):
        out = normalize(words, o)
        seen[text_key(out)] = verb_count(list(words))
        return out

    with mock.patch.object(R, "normalize_verbs", spy):
        for p in fetch_postings(con, inp["kind"], posting_ids=ids):
            R.extract_tasks(p["text"], opts, html=p["duties_source"] == "duties")
    return seen
