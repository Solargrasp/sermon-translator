"""Portable mode: everything on a USB drive, including offline translation.

Layout of the portable data folder (next to the app on the drive):

    SermonTranslator-data/
        config/        settings.json, glossary.txt, keys.json, usage.jsonl, app.log
        transcripts/   one Markdown file per service
        models/huggingface/   Whisper speech models
        ollama/windows/ | ollama/macos/   Ollama program for each computer type
        ollama/models/        Ollama translation models (shared by Windows and Mac)

Ollama runs straight from the drive on its own port, so nothing has to be
installed on the computer the drive is plugged into.
"""
from __future__ import annotations

import atexit
import json
import logging
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import threading
import time
import zipfile
from pathlib import Path
from typing import Callable

import httpx

from . import config
from .config import PORTABLE_DATA_FOLDER, PORTABLE_MARKER, app_folder

log = logging.getLogger(__name__)

OLLAMA_PORT = 11439  # not Ollama's usual 11434, so it never clashes with an installed copy
OLLAMA_DOWNLOADS = {
    "windows": "https://github.com/ollama/ollama/releases/latest/download/ollama-windows-amd64.zip",
    "macos": "https://github.com/ollama/ollama/releases/latest/download/ollama-darwin.tgz",
    "linux": "https://github.com/ollama/ollama/releases/latest/download/ollama-linux-amd64.tgz",
}
# Rough download sizes, for the free-space check and progress estimates.
SPEECH_MODEL_BYTES = 1.7e9
# Ollama: download + unpacked copy, both on the drive while unpacking (measured 2026-12:
# Windows 1.7 GB download -> 2.4 GB unpacked; Mac 0.19 GB -> 0.64 GB).
OLLAMA_BYTES = {"windows": 4.2e9, "macos": 0.9e9, "linux": 4.2e9}
TRANSLATION_MODEL_BYTES = 4.8e9
FAT_LIMIT = 4 * 1024**3 - 1  # largest file FAT32 can store


def os_key() -> str:
    if sys.platform == "win32":
        return "windows"
    if sys.platform == "darwin":
        return "macos"
    return "linux"


# ---------------------------------------------------------------------------
# Drive checks
# ---------------------------------------------------------------------------
def filesystem_of(path: Path) -> str:
    """Name of the file system holding `path` (e.g. NTFS, exFAT, FAT32, apfs), or '' if unknown."""
    path = Path(path).resolve()
    try:
        if sys.platform == "win32":
            import ctypes

            root = os.path.splitdrive(str(path))[0] + "\\"
            buf = ctypes.create_unicode_buffer(64)
            ok = ctypes.windll.kernel32.GetVolumeInformationW(
                ctypes.c_wchar_p(root), None, 0, None, None, None, buf, len(buf))
            return buf.value if ok else ""
        # macOS / Linux: find the longest mount point containing the path.
        out = subprocess.run(["mount"], capture_output=True, text=True, timeout=5).stdout
        best, fs = "", ""
        for line in out.splitlines():
            # macOS: "/dev/disk4s1 on /Volumes/USB (exfat, local, ...)"
            # Linux: "/dev/sdb1 on /media/usb type vfat (rw,...)"
            if " on " not in line:
                continue
            rest = line.split(" on ", 1)[1]
            if " type " in rest:
                mnt, after = rest.split(" type ", 1)
                kind = after.split()[0]
            elif " (" in rest:
                mnt, after = rest.rsplit(" (", 1)
                kind = after.split(",")[0].rstrip(")")
            else:
                continue
            if (str(path) == mnt or str(path).startswith(mnt.rstrip("/") + "/")) and len(mnt) > len(best):
                best, fs = mnt, kind
        return fs
    except Exception:
        log.exception("could not detect file system")
        return ""


def is_fat(fs: str) -> bool:
    return fs.lower() in {"fat", "fat32", "vfat", "msdos", "fat16"}


# ---------------------------------------------------------------------------
# Turning portable mode on / off (takes effect after restarting the app)
# ---------------------------------------------------------------------------
def can_enable() -> bool:
    return app_folder() is not None


def enable(copy_key: bool) -> Path:
    """Create portable.txt next to the app and copy this computer's settings onto the drive."""
    folder = app_folder()
    if folder is None:
        raise RuntimeError("Portable mode is only available in the installed app.")
    data = folder / PORTABLE_DATA_FOLDER
    new_config = data / "config"
    new_config.mkdir(parents=True, exist_ok=True)
    for name in ("settings.json", "glossary.txt", "usage.jsonl"):
        src = config.CONFIG_DIR / name
        if src.exists() and not (new_config / name).exists():
            shutil.copy2(src, new_config / name)
    if copy_key:
        from . import keys

        stored = {n: keys.get_key(n) for n in keys.ENV_VARS}
        stored = {n: v for n, v in stored.items() if v}
        if stored:
            (new_config / "keys.json").write_text(json.dumps(stored), encoding="utf-8")
    (folder / PORTABLE_MARKER).write_text(
        "This file switches Sermon Translator to portable mode.\n"
        f"Everything it keeps is stored in the {PORTABLE_DATA_FOLDER} folder next to it.\n"
        "Delete this file to go back to storing data on the computer.\n", encoding="utf-8")
    return data


def disable() -> None:
    folder = app_folder()
    if folder is not None:
        (folder / PORTABLE_MARKER).unlink(missing_ok=True)


def mac_translocated() -> bool:
    """macOS sometimes runs downloaded apps from a hidden temporary copy, which breaks portable mode."""
    return sys.platform == "darwin" and "/AppTranslocation/" in sys.executable


# ---------------------------------------------------------------------------
# Ollama running from the drive
# ---------------------------------------------------------------------------
class PortableOllama:
    def __init__(self, data_dir: Path):
        self.root = Path(data_dir) / "ollama"
        self.models_dir = self.root / "models"
        self.bin_dir = self.root / os_key()
        self.url = f"http://127.0.0.1:{OLLAMA_PORT}"
        self._proc: subprocess.Popen | None = None
        self._lock = threading.Lock()

    def binary(self) -> Path | None:
        name = "ollama.exe" if os_key() == "windows" else "ollama"
        if not self.bin_dir.is_dir():
            return None
        direct = self.bin_dir / name
        if direct.is_file():
            return direct
        for p in self.bin_dir.rglob(name):
            if p.is_file():
                return p
        return None

    def installed(self) -> bool:
        return self.binary() is not None

    def has_model(self, model: str) -> bool:
        """Check Ollama's manifest folder directly, without starting it."""
        name, _, tag = model.partition(":")
        tag = tag or "latest"
        parts = name.split("/")
        if len(parts) == 1:
            parts = ["library", *parts]
        return (self.models_dir / "manifests" / "registry.ollama.ai" / Path(*parts) / tag).is_file()

    def _responding(self) -> bool:
        try:
            return httpx.get(self.url + "/api/tags", timeout=1.0).status_code == 200
        except Exception:
            return False

    def ensure_running(self, timeout: float = 30.0) -> str:
        """Start `ollama serve` from the drive if it isn't running yet. Returns its URL."""
        with self._lock:
            if self._responding():
                return self.url
            exe = self.binary()
            if exe is None:
                raise RuntimeError("Offline translation isn't set up on this drive yet "
                                   "(Settings → Portable mode → Prepare this drive).")
            if os_key() != "windows":
                exe.chmod(exe.stat().st_mode | 0o111)
            env = dict(os.environ, OLLAMA_MODELS=str(self.models_dir),
                       OLLAMA_HOST=f"127.0.0.1:{OLLAMA_PORT}", OLLAMA_KEEP_ALIVE="60m")
            self.models_dir.mkdir(parents=True, exist_ok=True)
            flags = 0x08000000 if os_key() == "windows" else 0  # CREATE_NO_WINDOW: no console pops up
            log_file = open(self.root / "ollama.log", "ab")  # noqa: SIM115 - kept open for the process
            self._proc = subprocess.Popen([str(exe), "serve"], env=env, cwd=str(exe.parent),
                                          stdout=log_file, stderr=subprocess.STDOUT, creationflags=flags)
            atexit.register(self.stop)
            deadline = time.monotonic() + timeout
            while time.monotonic() < deadline:
                if self._proc.poll() is not None:
                    raise RuntimeError(f"Ollama on the drive stopped immediately (see {self.root / 'ollama.log'}).")
                if self._responding():
                    return self.url
                time.sleep(0.3)
            raise RuntimeError("Ollama on the drive didn't start in time.")

    def stop(self) -> None:
        proc, self._proc = self._proc, None
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()

    # ---- setup ----------------------------------------------------------
    def install(self, progress: Callable[[str, float | None], None]) -> None:
        """Download Ollama for this computer type onto the drive and unpack it."""
        url = OLLAMA_DOWNLOADS[os_key()]
        self.root.mkdir(parents=True, exist_ok=True)
        archive = self.root / ("download.zip" if url.endswith(".zip") else "download.tgz")
        try:
            _download(url, archive, lambda f: progress("Downloading Ollama (offline translation engine)…", f))
            progress("Unpacking Ollama onto the drive…", None)
            tmp = self.root / (os_key() + ".partial")
            shutil.rmtree(tmp, ignore_errors=True)
            _extract(archive, tmp)
            shutil.rmtree(self.bin_dir, ignore_errors=True)
            tmp.rename(self.bin_dir)
        finally:
            archive.unlink(missing_ok=True)
        if self.binary() is None:
            raise RuntimeError("The Ollama download didn't contain the program. Please try again later.")

    def pull(self, model: str, progress: Callable[[str, float | None], None]) -> None:
        """Download a translation model into the drive's Ollama model folder."""
        self.ensure_running()
        layers: dict[str, tuple[int, int]] = {}
        with httpx.stream("POST", self.url + "/api/pull", json={"model": model, "stream": True},
                          timeout=httpx.Timeout(None, connect=10)) as r:
            r.raise_for_status()
            for line in r.iter_lines():
                if not line.strip():
                    continue
                msg = json.loads(line)
                if msg.get("error"):
                    raise RuntimeError(f"Ollama couldn't download {model}: {msg['error']}")
                if msg.get("digest") and msg.get("total"):
                    layers[msg["digest"]] = (msg.get("completed", 0), msg["total"])
                done = sum(c for c, _ in layers.values())
                total = sum(t for _, t in layers.values())
                progress(f"Downloading translation model {model}…", done / total if total else None)


def _download(url: str, dest: Path, progress: Callable[[float | None], None]) -> None:
    with httpx.stream("GET", url, follow_redirects=True, timeout=httpx.Timeout(60, connect=15)) as r:
        r.raise_for_status()
        total = int(r.headers.get("content-length") or 0)
        got = 0
        last = 0.0
        with open(dest, "wb") as f:
            for chunk in r.iter_bytes(1 << 20):
                f.write(chunk)
                got += len(chunk)
                if time.monotonic() - last > 0.5:
                    last = time.monotonic()
                    progress(got / total if total else None)


def _extract(archive: Path, dest: Path) -> None:
    """Unpack an archive. Symbolic links (used in the Mac download) become plain copies,
    because USB drives formatted as exFAT/FAT can't store links."""
    dest.mkdir(parents=True, exist_ok=True)
    base = dest.resolve()

    def safe(name: str) -> Path:
        target = (dest / name).resolve()
        if base != target and base not in target.parents:
            raise RuntimeError(f"Unsafe path in archive: {name}")
        return target

    if archive.suffix == ".zip":
        with zipfile.ZipFile(archive) as z:
            for info in z.infolist():
                target = safe(info.filename)
                if info.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                with z.open(info) as src, open(target, "wb") as out:
                    shutil.copyfileobj(src, out, 1 << 20)
        return

    links: list[tuple[Path, str]] = []
    with tarfile.open(archive, "r:*") as t:
        for m in t.getmembers():
            target = safe(m.name)
            if m.isdir():
                target.mkdir(parents=True, exist_ok=True)
            elif m.issym() or m.islnk():
                links.append((target, m.linkname))
            elif m.isfile():
                target.parent.mkdir(parents=True, exist_ok=True)
                with t.extractfile(m) as src, open(target, "wb") as out:
                    shutil.copyfileobj(src, out, 1 << 20)
                if m.mode & 0o111:
                    target.chmod(0o755)
    # Copy the file each link points to. Repeat, because a link can point to another link.
    pending = list(links)
    while pending:
        remaining = []
        for target, linkname in pending:
            source = (target.parent / linkname).resolve()
            if base not in source.parents:
                continue  # link points outside the archive: skip it
            if source.is_file():
                shutil.copy2(source, target)
            else:
                remaining.append((target, linkname))
        if len(remaining) == len(pending):
            break  # nothing more can be resolved
        pending = remaining


# ---------------------------------------------------------------------------
# Status and "Prepare this drive"
# ---------------------------------------------------------------------------
_ollama: PortableOllama | None = None


def ollama() -> PortableOllama | None:
    global _ollama
    if not config.PORTABLE:
        return None
    if _ollama is None:
        _ollama = PortableOllama(config.PORTABLE_DIR)
    return _ollama


class PrepareJob:
    """Downloads everything needed for offline use onto the drive, in the background."""

    def __init__(self):
        self.state: dict = {"running": False}
        self._lock = threading.Lock()

    def snapshot(self) -> dict:
        with self._lock:
            return dict(self.state)

    def _set(self, **kw) -> None:
        with self._lock:
            self.state.update(kw)

    def start(self, settings, speech: bool, translation: bool) -> None:
        with self._lock:
            if self.state.get("running"):
                return
            self.state = {"running": True, "message": "Starting…", "fraction": None, "error": None, "done": False}
        threading.Thread(target=self._run, args=(settings, speech, translation), daemon=True).start()

    def _run(self, settings, speech: bool, translation: bool) -> None:
        def progress(message: str, fraction: float | None) -> None:
            self._set(message=message, fraction=fraction)

        try:
            if speech:
                from .asr import download_speech_model, speech_model_ready

                if not speech_model_ready(settings):
                    hf = Path(os.environ.get("HF_HOME", ""))
                    stop = threading.Event()

                    def watch():  # estimate progress from the folder size
                        while not stop.wait(1.0):
                            progress("Downloading speech model (about 1.5 GB)…",
                                     min(0.99, _folder_size(hf) / SPEECH_MODEL_BYTES))

                    threading.Thread(target=watch, daemon=True).start()
                    try:
                        download_speech_model(settings)
                    finally:
                        stop.set()
            if translation:
                o = ollama()
                if o is None:
                    raise RuntimeError("Portable mode is off.")
                if not o.installed():
                    o.install(progress)
                if not o.has_model(settings.ollama_model):
                    o.pull(settings.ollama_model, progress)
            self._set(running=False, done=True, message="This drive is ready to use offline.", fraction=1.0)
        except Exception as e:
            log.exception("prepare failed")
            self._set(running=False, error=str(e), message="Preparing the drive failed.")


def _folder_size(path: Path) -> int:
    total = 0
    for root, _dirs, files in os.walk(path):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return total


def status(settings, job: PrepareJob) -> dict:
    out = {
        "enabled": config.PORTABLE,
        "can_enable": can_enable(),
        "app_folder": str(app_folder()) if app_folder() else None,
        "data_dir": str(config.PORTABLE_DIR) if config.PORTABLE else None,
        "translocated": mac_translocated(),
        "computer": {"windows": "Windows", "macos": "Mac", "linux": "Linux"}[os_key()],
        "job": job.snapshot(),
    }
    if not config.PORTABLE:
        return out
    from .asr import speech_model_ready

    fs = filesystem_of(config.PORTABLE_DIR.parent)
    o = ollama()
    need = 0.0
    speech_ready = speech_model_ready(settings)
    if not speech_ready:
        need += SPEECH_MODEL_BYTES
    if not o.installed():
        need += OLLAMA_BYTES[os_key()]
    if not o.has_model(settings.ollama_model):
        need += TRANSLATION_MODEL_BYTES
    out.update({
        "filesystem": fs,
        "fat": is_fat(fs),
        "free_bytes": shutil.disk_usage(config.PORTABLE_DIR.parent).free,
        "needed_bytes": int(need),
        "speech_model": {"name": settings.local_asr_model, "ready": speech_ready},
        "ollama": {"installed": o.installed(), "model": settings.ollama_model,
                   "model_ready": o.has_model(settings.ollama_model)},
        "key_on_drive": (config.CONFIG_DIR / "keys.json").exists(),
    })
    return out
