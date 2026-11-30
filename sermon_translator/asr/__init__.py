"""Speech recognition backends (Korean audio -> Korean text)."""
from __future__ import annotations

import platform
import sys

from ..config import Settings
from .base import AsrBackend


def is_apple_silicon() -> bool:
    return sys.platform == "darwin" and platform.machine() == "arm64"


def create_asr(settings: Settings) -> AsrBackend:
    if settings.asr_backend == "openai":
        from .cloud_openai import OpenAIAsr

        return OpenAIAsr(model=settings.cloud_asr_model, language=settings.source_lang)
    if is_apple_silicon():
        from .local_mlx import MlxWhisperAsr

        return MlxWhisperAsr(model=settings.local_asr_model, language=settings.source_lang)
    from .local_faster import FasterWhisperAsr

    return FasterWhisperAsr(model=settings.local_asr_model, language=settings.source_lang)
