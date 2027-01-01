"""Local web server: operator UI, phone viewer, OBS overlay, and a WebSocket feed."""
from __future__ import annotations

import asyncio
import collections
import contextlib
import datetime as dt
import io
import json
import logging
import socket
import threading
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles

from . import __version__, glossary, keys, offline, portable
from .audio import FileSource, MicSource, list_input_devices
from .config import CLAUDE_MODELS, MODES, TRANSCRIPT_DIR, Settings
from .pipeline import Pipeline
from .usage import UsageLog

log = logging.getLogger(__name__)
WEB_DIR = Path(__file__).parent / "web"
HISTORY_LEN = 60


def lan_ip() -> str:
    """Best guess at this computer's address on the local network (no packets are sent)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        s.close()


# Pages anyone on the network may open: phone captions, projector/OBS captions and their
# assets. Everything else (operator screen, settings, keys, start/stop) is limited to
# the translation computer itself, so congregants on the church Wi-Fi can't change anything.
PUBLIC_PATHS = {"/view", "/overlay", "/present", "/ws", "/api/qr.svg", "/favicon.ico"}
PUBLIC_PREFIXES = ("/static/",)
# "testclient" is the address the test framework uses; real network clients are always IPs.
_LOOPBACK = {"127.0.0.1", "::1", "::ffff:127.0.0.1", "localhost", "testclient"}
_own_ip = {"value": None, "at": float("-inf")}  # look it up on first use


def is_local_client(host: str | None) -> bool:
    """True if the request comes from this computer (not from another device on the network)."""
    if not host:
        return False
    if host in _LOOPBACK:
        return True
    now = time.monotonic()
    if now - _own_ip["at"] > 30:  # this computer's own network address (e.g. 192.168.1.5)
        _own_ip.update(value=lan_ip(), at=now)
    return host == _own_ip["value"]


def is_public_path(path: str) -> bool:
    return path in PUBLIC_PATHS or path.startswith(PUBLIC_PREFIXES)


class Broadcaster:
    """Fan-out of pipeline events to all connected WebSocket clients (thread-safe)."""

    def __init__(self):
        self.loop: asyncio.AbstractEventLoop | None = None
        self.clients: set[asyncio.Queue] = set()
        self.history: collections.deque = collections.deque(maxlen=HISTORY_LEN)
        self._lock = threading.Lock()

    def clear(self) -> None:
        with self._lock:
            self.history.clear()  # phones that connect later don't get the old lines either
        self.publish({"type": "clear"})

    def remove(self, line_id: int) -> set[str]:
        """Take one line off every screen (a wrong translation). Returns its Korean text."""
        with self._lock:
            gone = [e for e in self.history if e.get("id") == line_id]
            keep = [e for e in self.history if e.get("id") != line_id]
            self.history.clear()
            self.history.extend(keep)
        self.publish({"type": "remove", "id": line_id})
        return {e["text"] if e["type"] == "source" else e.get("source", "") for e in gone} - {""}

    def publish(self, event: dict) -> None:
        if event["type"] in ("source", "translation"):
            with self._lock:
                self.history.append(event)
        if self.loop is None:
            return
        msg = json.dumps(event, ensure_ascii=False)
        for q in list(self.clients):
            self.loop.call_soon_threadsafe(_put_nowait, q, msg)


def _put_nowait(q: asyncio.Queue, msg: str) -> None:
    try:
        q.put_nowait(msg)
    except asyncio.QueueFull:
        pass  # slow client: drop rather than block everyone


class TranscriptWriter:
    """Saves each service as a Markdown file in Documents/SermonTranslator."""

    def __init__(self):
        self.path: Path | None = None
        self._lock = threading.Lock()

    def begin(self) -> None:
        TRANSCRIPT_DIR.mkdir(parents=True, exist_ok=True)
        self.path = TRANSCRIPT_DIR / f"{dt.datetime.now():%Y-%m-%d_%H%M}.md"
        with self._lock, self.path.open("a", encoding="utf-8") as f:
            f.write(f"# Sermon transcript — {dt.datetime.now():%Y-%m-%d %H:%M}\n\n")

    def write(self, event: dict) -> None:
        if self.path is None or event["type"] != "translation":
            return
        with self._lock, self.path.open("a", encoding="utf-8") as f:
            f.write(f"> {event['source']}\n\n{event['text']}\n\n")

    def end(self) -> None:
        self.path = None


def hardware_info(settings: Settings) -> dict:
    """Graphics hardware Windows reports, and which speech engine Automatic would pick."""
    try:
        from .asr import is_apple_silicon, local_engine
        from .asr.local_whispercpp import capable_gpu, gpu_names

        engine = local_engine(settings)
        labels = {"mlx": "Apple chip's GPU", "whisper.cpp": "graphics card (whisper.cpp)",
                  "faster-whisper": "processor" + ("" if engine != "faster-whisper" else "")}
        if engine == "faster-whisper":
            from .asr import nvidia_cuda_ready

            if nvidia_cuda_ready():
                labels["faster-whisper"] = "NVIDIA graphics card (CUDA)"
        return {"gpus": ["Apple Silicon"] if is_apple_silicon() else list(gpu_names()),
                "capable_gpu": capable_gpu(), "engine": engine, "engine_label": labels.get(engine, engine)}
    except Exception:
        log.exception("hardware detection failed")
        return {"gpus": [], "capable_gpu": None, "engine": "", "engine_label": ""}


class Controller:
    def __init__(self, settings: Settings | None = None, pipeline_factory=Pipeline):
        self.settings = settings or Settings.load()
        self.broadcaster = Broadcaster()
        self.transcript = TranscriptWriter()
        self.usage = UsageLog()
        self.pipeline = pipeline_factory(self.settings, self._on_event)
        self.last_status: dict = {"type": "status", "state": "idle", "message": "", "engines": {}}
        self.blank = False
        self.port = self.settings.port  # the port actually served this session
        # Set by the desktop app when it can open a second window on the projector.
        self.presenter = None
        # Set by the desktop app: save_file(filename, bytes) -> path or None (native Save dialog).
        self.save_file = None
        self.prepare_job = portable.PrepareJob()
        self.download_job = offline.DownloadJob()
        # Set by the desktop app: open_file(title) -> path or None (native Open dialog).
        self.open_file = None

    def _on_event(self, event: dict) -> None:
        if event["type"] == "usage":
            # Cost data stays on this computer: recorded, never sent to screens or phones.
            self.usage.record(event)
            return
        if event["type"] == "status":
            self.last_status = event
            if event["state"] == "running" and not self.usage.active:
                self.usage.begin(self.settings.mode, event.get("engines") or {}, list(self.settings.target_langs))
            if event["state"] in ("idle", "error"):
                self.transcript.end()
                try:
                    self.usage.end()
                except Exception:
                    log.exception("could not save usage")
        if event["type"] == "translation":
            self.usage.record(event)
        if self.settings.save_transcripts:
            try:
                self.transcript.write(event)
            except Exception:
                log.exception("transcript write failed")
        self.broadcaster.publish(event)

    quit = None  # set by the desktop app: close this copy completely

    def shutdown(self) -> None:
        """Stop the translation and every helper program (speech engine, Ollama)."""
        try:
            self.pipeline.stop()
        finally:
            asr = getattr(self.pipeline, "_asr", None)
            if asr is not None and hasattr(asr, "close"):
                asr.close()
            offline.stop_all()

    def start(self, file: str | None = None) -> None:
        if self.settings.save_transcripts:
            self.transcript.begin()
        source = FileSource(file) if file else MicSource(self.settings.input_device)
        self.pipeline.start(source)

    def stop(self) -> None:
        threading.Thread(target=self.pipeline.stop, daemon=True).start()

    def display(self) -> dict:
        s = self.settings
        return {"type": "display", "blank": self.blank, "spacing": s.present_spacing, "size": s.present_size,
                "show_korean": s.present_show_korean, "show_qr": s.present_show_qr,
                "viewer_url": self.viewer_url()}

    def set_display(self, data: dict) -> dict:
        if "blank" in data:
            self.blank = bool(data["blank"])
        mapping = {"spacing": "present_spacing", "size": "present_size",
                   "show_korean": "present_show_korean", "show_qr": "present_show_qr"}
        changes = {mapping[k]: v for k, v in data.items() if k in mapping}
        if changes:
            self.settings.update(changes)
            self.settings.save()
        d = self.display()
        self.broadcaster.publish(d)
        return d

    def presenter_state(self) -> dict:
        p = self.presenter
        if p is None:
            return {"desktop": False, "open": False, "screens": 0}
        return {"desktop": True, "open": p.is_open(), "screens": p.screen_count()}

    def viewer_url(self) -> str:
        host = lan_ip() if self.settings.lan_access else "127.0.0.1"
        return f"http://{host}:{self.port}/view"

    def state(self) -> dict:
        return {
            "version": __version__,
            "settings": self.settings.to_dict(),
            "modes": list(MODES),
            "claude_models": CLAUDE_MODELS,
            "keys": {name: keys.has_key(name) for name in keys.ENV_VARS},
            "devices": list_input_devices(),
            "status": self.last_status,
            "viewer_url": self.viewer_url(),
            "transcript_dir": str(TRANSCRIPT_DIR),
            "display": self.display(),
            "hardware": hardware_info(self.settings),
            "presenter": self.presenter_state(),
        }


def create_app(controller: Controller) -> FastAPI:
    @contextlib.asynccontextmanager
    async def lifespan(_app):
        controller.broadcaster.loop = asyncio.get_running_loop()
        yield
        controller.pipeline.stop()
        offline.stop_all()

    app = FastAPI(title="Sermon Translator", docs_url=None, redoc_url=None, lifespan=lifespan)
    app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")

    @app.middleware("http")
    async def operator_only_from_this_computer(request: Request, call_next):
        host = request.client.host if request.client else None
        if not is_public_path(request.url.path) and not is_local_client(host):
            if request.url.path == "/":
                return RedirectResponse("/view")  # a phone that opens the bare address gets captions
            return JSONResponse(
                {"detail": "This part of Sermon Translator only works on the translation computer."},
                status_code=403)
        return await call_next(request)

    def page(name: str):
        return FileResponse(WEB_DIR / name, headers={"Cache-Control": "no-store"})

    def operator_page(name: str):
        """Operator pages carry the chosen interface language, so Korean shows from the first paint."""
        html = (WEB_DIR / name).read_text(encoding="utf-8")
        html = html.replace("<html lang=\"en\">",
                            f'<html lang="en" data-ui-lang="{controller.settings.ui_language}">', 1)
        return Response(html, media_type="text/html; charset=utf-8", headers={"Cache-Control": "no-store"})

    @app.get("/")
    def operator():
        return operator_page("operator.html")

    @app.get("/view")
    def viewer():
        return page("viewer.html")

    @app.get("/overlay")
    def overlay():
        return page("overlay.html")

    @app.get("/present")
    def present():
        return page("present.html")

    @app.get("/usage")
    def usage_page():
        return operator_page("usage.html")

    @app.get("/api/usage")
    def get_usage():
        return controller.usage.report()

    @app.get("/api/display")
    def get_display():
        return controller.display()

    @app.post("/api/display")
    def post_display(data: dict):
        # Allowed while live: blanking and caption layout are operator actions during a service.
        return controller.set_display(data)

    @app.post("/api/save-file")
    def save_file(data: dict, request: Request):
        # Only the operator's own computer may trigger a Save dialog on it
        # (the server is also reachable from phones on the church Wi-Fi).
        if not is_local_client(request.client.host if request.client else None):
            raise HTTPException(403, "Only available on this computer.")
        if controller.save_file is None:
            return {"desktop": False}
        name = Path(str(data.get("filename") or "export.csv")).name
        if not name.lower().endswith(".csv"):
            name += ".csv"
        path = controller.save_file(name, str(data.get("content", "")).encode("utf-8"))
        return {"desktop": True, "path": path}

    # ---- offline engines: find / choose / download Ollama and the speech model ----
    @app.get("/api/offline")
    def get_offline():
        return offline.status(controller.settings, controller.download_job)

    def use_ollama_path(path: str) -> dict:
        exe = offline.normalize_path(path or "")
        if exe is None:
            raise HTTPException(400, "Ollama wasn't found there. Choose ollama.exe (Windows) or Ollama.app (Mac).")
        try:
            version = offline.validate(exe)
        except RuntimeError as e:
            raise HTTPException(400, str(e))
        controller.settings.update({"ollama_path": str(exe)})
        controller.settings.save()
        return {"ok": True, "path": str(exe), "version": version,
                **offline.status(controller.settings, controller.download_job)}

    @app.post("/api/offline/choose")
    def choose_ollama():
        if controller.open_file is None:
            return {"desktop": False}  # browser: the page asks for the path instead
        path = controller.open_file("Choose Ollama")
        if not path:
            return {"desktop": True, "cancelled": True}
        return {"desktop": True, **use_ollama_path(path)}

    @app.post("/api/offline/path")
    def set_ollama_path(data: dict):
        return use_ollama_path(str(data.get("path", "")))

    @app.post("/api/offline/download")
    def download_offline(data: dict):
        if controller.pipeline.state in ("running", "loading"):
            raise HTTPException(409, "Stop translation first.")
        controller.download_job.start(controller.settings, speech=bool(data.get("speech")),
                                      ollama=bool(data.get("ollama")), model=bool(data.get("model")))
        return controller.download_job.snapshot()

    @app.post("/api/offline/skip")
    def skip_offline_backup():
        """Use cloud translation only: don't ask about an offline backup again."""
        controller.settings.update({"fallback_to_local": False})
        controller.settings.save()
        return {"ok": True}

    # ---- portable mode (USB drive) ----
    @app.get("/api/portable")
    def get_portable():
        return portable.status(controller.settings, controller.prepare_job)

    @app.post("/api/portable/enable")
    def enable_portable(data: dict):
        try:
            path = portable.enable(copy_key=bool(data.get("copy_key")))
        except Exception as e:
            raise HTTPException(400, str(e))
        return {"ok": True, "data_dir": str(path), "restart": True}

    @app.post("/api/portable/disable")
    def disable_portable():
        portable.disable()
        return {"ok": True, "restart": True}

    @app.post("/api/portable/prepare")
    def prepare_portable(data: dict):
        if not portable.config.PORTABLE:
            raise HTTPException(400, "Portable mode is off.")
        if controller.pipeline.state in ("running", "loading"):
            raise HTTPException(409, "Stop translation before preparing the drive.")
        st = portable.status(controller.settings, controller.prepare_job)
        if data.get("translation", True) and st.get("fat") and not st["ollama"]["model_ready"]:
            raise HTTPException(400, "This drive is formatted as FAT32, which can't hold files over 4 GB. "
                                     "Reformat it as exFAT first (this erases it).")
        controller.prepare_job.start(controller.settings, speech=bool(data.get("speech", True)),
                                     translation=bool(data.get("translation", True)))
        return controller.prepare_job.snapshot()

    @app.post("/api/voice")
    def set_voice(data: dict):
        """Voice-detection threshold. Allowed during a service; applies immediately."""
        changes = {k: data[k] for k in ("voice_threshold_mode", "voice_threshold_db") if k in data}
        controller.settings.update(changes)
        controller.settings.save()
        if hasattr(controller.pipeline, "apply_voice_settings"):
            controller.pipeline.apply_voice_settings()
        s = controller.settings
        return {"voice_threshold_mode": s.voice_threshold_mode, "voice_threshold_db": s.voice_threshold_db}

    @app.post("/api/ui-language")
    def set_ui_language(data: dict):
        """한국어 / English switch. Allowed during a service (it only changes the operator's screens)."""
        controller.settings.update({"ui_language": data.get("ui_language", "auto")})
        controller.settings.save()
        return {"ui_language": controller.settings.ui_language}

    @app.get("/api/presenter")
    def get_presenter():
        return controller.presenter_state()

    @app.post("/api/presenter")
    def post_presenter(data: dict):
        p = controller.presenter
        if p is None:
            return {"desktop": False, "open": False, "screens": 0}
        if data.get("open"):
            p.open()
        else:
            p.close()
        return controller.presenter_state()

    @app.get("/api/state")
    def get_state():
        return controller.state()

    @app.post("/api/settings")
    def post_settings(data: dict):
        if controller.pipeline.state in ("running", "loading"):
            raise HTTPException(409, "Stop translation before changing settings.")
        controller.settings.update(data)
        controller.settings.save()
        return controller.state()

    @app.post("/api/keys")
    def post_keys(data: dict):
        for name, value in data.items():
            if name in keys.ENV_VARS and value is not None:
                keys.set_key(name, value)
        return {name: keys.has_key(name) for name in keys.ENV_VARS}

    def glossary_payload(text: str) -> dict:
        return {"text": text, "entries": [{k: v for k, v in vars(e).items() if k != "asr"}
                                          for e in glossary.parse(text)],
                "people": [vars(p) for p in glossary.parse_people(text)]}

    @app.get("/api/glossary")
    def get_glossary():
        return glossary_payload(glossary.load_text())

    @app.post("/api/glossary")
    def post_glossary(data: dict):
        # Accepts rows from the table editor ("entries", "people") or raw text ("text").
        if "entries" in data:
            rows = [glossary.Entry(ko=str(r.get("ko", "")), en=str(r.get("en", "")),
                                   ja=str(r.get("ja", "") or ""), exact=bool(r.get("exact")))
                    for r in data["entries"]]
            if "people" in data:
                people = [glossary.Person(*(str(r.get(k, "") or "").strip() for k in
                                            ("ko_last", "ko_first", "en_first", "en_last", "title")))
                          for r in data["people"] or []]
            else:  # an older page: keep the people already saved
                people = glossary.parse_people(glossary.load_text())
            text = glossary.serialize(rows, people)
        else:
            text = data.get("text", "")
        glossary.save_text(text)
        return glossary_payload(text)

    @app.post("/api/glossary/reset")
    def reset_glossary():
        # Only the terms go back to the defaults; the church's people stay.
        text = glossary.people_lines(glossary.load_text()) + glossary.DEFAULT_GLOSSARY_TEXT
        glossary.save_text(text)
        return glossary_payload(text)

    @app.post("/api/start")
    def start(data: dict | None = None):
        controller.start(file=(data or {}).get("file") or None)
        return {"ok": True}

    @app.post("/api/quit")
    def quit_app():
        """Used by a newly opened copy of the app to close a leftover one (this computer only)."""
        if controller.pipeline.state in ("running", "loading"):
            raise HTTPException(409, "A live translation is running.")
        if controller.quit is None:
            return {"ok": False}
        controller.quit()
        return {"ok": True}

    @app.post("/api/remove-line")
    def remove_line(data: dict):
        """Remove one caption everywhere (e.g. a wrong translation), and stop the translator
        from using it as context for the next lines."""
        try:
            line_id = int(data["id"])
        except (KeyError, TypeError, ValueError):
            raise HTTPException(400, "Which line?")
        texts = controller.broadcaster.remove(line_id)
        if texts and hasattr(controller.pipeline, "forget"):
            controller.pipeline.forget(texts)
        return {"ok": True}

    @app.post("/api/sermon")
    def set_sermon(data: dict):
        """Today's passage and topic (optional). Allowed during a service; the next line uses it."""
        changes = {f"sermon_{k}": data[k] for k in ("passage", "topic") if k in data}
        controller.settings.update(changes)
        controller.settings.save()
        if hasattr(controller.pipeline, "apply_sermon"):
            controller.pipeline.apply_sermon()
        s = controller.settings
        return {"passage": s.sermon_passage, "topic": s.sermon_topic}

    @app.post("/api/timing")
    def set_timing(data: dict):
        """Caption length (where speech is cut). Allowed during a service; applies right away."""
        keys = ("silence_ms", "soft_max_seconds", "max_chunk_seconds", "min_caption_words")
        controller.settings.update({k: data[k] for k in keys if k in data})
        controller.settings.save()
        if hasattr(controller.pipeline, "apply_timing"):
            controller.pipeline.apply_timing()
        s = controller.settings
        return {k: getattr(s, k) for k in keys}

    @app.post("/api/clear")
    def clear_text():
        """Clear the captions everywhere: this window, the projector and phones (not the saved transcript)."""
        controller.broadcaster.clear()
        return {"ok": True}

    @app.post("/api/stop")
    def stop():
        controller.stop()
        return {"ok": True}

    @app.post("/api/test-speech")
    def test_speech(data: dict):
        """Check a cloud speech-recognition key works (key, permissions, model), without a service."""
        import time

        import numpy as np

        from .asr import create_asr

        s = Settings()
        s.update(controller.settings.to_dict())  # a copy, so the test doesn't change real settings
        s.update({"mode": "cloud", "cloud_asr_provider": data.get("provider") or s.cloud_asr_provider})
        try:
            engine = create_asr(s)
            engine.load(lambda m: None)
            t0 = time.monotonic()
            # 1.5 s of very quiet noise: enough to check the key, permissions and model.
            audio = (np.random.default_rng(0).standard_normal(24000) * 0.003).astype(np.float32)
            result = engine.transcribe(audio, "")
            return {"ok": True, "engine": engine.name, "ms": int((time.monotonic() - t0) * 1000),
                    "text": result.text}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    @app.post("/api/test-translation")
    def test_translation(data: dict):
        from .mt import create_translator

        text = data.get("text") or "사랑하는 성도 여러분, 오늘 말씀은 요한복음 3장 16절입니다."
        kind = data.get("engine") or controller.settings.mt_backend
        lang = data.get("lang") or controller.settings.target_langs[0]
        try:
            import time

            t = create_translator(kind, controller.settings)
            t.sermon = {"passage": controller.settings.sermon_passage, "topic": controller.settings.sermon_topic}
            t.check()
            t0 = time.monotonic()
            from .mt.protect import translate as translate_with_glossary

            out = translate_with_glossary(t, text, [], lang, glossary.load())
            return {"ok": True, "text": out, "engine": t.name, "ms": int((time.monotonic() - t0) * 1000)}
        except Exception as e:
            return JSONResponse({"ok": False, "error": str(e)}, status_code=200)

    @app.get("/api/qr.svg")
    def qr():
        import qrcode
        import qrcode.image.svg

        img = qrcode.make(controller.viewer_url(), image_factory=qrcode.image.svg.SvgPathImage, box_size=12)
        buf = io.BytesIO()
        img.save(buf)
        return Response(buf.getvalue(), media_type="image/svg+xml")

    @app.websocket("/ws")
    async def ws(websocket: WebSocket):
        await websocket.accept()
        q: asyncio.Queue = asyncio.Queue(maxsize=500)
        controller.broadcaster.clients.add(q)
        try:
            await websocket.send_text(json.dumps(controller.last_status, ensure_ascii=False))
            await websocket.send_text(json.dumps(controller.display(), ensure_ascii=False))
            for event in list(controller.broadcaster.history):
                await websocket.send_text(json.dumps(event, ensure_ascii=False))
            while True:
                await websocket.send_text(await q.get())
        except (WebSocketDisconnect, RuntimeError):
            pass
        finally:
            controller.broadcaster.clients.discard(q)

    return app
