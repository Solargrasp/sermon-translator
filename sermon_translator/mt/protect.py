"""Exact glossary replacements.

Before translation, every Korean term marked "exact" is swapped for a
placeholder such as [[1]]. The translator is told to copy placeholders
through unchanged, and afterwards each placeholder is replaced with the
exact target text. The model never sees the term, so it cannot reword it.
"""
from __future__ import annotations

import logging
import re

from ..glossary import Entry

log = logging.getLogger(__name__)

PLACEHOLDER_RE = re.compile(r"\[\[\s*(\d+)\s*\]\]")


def _key(s: str) -> str:
    return re.sub(r"\s+", "", s)


def protect(text: str, entries: list[Entry], lang: str) -> tuple[str, dict[str, str]]:
    """Replace exact-entry Korean terms with numbered placeholders."""
    exact = [e for e in entries if e.exact and e.target(lang)]
    if not exact:
        return text, {}
    lookup: dict[str, str] = {}
    for e in exact:
        lookup.setdefault(_key(e.ko), e.target(lang))  # first row wins on duplicates
    # Longest terms first, so "김영수 목사님" wins over "목사님"; spacing is flexible
    # because speech recognition often adds or drops spaces in Korean names.
    terms = sorted(lookup, key=len, reverse=True)
    pattern = re.compile("|".join(r"\s*".join(map(re.escape, t)) for t in terms))
    mapping: dict[str, str] = {}

    def sub(m: re.Match) -> str:
        target = lookup[_key(m.group(0))]
        for num, value in mapping.items():
            if value == target:
                return f"[[{num}]]"
        num = str(len(mapping) + 1)
        mapping[num] = target
        return f"[[{num}]]"

    return pattern.sub(sub, text), mapping


def restore(output: str, mapping: dict[str, str]) -> str:
    """Put the exact target text back in place of the placeholders."""
    if not mapping:
        return output
    missing = [n for n in mapping if not re.search(rf"\[\[\s*{n}\s*\]\]", output)]
    if missing:
        log.warning("Translator dropped exact term(s): %s", [mapping[n] for n in missing])
    starts_with_placeholder = bool(PLACEHOLDER_RE.match(output.lstrip("\"'“ ")))
    out = PLACEHOLDER_RE.sub(lambda m: mapping.get(m.group(1), ""), output)
    out = re.sub(r"[ \t]{2,}", " ", out).strip()
    if starts_with_placeholder and out[:1].islower():
        out = out[0].upper() + out[1:]  # "the Lord said…" at the start of a caption
    return out


def translate(engine, text: str, context: list[tuple[str, str]], lang: str, glossary: list[Entry]) -> str:
    """Translate one chunk with exact glossary replacements applied."""
    protected, mapping = protect(text, glossary, lang)
    out = engine.translate(protected, context, lang, glossary)
    return restore(out, mapping) if out else out
