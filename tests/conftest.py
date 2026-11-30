import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# Keep tests away from the real user config/documents folders.
_tmp = tempfile.mkdtemp(prefix="sermon-test-")
os.environ["XDG_CONFIG_HOME"] = os.path.join(_tmp, "config")
os.environ["XDG_DOCUMENTS_DIR"] = os.path.join(_tmp, "docs")
os.environ["HOME"] = _tmp

import pytest


@pytest.fixture(autouse=True)
def default_glossary():
    """Each test starts with the built-in glossary (tests that save one don't leak)."""
    from sermon_translator import glossary

    glossary.GLOSSARY_FILE.unlink(missing_ok=True)
    yield
    glossary.GLOSSARY_FILE.unlink(missing_ok=True)
