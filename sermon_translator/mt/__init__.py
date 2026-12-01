"""Translation backends (Korean text -> target language)."""
from __future__ import annotations

from ..config import Settings
from .base import Translator


def create_translator(kind: str, settings: Settings) -> Translator:
    if kind == "claude":
        from .claude import ClaudeTranslator

        return ClaudeTranslator(model=settings.claude_model, effort=settings.claude_effort)
    if kind == "ollama":
        from .. import offline
        from .ollama import OllamaTranslator

        # Use whichever Ollama was found (chosen location, the app's own copy / the USB drive,
        # one already running, or a standard install), starting it if needed.
        url, where = offline.runner_url(settings)
        translator = OllamaTranslator(model=settings.ollama_model, url=url)
        translator.name = f"Ollama ({settings.ollama_model}, {where})"
        translator.on_drive = where == "from this drive"
        return translator
    raise ValueError(f"unknown translator {kind}")
