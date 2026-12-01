"""Print the app version from pyproject.toml (the single source of truth)."""
import pathlib
import tomllib

ROOT = pathlib.Path(__file__).resolve().parent.parent


def version() -> str:
    with open(ROOT / "pyproject.toml", "rb") as f:
        return tomllib.load(f)["project"]["version"]


if __name__ == "__main__":
    print(version())
