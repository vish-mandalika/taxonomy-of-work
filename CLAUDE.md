# Taxonomy of Work Capstone
Build task/skill taxonomies from public job postings.
Sprint 1: ingest postings (Kaggle, USAJobs, Adzuna) + O*NET 31.0 + ESCO v1.2.1
into data/taxonomy.duckdb, then produce exploration stats.
SectionA: task taxonomy (reference: O*NET tasks + GWAs/DWAs)

## Conventions
- Python 3.12, venv at .venv, Windows/PowerShell
- API keys from .env via python-dotenv; never hardcode
- Cache every API response to data/cache/ as JSON; re-runs must not re-call APIs
- postings table: posting_id (source-prefixed, e.g. usaj_123), source, title,
  raw_text, industry, location, posted_date, fetched_at
- Keep scripts small and runnable: `python -m src.ingest.<name>`
- onet_skills: filter by scale_id (IM or LV); 910 rated occupations
