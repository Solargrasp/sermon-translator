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
        if r.status_code >= 400:
            raise RuntimeError(explain_error(r.status_code, _detail(r), self.model))
        return AsrResult(text=(r.json().get("text") or "").strip())


def _detail(r: httpx.Response) -> str:
    """ElevenLabs puts the reason in {"detail": {"status": ..., "message": ...}} (or a list)."""
    try:
        d = r.json().get("detail")
    except Exception:
        return r.text[:300]
    if isinstance(d, dict):
        return " ".join(str(d.get(k, "")) for k in ("status", "message")).strip()
    if isinstance(d, list) and d:
        return "; ".join(str(x.get("msg", x)) if isinstance(x, dict) else str(x) for x in d)[:300]
    return str(d or r.text)[:300]


def explain_error(code: int, detail: str, model: str) -> str:
    """Turn an ElevenLabs error into what to do about it."""
    low = detail.lower()
    if code in (401, 403) and ("permission" in low or "missing_permissions" in low or "speech_to_text" in low):
        return ("ElevenLabs says this API key isn't allowed to use Speech to Text. On elevenlabs.io go to "
                "Developers → API keys, edit the key and set Speech to Text to \"Access\" (or create a "
                f"new key with it), then paste it in the API keys tab. ({detail})")
    if code == 401:
        return f"ElevenLabs rejected the API key: check it in the API keys tab. ({detail})"
    if code == 402 or "quota" in low or "credit" in low or "payment" in low or "plan" in low:
        return f"ElevenLabs refused because of your plan or credits: check your ElevenLabs subscription. ({detail})"
    if code == 422 and "model" in low:
        return (f"ElevenLabs doesn't accept the model \"{model}\" any more. Settings → Full Cloud speech "
                f"model: try \"scribe_v3\" or \"scribe_v1\". ({detail})")
    if code == 429:
        return f"ElevenLabs is rate-limiting requests (too many at once or plan limit). ({detail})"
    return f"ElevenLabs error {code}: {detail}"
