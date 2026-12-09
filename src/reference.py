"""Where the raw reference files live (O*NET 31.0, ESCO v1.2.1): one resolver for every reader.

The files are not in git. Put them in the folders named in config.yaml `reference:`
(default data/raw/onet and data/raw/esco), or point elsewhere with the environment variables
TAXONOMY_ONET_DIR / TAXONOMY_ESCO_DIR (also read from .env). See README "Get the reference data".

    from src.reference import reference_dir, reference_file, require
    path = reference_file(cfg, "onet", "Task Statements.xlsx")   # stops with a download hint if missing
"""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
ENV = {"onet": "TAXONOMY_ONET_DIR", "esco": "TAXONOMY_ESCO_DIR"}
DOWNLOADS = {"onet": "O*NET 31.0 database (Excel): https://www.onetcenter.org/database.html",
             "esco": "ESCO v1.2.1 classification (CSV, English): https://esco.ec.europa.eu/en/use-esco/download"}


def reference_dir(cfg, kind, dotenv_path=None):
    """Folder for 'onet' or 'esco': environment override, else config reference.<kind>_dir;
    relative paths are taken from the repo root. Loads .env first (as src/config.py does; an
    environment variable already set wins), so the overrides work for any caller. dotenv_path:
    a specific .env file instead of the one python-dotenv finds (tests)."""
    if kind not in ENV:
        raise ValueError(f"unknown reference kind {kind!r}; use one of {sorted(ENV)}")
    load_dotenv(dotenv_path)
    p = Path(os.environ.get(ENV[kind]) or cfg["reference"][f"{kind}_dir"])
    return p if p.is_absolute() else ROOT / p


def missing_message(kind, folder, names):
    return (f"Missing {kind.upper()} reference file(s) in {folder}:\n"
            + "".join(f"  - {n}\n" for n in names)
            + f"Download: {DOWNLOADS[kind]}\n"
            f"Put the files in that folder, or set {ENV[kind]} (README: 'Get the reference data').")


def require(cfg, kind, names):
    """Stop with one message listing every missing file, the folder searched and the download link."""
    folder = reference_dir(cfg, kind)
    missing = [n for n in names if not (folder / n).is_file()]
    if missing:
        raise SystemExit(missing_message(kind, folder, missing))
    return folder


def reference_file(cfg, kind, name):
    return require(cfg, kind, [name]) / name
