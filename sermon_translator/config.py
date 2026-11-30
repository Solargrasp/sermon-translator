"""Persistent settings for Sermon Translator."""
from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

import platformdirs

APP_NAME = "SermonTranslator"
APP_DISPLAY_NAME = "Sermon Translator"

CONFIG_DIR = Path(platformdirs.user_config_dir(APP_NAME, appauthor=False))
TRANSCRIPT_DIR = Path(platformdirs.user_documents_dir()) / APP_NAME
SETTINGS_FILE = CONFIG_DIR / "settings.json"

log = logging.getLogger(__name__)

# mode -> (speech recognition backend, translation backend)
MODES: dict[str, tuple[str, str]] = {
    "hybrid": ("local", "claude"),   # default: Whisper on this computer, Claude in the cloud
    "local": ("local", "ollama"),    # fully offline
    "cloud": ("openai", "claude"),   # nothing heavy runs on this computer
}

LANGUAGE_NAMES = {"en": "English", "ja": "Japanese", "ko": "Korean"}

# Models offered in the settings dropdown for cloud translation.
CLAUDE_MODELS = ["claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"]


@dataclass
class Settings:
    mode: str = "hybrid"
    source_lang: str = "ko"
    target_langs: list[str] = field(default_factory=lambda: ["en"])

    # Audio input
    input_device: int | None = None  # None = system default

    # Speech recognition
    local_asr_model: str = "large-v3-turbo"
    cloud_asr_model: str = "gpt-4o-transcribe"

    # Translation
    claude_model: str = "claude-opus-5-5"
    claude_effort: str = "low"  # low keeps latency down; raise for more careful output
    ollama_model: str = "qwen2.5:7b"
    ollama_url: str = "http://localhost:11434"
    fallback_to_local: bool = True  # if cloud translation fails (Wi-Fi drops), use Ollama
    context_segments: int = 6  # previous segments shown to the translator

    # Chunking: controls the latency/accuracy trade-off
    vad_aggressiveness: int = 2      # 0-3, higher = stricter about what counts as speech
    silence_ms: int = 450            # pause that ends a chunk
    short_silence_ms: int = 200      # shorter pause accepted once a chunk is "long enough"
    soft_max_seconds: float = 4.0    # after this, cut at the next short pause
    max_chunk_seconds: float = 7.0   # hard cut
    min_chunk_seconds: float = 0.6   # ignore blips shorter than this

    # Server
    port: int = 8765
    lan_access: bool = True  # let phones on the same Wi-Fi open the viewer page
    save_transcripts: bool = True

    # Audience screen (projector)
    present_lines: int = 2           # caption lines shown at once
    present_size: str = "M"          # S, M, L, XL
    present_show_korean: bool = False
    present_show_qr: bool = True     # small "follow on your phone" QR code in the corner

    @property
    def asr_backend(self) -> str:
        return MODES.get(self.mode, MODES["hybrid"])[0]

    @property
    def mt_backend(self) -> str:
        return MODES.get(self.mode, MODES["hybrid"])[1]

    def update(self, data: dict) -> None:
        names = {f.name for f in fields(self)}
        for key, value in data.items():
            if key in names:
                setattr(self, key, value)
        self.validate()

    def validate(self) -> None:
        if self.mode not in MODES:
            self.mode = "hybrid"
        self.target_langs = [l for l in self.target_langs if l in ("en", "ja")] or ["en"]
        self.vad_aggressiveness = max(0, min(3, int(self.vad_aggressiveness)))
        self.present_lines = max(1, min(4, int(self.present_lines)))
        if self.present_size not in ("S", "M", "L", "XL"):
            self.present_size = "M"
        if self.claude_effort not in ("low", "medium", "high", "xhigh", "max"):
            self.claude_effort = "low"

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def load(cls, path: Path = SETTINGS_FILE) -> "Settings":
        s = cls()
        if path.exists():
            try:
                s.update(json.loads(path.read_text(encoding="utf-8")))
            except Exception:  # corrupted file: fall back to defaults
                log.exception("Could not read settings; using defaults")
        return s

    def save(self, path: Path = SETTINGS_FILE) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
