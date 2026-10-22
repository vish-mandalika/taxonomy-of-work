"""LLM extractor: one atomic task/skill statement per item mentioned in a posting.

  python -m src.extract_llm --ids-file data/gold/dev_postings.csv --dry-run   # see the prompt
  python -m src.extract_llm --ids-file data/gold/dev_postings.csv             # tune on dev set
  python -m src.extract_llm --ids-file data/gold/gold_postings.csv            # evaluate
  python -m src.extract_llm --limit 500                                       # scale up
"""
import argparse

from .config import load_config
from .db import connect, ensure_statements_table, fetch_postings, read_ids, write_statements
from .llm_client import LLMClient

# Keep these rules identical to your labeling guide, or the evaluation is unfair.
PROMPTS = {
    "task": """You extract work TASKS from job postings. A task is an activity the job holder performs.
Rules:
- One atomic activity per statement. Split "prepare and present monthly reports" into
  "Prepare monthly reports" and "Present monthly reports".
- Write each as an imperative verb phrase: verb + object (+ brief context),
  e.g. "Analyze monthly sales data".
- Include only activities the job holder performs. Exclude qualifications, degrees,
  years of experience, personal traits, benefits, company descriptions, and
  application instructions.
- Stay faithful to the text. Do not invent or generalize tasks.
- Do not include company names or personal details.
- If the posting describes no tasks, return an empty list.""",
    "skill": """You extract SKILLS from job postings. A skill is a capability the job requires:
a tool, technology, method, body of knowledge, or interpersonal ability.
Rules:
- One atomic skill per statement. Split "Python, SQL and Tableau" into three statements.
- Write each as a short noun phrase (1-6 words), e.g. "SQL", "Financial modeling",
  "Stakeholder communication".
- Exclude degrees, years of experience, certifications-as-requirements, personal
  traits without a capability (e.g. "hardworking"), benefits, and application instructions.
- Stay faithful to the text. Do not invent skills.
- If the posting requires no skills, return an empty list.""",
}

TOOL_NAME = "record_statements"
SCHEMA = {
    "type": "object",
    "properties": {
        "statements": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "text": {"type": "string", "description": "The atomic statement."},
                    "evidence": {"type": "string",
                                 "description": "A short exact phrase from the posting it came from."},
                },
                "required": ["text", "evidence"],
            },
        }
    },
    "required": ["statements"],
}


def build_user_prompt(p, kind, max_chars):
    text = p["text"][:max_chars]
    return (f"Job title: {p['title'] or 'unknown'}\n\n"
            f"Posting text:\n<posting>\n{text}\n</posting>\n\n"
            f"Extract every {kind} statement following the rules.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--ids-file", help="CSV with a posting_id column")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--source", help="only postings from this source")
    ap.add_argument("--dry-run", action="store_true", help="print the first prompt and exit")
    args = ap.parse_args()

    cfg = load_config(args.config)
    kind = cfg["kind"]
    con = connect(cfg)
    ensure_statements_table(con)
    ids = read_ids(args.ids_file) if args.ids_file else None
    postings = fetch_postings(con, kind, limit=args.limit, posting_ids=ids, source=args.source)
    print(f"{len(postings)} postings, kind={kind}, prompt={cfg['prompt_version']}")

    system = PROMPTS[kind]
    max_chars = cfg["llm"].get("max_input_chars", 8000)
    if args.dry_run:
        print("\n--- SYSTEM ---\n" + system)
        print("\n--- USER ---\n" + build_user_prompt(postings[0], kind, max_chars))
        return

    client = LLMClient(cfg)
    rows, done, failed = [], [], []
    for i, p in enumerate(postings, 1):
        try:
            out = client.extract_json(system, build_user_prompt(p, kind, max_chars), TOOL_NAME, SCHEMA)
        except Exception as e:  # keep going; failed ones can be rerun (successes are cached)
            failed.append(p["posting_id"])
            print(f"  [failed] {p['posting_id']}: {e}")
            continue
        for s in out.get("statements", []):
            rows.append({"posting_id": p["posting_id"], "text": s.get("text", ""),
                         "evidence": s.get("evidence"), "source_field": p["source_field"]})
        done.append(p["posting_id"])
        if i % 25 == 0:
            print(f"  {i}/{len(postings)}  api_calls={client.api_calls}  cache_hits={client.cache_hits}")

    n = write_statements(con, rows, kind, "llm", client.model, cfg["prompt_version"], done)
    print(f"Wrote {n} statements from {len(done)} postings "
          f"({client.api_calls} API calls, {client.cache_hits} cache hits, {len(failed)} failed)")


if __name__ == "__main__":
    main()
