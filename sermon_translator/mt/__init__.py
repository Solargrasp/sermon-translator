"""Translation backends (Korean text -> target language)."""
from __future__ import annotations

from ..config import Settings
from .base import Translator


def create_translator(kind: str, settings: Settings) -> Translator:
    if kind == "claude":
        from .claude import ClaudeTranslator

        return ClaudeTranslator(model=settings.claude_model, effort=settings.claude_effort)
    if kind == "ollama":
        from .ollama import OllamaTranslator

        return OllamaTranslator(model=settings.ollama_model, url=settings.ollama_url)
    raise ValueError(f"unknown translator {kind}")
