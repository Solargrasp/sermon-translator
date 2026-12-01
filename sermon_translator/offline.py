"""Offline engines: finding Ollama, and downloading things only when the user asks.

Nothing here downloads on its own. The operator window asks first (Start →
"Offline translation (Ollama) not found" / "Speech model not downloaded yet")
and shows progress while the download runs.
"""
from __future__ import annotations

import logging
import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import httpx
import platformdirs

from . import config
from .portable import PortableOllama, folder_size, os_key, pull_model

log = logging.getLogger(__name__)

SIZES = {  # approximate downloads, shown to the user before they agree
    "speech": 1.6e9,
    "ollama": {"windows": 1.7e9, "macos": 0.2e9, "linux": 1.9e9},
    "model": 4.7e9,
}


def data_base() -> Path:
    """Where the app keeps its own copy of Ollama: the USB drive in portable mode."""
    if config.PORTABLE:
        return config.PORTABLE_DIR
    return Path(platformdirs.user_data_dir(config.APP_NAME, appauthor=False))


_managed: PortableOllama | None = None
_external: dict[str, PortableOllama] = {}


def managed() -> PortableOllama:
    global _managed
    if _managed is None or _managed.root != data_base() / "ollama":
        _managed = PortableOllama(data_base())
    return _managed


def default_models_dir() -> Path:
    """Where an installed Ollama keeps its models (it reads OLLAMA_MODELS, else ~/.ollama/models)."""
    return Path(os.environ.get("OLLAMA_MODELS") or Path.home() / ".ollama" / "models")


def models_dir_for(binary: Path) -> Path:
    """Where the models for this Ollama program are. A copy the app downloaded (…/ollama/windows/
    ollama.exe, e.g. on a USB drive) keeps them in …/ollama/models next to it; an Ollama installed
    from ollama.com uses OLLAMA_MODELS or ~/.ollama/models."""
    for parent in list(binary.parents)[:3]:
        if parent.name == "ollama" and (parent / "models").is_dir():
            return parent / "models"
    return default_models_dir()


def external(binary: Path) -> PortableOllama:
    key = str(binary)
    if key not in _external:
        _external[key] = PortableOllama(data_base(), binary=binary, models_dir=models_dir_for(binary))
    return _external[key]


def normalize_path(path: str) -> Path | None:
    """Accept the program itself, its folder, or (Mac) Ollama.app."""
    p = Path(path.strip().strip('"')).expanduser()
    if p.suffix == ".app":
        p = p / "Contents" / "Resources" / "ollama"
    if p.is_dir():
        name = "ollama.exe" if os_key() == "windows" else "ollama"
        hits = [x for x in p.rglob(name) if x.is_file()]
        p = hits[0] if hits else p / name
    return p if p.is_file() else None


def validate(binary: Path) -> str:
    """Run `ollama --version`; returns its output or raises with a friendly message."""
    try:
        flags = 0x08000000 if os_key() == "windows" else 0
        out = subprocess.run([str(binary), "--version"], capture_output=True, text=True, timeout=15,
                             creationflags=flags)
    except Exception as e:
        raise RuntimeError(f"That file couldn't be run as Ollama ({e}).") from None
    text = (out.stdout + out.stderr).strip()
    if "ollama" not in text.lower():
        raise RuntimeError("That doesn't look like Ollama. Choose ollama.exe (Windows) or Ollama.app (Mac).")
    return text


def _known_install_paths() -> list[Path]:
    home = Path.home()
    paths = {
        "windows": [Path(os.environ.get("LOCALAPPDATA", home / "AppData/Local")) / "Programs/Ollama/ollama.exe",
                    Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Ollama/ollama.exe"],
        "macos": [Path("/Applications/Ollama.app/Contents/Resources/ollama"),
                  home / "Applications/Ollama.app/Contents/Resources/ollama",
                  Path("/opt/homebrew/bin/ollama"), Path("/usr/local/bin/ollama")],
        "linux": [Path("/usr/local/bin/ollama"), Path("/usr/bin/ollama")],
    }[os_key()]
    which = shutil.which("ollama")
    if which:
        paths.append(Path(which))
    return paths


def _beside_app() -> Path | None:
    """Ollama downloaded earlier into SermonTranslator-data next to the app (e.g. on a USB drive)."""
    folder = config.app_folder()
    if folder is None:
        return None
    name = "ollama.exe" if os_key() == "windows" else "ollama"
    exe = folder / config.PORTABLE_DATA_FOLDER / "ollama" / os_key() / name
    return exe if exe.is_file() else None


def _running_models(url: str) -> set[str] | None:
    try:
        r = httpx.get(url.rstrip("/") + "/api/tags", timeout=1.5)
        r.raise_for_status()
        return {m.get("name", "") for m in r.json().get("models", [])}
    except Exception:
        return None


def locate(settings) -> dict:
    """Find an Ollama to use, without starting or downloading anything."""
    model = settings.ollama_model
    if settings.ollama_path:
        exe = normalize_path(settings.ollama_path)
        if exe:
            o = external(exe)
            return {"found": True, "source": "chosen", "binary": str(exe), "model_ready": o.has_model(model)}
    m = managed()
    if m.installed():
        return {"found": True, "source": "drive" if config.PORTABLE else "app",
                "binary": str(m.binary()), "model_ready": m.has_model(model)}
    beside = _beside_app()
    if beside is not None:  # a drive copy next to the app, even if portable mode is currently off
        return {"found": True, "source": "beside", "binary": str(beside),
                "model_ready": external(beside).has_model(model)}
    names = _running_models(settings.ollama_url)
    if names is not None:
        return {"found": True, "source": "running", "url": settings.ollama_url,
                "model_ready": model in names or f"{model}:latest" in names}
    for p in _known_install_paths():
        if p.is_file():
            return {"found": True, "source": "installed", "binary": str(p),
                    "model_ready": external(p).has_model(model)}
    return {"found": False, "model_ready": False}


def runner_url(settings, require_model: bool = True) -> tuple[str, str]:
    """Make the located Ollama ready to translate. Returns (url, description)."""
    info = locate(settings)
    if not info["found"]:
        raise RuntimeError("Offline translation (Ollama) wasn't found. Press Start to choose or download it.")
    if require_model and not info["model_ready"]:
        raise RuntimeError(f"The translation model {settings.ollama_model} isn't downloaded yet. "
                           "Press Start to download it.")
    if info["source"] == "running":
        return info["url"], "local"
    runner = managed() if info["source"] in ("drive", "app") else external(Path(info["binary"]))
    label = "from this drive" if info["source"] in ("drive", "beside") else "local"
    return runner.ensure_running(), label


def stop_all() -> None:
    for o in [_managed, *_external.values()]:
        if o is not None:
            o.stop()


class DownloadJob:
    """Downloads the parts the user agreed to, in the background, with progress."""

    def __init__(self):
        self.state: dict = {"running": False}
        self._lock = threading.Lock()

    def snapshot(self) -> dict:
        with self._lock:
            return dict(self.state)

    def _set(self, **kw) -> None:
        with self._lock:
            self.state.update(kw)

    def start(self, settings, speech: bool, ollama: bool, model: bool) -> None:
        with self._lock:
            if self.state.get("running"):
                return
            self.state = {"running": True, "message": "Starting…", "fraction": None, "error": None, "done": False}
        threading.Thread(target=self._run, args=(settings, speech, ollama, model), daemon=True).start()

    def _run(self, settings, speech: bool, ollama: bool, model: bool) -> None:
        def progress(message: str, fraction: float | None) -> None:
            self._set(message=message, fraction=fraction)

        try:
            if speech:
                from .asr import download_speech_model, speech_model_ready

                if not speech_model_ready(settings):
                    from huggingface_hub import constants

                    cache = Path(constants.HF_HUB_CACHE)
                    start = folder_size(cache)
                    size = _speech_size(settings)
                    stop = threading.Event()

                    def watch():  # estimate progress from how much has arrived on disk
                        while not stop.wait(1.0):
                            got = folder_size(cache) - start
                            progress(f"Downloading speech recognition model (about {size / 1e9:.1f} GB)…",
                                     max(0.0, min(0.99, got / size)))

                    threading.Thread(target=watch, daemon=True).start()
                    try:
                        download_speech_model(settings)
                    finally:
                        stop.set()
            if ollama and not locate(settings)["found"]:
                managed().install(progress)
            if model:
                info = locate(settings)
                if not info["found"]:
                    raise RuntimeError("Ollama isn't available to download the translation model.")
                if not info["model_ready"]:
                    url, _ = runner_url(settings, require_model=False)
                    pull_model(url, settings.ollama_model, progress)
            self._set(running=False, done=True, fraction=1.0, message="Download complete.")
        except Exception as e:
            log.exception("download failed")
            self._set(running=False, message="The download didn't finish.",
                      error=f"The download didn't finish ({e}). Check the internet connection.")


def _speech_size(settings) -> float:
    try:
        from .asr import speech_model_size

        return speech_model_size(settings)
    except Exception:
        return SIZES["speech"]


def status(settings, job: DownloadJob) -> dict:
    from .asr import speech_model_ready

    return {
        "ollama": locate(settings),
        "speech_ready": settings.asr_backend != "local" or speech_model_ready(settings),
        "sizes": {"speech": _speech_size(settings), "ollama": SIZES["ollama"][os_key()], "model": SIZES["model"]},
        "computer": {"windows": "Windows", "macos": "Mac", "linux": "Linux"}[os_key()],
        "job": job.snapshot(),
    }
