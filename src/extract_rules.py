"""Rule-based baseline extractor (no LLM, free, fast).

  python -m src.extract_rules --ids-file data/samples/extraction_sample_v1.csv
The version comes from config.yaml (rules.prompt_version); rows are written under
that version, so earlier versions' rows stay in statements for comparison.
"""
import argparse
import re

BULLET_RE = re.compile(r"^\s*(?:[-*•·▪◦>]|\d+[.)])\s*")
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

# v2: "Duty 1:", "Major Duty 2 (40%):", "Task 3 -", "Duties:"
LABEL_RE = re.compile(
    r"^(?:major\s+)?(?:duty|duties|task|responsibility)\s*(?:no\.?\s*)?(?:#?\d+[a-z]?|[ivx]+)?"
    r"\s*(?:\(\s*\d{1,3}\s*%\s*\))?\s*[:\-–—]\s*", re.I)
# v2: inline lead-in ending in ":" with text after it, e.g.
# "As an Auditor, you will perform the following duties: Plans ..."
LEADIN_COLON_RE = re.compile(
    r"^(?=[^:]*\b(?:you will|will be|duties|responsibilities|following|includes?|including|"
    r"responsible for)\b)[^:]{3,200}:\s+(?=\S)", re.I)
TERMINAL_RE = re.compile(r"[.!?;:][\"')\]]*$")
CONNECTORS = {"and", "or", "and/or", "&"}

# What each version does. Rows are labelled with the version that produced them.
RULES = {
    "rules-v1": frozenset(),
    "rules-v2": frozenset({
        "keep_verb_punct",   # "Installs, modifies" -> "Install, ..." not "Install modifies"
        "base_verb_list",    # every verb in a leading coordinated list -> base form
        "strip_labels",      # drop "Duty 1:" style labels
        "after_colon",       # extract from the text after an inline lead-in's colon
        "join_html_lines",   # HTML duties: rejoin a line broken mid-sentence
    }),
}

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


def s_form_base(word):
    """Third-person -s verb -> base form, for verbs outside VERBS that sit in a verb list:
    'modifies' -> 'modify', 'processes' -> 'process', 'selects' -> 'select'. None if not an -s form."""
    w = word.lower()
    if len(w) < 4 or not w.isalpha() or not w.endswith("s") or w.endswith(("ss", "is", "us")):
        return None
    if w.endswith("ies"):
        return w[:-3] + "y"
    if w.endswith(("sses", "shes", "ches", "xes", "zzes")):
        return w[:-2]
    return w[:-1]


def split_punct(word):
    """'repairs,' -> ('', 'repairs', ',')"""
    return re.match(r"^(\W*)(.*?)(\W*)$", word).groups()


def leading_verbs(words):
    """Indices of the leading coordinated verb list.
    'Installs, modifies, and repairs lines' -> [0, 1, 3]; 'Manage and maintains X' -> [0, 2]."""
    if not words or not base_form(words[0]):
        return []
    idx, i = [0], 1
    while i < len(words):
        j = i
        if words[j].lower() in CONNECTORS:
            j += 1
        elif not split_punct(words[idx[-1]])[2].endswith(","):
            break  # the list continues only after a comma or a connector
        if j >= len(words):
            break
        core = split_punct(words[j])[1]
        if not (base_form(core) or s_form_base(core)):
            break
        idx.append(j)
        i = j + 1
    return idx


def normalize_verbs(words, opts):
    words = list(words)
    for n, i in enumerate(leading_verbs(words) if "base_verb_list" in opts else [0]):
        pre, core, post = split_punct(words[i])
        base = base_form(core) or s_form_base(core)
        if n == 0:
            base = base.capitalize()
            if "keep_verb_punct" not in opts:
                pre = post = ""
        words[i] = pre + base + post
    return " ".join(words)


def join_broken_lines(text):
    """Join a line to the next when it lacks terminal punctuation and the next starts lowercase."""
    out = []
    for line in (text or "").splitlines():
        line = line.strip()
        if out and line[:1].islower() and not TERMINAL_RE.search(out[-1]):
            out[-1] = f"{out[-1]} {line}"
        else:
            out.append(line)
    return "\n".join(out)


def segments(text, opts=frozenset()):
    for line in re.split(r"[\r\n]+", text or ""):
        line = BULLET_RE.sub("", line).strip()
        if line.endswith(":") and len(line.split()) <= 5:  # section header like "Requirements:"
            continue
        for part in re.split(r"(?<=[.;])\s+(?=[A-Z])", line):
            if "strip_labels" in opts:
                part = LABEL_RE.sub("", part)
            part = part.strip(" .;:-")
            if part:
                yield part


def task_from(seg, opts):
    """The task statement a segment yields, or None."""
    prev = None
    while prev != seg:  # strip stacked lead-ins like "You will be responsible for"
        prev, seg = seg, TASK_LEAD_RE.sub("", seg).strip()
    seg = re.sub(r"^be\s+responsible\s+for\s+", "", seg, flags=re.I)
    words = seg.split()
    if not (2 <= len(words) <= 40 and base_form(words[0])):
        return None
    if opts:
        return normalize_verbs(words, opts)
    return " ".join([base_form(words[0]).capitalize()] + words[1:])  # rules-v1, unchanged


def extract_tasks(text, opts=frozenset(), html=False):
    if html and "join_html_lines" in opts:
        text = join_broken_lines(text)
    out = []
    for seg in segments(text, opts):
        task = task_from(seg, opts)
        lead = LEADIN_COLON_RE.match(seg) if "after_colon" in opts else None
        if lead:
            after = task_from(seg[lead.end():], opts)
            # A non-task lead-in ("As an Auditor, you will ... duties:") gives way to the text
            # after the colon. A task before the colon ("Serve as POC including: launch
            # vehicles, ...") is kept unless the text after the colon is a task too.
            if after or not task:
                task = after
        if task:
            out.append(task)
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
    version = cfg["rules"]["prompt_version"]
    if version not in RULES:
        raise ValueError(f"config.yaml: rules.prompt_version must be one of {list(RULES)}")
    opts = RULES[version]
    con = connect(cfg)
    ids = read_ids(args.ids_file) if args.ids_file else None
    postings = fetch_postings(con, kind, limit=args.limit, posting_ids=ids)
    if kind == "task":
        extract = lambda p: extract_tasks(p["text"], opts, html=p["duties_source"] == "duties")
    else:  # skill rules are unchanged across versions
        extract = lambda p: extract_skills(p["text"])
    rows = [{"posting_id": p["posting_id"], "text": s, "source_field": p["source_field"]}
            for p in postings for s in extract(p)]
    n = write_statements(con, rows, kind, "rules", None, version,
                         [p["posting_id"] for p in postings])
    print(f"Wrote {n} {kind} statements ({version}) from {len(postings)} postings")


if __name__ == "__main__":
    main()
