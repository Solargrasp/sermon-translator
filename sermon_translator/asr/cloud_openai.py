"""Cloud speech recognition (Full Cloud mode) via OpenAI's transcription API.

Claude does not do speech-to-text, so Full Cloud mode uses OpenAI for this
one step; translation still goes to Claude.
"""
from __future__ import annotations

import io
import wave

import numpy as np

from .. import keys
from ..filters import AsrResult
from ..segmenter import SAMPLE_RATE
from .base import StatusCallback


def to_wav_bytes(audio: np.ndarray) -> bytes:
    pcm = (np.clip(audio, -1.0, 1.0) * 32767).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SAMPLE_RATE)
        w.writeframes(pcm.tobytes())
    return buf.getvalue()


class OpenAIAsr:
    def __init__(self, model: str = "gpt-4o-transcribe", language: str = "ko"):
        self.model = model
        self.language = language
        self.name = f"OpenAI {model} (cloud)"
        self.cloud = True  # billed per audio minute; the pipeline reports usage
        self._client = None

    def load(self, status: StatusCallback) -> None:
        from openai import OpenAI

        key = keys.get_key("openai")
        if not key:
            raise RuntimeError("Full Cloud mode needs an OpenAI API key (Settings → API keys).")
        status("Connecting to cloud speech recognition…")
        self._client = OpenAI(api_key=key, timeout=15.0, max_retries=1)

    def transcribe(self, audio: np.ndarray, prompt: str) -> AsrResult:
        kwargs = {"prompt": prompt} if prompt else {}
        resp = self._client.audio.transcriptions.create(
            model=self.model,
            file=("chunk.wav", to_wav_bytes(audio), "audio/wav"),
            language=self.language,
            **kwargs,
        )
        return AsrResult(text=getattr(resp, "text", "") or "")
