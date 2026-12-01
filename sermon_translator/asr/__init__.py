"""Speech recognition backends (Korean audio -> Korean text)."""
from __future__ import annotations

import platform
from pathlib import Path
import sys

from ..config import Settings
from .base import AsrBackend


def is_apple_silicon() -> bool:
    return sys.platform == "darwin" and platform.machine() == "arm64"


def speech_model_repo(settings: Settings) -> str:
    """Hugging Face repository of the local Whisper model this computer uses."""
    name = settings.local_asr_model
    if is_apple_silicon():
        from .local_mlx import MLX_REPOS

        return MLX_REPOS.get(name, name)
    from faster_whisper.utils import _MODELS

    return _MODELS.get(name, name)


def speech_model_ready(settings: Settings) -> bool:
    """True if the local Whisper model is already downloaded (e.g. onto the USB drive)."""
    try:
        from huggingface_hub import constants

        repo = speech_model_repo(settings)
    except Exception:
        return False
    snapshots = Path(constants.HF_HUB_CACHE) / ("models--" + repo.replace("/", "--")) / "snapshots"
    return snapshots.is_dir() and any(any(s.iterdir()) for s in snapshots.iterdir() if s.is_dir())


def download_speech_model(settings: Settings) -> None:
    """Download the local Whisper model into the Hugging Face cache (HF_HOME)."""
    from huggingface_hub import snapshot_download

    snapshot_download(speech_model_repo(settings))


def create_asr(settings: Settings) -> AsrBackend:
    if settings.asr_backend == "openai":
        from .cloud_openai import OpenAIAsr

        return OpenAIAsr(model=settings.cloud_asr_model, language=settings.source_lang)
    if is_apple_silicon():
        from .local_mlx import MlxWhisperAsr

        return MlxWhisperAsr(model=settings.local_asr_model, language=settings.source_lang)
    from .local_faster import FasterWhisperAsr

    return FasterWhisperAsr(model=settings.local_asr_model, language=settings.source_lang)
