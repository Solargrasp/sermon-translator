import json

from fastapi.testclient import TestClient

from sermon_translator.config import Settings
from sermon_translator.server import Controller, create_app


class DummyPipeline:
    def __init__(self, settings, emit):
        self.settings, self.emit, self.state = settings, emit, "idle"

    def start(self, source):
        self.state = "running"
        self.emit({"type": "status", "state": "running", "message": "Listening", "engines": {}})
        self.emit({"type": "source", "id": 1, "text": "아멘", "ts": 0})
        self.emit({"type": "translation", "id": 1, "lang": "en", "text": "Amen", "source": "아멘",
                   "ts": 0, "latency": 2.5, "asr_ms": 600, "mt_ms": 900, "engine": "x"})

    def stop(self):
        self.state = "idle"


def make_client():
    controller = Controller(Settings(save_transcripts=False), pipeline_factory=DummyPipeline)
    controller.start = lambda file=None: controller.pipeline.start(None)
    return TestClient(create_app(controller)), controller


def test_pages_and_state():
    client, _ = make_client()
    with client:
        for path in ("/", "/view", "/overlay", "/static/operator.js", "/static/style.css"):
            assert client.get(path).status_code == 200, path
        st = client.get("/api/state").json()
        assert st["settings"]["mode"] == "hybrid"
        assert st["viewer_url"].endswith("/view")
        assert client.get("/api/qr.svg").headers["content-type"].startswith("image/svg")


def test_settings_glossary_and_lock_while_running():
    client, controller = make_client()
    with client:
        assert client.post("/api/settings", json={"mode": "local"}).json()["settings"]["mode"] == "local"
        assert len(client.post("/api/glossary", json={"text": "교회 = church\n"}).json()["entries"]) == 1
        assert client.get("/api/glossary").json()["text"] == "교회 = church\n"
        people = [{"ko_last": "최", "ko_first": "유진", "title": "목사님", "en_first": "Yujin", "en_last": "Choi"}]
        data = client.post("/api/glossary", json={"entries": [{"ko": "교회", "en": "church"}], "people": people}).json()
        assert data["people"] == people and len(data["entries"]) == 1
        # An older page that only sends terms keeps the people; resetting the terms keeps them too.
        assert client.post("/api/glossary", json={"entries": [{"ko": "교회", "en": "church"}]}).json()["people"] == people
        assert client.post("/api/glossary/reset", json={}).json()["people"] == people
        controller.pipeline.state = "running"
        assert client.post("/api/settings", json={"mode": "cloud"}).status_code == 409


def test_websocket_receives_live_and_history():
    client, _ = make_client()
    with client:
        with client.websocket_connect("/ws") as ws:
            assert json.loads(ws.receive_text())["type"] == "status"
            assert json.loads(ws.receive_text())["type"] == "display"
            client.post("/api/start", json={})
            types = [json.loads(ws.receive_text())["type"] for _ in range(3)]
            assert types == ["status", "source", "translation"]
        # late joiner (e.g. a phone opening the page mid-sermon) gets the history
        with client.websocket_connect("/ws") as ws2:
            msgs = [json.loads(ws2.receive_text()) for _ in range(4)]
            assert [m["type"] for m in msgs] == ["status", "display", "source", "translation"]
            assert msgs[3]["text"] == "Amen"


def test_devices_on_the_network_can_only_view_captions():
    controller = Controller(Settings(save_transcripts=False), pipeline_factory=DummyPipeline)
    phone = TestClient(create_app(controller), client=("192.168.1.77", 51000), follow_redirects=False)
    with phone:
        for path in ("/view", "/overlay", "/present", "/static/style.css", "/static/common.js", "/api/qr.svg"):
            assert phone.get(path).status_code == 200, path
        r = phone.get("/")
        assert r.status_code in (302, 307) and r.headers["location"] == "/view"
        for path in ("/usage", "/api/state", "/api/usage", "/api/glossary", "/api/display", "/api/presenter"):
            assert phone.get(path).status_code == 403, path
        for path, body in (("/api/stop", {}), ("/api/start", {}), ("/api/settings", {"mode": "local"}),
                           ("/api/keys", {"anthropic": "x"}), ("/api/display", {"blank": True}),
                           ("/api/glossary", {"text": ""}), ("/api/presenter", {"open": True})):
            assert phone.post(path, json=body).status_code == 403, path
        assert controller.settings.mode == "hybrid" and controller.blank is False
        with phone.websocket_connect("/ws") as ws:  # live captions still stream to phones
            assert json.loads(ws.receive_text())["type"] == "status"


def test_clear_text_everywhere():
    client, controller = make_client()
    with client:
        client.post("/api/start", json={})
        assert len(controller.broadcaster.history) == 2
        with client.websocket_connect("/ws") as ws:
            for _ in range(4):
                ws.receive_text()  # status, display, then history
            assert client.post("/api/clear", json={}).json() == {"ok": True}
            assert json.loads(ws.receive_text()) == {"type": "clear"}
        assert len(controller.broadcaster.history) == 0  # phones joining later see nothing old
        phone = TestClient(create_app(controller), client=("192.168.1.5", 1))
        assert phone.post("/api/clear", json={}).status_code == 403  # only the operator can clear


def test_interface_language_switch():
    client, controller = make_client()
    with client:
        assert 'data-ui-lang="auto"' in client.get("/").text
        controller.pipeline.state = "running"  # switching is allowed during a service
        assert client.post("/api/ui-language", json={"ui_language": "ko"}).json() == {"ui_language": "ko"}
        assert 'data-ui-lang="ko"' in client.get("/").text and 'data-ui-lang="ko"' in client.get("/usage").text
        assert client.post("/api/ui-language", json={"ui_language": "xx"}).json() == {"ui_language": "auto"}
        assert client.get("/static/i18n.js").status_code == 200


def test_remove_one_line_everywhere():
    client, controller = make_client()
    forgotten = []
    controller.pipeline.forget = forgotten.append
    with client:
        client.post("/api/start", json={})
        with client.websocket_connect("/ws") as ws:
            for _ in range(4):
                ws.receive_text()
            assert client.post("/api/remove-line", json={"id": 1}).json() == {"ok": True}
            assert json.loads(ws.receive_text()) == {"type": "remove", "id": 1}
        assert not [e for e in controller.broadcaster.history if e.get("id") == 1]
        assert forgotten == [{"아멘"}]  # no longer used as context for the next lines
        assert client.post("/api/remove-line", json={}).status_code == 400
        phone = TestClient(create_app(controller), client=("192.168.1.5", 1))
        assert phone.post("/api/remove-line", json={"id": 1}).status_code == 403


def test_caption_timing_changes_during_a_service():
    client, controller = make_client()
    applied = []
    controller.pipeline.apply_timing = lambda: applied.append(True)
    with client:
        controller.pipeline.state = "running"
        r = client.post("/api/timing", json={"soft_max_seconds": 6, "max_chunk_seconds": 5, "min_caption_words": 3}).json()
        assert r["soft_max_seconds"] == 6 and r["max_chunk_seconds"] == 7  # max kept above the target
        assert r["min_caption_words"] == 3 and applied


def test_sermon_info_can_change_during_a_service():
    client, controller = make_client()
    applied = []
    controller.pipeline.apply_sermon = lambda: applied.append(True)
    with client:
        controller.pipeline.state = "running"
        r = client.post("/api/sermon", json={"passage": " 히브리서  10:19-25 ", "topic": "믿음"}).json()
        assert r == {"passage": "히브리서 10:19-25", "topic": "믿음"} and applied
        assert client.get("/api/state").json()["settings"]["sermon_passage"] == "히브리서 10:19-25"
