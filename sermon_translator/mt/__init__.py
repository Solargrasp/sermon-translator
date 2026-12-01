"""Translation backends (Korean text -> target language)."""
from __future__ import annotations

from ..config import Settings
from .base import Translator


def create_translator(kind: str, settings: Settings) -> Translator:
    if kind == "claude":
        from .claude import ClaudeTranslator

        return ClaudeTranslator(model=settings.claude_model, effort=settings.claude_effort)
    if kind == "ollama":
        from .. import portable
        from .ollama import OllamaTranslator

        url = settings.ollama_url
        drive = portable.ollama()
        if drive is not None and drive.installed():
            url = drive.ensure_running()  # portable mode: Ollama runs from the USB drive
        translator = OllamaTranslator(model=settings.ollama_model, url=url)
        if drive is not None and drive.installed():
            translator.name = f"Ollama ({settings.ollama_model}, from this drive)"
            translator.on_drive = True
        return translator
    raise ValueError(f"unknown translator {kind}")
