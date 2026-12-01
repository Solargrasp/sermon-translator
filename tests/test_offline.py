import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from sermon_translator import offline
from sermon_translator.config import Settings


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    """No real Ollama on this machine is seen; the app's own copy lives in tmp_path."""
    monkeypatch.setattr(offline, "data_base", lambda: tmp_path / "appdata")
    monkeypatch.setattr(offline, "_managed", None)
    monkeypatch.setattr(offline, "_external", {})
    monkeypatch.setattr(offline, "_known_install_paths", lambda: [])
    monkeypatch.setattr(offline, "_running_models", lambda url: None)
    monkeypatch.setenv("OLLAMA_MODELS", str(tmp_path / "user-models"))
    return tmp_path


def fake_ollama(path: Path, version_text="ollama version is 0.9.0") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"#!{sys.executable}\nprint({version_text!r})\n")
    path.chmod(0o755)
    return path


def add_model(models: Path, name="qwen2.5", tag="7b"):
    m = models / "manifests" / "registry.ollama.ai" / "library" / name / tag
    m.parent.mkdir(parents=True, exist_ok=True)
    m.write_text("{}")


@pytest.mark.skipif(sys.platform == "win32", reason="fake program is a script")
def test_locate_order_chosen_then_app_copy_then_running_then_installed(isolated, monkeypatch):
    s = Settings()
    assert offline.locate(s) == {"found": False, "model_ready": False}

    installed = fake_ollama(isolated / "Programs" / "ollama")
    monkeypatch.setattr(offline, "_known_install_paths", lambda: [installed])
    r = offline.locate(s)
    assert r["source"] == "installed" and not r["model_ready"]
    add_model(isolated / "user-models")
    assert offline.locate(s)["model_ready"]

    monkeypatch.setattr(offline, "_running_models", lambda url: {"qwen2.5:7b"})
    assert offline.locate(s)["source"] == "running"

    fake_ollama(isolated / "appdata" / "ollama" / offline.os_key() / "ollama")
    assert offline.locate(s)["source"] == "app"

    chosen = fake_ollama(isolated / "USB" / "ollama")
    s.ollama_path = str(chosen)
    assert offline.locate(s)["source"] == "chosen"


def test_status_for_cloud_mode_needs_no_speech_model(isolated):
    st = offline.status(Settings(mode="cloud"), offline.DownloadJob())
    assert st["speech_ready"] is True and st["ollama"]["found"] is False
    assert st["sizes"]["model"] > 4e9


@pytest.mark.skipif(sys.platform == "win32", reason="fake program is a script")
def test_choose_location_validates_and_remembers(isolated, monkeypatch):
    from sermon_translator.server import Controller, create_app
    controller = Controller(Settings(save_transcripts=False))
    controller.settings.save = lambda *a, **k: None
    client = TestClient(create_app(controller))
    good = fake_ollama(isolated / "drive" / "ollama")
    wrong = fake_ollama(isolated / "drive" / "notepad", version_text="hello")
    with client:
        assert client.post("/api/offline/choose", json={}).json() == {"desktop": False}  # browser: page asks
        r = client.post("/api/offline/path", json={"path": str(isolated / "nowhere")})
        assert r.status_code == 400 and "wasn't found there" in r.json()["detail"]
        r = client.post("/api/offline/path", json={"path": str(wrong)})
        assert r.status_code == 400 and "doesn't look like Ollama" in r.json()["detail"]
        r = client.post("/api/offline/path", json={"path": str(good.parent)})  # a folder works too
        assert r.status_code == 200 and r.json()["ollama"]["source"] == "chosen"
        assert controller.settings.ollama_path == str(good)
        # native dialog in the desktop app
        controller.open_file = lambda title: str(good)
        assert client.post("/api/offline/choose", json={}).json()["path"] == str(good)
        controller.open_file = lambda title: None
        assert client.post("/api/offline/choose", json={}).json()["cancelled"] is True


def test_continue_without_offline_backup_is_remembered(isolated):
    from sermon_translator.server import Controller, create_app
    controller = Controller(Settings(save_transcripts=False))
    saved = []
    controller.settings.save = lambda *a, **k: saved.append(True)
    client = TestClient(create_app(controller))
    with client:
        assert controller.settings.fallback_to_local is True
        client.post("/api/offline/skip", json={})
        assert controller.settings.fallback_to_local is False and saved
        # phones on the network can't use any of this
        phone = TestClient(create_app(controller), client=("192.168.1.30", 1))
        assert phone.post("/api/offline/skip", json={}).status_code == 403
        assert phone.post("/api/offline/download", json={"model": True}).status_code == 403


def test_translator_refuses_to_start_ollama_without_its_model(isolated, monkeypatch):
    from sermon_translator.mt import create_translator
    installed = fake_ollama(isolated / "Programs" / "ollama")
    monkeypatch.setattr(offline, "_known_install_paths", lambda: [installed])
    with pytest.raises(RuntimeError, match="isn't downloaded yet"):
        create_translator("ollama", Settings())
    assert not offline._external[str(installed)]._proc  # nothing was started


@pytest.mark.skipif(sys.platform == "win32", reason="fake program is a script")
def test_choosing_an_app_downloaded_copy_uses_its_own_models(isolated):
    # e.g. E:\Sermon Translator\SermonTranslator-data\ollama\windows\ollama.exe chosen by hand
    drive = isolated / "USB" / "SermonTranslator-data" / "ollama"
    exe = fake_ollama(drive / offline.os_key() / "ollama")
    add_model(drive / "models")                      # model downloaded onto the drive earlier
    assert offline.models_dir_for(exe) == drive / "models"
    s = Settings(ollama_path=str(exe))
    r = offline.locate(s)
    assert r["source"] == "chosen" and r["model_ready"] is True   # no 4.7 GB re-download
    # an Ollama installed from ollama.com still uses ~/.ollama/models (OLLAMA_MODELS here)
    other = fake_ollama(isolated / "Programs" / "Ollama" / "ollama")
    assert offline.models_dir_for(other) == isolated / "user-models"


@pytest.mark.skipif(sys.platform == "win32", reason="fake program is a script")
def test_finds_drive_copy_next_to_app_even_when_portable_mode_is_off(isolated, monkeypatch):
    usb = isolated / "USB" / "Sermon Translator"
    drive = usb / "SermonTranslator-data" / "ollama"
    fake_ollama(drive / offline.os_key() / "ollama")
    add_model(drive / "models")
    monkeypatch.setattr(offline.config, "app_folder", lambda: usb)
    r = offline.locate(Settings())
    assert r["found"] and r["source"] == "beside" and r["model_ready"]
