from __future__ import annotations

from typing import Protocol

from ..glossary import Entry


class Translator(Protocol):
    name: str

    def check(self) -> None:
        """Raise a RuntimeError with a user-friendly message if this backend can't be used."""

    def translate(self, text: str, context: list[tuple[str, str]], target_lang: str,
                  glossary: list[Entry]) -> str:
        """Translate one chunk. Returns '' if the chunk should not be shown."""
