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
from pathlib import Path

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from . import __version__, glossary, keys
from .audio import FileSource, MicSource, list_input_devices
from .config import CLAUDE_MODELS, MODES, TRANSCRIPT_DIR, Settings
from .pipeline import Pipeline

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


class Broadcaster:
    """Fan-out of pipeline events to all connected WebSocket clients (thread-safe)."""

    def __init__(self):
        self.loop: asyncio.AbstractEventLoop | None = None
        self.clients: set[asyncio.Queue] = set()
        self.history: collections.deque = collections.deque(maxlen=HISTORY_LEN)
        self._lock = threading.Lock()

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


class Controller:
    def __init__(self, settings: Settings | None = None, pipeline_factory=Pipeline):
        self.settings = settings or Settings.load()
        self.broadcaster = Broadcaster()
        self.transcript = TranscriptWriter()
        self.pipeline = pipeline_factory(self.settings, self._on_event)
        self.last_status: dict = {"type": "status", "state": "idle", "message": "", "engines": {}}

    def _on_event(self, event: dict) -> None:
        if event["type"] == "status":
            self.last_status = event
            if event["state"] in ("idle", "error"):
                self.transcript.end()
        if self.settings.save_transcripts:
            try:
                self.transcript.write(event)
            except Exception:
                log.exception("transcript write failed")
        self.broadcaster.publish(event)

    def start(self, file: str | None = None) -> None:
        if self.settings.save_transcripts:
            self.transcript.begin()
        source = FileSource(file) if file else MicSource(self.settings.input_device)
        self.pipeline.start(source)

    def stop(self) -> None:
        threading.Thread(target=self.pipeline.stop, daemon=True).start()

    def viewer_url(self) -> str:
        host = lan_ip() if self.settings.lan_access else "127.0.0.1"
        return f"http://{host}:{self.settings.port}/view"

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
        }


def create_app(controller: Controller) -> FastAPI:
    @contextlib.asynccontextmanager
    async def lifespan(_app):
        controller.broadcaster.loop = asyncio.get_running_loop()
        yield
        controller.pipeline.stop()

    app = FastAPI(title="Sermon Translator", docs_url=None, redoc_url=None, lifespan=lifespan)
    app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")

    def page(name: str):
        return FileResponse(WEB_DIR / name, headers={"Cache-Control": "no-store"})

    @app.get("/")
    def operator():
        return page("operator.html")

    @app.get("/view")
    def viewer():
        return page("viewer.html")

    @app.get("/overlay")
    def overlay():
        return page("overlay.html")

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

    @app.get("/api/glossary")
    def get_glossary():
        return {"text": glossary.load_text()}

    @app.post("/api/glossary")
    def post_glossary(data: dict):
        text = data.get("text", "")
        entries = glossary.parse(text)
        glossary.save_text(text)
        return {"entries": len(entries)}

    @app.post("/api/glossary/reset")
    def reset_glossary():
        glossary.save_text(glossary.DEFAULT_GLOSSARY_TEXT)
        return {"text": glossary.DEFAULT_GLOSSARY_TEXT}

    @app.post("/api/start")
    def start(data: dict | None = None):
        controller.start(file=(data or {}).get("file") or None)
        return {"ok": True}

    @app.post("/api/stop")
    def stop():
        controller.stop()
        return {"ok": True}

    @app.post("/api/test-translation")
    def test_translation(data: dict):
        from .mt import create_translator

        text = data.get("text") or "사랑하는 성도 여러분, 오늘 말씀은 요한복음 3장 16절입니다."
        kind = data.get("engine") or controller.settings.mt_backend
        lang = data.get("lang") or controller.settings.target_langs[0]
        try:
            import time

            t = create_translator(kind, controller.settings)
            t.check()
            t0 = time.monotonic()
            out = t.translate(text, [], lang, glossary.load())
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
            for event in list(controller.broadcaster.history):
                await websocket.send_text(json.dumps(event, ensure_ascii=False))
            while True:
                await websocket.send_text(await q.get())
        except (WebSocketDisconnect, RuntimeError):
            pass
        finally:
            controller.broadcaster.clients.discard(q)

    return app
