"""Desktop entry point: starts the local server and opens the operator window."""
from __future__ import annotations

import argparse
import logging
import multiprocessing
from pathlib import Path
import sys
import threading
import time
import urllib.request
import webbrowser

import uvicorn

from .config import APP_DISPLAY_NAME, CONFIG_DIR, Settings
from .server import Controller, create_app


def _setup_logging(verbose: bool) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    handlers: list[logging.Handler] = [logging.FileHandler(CONFIG_DIR / "app.log", encoding="utf-8")]
    if sys.stderr is not None:  # windowed apps (PyInstaller console=False) have no stderr
        handlers.append(logging.StreamHandler())
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=handlers,
    )


def self_test() -> int:
    """Import every runtime dependency; used by CI to check the packaged app is complete."""
    import importlib

    from .asr import is_apple_silicon

    modules = ["numpy", "webrtcvad", "av", "fastapi", "uvicorn", "anthropic", "openai",
               "httpx", "keyring", "qrcode", "huggingface_hub", "webview", "sounddevice"]
    modules += ["mlx_whisper"] if is_apple_silicon() else ["faster_whisper", "ctranslate2"]
    failed = []
    for name in modules:
        try:
            importlib.import_module(name)
        except Exception as e:  # sounddevice raises OSError if PortAudio is missing
            failed.append(f"{name}: {e!r}")
    if sys.platform == "win32" and getattr(sys, "frozen", False):
        from .asr.local_whispercpp import bundled_dir

        folder = bundled_dir()
        if folder is None or not (folder / "ggml-vulkan.dll").exists():
            failed.append("whisper.cpp (graphics-card speech recognition) missing from the build")
    from .server import WEB_DIR

    if not (WEB_DIR / "operator.html").exists():
        failed.append(f"web assets missing at {WEB_DIR}")
    out = "\n".join(failed) if failed else "SELF-TEST OK"
    if sys.stdout is not None:
        print(out)
    (CONFIG_DIR / "self-test.txt").write_text(out, encoding="utf-8")
    return 1 if failed else 0


class DesktopPresenter:
    """Opens the audience caption window on the second screen (Windows + P → Extend)."""

    def __init__(self, base_url: str):
        self.url = base_url + "/present"
        self.window = None

    def screen_count(self) -> int:
        import webview

        try:
            return len(webview.screens)
        except Exception:
            return 1

    def is_open(self) -> bool:
        return self.window is not None

    def open(self) -> None:
        import webview

        if self.window is not None:
            return
        try:
            screens = webview.screens
        except Exception:
            screens = []
        kwargs = {"title": "Sermon Translator — Audience", "url": self.url, "background_color": "#000000"}
        if len(screens) > 1:
            # Projector = any screen other than the main one; fill it completely.
            kwargs.update(screen=screens[1], fullscreen=True)
        else:
            # Only one screen (or "Duplicate" mode): a normal window the operator can drag.
            kwargs.update(width=960, height=540)
        self.window = webview.create_window(**kwargs)
        self.window.events.closed += self._on_closed

    def _on_closed(self, *args) -> None:
        self.window = None

    def close(self) -> None:
        w, self.window = self.window, None
        if w is not None:
            w.destroy()


def _save_dialog(window, filename: str, data: bytes) -> str | None:
    """Ask where to save with the system "Save As" dialog, then write the file."""
    import webview

    save = getattr(getattr(webview, "FileDialog", None), "SAVE", None)
    if save is None:  # older pywebview
        save = webview.SAVE_DIALOG
    result = window.create_file_dialog(save, save_filename=filename,
                                       file_types=("CSV files (*.csv)", "All files (*.*)"))
    if not result:
        return None  # cancelled
    path = Path(result if isinstance(result, str) else result[0])
    path.write_bytes(data)
    return str(path)


def _open_dialog(window) -> str | None:
    """System "Open" dialog to pick the Ollama program (ollama.exe, or Ollama.app on a Mac)."""
    import webview

    kind = getattr(getattr(webview, "FileDialog", None), "OPEN", None)
    if kind is None:
        kind = webview.OPEN_DIALOG
    types = ("Programs (*.exe)", "All files (*.*)") if sys.platform == "win32" else ()
    result = window.create_file_dialog(kind, allow_multiple=False, file_types=types)
    if not result:
        return None
    return result if isinstance(result, str) else result[0]


def _wait_for_server(url: str, timeout: float = 15.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            urllib.request.urlopen(url + "/api/state", timeout=1)
            return
        except Exception:
            time.sleep(0.1)


def main(argv: list[str] | None = None) -> None:
    multiprocessing.freeze_support()  # required for PyInstaller on Windows
    parser = argparse.ArgumentParser(description=APP_DISPLAY_NAME)
    parser.add_argument("--port", type=int, help="server port (default from settings, 8765)")
    parser.add_argument("--no-window", action="store_true", help="don't open the desktop window; use a browser")
    parser.add_argument("--simulate", metavar="AUDIO_FILE", help="play an audio file as if it were live and start immediately")
    parser.add_argument("--verbose", action="store_true")
    parser.add_argument("--self-test", action="store_true", help="check all components load, then exit")
    args = parser.parse_args(argv)

    _setup_logging(args.verbose)
    if args.self_test:
        sys.exit(self_test())
    settings = Settings.load()
    if args.port:
        settings.port = args.port
    controller = Controller(settings)
    app = create_app(controller)

    host = "0.0.0.0" if settings.lan_access else "127.0.0.1"
    server = uvicorn.Server(uvicorn.Config(app, host=host, port=settings.port, log_level="warning",
                                           log_config=None))  # default log config needs a console
    thread = threading.Thread(target=server.run, name="server", daemon=True)
    thread.start()

    local_url = f"http://127.0.0.1:{settings.port}"
    _wait_for_server(local_url)
    logging.info("Operator UI: %s   Phone viewer: %s", local_url, controller.viewer_url())

    if args.simulate:
        controller.start(file=args.simulate)

    if not args.no_window:
        try:
            import webview

            controller.presenter = DesktopPresenter(local_url)
            main_window = webview.create_window(APP_DISPLAY_NAME, local_url, width=1280, height=860,
                                                min_size=(900, 600))
            # Closing the operator window also closes the audience screen.
            main_window.events.closed += lambda *a: controller.presenter.close()
            controller.save_file = lambda name, data: _save_dialog(main_window, name, data)
            controller.open_file = lambda title: _open_dialog(main_window)
            webview.start()
            server.should_exit = True
            controller.pipeline.stop()
            return
        except Exception:
            logging.exception("Desktop window unavailable; opening in browser instead")

    webbrowser.open(local_url)
    try:
        while thread.is_alive():
            thread.join(0.5)
    except KeyboardInterrupt:
        server.should_exit = True
        controller.pipeline.stop()


if __name__ == "__main__":
    main(sys.argv[1:])
