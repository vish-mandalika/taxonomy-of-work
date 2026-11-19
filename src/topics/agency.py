"""Agency / employer vocabulary for Sprint 4 topic naming.

Sprint 3 found ~11% of statements in topics whose keywords name the employer (VA, GSA, Army,
IHSC, Inspector General ...) rather than the work. Clustering is NOT changed for this (the
Sprint 4 topic set is final); the vocabulary is only kept out of topic names:
  - name_keywords: c-TF-IDF keywords without the team stoplist, topics.agency_stoplist.terms in
    config.yaml (applied with ctfidf_keywords(exclude=...), as in src.topics.seed_stability);
  - mask: removes or replaces agency names in statements before the LLM sees them. It uses the
    built-in lists below (acronyms case-sensitive, phrases not) plus the config stoplist;
  - agency_shares: per topic, the share of member texts that name an agency (review hint).
"""
import re
from functools import lru_cache

import numpy as np

# Upper-case acronyms, matched as whole words with case. Ambiguous ones (ED, ACC, DOC, CMS)
# are left out on purpose, and so is PCS (permanent change of station is travel work, not an
# employer).
AGENCY_ACRONYMS = [
    # Veterans Affairs
    "VA", "VHA", "VBA", "VAMC", "VAMCs", "VISN", "CBOC", "CBOCs",
    # Defense and services
    "DoD", "DOD", "OSD", "DLA", "DISA", "DCMA", "NSA", "DIA", "NGA", "USAF", "USMC", "USN",
    "ARNG", "ANG", "USACE", "NAVSEA", "NAVAIR", "NAVFAC", "NAVSUP", "NNSY", "PSNS", "AETC", "AMC",
    "AFMC", "AFRC", "MWR", "CYP", "CYS", "HQ", "HQs",
    # Homeland security / justice
    "DHS", "ICE", "IHSC", "USCIS", "CBP", "TSA", "FEMA", "USSS", "DOJ", "DEA", "FBI", "ATF", "USMS",
    "BOP", "FOD", "ERO",
    # Civilian departments and agencies
    "GSA", "OPM", "OIG", "IG", "DAEO", "HUD", "HHS", "CDC", "NIH", "FDA", "IHS", "SSA", "SBA",
    "DOE", "NNSA", "DOI", "DOT", "FAA", "DOL", "USDA", "EPA", "NASA", "NOAA", "NIST", "USPTO",
    "SEC", "IRS", "GAO", "OMB", "NARA", "USPS", "TVA", "BPA", "NPS", "BLM", "USFS", "FWS", "USGS",
    "BIA", "NLS", "USAID",
]

# Phrases matched case-insensitively as whole words; longer phrases are matched first.
AGENCY_PHRASES = [
    "department of veterans affairs", "veterans affairs", "veterans health administration",
    "veterans", "veteran",
    "department of defense", "department of the army", "department of the navy",
    "department of the air force", "air force", "army", "navy", "naval", "marine corps",
    "coast guard", "national guard", "space force", "military", "armed forces",
    "airmen", "soldiers", "sailors", "marines", "wing", "wings", "squadron", "squadrons",
    "commanders", "commander", "installation commander",
    "department of homeland security", "homeland security",
    "immigration and customs enforcement", "inspector general", "office of inspector general",
    "general services administration", "office of personnel management",
    "department of the treasury", "treasury",
    "department of energy", "department of the interior", "department of justice",
    "department of labor", "department of agriculture", "department of transportation",
    "department of health and human services", "department of state",
    "indian health service", "bureau of prisons", "social security administration",
]

def stoplist_terms(cfg):
    """The team's agency stoplist (topics.agency_stoplist.terms), lower-cased."""
    stop = ((cfg or {}).get("topics", {}).get("agency_stoplist") or {})
    return [" ".join(str(t).lower().split()) for t in stop.get("terms") or [] if str(t).strip()]


@lru_cache(maxsize=8)
def _patterns(extra_acr=(), extra_phr=()):
    acr = sorted(set(AGENCY_ACRONYMS) | set(extra_acr), key=len, reverse=True)
    phr = sorted(set(AGENCY_PHRASES) | set(extra_phr), key=len, reverse=True)
    # Possessives stay attached to the match ("VA's"); hyphens count as word breaks ("non-IHSC").
    acr_re = re.compile(r"(?<!\w)(?:" + "|".join(map(re.escape, acr)) + r")(?:'s|’s)?(?!\w)")
    phr_re = re.compile(r"(?<!\w)(?:" + "|".join(re.escape(p).replace(r"\ ", r"\s+") for p in phr)
                        + r")(?:'s|’s)?(?!\w)", re.IGNORECASE)
    return acr_re, phr_re


# Stoplist terms that are also ordinary words: dropped from keywords, but not masked in text
# ("maintain reserve stock" must keep its meaning). Military reserve is still caught by "military".
NO_MASK = {"reserve"}


def patterns(cfg=None):
    """Built-in lists plus the config stoplist (its terms match case-insensitively)."""
    return _patterns((), tuple(t for t in stoplist_terms(cfg) if t not in NO_MASK))


def find_terms(text, cfg=None):
    """Agency terms in text, in order of appearance (lowercased)."""
    acr_re, phr_re = patterns(cfg)
    hits = [(m.start(), m.group(0)) for m in phr_re.finditer(text)]
    hits += [(m.start(), m.group(0)) for m in acr_re.finditer(text)]
    return [h.lower() for _, h in sorted(hits)]


def has_agency(text, cfg=None):
    acr_re, phr_re = patterns(cfg)
    return bool(phr_re.search(text) or acr_re.search(text))


def mask(text, cfg=None, repl=""):
    """Remove (repl="") or replace agency names/acronyms, and tidy what's left.
    Deletion is for embedding; repl="[agency]" keeps sentences readable for people and the LLM.
      'Liaise with non-IHSC facilities and the VA's pharmacies'
        ""         -> 'Liaise with non facilities and the pharmacies'
        "[agency]" -> 'Liaise with non-[agency] facilities and the [agency] pharmacies'"""
    acr_re, phr_re = patterns(cfg)
    out = phr_re.sub(repl or " ", text)
    out = acr_re.sub(repl or " ", out)
    if repl:
        r = re.escape(repl)
        out = re.sub(rf"{r}(?:[\s/,&-]*{r})+", repl, out)          # "[agency]/[agency]" -> one
        out = re.sub(rf"\(\s*{r}\s*\)", "", out)                   # "(OIG)" after its full name
        return " ".join(out.split())
    out = re.sub(r"(?<=\w)-(?=\s|$)|(?<=\s)-(?=\w)", "", out)      # "non-" / "-approved" leftovers
    out = re.sub(r"\(\s*[/,&-]?\s*\)", " ", out)                  # emptied "( )", "(/)"
    out = re.sub(r"\b(the|a|an)(\s+(?:the|a|an))+\b", r"\1", out,
                 flags=re.IGNORECASE)                              # "the the" -> "the"
    out = re.sub(r"\s*([/,&-])\s*(?=[/,&-]|$)", " ", out)          # dangling separators
    out = re.sub(r"\s+([,.;:)])", r"\1", out)
    out = re.sub(r"\(\s+", "(", out)
    out = " ".join(out.split()).strip(" ,;/-")
    return out or text


def name_keywords(texts, labels, top_n, cfg=None):
    """Topic keywords for naming: c-TF-IDF without the config stoplist terms."""
    from src.topics.common import ctfidf_keywords
    return ctfidf_keywords(texts, np.asarray(labels), top_n, exclude=stoplist_terms(cfg) or None)


def agency_shares(texts, labels, cfg=None):
    """Per topic: share of member texts containing an agency term, and the top terms."""
    from collections import Counter
    out = {}
    hits = [find_terms(t, cfg) for t in texts]
    for c in sorted(set(labels) - {-1}):
        idx = [i for i, l in enumerate(labels) if l == c]
        n_hit = sum(bool(hits[i]) for i in idx)
        cnt = Counter(t for i in idx for t in set(hits[i]))
        out[c] = {"n_texts": len(idx), "agency_texts": n_hit, "agency_share": n_hit / len(idx) if idx else 0.0,
                  "top_terms": ", ".join(f"{t} ({n})" for t, n in cnt.most_common(5))}
    return out
