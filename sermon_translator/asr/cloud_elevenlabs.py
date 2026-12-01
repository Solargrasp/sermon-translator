"""Cloud speech recognition with ElevenLabs Scribe (Full Cloud mode, alternative to OpenAI)."""
from __future__ import annotations

import httpx
import numpy as np

from .. import keys
from ..filters import AsrResult
from .base import StatusCallback
from .cloud_openai import to_wav_bytes

API_URL = "https://api.elevenlabs.io/v1/speech-to-text"


class ElevenLabsAsr:
    def __init__(self, model: str = "scribe_v2", language: str = "ko"):
        self.model = model
        self.language = language
        self.name = f"ElevenLabs {model} (cloud)"
        self.cloud = True  # billed per audio minute; the pipeline reports usage
        self._http: httpx.Client | None = None

    def load(self, status: StatusCallback) -> None:
        key = keys.get_key("elevenlabs")
        if not key:
            raise RuntimeError("Full Cloud mode with ElevenLabs needs an ElevenLabs API key (API keys tab).")
        status("Connecting to ElevenLabs speech recognition…")
        # Short timeouts: a caption that arrives 20 s late is no use.
        self._http = httpx.Client(headers={"xi-api-key": key}, timeout=httpx.Timeout(15.0, connect=5.0))

    def transcribe(self, audio: np.ndarray, prompt: str) -> AsrResult:
        r = self._http.post(API_URL, files={"file": ("chunk.wav", to_wav_bytes(audio), "audio/wav")},
                            data={"model_id": self.model, "language_code": self.language,
                                  "tag_audio_events": "false"})
        if r.status_code == 401:
            raise RuntimeError("ElevenLabs rejected the API key (check the API keys tab).")
        if r.status_code >= 400:
            detail = r.text[:200]
            raise RuntimeError(f"ElevenLabs error {r.status_code}: {detail}")
        return AsrResult(text=(r.json().get("text") or "").strip())
