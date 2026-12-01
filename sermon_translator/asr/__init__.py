"""Speech recognition backends (Korean audio -> Korean text)."""
from __future__ import annotations

import platform
import sys
from functools import lru_cache
from pathlib import Path

from ..config import Settings
from .base import AsrBackend

ENGINES = ("auto", "faster-whisper", "whisper.cpp")


def is_apple_silicon() -> bool:
    return sys.platform == "darwin" and platform.machine() == "arm64"


@lru_cache(maxsize=1)
def nvidia_cuda_ready() -> bool:
    """True on the NVIDIA edition with an NVIDIA card: CTranslate2 can use CUDA."""
    if sys.platform == "darwin":
        return False
    try:
        import ctranslate2

        if ctranslate2.get_cuda_device_count() == 0:
            return False
    except Exception:
        return False
    # The Standard edition doesn't bundle cuBLAS/cuDNN, so CUDA would fail at the first chunk.
    roots = [Path(p) for p in sys.path if p]
    if getattr(sys, "frozen", False):
        roots.insert(0, Path(getattr(sys, "_MEIPASS", ".")))
    return any((r / "nvidia" / "cublas").is_dir() for r in roots)


def local_engine(settings: Settings) -> str:
    """Which local Whisper engine to use: 'mlx', 'faster-whisper' or 'whisper.cpp'."""
    if is_apple_silicon():
        return "mlx"
    from .local_whispercpp import bundled_dir, capable_gpu

    choice = getattr(settings, "local_asr_engine", "auto")
    if choice == "faster-whisper":
        return "faster-whisper"
    if choice == "whisper.cpp":
        return "whisper.cpp" if bundled_dir() else "faster-whisper"
    # auto: NVIDIA edition + NVIDIA card -> CUDA; any other graphics card -> whisper.cpp (Vulkan)
    if nvidia_cuda_ready():
        return "faster-whisper"
    if bundled_dir() and capable_gpu():
        return "whisper.cpp"
    return "faster-whisper"


def speech_model_repo(settings: Settings) -> str:
    """Hugging Face repository of the local Whisper model this computer uses."""
    name = settings.local_asr_model
    engine = local_engine(settings)
    if engine == "mlx":
        from .local_mlx import MLX_REPOS

        return MLX_REPOS.get(name, name)
    if engine == "whisper.cpp":
        from .local_whispercpp import GGML_REPO

        return GGML_REPO
    from faster_whisper.utils import _MODELS

    return _MODELS.get(name, name)


def speech_model_size(settings: Settings) -> float:
    if local_engine(settings) == "whisper.cpp":
        from .local_whispercpp import model_file

        return model_file(settings.local_asr_model)[1]
    return 1.6e9


def speech_model_ready(settings: Settings) -> bool:
    """True if the local Whisper model is already downloaded (e.g. onto the USB drive)."""
    try:
        if local_engine(settings) == "whisper.cpp":
            from huggingface_hub import try_to_load_from_cache

            from .local_whispercpp import GGML_REPO, model_file

            return isinstance(try_to_load_from_cache(GGML_REPO, model_file(settings.local_asr_model)[0]), str)
        from huggingface_hub import constants

        repo = speech_model_repo(settings)
    except Exception:
        return False
    snapshots = Path(constants.HF_HUB_CACHE) / ("models--" + repo.replace("/", "--")) / "snapshots"
    return snapshots.is_dir() and any(any(s.iterdir()) for s in snapshots.iterdir() if s.is_dir())


def download_speech_model(settings: Settings) -> None:
    """Download the local Whisper model into the Hugging Face cache (HF_HOME)."""
    if local_engine(settings) == "whisper.cpp":
        from huggingface_hub import hf_hub_download

        from .local_whispercpp import GGML_REPO, model_file

        hf_hub_download(GGML_REPO, model_file(settings.local_asr_model)[0])
        return
    from huggingface_hub import snapshot_download

    snapshot_download(speech_model_repo(settings))


def create_asr(settings: Settings) -> AsrBackend:
    if settings.asr_backend == "cloud" and settings.cloud_asr_provider == "elevenlabs":
        from .cloud_elevenlabs import ElevenLabsAsr

        return ElevenLabsAsr(model=settings.elevenlabs_model, language=settings.source_lang)
    if settings.asr_backend == "cloud":
        from .cloud_openai import OpenAIAsr

        return OpenAIAsr(model=settings.cloud_asr_model, language=settings.source_lang)
    engine = local_engine(settings)
    if engine == "mlx":
        from .local_mlx import MlxWhisperAsr

        return MlxWhisperAsr(model=settings.local_asr_model, language=settings.source_lang)
    if engine == "whisper.cpp":
        from .local_faster import FasterWhisperAsr
        from .local_whispercpp import WhisperCppAsr

        asr = WhisperCppAsr(model=settings.local_asr_model, language=settings.source_lang)
        # If the graphics card engine can't start on this PC, use the processor instead.
        asr.fallback = lambda: FasterWhisperAsr(model=settings.local_asr_model, language=settings.source_lang)
        return asr
    from .local_faster import FasterWhisperAsr

    return FasterWhisperAsr(model=settings.local_asr_model, language=settings.source_lang)
