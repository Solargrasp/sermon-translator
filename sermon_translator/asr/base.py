from __future__ import annotations

from typing import Callable, Protocol

import numpy as np

from ..filters import AsrResult

StatusCallback = Callable[[str], None]


class AsrBackend(Protocol):
    name: str

    def load(self, status: StatusCallback) -> None:
        """Download/load the model. May take minutes on first run."""

    def transcribe(self, audio: np.ndarray, prompt: str) -> AsrResult:
        """Transcribe float32 16 kHz mono audio."""


def merge_segments(segments) -> AsrResult:
    """Combine Whisper sub-segments into one result (worst-case quality stats)."""
    segments = list(segments)
    if not segments:
        return AsrResult(text="")

    def get(s, key, default):
        return s.get(key, default) if isinstance(s, dict) else getattr(s, key, default)

    return AsrResult(
        text=" ".join(get(s, "text", "").strip() for s in segments).strip(),
        no_speech_prob=max(get(s, "no_speech_prob", 0.0) for s in segments),
        avg_logprob=min(get(s, "avg_logprob", 0.0) for s in segments),
        compression_ratio=max(get(s, "compression_ratio", 1.0) for s in segments),
    )
