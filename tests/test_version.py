import tomllib
from pathlib import Path

import sermon_translator


def test_app_version_matches_pyproject():
    root = Path(__file__).resolve().parents[1]
    with open(root / "pyproject.toml", "rb") as f:
        assert sermon_translator.__version__ == tomllib.load(f)["project"]["version"]
