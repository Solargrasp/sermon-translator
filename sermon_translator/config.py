"""Persistent settings for Sermon Translator."""
from __future__ import annotations

import json
import logging
import os
import sys
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

import platformdirs

APP_NAME = "SermonTranslator"
APP_DISPLAY_NAME = "Sermon Translator"

# ---------------------------------------------------------------------------
# Portable mode (e.g. running from a USB drive)
#
# If a file named portable.txt sits next to the app, everything the app keeps
# (settings, glossary, API keys, transcripts, usage, speech model, Ollama and
# its translation model) is stored in a "SermonTranslator-data" folder beside
# it instead of in this computer's user folders.
#   Windows: E:\Sermon Translator\portable.txt  (next to SermonTranslator.exe)
#   Mac:     /Volumes/USB/portable.txt          (next to "Sermon Translator.app")
# ---------------------------------------------------------------------------
PORTABLE_MARKER = "portable.txt"
PORTABLE_DATA_FOLDER = "SermonTranslator-data"
PORTABLE_ENV = "SERMON_TRANSLATOR_PORTABLE"  # for development: a data folder path


def app_folder() -> Path | None:
    """Folder holding the installed app: the .exe's folder, or the folder containing the .app.
    None when running from source."""
    if not getattr(sys, "frozen", False):
        return None
    exe = Path(sys.executable).resolve()
    for parent in exe.parents:
        if parent.suffix == ".app":
            return parent.parent
    return exe.parent


def _portable_data_dir() -> Path | None:
    if os.environ.get(PORTABLE_ENV):
        return Path(os.environ[PORTABLE_ENV]).resolve()
    folder = app_folder()
    if folder is not None and (folder / PORTABLE_MARKER).exists():
        return folder / PORTABLE_DATA_FOLDER
    return None


PORTABLE_DIR = _portable_data_dir()
PORTABLE = PORTABLE_DIR is not None

if PORTABLE:
    CONFIG_DIR = PORTABLE_DIR / "config"
    TRANSCRIPT_DIR = PORTABLE_DIR / "transcripts"
    MODELS_DIR = PORTABLE_DIR / "models"
    # Speech models (Whisper, via Hugging Face) download into the portable folder.
    # Must be set before huggingface_hub is imported, which happens later on demand.
    os.environ["HF_HOME"] = str(MODELS_DIR / "huggingface")
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")  # USB drives can't store symlinks
else:
    CONFIG_DIR = Path(platformdirs.user_config_dir(APP_NAME, appauthor=False))
    TRANSCRIPT_DIR = Path(platformdirs.user_documents_dir()) / APP_NAME
    MODELS_DIR = None
SETTINGS_FILE = CONFIG_DIR / "settings.json"

log = logging.getLogger(__name__)

# mode -> (speech recognition backend, translation backend)
MODES: dict[str, tuple[str, str]] = {
    "hybrid": ("local", "claude"),   # default: Whisper on this computer, Claude in the cloud
    "local": ("local", "ollama"),    # fully offline
    "cloud": ("cloud", "claude"),    # nothing heavy runs on this computer
}

LANGUAGE_NAMES = {"en": "English", "ja": "Japanese", "ko": "Korean"}

SETTINGS_VERSION = 2  # bump when saved settings need adjusting on load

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
    # Windows: "auto" picks NVIDIA CUDA (NVIDIA edition), else any graphics card via whisper.cpp
    # (AMD, Intel Arc, NVIDIA), else the processor. "faster-whisper" / "whisper.cpp" force one.
    local_asr_engine: str = "auto"
    cloud_asr_provider: str = "openai"   # Full Cloud speech recognition: "openai" or "elevenlabs"
    cloud_asr_model: str = "gpt-4o-transcribe"
    elevenlabs_model: str = "scribe_v2"

    # Translation
    claude_model: str = "claude-opus-5-5"
    claude_effort: str = "low"  # low keeps latency down; raise for more careful output
    ollama_model: str = "qwen2.5:7b"
    ollama_url: str = "http://localhost:11434"
    ollama_path: str = ""  # Ollama program the user chose (empty = find it automatically)
    fallback_to_local: bool = True  # if cloud translation fails (Wi-Fi drops), use Ollama
    context_segments: int = 6  # previous segments shown to the translator

    # Chunking: controls the latency/accuracy trade-off
    vad_aggressiveness: int = 2      # 0-3, higher = stricter about what counts as speech
    voice_threshold_mode: str = "auto"   # "auto": learn the room's noise; "manual": fixed level below
    voice_threshold_db: float = -40.0    # manual: sound louder than this (dBFS) counts as voice
    silence_ms: int = 450            # pause that ends a chunk
    short_silence_ms: int = 200      # shorter pause accepted once a chunk is "long enough"
    soft_max_seconds: float = 4.0    # after this, cut at the next short pause
    max_chunk_seconds: float = 7.0   # hard cut
    min_chunk_seconds: float = 0.6   # ignore blips shorter than this
    # A recognised piece shorter than this many (Korean) words that doesn't end a sentence waits
    # to be joined with the next piece, instead of becoming a lone 1-3 word caption. 1 = off.
    min_caption_words: int = 4

    # This sermon (optional, typed by the operator): helps recognise and translate the passage
    # and theme. Can be changed during a service.
    sermon_passage: str = ""   # e.g. "히브리서 10:19-25"
    sermon_topic: str = ""     # e.g. "믿음으로 나아가자"

    # Interface language for the operator screens: "auto" (follow the computer), "ko" or "en".
    # The audience screens (projector, phones) always show the translation.
    ui_language: str = "auto"

    # Server
    port: int = 8765
    lan_access: bool = True  # let phones on the same Wi-Fi open the viewer page
    save_transcripts: bool = True

    # Audience screen (projector)
    present_spacing: str = "normal"  # gap between lines: tight, normal, wide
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
        if self.voice_threshold_mode not in ("auto", "manual"):
            self.voice_threshold_mode = "auto"
        self.voice_threshold_db = max(-70.0, min(-5.0, float(self.voice_threshold_db)))
        if self.present_spacing not in ("tight", "normal", "wide"):
            self.present_spacing = "normal"
        if self.present_size not in ("S", "M", "L", "XL", "XXL"):
            self.present_size = "M"
        if self.local_asr_engine not in ("auto", "faster-whisper", "whisper.cpp"):
            self.local_asr_engine = "auto"
        if self.cloud_asr_provider not in ("openai", "elevenlabs"):
            self.cloud_asr_provider = "openai"
        self.silence_ms = max(150, min(1500, int(self.silence_ms)))
        self.soft_max_seconds = max(2.0, min(12.0, float(self.soft_max_seconds)))
        self.max_chunk_seconds = max(self.soft_max_seconds + 1.0, min(15.0, float(self.max_chunk_seconds)))
        self.min_caption_words = max(1, min(8, int(self.min_caption_words)))
        self.sermon_passage = " ".join(str(self.sermon_passage or "").split())[:200]
        self.sermon_topic = " ".join(str(self.sermon_topic or "").split())[:300]
        if self.ui_language not in ("auto", "ko", "en"):
            self.ui_language = "auto"
        if self.claude_effort not in ("low", "medium", "high", "xhigh", "max"):
            self.claude_effort = "low"

    def to_dict(self) -> dict:
        return {**asdict(self), "settings_version": SETTINGS_VERSION}

    @classmethod
    def load(cls, path: Path = SETTINGS_FILE) -> "Settings":
        s = cls()
        if path.exists():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                if data.get("settings_version", 1) < SETTINGS_VERSION:
                    # 0.2.1 saved the strictest speech detector (3), which rejected real speech
                    # from some microphones; go back to the default.
                    data.pop("vad_aggressiveness", None)
                s.update(data)
            except Exception:  # corrupted file: fall back to defaults
                log.exception("Could not read settings; using defaults")
        return s

    def save(self, path: Path = SETTINGS_FILE) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
