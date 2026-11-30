"""Post the end of a failed build log as a GitHub Actions error annotation.

Annotations are visible through the public API and on the run page, so a
failure can be diagnosed without downloading logs.
Usage: python packaging/ci_annotate.py build.log "macOS build"
"""
import sys
from pathlib import Path

path, title = sys.argv[1], sys.argv[2]
try:
    text = Path(path).read_text(encoding="utf-8", errors="replace")
except OSError:
    text = f"(no log at {path})"
tail = text[-3500:]
tail = tail.replace("%", "%25").replace("\r", "").replace("\n", "%0A")
print(f"::error title={title} failed::{tail}")
