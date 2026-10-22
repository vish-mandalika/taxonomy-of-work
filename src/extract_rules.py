"""Rule-based baseline extractor (no LLM, free, fast).

  python -m src.extract_rules --ids-file data/gold/gold_postings.csv
"""
import argparse
import re

BULLET_RE = re.compile(r"^\s*(?:[-*\u2022\u00b7\u25aa\u25e6>]|\d+[.)])\s*")
TASK_LEAD_RE = re.compile(
    r"^(?:the (?:candidate|incumbent|employee|successful applicant) will|you will|will|to|"
    r"responsible for|responsibilities include|duties include|including|and)\s+", re.I)
SKILL_LEAD_RE = re.compile(
    r"^(?:(?:strong|excellent|good|solid|proven|demonstrated|working|advanced|basic|"
    r"thorough|in-depth|hands-on)\s+)*"
    r"(?:knowledge of|experience (?:with|in|using)|proficiency (?:in|with)|familiarity with|"
    r"understanding of|ability to|skills? in|expertise in|command of)\s+", re.I)
SKILL_EXCLUDE_RE = re.compile(
    r"\b(degree|bachelor|master'?s|phd|diploma|years?|salary|benefits?|apply|cv|resume|"
    r"deadline|citizen)\b", re.I)

# Common job-posting verbs (base form). Extend this after looking at your errors.
VERBS = set("""
analyze analyse assess assist build collaborate collect communicate compile conduct
consult coordinate create define deliver design develop document draft ensure establish
evaluate execute facilitate forecast gather generate guide handle identify implement
improve inspect install integrate interpret investigate lead liaise maintain manage
mentor model monitor negotiate operate optimize optimise organize organise oversee
participate perform plan prepare present prioritize process produce program promote
provide recommend reconcile record recruit report research resolve review schedule
serve set solve support supervise test track train translate troubleshoot update
validate verify write administer advise approve audit calculate check clean configure
contribute control deploy determine direct draft edit enforce estimate examine explain
file follow help inform interview lead market measure meet obtain order own plan
purchase quote rank receive repair respond run sell ship sort supply teach visit
""".split())


def base_form(word):
    w = word.lower().strip(",.;:()")
    candidates = [w]
    if w.endswith("ies"):
        candidates.append(w[:-3] + "y")
    if w.endswith("es"):
        candidates.append(w[:-2])
    if w.endswith("s"):
        candidates.append(w[:-1])
    if w.endswith("ing"):
        candidates += [w[:-3], w[:-3] + "e"]
    if w.endswith("ed"):
        candidates += [w[:-2], w[:-1]]
    return next((c for c in candidates if c in VERBS), None)


def segments(text):
    for line in re.split(r"[\r\n]+", text or ""):
        line = BULLET_RE.sub("", line).strip()
        if line.endswith(":") and len(line.split()) <= 5:  # section header like "Requirements:"
            continue
        for part in re.split(r"(?<=[.;])\s+(?=[A-Z])", line):
            part = part.strip(" .;:-")
            if part:
                yield part


def extract_tasks(text):
    out = []
    for seg in segments(text):
        prev = None
        while prev != seg:  # strip stacked lead-ins like "You will be responsible for"
            prev, seg = seg, TASK_LEAD_RE.sub("", seg).strip()
        seg = re.sub(r"^be\s+responsible\s+for\s+", "", seg, flags=re.I)
        words = seg.split()
        if 2 <= len(words) <= 40 and base_form(words[0]):
            verb = base_form(words[0])
            out.append(" ".join([verb.capitalize()] + words[1:]))
    return out


def extract_skills(text):
    out = []
    for seg in segments(text):
        if SKILL_EXCLUDE_RE.search(seg):
            continue
        seg = SKILL_LEAD_RE.sub("", seg)
        parts = re.split(r",|;|/|\band\b|\bor\b|\betc\b", seg) if len(seg.split()) <= 25 else [seg]
        for p in parts:
            p = p.strip(" .()-:")
            if 1 <= len(p.split()) <= 6:
                out.append(p[0].upper() + p[1:])
    return out


EXTRACTORS = {"task": extract_tasks, "skill": extract_skills}


def main():
    from .config import load_config
    from .db import connect, fetch_postings, read_ids, write_statements

    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--ids-file")
    ap.add_argument("--limit", type=int)
    args = ap.parse_args()

    cfg = load_config(args.config)
    kind = cfg["kind"]
    con = connect(cfg)
    ids = read_ids(args.ids_file) if args.ids_file else None
    postings = fetch_postings(con, kind, limit=args.limit, posting_ids=ids)
    fn = EXTRACTORS[kind]
    rows = [{"posting_id": p["posting_id"], "text": s, "source_field": p["source_field"]}
            for p in postings for s in fn(p["text"])]
    n = write_statements(con, rows, kind, "rules", None, "rules-v1",
                         [p["posting_id"] for p in postings])
    print(f"Wrote {n} {kind} statements from {len(postings)} postings")


if __name__ == "__main__":
    main()
