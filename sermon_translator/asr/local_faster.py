"""Local Whisper via faster-whisper (CTranslate2). Used on Windows/Linux and Intel Macs.

Uses the NVIDIA GPU when CUDA is available, otherwise the CPU (int8).
"""
from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

import numpy as np

from ..filters import AsrResult
from .base import StatusCallback, merge_segments

log = logging.getLogger(__name__)


def _add_cuda_dll_dirs() -> None:
    """On Windows, make pip-installed NVIDIA libraries (cuBLAS/cuDNN) findable by CTranslate2."""
    if sys.platform != "win32":
        return
    roots = [Path(p) for p in sys.path if p]
    if getattr(sys, "frozen", False):
        roots.insert(0, Path(getattr(sys, "_MEIPASS", ".")))
    for root in roots:
        nvidia = root / "nvidia"
        if not nvidia.is_dir():
            continue
        for bin_dir in nvidia.glob("*/bin"):
            try:
                os.add_dll_directory(str(bin_dir))
                os.environ["PATH"] = str(bin_dir) + os.pathsep + os.environ.get("PATH", "")
            except OSError:
                pass


class FasterWhisperAsr:
    def __init__(self, model: str = "large-v3-turbo", language: str = "ko"):
        self.model_name = model
        self.language = language
        self._model = None
        self.device = "cpu"
        self.name = f"faster-whisper {model}"

    def load(self, status: StatusCallback) -> None:
        _add_cuda_dll_dirs()
        import ctranslate2
        from faster_whisper import WhisperModel

        try:
            has_cuda = ctranslate2.get_cuda_device_count() > 0
        except Exception:
            has_cuda = False
        self.device = "cuda" if has_cuda else "cpu"
        compute_type = "float16" if has_cuda else "int8"
        status(f"Loading speech model {self.model_name} on {self.device.upper()} "
               f"(first run downloads ~1.5 GB)…")
        gpu_note = ""
        try:
            self._model = WhisperModel(self.model_name, device=self.device, compute_type=compute_type)
            # Warm-up: also the first moment missing GPU libraries (cuBLAS/cuDNN) show up,
            # because CTranslate2 only loads them when it first runs the model.
            self.transcribe(np.zeros(16000, dtype=np.float32), prompt="", use_vad=False)
        except Exception:
            if not has_cuda:
                raise
            # NVIDIA card present but GPU libraries missing (e.g. the Standard edition): use the CPU.
            log.exception("GPU start failed; falling back to CPU")
            status("NVIDIA card found but GPU support isn't installed. Using the CPU (slower). "
                   "Install the NVIDIA edition for faster speech recognition…")
            self.device = "cpu"
            self._model = WhisperModel(self.model_name, device="cpu", compute_type="int8")
            self.transcribe(np.zeros(16000, dtype=np.float32), prompt="", use_vad=False)
            gpu_note = " · NVIDIA edition recommended"
        self.name = f"faster-whisper {self.model_name} ({self.device.upper()}{gpu_note})"

    def transcribe(self, audio: np.ndarray, prompt: str, use_vad: bool = True) -> AsrResult:
        segments, _info = self._model.transcribe(
            audio,
            language=self.language,
            task="transcribe",
            # On the CPU, greedy decoding (beam 1) is roughly twice as fast with little loss.
            beam_size=5 if self.device == "cuda" else 1,
            initial_prompt=prompt or None,
            condition_on_previous_text=False,
            # Silero speech detector inside faster-whisper: strips any non-speech the chunker
            # let through, which is what Whisper turns into phantom "감사합니다 / Thank you".
            vad_filter=use_vad,
            vad_parameters={"min_silence_duration_ms": 300, "speech_pad_ms": 200},
            without_timestamps=True,
            temperature=[0.0, 0.2, 0.4],
        )
        return merge_segments(segments)
