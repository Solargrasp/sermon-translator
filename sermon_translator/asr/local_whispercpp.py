"""Local Whisper on any graphics card (AMD, Intel Arc, NVIDIA) via whisper.cpp + Vulkan.

faster-whisper (CTranslate2) only uses NVIDIA cards, so on PCs with e.g. an AMD Radeon
it ran on the processor and fell behind. whisper.cpp's Vulkan build runs on every
modern graphics card. The Windows app ships whisper-server.exe (built with Vulkan by
our release workflow); this backend starts it on a private port and sends it chunks.
"""
from __future__ import annotations

import atexit
import logging
import os
import re
import subprocess
import sys
import time
from functools import lru_cache
from pathlib import Path

import httpx
import numpy as np

from ..filters import AsrResult
from .base import StatusCallback, merge_segments
from .cloud_openai import to_wav_bytes

log = logging.getLogger(__name__)

PORT = 11441
GGML_REPO = "ggerganov/whisper.cpp"
# 8-bit models: about half the size of the full ones, faster on graphics cards, near-identical accuracy.
GGML_MODELS = {
    "large-v3-turbo": ("ggml-large-v3-turbo-q8_0.bin", 0.9e9),
    "large-v3": ("ggml-large-v3-q5_0.bin", 1.1e9),
    "medium": ("ggml-medium-q8_0.bin", 0.8e9),
    "small": ("ggml-small-q8_0.bin", 0.26e9),
}
_EXE = "whisper-server.exe" if sys.platform == "win32" else "whisper-server"


def bundled_dir() -> Path | None:
    """Folder with whisper-server and its libraries, if this build includes them."""
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent)) / "whispercpp"
    else:
        key = {"win32": "windows", "darwin": "macos"}.get(sys.platform, "linux")
        base = Path(__file__).resolve().parents[2] / "packaging" / "whispercpp" / key
    return base if (base / _EXE).is_file() else None


@lru_cache(maxsize=1)
def gpu_names() -> tuple[str, ...]:
    """Names of this computer's graphics cards (Windows), e.g. 'AMD Radeon RX 6700'."""
    if sys.platform != "win32":
        return ()
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-Command", "(Get-CimInstance Win32_VideoController).Name"],
            capture_output=True, text=True, timeout=15, creationflags=0x08000000)
        return tuple(line.strip() for line in out.stdout.splitlines() if line.strip())
    except Exception:
        log.exception("could not list graphics cards")
        return ()


_GPU_RE = re.compile(r"radeon|nvidia|geforce|rtx|gtx|quadro|intel.*arc|\barc\b", re.I)


def capable_gpu() -> str | None:
    """A graphics card worth using for speech recognition (not basic display adapters)."""
    for name in gpu_names():
        if _GPU_RE.search(name):
            return name
    return None


def model_file(name: str) -> tuple[str, float]:
    return GGML_MODELS.get(name, GGML_MODELS["large-v3-turbo"])


class WhisperCppAsr:
    def __init__(self, model: str = "large-v3-turbo", language: str = "ko"):
        self.model_name = model
        self.language = language
        self.url = f"http://127.0.0.1:{PORT}"
        self.name = f"whisper.cpp {model}"
        self._proc: subprocess.Popen | None = None
        self._http = httpx.Client(timeout=httpx.Timeout(60.0, connect=5.0))

    def load(self, status: StatusCallback) -> None:
        from huggingface_hub import hf_hub_download

        folder = bundled_dir()
        if folder is None:
            raise RuntimeError("The graphics-card speech engine isn't included in this build.")
        filename, _ = model_file(self.model_name)
        status(f"Loading speech model {self.model_name} on the graphics card…")
        model_path = hf_hub_download(GGML_REPO, filename)  # already downloaded: returns the cached file

        self.close()
        from ..offline import data_base

        data_base().mkdir(parents=True, exist_ok=True)
        log_path = data_base() / "whisper-server.log"
        threads = str(max(2, min(8, (os.cpu_count() or 4) - 2)))
        cmd = [str(folder / _EXE), "-m", model_path, "--host", "127.0.0.1", "--port", str(PORT),
               "-l", self.language, "-t", threads]
        flags = 0x08000000 if sys.platform == "win32" else 0  # no console window
        with open(log_path, "wb") as log_file:
            self._proc = subprocess.Popen(cmd, cwd=str(folder), stdout=log_file, stderr=subprocess.STDOUT,
                                          creationflags=flags)
        atexit.register(self.close)

        deadline = time.monotonic() + 180  # loading from a slow USB drive can take a while
        while time.monotonic() < deadline:
            if self._proc.poll() is not None:
                raise RuntimeError(f"The graphics-card speech engine stopped while starting. Details: {log_path}")
            try:
                if self._http.get(self.url + "/health", timeout=2).status_code == 200:
                    break
            except Exception:
                pass
            time.sleep(0.5)
        else:
            raise RuntimeError("The graphics-card speech engine didn't start in time.")

        text = log_path.read_text(errors="replace")
        on_gpu = "no GPU found" not in text and re.search(r"using \S+ backend", text) is not None
        device = capable_gpu() or "graphics card"
        self.device = device if on_gpu else "CPU"
        self.name = f"whisper.cpp {self.model_name} ({self.device})"
        if not on_gpu:
            status("No usable graphics card found by Vulkan; running on the processor…")
        # Warm-up so the first real chunk isn't slow (compiles GPU kernels).
        self.transcribe(np.zeros(16000, dtype=np.float32), prompt="")

    def transcribe(self, audio: np.ndarray, prompt: str) -> AsrResult:
        data = {"response_format": "verbose_json", "language": self.language,
                "temperature": "0.0", "temperature_inc": "0.2"}
        if prompt:
            data["prompt"] = prompt
        r = self._http.post(self.url + "/inference",
                            files={"file": ("chunk.wav", to_wav_bytes(audio), "audio/wav")}, data=data)
        r.raise_for_status()
        body = r.json()
        segments = body.get("segments") or [{"text": body.get("text", "")}]
        return merge_segments(segments)

    def close(self) -> None:
        proc, self._proc = self._proc, None
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
