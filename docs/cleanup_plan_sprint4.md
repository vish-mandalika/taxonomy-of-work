# Sprint 4 repo cleanup plan (executed in Sprint 6)

Status: **executed in Sprint 6** on `sprint6-skill-quality` (docs/prompt_log.md #33), with the
decisions: Python 3.11.9 in `.python-version`; reference data in `data/raw/{onet,esco}`; one
resolver, `src/reference.py`, used by every reader; `load_reference.py --dry-run` for verification
instead of a reload. The original plan is kept below as it was written in Sprint 4.

---

Original status: **parked, not started.** Nothing below has been changed. This records the
inspection findings and the plan, so the cleanup can be run later. Re-check the findings
before starting, because the repo may have moved on.

Open decisions before running it:
1. **Python version:** pin 3.11 (recommended: every Sprint 1–4 result was produced on 3.11.9)
   or move to 3.12, which CLAUDE.md still says.
2. **Data location:** move the files on disk to `data/raw/{onet,esco}` (recommended; matches
   the loader default and the existing `data/raw/` ignore), or keep `data/onet` /
   `data/esco` as the defaults.
3. **Commit:** stage only, or commit on a branch once verified.

## 1. Reference data out of git

**Findings (Sprint 4 inspection):**
- 65 reference files are tracked, **107.9 MB** in total:
  - `data/onet/`: 46 files, 56.1 MB (O*NET 31.0 Excel plus `Read Me.txt`).
  - `data/esco/`: 19 files, 51.8 MB (ESCO v1.2.1 CSV). The largest is
    `occupationSkillRelations_en.csv` at 28 MB.
- **No Lightcast files** exist in the repo. Report and code files with "onet" in the name
  (`reports/sprint4_onet_*`, `reports/figures/onet_*`, `src/topics/onet_eval.py`) are
  outputs or code and stay.
- `data/gold/` and `data/samples/` are project data and stay tracked.
- `.gitignore` already ignores `data/raw/`. There are no extracted `data/raw/onet` or
  `data/raw/esco` folders. The user's local `data/raw/` holds `onet.rar` and `esco.rar`.

**Plan:**
1. Run `git rm -r --cached data/onet data/esco`. This untracks the 65 files and does **not**
   rewrite history, so the 108 MB stays in `.git` and clone size doesn't shrink.
2. Move the folders on disk: `data/onet` → `data/raw/onet` and `data/esco` → `data/raw/esco`.
   They are then covered by the existing `data/raw/` rule.
3. Add `data/onet/` and `data/esco/` to `.gitignore`, so an old copy can't be re-added.

**What teammates see on pull:** git **deletes `data/onet/` and `data/esco/`** from their
working copy, because the commit removes those tracked files. Their `taxonomy.duckdb` is
unaffected, since the reference tables are already loaded. They only need the raw files to
reload.

**What teammates must do first:**
- **Before pulling:**
  `New-Item -ItemType Directory -Force data/raw; Copy-Item -Recurse data/onet data/raw/onet; Copy-Item -Recurse data/esco data/raw/esco`
- **If they've already pulled:** `git restore --source=<commit before the cleanup> data/onet data/esco`,
  then move the folders. Or download the files again (links in part 2).
- Put these instructions in the README and the commit message.

**Files:** `.gitignore`, the git index (65 deletions), and the folders moved on disk.

## 2. Reference loader

**Findings:**
- `src/ingest/load_reference.py` (`python -m src.ingest.load_reference`) hard-codes
  `data/raw/onet`, `data/raw/esco` and `data/taxonomy.duckdb`, so it ignores
  `config.db_path`.
  - Those folders don't exist, because the files are in `data/onet` and `data/esco`. **The
    loader can't run as the repo stands** (also noted in `docs/prompt_log.md`, #5).
- It loads 9 tables with `CREATE OR REPLACE` in one transaction. It's already idempotent and
  touches no other tables. Row counts at inspection:

  | Table | Rows | | Table | Rows |
  |---|---|---|---|---|
  | `onet_occupations` | 1,016 | | `onet_skills` | 63,700 |
  | `onet_tasks` | 18,838 | | `esco_skills` | 13,960 |
  | `onet_work_activities` | 74,702 | | `esco_occupations` | 3,043 |
  | `onet_task_dwa` | 24,087 | | `esco_occupation_skill` | 126,051 |
  | `onet_skill_activity_link` | 122 | | | |

- `src/topics/onet_eval.py` separately hard-codes `data/onet` (`ONET_DIR`). It reads Task
  Statements, Tasks to DWAs and GWAs to IWAs to DWAs directly, so it must change together
  with the move in part 1.

**Plan:**
- Keep the entry point `python -m src.ingest.load_reference`, which follows the
  `src.ingest.<name>` convention.
- **Config:** `reference: {onet_dir: data/raw/onet, esco_dir: data/raw/esco}`.
- **Environment overrides:** `TAXONOMY_ONET_DIR` and `TAXONOMY_ESCO_DIR`. They also work from
  `.env`, because `load_config` calls `load_dotenv`.
- **Shared resolver:** `reference_dir(cfg, "onet" | "esco")` in `src/config.py`, used by both
  the loader and `onet_eval.py`. The loader also switches to `cfg["db_path"]`.
- **Check required files before loading anything.** If any are missing, fail with the file
  name, the folder searched and the download page:
  - O*NET 31.0 (Excel): https://www.onetcenter.org/database.html
  - ESCO v1.2.1 (CSV, English): https://esco.ec.europa.eu/en/use-esco/download

  Give `onet_eval.find_file` the same hint.
- Keep `CREATE OR REPLACE` for the 9 reference tables only.

**Verification:**
- Before: snapshot each reference table's row count, `DESCRIBE` schema, and an
  order-independent checksum (md5 over the sorted text form of every row).
- Reload, then compare.
- Also confirm the checksums of `postings`, `statements`, `statement_embeddings` and all
  topic tables and views are unchanged.
- **Risk:** a different pandas or openpyxl version may read the Excel files differently
  (dtypes, float text). If the checksums differ, report the tables and columns involved
  rather than forcing a match.

**Files:** `src/ingest/load_reference.py`, `src/config.py`, `config.yaml`, `src/topics/onet_eval.py`.

## 3. Python version

**Findings:**
- `.venv` is **Python 3.11.9**. CLAUDE.md says 3.12.
- There's no `pyproject.toml` or `.python-version`, and `requirements.txt` is unpinned.
- `src/topics/hierarchy.py` imports `scipy` directly, but scipy is only installed as a
  scikit-learn dependency.

**Plan:**
- Pin the chosen version in a new `.python-version`, the single source, which pyenv and uv
  read. Point to it from the README and CLAUDE.md.
- Add `scipy` to `requirements.txt`.
- Package pinning is out of scope. The versions used are recorded in `docs/handoff_sprint3.md`.

**Files:** `.python-version` (new), `README.md`, `requirements.txt`.

## 4. CLAUDE.md

**Findings:** it is outdated:
- it says Python 3.12;
- it lists Kaggle, USAJobs and Adzuna as sources (only USAJobs is used);
- it covers Sprint 1 only;
- it has no pipeline commands.

**Plan:** a concise rewrite (about 50 lines) that links to `docs/data_contract.md`, the README
and the reports instead of repeating them.
- **Purpose.**
- **Setup:** Python version, venv, `.env` keys, reference file location.
- **Pipeline commands.**
- **Sprint 4 state:** run IDs, hierarchy ID, and the views downstream reads
  (`hierarchy_leaf_membership`, `topic_nodes` / `topic_hierarchy`, `persistent_topics`).
- **Conventions:**
  - plan first;
  - `--dry-run` with a read-only DB before any write;
  - new run IDs instead of overwriting;
  - checksum comparison before and after writes;
  - no new columns on `topics` / `topic_membership` (positional `INSERT … SELECT *` in
    `finalize.py` / `seed_stability.py`); add a table or view instead;
  - cache API responses;
  - the `postings` schema;
  - `onet_skills` scale_id filter.
- **Known issues:** mojibake at ingest; agency stoplist applied to names only; masked
  re-embed deferred; field-vs-activity grouping in the hierarchy.

**Files:** `CLAUDE.md`.
