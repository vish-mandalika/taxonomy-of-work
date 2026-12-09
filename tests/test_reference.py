"""src.reference: the TAXONOMY_*_DIR overrides are read from .env by the resolver itself."""
from src.reference import ENV, reference_dir

CFG = {"reference": {"onet_dir": "data/raw/onet", "esco_dir": "data/raw/esco"}}


def unset(monkeypatch, name):
    """Remove name from the environment and have monkeypatch restore the original state afterwards,
    including deleting what load_dotenv puts there (delenv alone records nothing if name is unset)."""
    monkeypatch.setenv(name, "placeholder")
    monkeypatch.delenv(name)


def test_override_only_in_dotenv_is_picked_up(tmp_path, monkeypatch):
    target = tmp_path / "my_onet"
    env_file = tmp_path / ".env"
    env_file.write_text(f"{ENV['onet']}={target.as_posix()}\n", encoding="utf-8")
    unset(monkeypatch, ENV["onet"])                     # not in the environment: only in the .env file
    assert reference_dir(CFG, "onet", dotenv_path=env_file) == target


def test_environment_wins_over_dotenv(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text(f"{ENV['esco']}={(tmp_path / 'from_dotenv').as_posix()}\n", encoding="utf-8")
    monkeypatch.setenv(ENV["esco"], str(tmp_path / "from_env"))
    assert reference_dir(CFG, "esco", dotenv_path=env_file) == tmp_path / "from_env"


def test_default_is_config_relative_to_repo_root(tmp_path, monkeypatch):
    empty = tmp_path / ".env"
    empty.write_text("", encoding="utf-8")
    unset(monkeypatch, ENV["onet"])
    p = reference_dir(CFG, "onet", dotenv_path=empty)
    assert p.is_absolute() and p.parts[-3:] == ("data", "raw", "onet")
