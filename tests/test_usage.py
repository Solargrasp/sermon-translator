import json

from fastapi.testclient import TestClient

from sermon_translator.config import Settings
from sermon_translator.server import Controller, create_app
from sermon_translator.usage import UsageLog, claude_cost


def test_claude_cost_math():
    # Opus 5.5: $4 in, $20 out, $0.20 cache read, cache write defaults to 1.25x input
    t = {"input": 1_000_000, "output": 100_000, "cache_read": 1_000_000, "cache_write": 1_000_000}
    assert round(claude_cost("claude-opus-5-5", t), 4) == round(4 + 2 + 0.20 + 5, 4)
    assert claude_cost("claude-unknown", t) is None


def test_session_recording_and_report(tmp_path):
    log = UsageLog(tmp_path / "usage.jsonl")
    log.begin("hybrid", {"asr": "w", "mt": "c"}, ["en"])
    for _ in range(10):
        log.record({"type": "usage", "kind": "claude", "model": "claude-haiku-5-5",
                    "input": 1000, "output": 100, "cache_read": 0, "cache_write": 0})
        log.record({"type": "translation", "fallback": False})
    log.record({"type": "translation", "fallback": True})
    log.record({"type": "usage", "kind": "cloud_asr", "model": "gpt-4o-transcribe", "seconds": 600})
    s = log.end()
    assert s["lines"] == 11 and s["fallback_lines"] == 1
    r = log.report()
    assert r["totals"]["sessions"] == 1
    expected = (10_000 * 0.10 + 1_000 * 0.50) / 1e6 + 10 * 0.006
    assert abs(r["sessions"][0]["cost"] - expected) < 1e-9
    assert r["by_model"]["claude-haiku-5-5"]["calls"] == 10
    assert log.end() is None  # nothing active


class UsagePipeline:
    def __init__(self, settings, emit):
        self.emit, self.state = emit, "idle"

    def start(self, source):
        self.state = "running"
        self.emit({"type": "status", "state": "running", "message": "", "engines": {"mt": "Claude"}})
        self.emit({"type": "usage", "kind": "claude", "model": "claude-opus-5-5",
                   "input": 500, "output": 80, "cache_read": 1200, "cache_write": 0})
        self.emit({"type": "translation", "id": 1, "lang": "en", "text": "Amen", "source": "아멘",
                   "ts": 0, "latency": 2, "asr_ms": 1, "mt_ms": 1, "engine": "x", "fallback": False})

    def stop(self):
        self.state = "idle"
        self.emit({"type": "status", "state": "idle", "message": "", "engines": {}})


def test_usage_never_reaches_screens_and_is_saved_on_stop(tmp_path):
    controller = Controller(Settings(save_transcripts=False), pipeline_factory=UsagePipeline)
    controller.usage = UsageLog(tmp_path / "usage.jsonl")
    controller.start = lambda file=None: controller.pipeline.start(None)
    client = TestClient(create_app(controller))
    with client:
        with client.websocket_connect("/ws") as ws:
            ws.receive_text(), ws.receive_text()  # status + display
            client.post("/api/start", json={})
            types = [json.loads(ws.receive_text())["type"] for _ in range(2)]
            assert types == ["status", "translation"]  # no "usage" event in between
        controller.pipeline.stop()
        report = client.get("/api/usage").json()
        assert report["totals"]["sessions"] == 1
        assert report["sessions"][0]["claude"]["claude-opus-5-5"]["cache_read"] == 1200
        assert client.get("/usage").status_code == 200


def test_display_controls_work_while_live(tmp_path, monkeypatch):
    monkeypatch.setattr("sermon_translator.config.SETTINGS_FILE", tmp_path / "s.json")
    controller = Controller(Settings(save_transcripts=False), pipeline_factory=UsagePipeline)
    controller.settings.save = lambda path=tmp_path / "s.json": Settings.save(controller.settings, path)
    client = TestClient(create_app(controller))
    with client:
        controller.pipeline.state = "running"
        with client.websocket_connect("/ws") as ws:
            ws.receive_text()
            assert json.loads(ws.receive_text())["type"] == "display"
            d = client.post("/api/display", json={"blank": True, "spacing": "wide", "size": "XXL"}).json()
            assert d["blank"] and d["spacing"] == "wide" and d["size"] == "XXL"
            pushed = json.loads(ws.receive_text())
            assert pushed["type"] == "display" and pushed["blank"] is True
        assert client.get("/present").status_code == 200
        # no desktop window available in tests -> browser fallback
        assert client.post("/api/presenter", json={"open": True}).json()["desktop"] is False
