import http.server
import io
import json
import os
import subprocess
import sys
import tarfile
import textwrap
import threading
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from sermon_translator import portable

ROOT = Path(__file__).resolve().parents[1]


def run_py(code: str, env: dict) -> str:
    out = subprocess.run([sys.executable, "-c", textwrap.dedent(code)], cwd=ROOT, env={**os.environ, **env},
                         capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    return out.stdout.strip()


def test_portable_mode_keeps_everything_in_the_data_folder(tmp_path):
    data = tmp_path / "USB" / "SermonTranslator-data"
    out = run_py("""
        import json, os
        from sermon_translator import config, keys, glossary, usage
        keys.set_key("anthropic", "sk-ant-test")
        glossary.save_text("교회 = church\\n")
        print(json.dumps({"portable": config.PORTABLE, "config": str(config.CONFIG_DIR),
                          "transcripts": str(config.TRANSCRIPT_DIR), "hf": os.environ["HF_HOME"],
                          "key": keys.get_key("anthropic"), "usage": str(usage.USAGE_FILE)}))
    """, {"SERMON_TRANSLATOR_PORTABLE": str(data), "ANTHROPIC_API_KEY": ""})
    r = json.loads(out)
    assert r["portable"] is True
    for k in ("config", "transcripts", "hf", "usage"):
        assert r[k].startswith(str(data)), k
    assert r["key"] == "sk-ant-test"
    assert json.loads((data / "config" / "keys.json").read_text())["anthropic"] == "sk-ant-test"  # on the drive
    assert (data / "config" / "glossary.txt").read_text(encoding="utf-8") == "교회 = church\n"


def test_enable_copies_settings_and_optionally_key(tmp_path, monkeypatch):
    usb = tmp_path / "USB"
    usb.mkdir()
    home_cfg = tmp_path / "home-config"
    home_cfg.mkdir()
    (home_cfg / "settings.json").write_text('{"mode": "local"}')
    (home_cfg / "glossary.txt").write_text("! 새생명교회 = New Life Church\n", encoding="utf-8")
    monkeypatch.setattr(portable, "app_folder", lambda: usb)
    monkeypatch.setattr(portable.config, "CONFIG_DIR", home_cfg)
    from sermon_translator import keys
    monkeypatch.setattr(keys, "get_key", lambda n: "sk-ant-abc" if n == "anthropic" else None)

    data = portable.enable(copy_key=False)
    assert (usb / "portable.txt").exists() and data == usb / "SermonTranslator-data"
    assert "새생명교회" in (data / "config" / "glossary.txt").read_text(encoding="utf-8")
    assert not (data / "config" / "keys.json").exists()
    portable.enable(copy_key=True)
    assert json.loads((data / "config" / "keys.json").read_text()) == {"anthropic": "sk-ant-abc"}
    portable.disable()
    assert not (usb / "portable.txt").exists() and data.exists()  # data is kept


def test_extract_turns_links_into_copies(tmp_path):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as t:
        def add(name, data=b"", mode=0o644):
            info = tarfile.TarInfo(name)
            info.size, info.mode = len(data), mode
            t.addfile(info, io.BytesIO(data))
        add("ollama", b"#!bin", 0o755)
        add("libggml-base.1.0.0.dylib", b"LIB")
        for name, target in (("libggml-base.1.dylib", "libggml-base.1.0.0.dylib"),
                             ("libggml-base.dylib", "libggml-base.1.dylib"),     # link -> link
                             ("evil", "../../outside")):                        # escapes: ignored
            info = tarfile.TarInfo(name)
            info.type, info.linkname = tarfile.SYMTYPE, target
            t.addfile(info)
    archive = tmp_path / "o.tgz"
    archive.write_bytes(buf.getvalue())
    portable._extract(archive, tmp_path / "out")
    out = tmp_path / "out"
    assert (out / "libggml-base.1.dylib").read_bytes() == b"LIB" and not (out / "libggml-base.1.dylib").is_symlink()
    assert (out / "libggml-base.dylib").read_bytes() == b"LIB"
    assert os.access(out / "ollama", os.X_OK)
    assert not (out / "evil").exists()


def test_filesystem_detection():
    fs = portable.filesystem_of(Path("/"))
    assert isinstance(fs, str)
    assert portable.is_fat("vfat") and portable.is_fat("FAT32") and portable.is_fat("msdos")
    assert not portable.is_fat("exfat") and not portable.is_fat("NTFS")


# ---------------- a stand-in Ollama that behaves like the real one ----------------
FAKE_OLLAMA = r'''#!/usr/bin/env python3
import http.server, json, os, sys, pathlib
host, port = os.environ["OLLAMA_HOST"].split(":")
models = pathlib.Path(os.environ["OLLAMA_MODELS"])
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        root = models / "manifests" / "registry.ollama.ai" / "library"
        names = [f"{p.parent.name}:{p.name}" for p in root.glob("*/*")] if root.exists() else []
        self.send_response(200); self.end_headers()
        self.wfile.write(json.dumps({"models": [{"name": n} for n in names]}).encode())
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        name, _, tag = body["model"].partition(":")
        self.send_response(200); self.end_headers()
        for done in (0, 50, 100):
            self.wfile.write((json.dumps({"status": "pulling", "digest": "sha256:x", "total": 100, "completed": done}) + "\n").encode())
        m = models / "manifests" / "registry.ollama.ai" / "library" / name / (tag or "latest")
        m.parent.mkdir(parents=True, exist_ok=True); m.write_text("{}")
        self.wfile.write(b'{"status": "success"}\n')
assert sys.argv[1] == "serve"
http.server.HTTPServer((host, int(port)), H).serve_forever()
'''


@pytest.fixture
def ollama_download(tmp_path):
    """Serve a .tgz shaped like Ollama's Linux/Mac download, over HTTP."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as t:
        info = tarfile.TarInfo("bin/ollama")
        data = FAKE_OLLAMA.replace("/usr/bin/env python3", sys.executable).encode()
        info.size, info.mode = len(data), 0o755
        t.addfile(info, io.BytesIO(data))
    payload = buf.getvalue()

    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}/ollama.tgz"
    srv.shutdown()


@pytest.mark.skipif(sys.platform == "win32", reason="stand-in uses a script as the program")
def test_prepare_drive_installs_ollama_pulls_model_and_runs(tmp_path, monkeypatch, ollama_download):
    data = tmp_path / "SermonTranslator-data"
    monkeypatch.setattr(portable.config, "PORTABLE", True)
    monkeypatch.setattr(portable.config, "PORTABLE_DIR", data)
    from sermon_translator import offline
    monkeypatch.setattr(offline, "_managed", None)
    monkeypatch.setattr(offline, "_known_install_paths", lambda: [])  # ignore any Ollama on this machine
    monkeypatch.setitem(portable.OLLAMA_DOWNLOADS, portable.os_key(), ollama_download)
    import sermon_translator.asr as asr
    fetched = []
    monkeypatch.setattr(asr, "speech_model_ready", lambda s: bool(fetched))
    monkeypatch.setattr(asr, "download_speech_model", lambda s: fetched.append(s.local_asr_model))

    from sermon_translator.config import Settings
    settings = Settings(ollama_model="qwen2.5:7b")
    st = portable.status(settings, portable.PrepareJob())
    assert st["enabled"] and not st["ollama"]["installed"] and not st["ollama"]["model_ready"]
    assert st["needed_bytes"] > 6e9

    job = portable.PrepareJob()
    job.start(settings, speech=True, translation=True)
    for _ in range(300):
        if not job.snapshot()["running"]:
            break
        threading.Event().wait(0.1)
    s = job.snapshot()
    assert s.get("done") and not s.get("error"), s
    assert fetched == ["large-v3-turbo"]
    drive = portable.ollama()
    try:
        assert drive.installed() and drive.has_model("qwen2.5:7b")
        st = portable.status(settings, job)
        assert st["speech_model"]["ready"] and st["ollama"]["model_ready"] and st["needed_bytes"] == 0

        # translation uses the drive's Ollama
        from sermon_translator.mt import create_translator
        t = create_translator("ollama", settings)
        assert t.url == f"http://127.0.0.1:{portable.OLLAMA_PORT}" and "from this drive" in t.name
        t.check()
    finally:
        drive.stop()
    assert drive._proc is None


def test_portable_api_when_off():
    from sermon_translator.config import Settings
    from sermon_translator.server import Controller, create_app
    client = TestClient(create_app(Controller(Settings(save_transcripts=False))))
    with client:
        st = client.get("/api/portable").json()
        assert st["enabled"] is False and st["can_enable"] is False  # running from source
        assert client.post("/api/portable/prepare", json={}).status_code == 400
        assert client.post("/api/portable/enable", json={}).status_code == 400
        phone = TestClient(create_app(Controller(Settings(save_transcripts=False))), client=("192.168.1.9", 1))
        assert phone.get("/api/portable").status_code == 403
