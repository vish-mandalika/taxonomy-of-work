"""Load config.yaml and the API key from .env."""
import yaml
from dotenv import load_dotenv


def load_config(path="config.yaml"):
    load_dotenv()  # puts GROQ_API_KEY from .env into the environment
    with open(path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    if cfg["kind"] not in ("task", "skill"):
        raise ValueError("config.yaml: kind must be 'task' or 'skill'")
    return cfg
