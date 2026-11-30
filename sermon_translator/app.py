"""Desktop entry point: starts the local server and opens the operator window."""
from __future__ import annotations

import argparse
import logging
import multiprocessing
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
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[logging.StreamHandler(), logging.FileHandler(CONFIG_DIR / "app.log", encoding="utf-8")],
    )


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
    args = parser.parse_args(argv)

    _setup_logging(args.verbose)
    settings = Settings.load()
    if args.port:
        settings.port = args.port
    controller = Controller(settings)
    app = create_app(controller)

    host = "0.0.0.0" if settings.lan_access else "127.0.0.1"
    server = uvicorn.Server(uvicorn.Config(app, host=host, port=settings.port, log_level="warning"))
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

            webview.create_window(APP_DISPLAY_NAME, local_url, width=1280, height=860, min_size=(900, 600))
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
