# Sprint 2: Text Extraction

Copy `src/`, `config.yaml`, `requirements.txt`, and `.env.example` into your repo root
(next to `data/`). Run everything from the repo root.

## Setup
    pip install -r requirements.txt
    copy .env.example .env        # then paste the API key into .env
Make sure `.gitignore` contains `.env` and `data/`.

## Run order
    python -m src.sample_gold                                          # 1. draw dev + gold sets
    # 2. hand-label data/gold/gold_postings.csv into data/gold/labels.csv
    python -m src.evaluate --agreement                                 # 3. labeler agreement
    python -m src.extract_rules --ids-file data/gold/gold_postings.csv # 4. baseline
    python -m src.evaluate --extractor rules --prompt-version rules-v1
    python -m src.extract_llm --ids-file data/gold/dev_postings.csv --dry-run
    python -m src.extract_llm --ids-file data/gold/dev_postings.csv    # 5. tune prompt on dev
    python -m src.extract_llm --ids-file data/gold/gold_postings.csv   # 6. score on gold
    python -m src.evaluate --extractor llm --prompt-version v1
    python -m src.extract_llm --limit 500                              # 7. scale up
    python -m src.llm_client                                           # token usage summary

## Files
| File | Purpose |
|---|---|
| `config.yaml` | section (`kind`), model, prompt version, paths, thresholds |
| `src/llm_client.py` | provider-agnostic LLM calls, disk cache, retries, token log |
| `src/extract_llm.py` | LLM extractor and prompts |
| `src/extract_rules.py` | rule-based baseline |
| `src/sample_gold.py` | stratified dev/gold samples |
| `src/evaluate.py` | precision/recall/F1, agreement, error CSV |
| `src/db.py` | DuckDB reads/writes; adds traceability columns to `statements` |
