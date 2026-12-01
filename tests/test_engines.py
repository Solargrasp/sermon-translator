import http.server
import json
import sys
import threading
from pathlib import Path

import numpy as np
import pytest

import sermon_translator.asr as asr
from sermon_translator.asr import local_whispercpp as wcpp
from sermon_translator.config import Settings


def parse_multipart(handler) -> dict:
    """Read a multipart/form-data request into {name: bytes} (without the removed cgi module)."""
    from email.parser import BytesParser
    from email.policy import HTTP
    body = handler.rfile.read(int(handler.headers["Content-Length"]))
    msg = BytesParser(policy=HTTP).parsebytes(
        b"Content-Type: " + handler.headers["Content-Type"].encode() + b"\r\n\r\n" + body)
    return {part.get_param("name", header="content-disposition"): part.get_payload(decode=True)
            for part in msg.iter_parts()}

# ---------------- choosing the engine ----------------


@pytest.mark.parametrize("gpus,expected", [
    (("AMD Radeon RX 6700",), "AMD Radeon RX 6700"),
    (("NVIDIA GeForce RTX 3060",), "NVIDIA GeForce RTX 3060"),
    (("Intel(R) UHD Graphics 630",), None),
    (("Microsoft Basic Display Adapter",), None),
    (("Intel(R) UHD Graphics 770", "AMD Radeon RX 7600"), "AMD Radeon RX 7600"),
    (("Intel(R) Arc(TM) A770 Graphics",), "Intel(R) Arc(TM) A770 Graphics"),
])
def test_capable_gpu(monkeypatch, gpus, expected):
    monkeypatch.setattr(wcpp, "gpu_names", lambda: gpus)
    assert wcpp.capable_gpu() == expected


def test_engine_choice(monkeypatch, tmp_path):
    monkeypatch.setattr(asr, "is_apple_silicon", lambda: False)
    monkeypatch.setattr(asr, "nvidia_cuda_ready", lambda: False)
    monkeypatch.setattr(wcpp, "bundled_dir", lambda: tmp_path)
    monkeypatch.setattr(wcpp, "gpu_names", lambda: ("AMD Radeon RX 6700",))
    s = Settings()
    assert asr.local_engine(s) == "whisper.cpp"               # AMD card -> graphics card engine
    monkeypatch.setattr(asr, "nvidia_cuda_ready", lambda: True)
    assert asr.local_engine(s) == "faster-whisper"            # NVIDIA edition + NVIDIA card -> CUDA
    monkeypatch.setattr(asr, "nvidia_cuda_ready", lambda: False)
    monkeypatch.setattr(wcpp, "gpu_names", lambda: ("Intel(R) UHD Graphics 630",))
    assert asr.local_engine(s) == "faster-whisper"            # no real GPU -> processor
    s.local_asr_engine = "whisper.cpp"
    assert asr.local_engine(s) == "whisper.cpp"               # forced
    monkeypatch.setattr(wcpp, "bundled_dir", lambda: None)
    assert asr.local_engine(s) == "faster-whisper"            # not in this build -> processor
    assert asr.speech_model_size(Settings()) == 1.6e9
    monkeypatch.setattr(wcpp, "bundled_dir", lambda: tmp_path)
    assert asr.speech_model_size(Settings(local_asr_engine="whisper.cpp")) < 1e9  # 8-bit model is smaller


# ---------------- whisper.cpp server (stand-in that behaves like whisper-server) ----------------
FAKE_SERVER = r'''#!PYTHON
import http.server, json, sys, time
from email.parser import BytesParser
from email.policy import HTTP
args = dict(zip(sys.argv[1::2], sys.argv[2::2]))
assert args["-l"] == "ko" and args["--host"] == "127.0.0.1" and int(args["-t"]) >= 2
print("whisper_backend_init_gpu: using Vulkan0 backend", flush=True)
started = time.time()
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        ready = time.time() - started > 0.8          # "loading model" first, like the real server
        self.send_response(200 if ready else 503); self.end_headers()
        self.wfile.write(b'{"status":"ok"}' if ready else b'{"status":"loading model"}')
    def do_POST(self):
        raw = self.rfile.read(int(self.headers["Content-Length"]))
        msg = BytesParser(policy=HTTP).parsebytes(b"Content-Type: " + self.headers["Content-Type"].encode() + b"\r\n\r\n" + raw)
        form = {p.get_param("name", header="content-disposition"): p.get_payload(decode=True) for p in msg.iter_parts()}
        audio = form["file"]
        assert audio[:4] == b"RIFF" and form["response_format"] == b"verbose_json" and form["language"] == b"ko"
        text = "오늘 말씀은" if len(audio) > 40000 else ""
        body = {"text": text, "segments": [{"text": text, "avg_logprob": -0.2, "no_speech_prob": 0.01}]}
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers()
        self.wfile.write(json.dumps(body).encode())
http.server.HTTPServer(("127.0.0.1", int(args["--port"])), H).serve_forever()
'''


@pytest.mark.skipif(sys.platform == "win32", reason="stand-in server is a script")
def test_whispercpp_engine_starts_server_and_transcribes(tmp_path, monkeypatch):
    folder = tmp_path / "whispercpp"
    folder.mkdir()
    exe = folder / "whisper-server"
    exe.write_text(FAKE_SERVER.replace("#!PYTHON", "#!" + sys.executable))
    exe.chmod(0o755)
    model = tmp_path / "ggml-large-v3-turbo-q8_0.bin"
    model.write_bytes(b"model")
    monkeypatch.setattr(wcpp, "bundled_dir", lambda: folder)
    monkeypatch.setattr(wcpp, "gpu_names", lambda: ("AMD Radeon RX 6700",))
    import huggingface_hub
    monkeypatch.setattr(huggingface_hub, "hf_hub_download", lambda repo, name: str(model))
    from sermon_translator import offline
    monkeypatch.setattr(offline, "data_base", lambda: tmp_path / "data")

    engine = wcpp.WhisperCppAsr()
    statuses = []
    engine.load(statuses.append)
    try:
        assert engine.name == "whisper.cpp large-v3-turbo (AMD Radeon RX 6700)"
        result = engine.transcribe(np.ones(32000, dtype=np.float32) * 0.1, prompt="하나님")
        assert result.text == "오늘 말씀은" and result.no_speech_prob == 0.01
    finally:
        engine.close()
    assert engine._proc is None


def test_pipeline_falls_back_to_processor_when_gpu_engine_fails():
    from sermon_translator import pipeline as pl

    class Broken:
        name = "whisper.cpp"
        closed = False

        def load(self, status):
            raise RuntimeError("vulkan-1.dll not found")

        def close(self):
            Broken.closed = True

    class Cpu:
        name = "faster-whisper (CPU)"
        loaded = False

        def load(self, status):
            Cpu.loaded = True

    broken = Broken()
    broken.fallback = Cpu
    events = []
    p = pl.Pipeline(Settings(), events.append, asr_factory=lambda s: broken,
                    mt_factory=lambda k, s: (_ for _ in ()).throw(RuntimeError("stop here")))
    p._start(source=None)  # translation setup fails afterwards; we only check the speech engine
    assert Cpu.loaded and Broken.closed
    assert any(e["type"] == "warning" and "couldn't start" in e["message"] for e in events)


# ---------------- ElevenLabs ----------------


def test_elevenlabs_request(monkeypatch):
    from sermon_translator.asr import cloud_elevenlabs as el
    seen = {}

    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            seen["key"] = self.headers.get("xi-api-key")
            form = parse_multipart(self)
            seen.update(model=form["model_id"].decode(), lang=form["language_code"].decode(),
                        tags=form["tag_audio_events"].decode(), wav=form["file"][:4])
            code = 401 if seen["key"] == "bad" else 200
            self.send_response(code)
            self.end_headers()
            self.wfile.write(json.dumps({"text": " 사랑하는 성도 여러분 ", "language_code": "kor"}).encode())

    srv = http.server.HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setattr(el, "API_URL", f"http://127.0.0.1:{srv.server_port}/v1/speech-to-text")
    from sermon_translator import keys
    monkeypatch.setattr(keys, "get_key", lambda n: "test-key" if n == "elevenlabs" else None)
    try:
        engine = asr.create_asr(Settings(mode="cloud", cloud_asr_provider="elevenlabs"))
        assert isinstance(engine, el.ElevenLabsAsr) and engine.cloud and engine.model == "scribe_v2"
        engine.load(lambda m: None)
        assert engine.transcribe(np.zeros(16000, dtype=np.float32), "").text == "사랑하는 성도 여러분"
        assert seen == {"key": "test-key", "model": "scribe_v2", "lang": "ko", "tags": "false", "wav": b"RIFF"}
        monkeypatch.setattr(keys, "get_key", lambda n: "bad")
        engine.load(lambda m: None)
        with pytest.raises(RuntimeError, match="rejected the API key"):
            engine.transcribe(np.zeros(16000, dtype=np.float32), "")
        monkeypatch.setattr(keys, "get_key", lambda n: None)
        with pytest.raises(RuntimeError, match="needs an ElevenLabs API key"):
            engine.load(lambda m: None)
    finally:
        srv.shutdown()


def test_cloud_provider_choice_and_pricing():
    from sermon_translator.asr.cloud_openai import OpenAIAsr
    from sermon_translator.usage import TRANSCRIBE_PRICES
    assert isinstance(asr.create_asr(Settings(mode="cloud", cloud_asr_provider="openai")), OpenAIAsr)
    assert Settings(cloud_asr_provider="nonsense").cloud_asr_provider == "nonsense"  # validated on update
    s = Settings()
    s.update({"cloud_asr_provider": "nonsense"})
    assert s.cloud_asr_provider == "openai"
    # 45 minutes of audio
    assert round(45 * TRANSCRIBE_PRICES["scribe_v2"], 2) == 0.17
    assert round(45 * TRANSCRIBE_PRICES["gpt-4o-transcribe"], 2) == 0.27


def test_elevenlabs_errors_say_what_to_fix():
    from sermon_translator.asr.cloud_elevenlabs import explain_error
    m = explain_error(401, "missing_permissions The API key you used is missing the permission speech_to_text", "scribe_v2")
    assert "Speech to Text" in m and "Developers → API keys" in m
    assert "rejected the API key" in explain_error(401, "invalid_api_key", "scribe_v2")
    assert "scribe_v3" in explain_error(422, "Invalid model_id: scribe_v2", "scribe_v2")
    assert "plan or credits" in explain_error(402, "quota_exceeded", "scribe_v2")


def test_problem_banner_shows_once_and_clears():
    from sermon_translator import pipeline as pl
    events = []
    p = pl.Pipeline(Settings(), events.append, asr_factory=lambda s: None, mt_factory=lambda k, s: None)
    for _ in range(5):
        p._problem("speech", "Speech recognition isn't working: ElevenLabs error 401")
    p._problem("speech", None)
    p._problem("speech", None)
    assert [e["message"] for e in events if e["type"] == "problem"] == [
        "Speech recognition isn't working: ElevenLabs error 401", None]


def test_test_speech_endpoint_reports_errors(monkeypatch):
    from fastapi.testclient import TestClient
    from sermon_translator import keys
    from sermon_translator.server import Controller, create_app
    monkeypatch.setattr(keys, "get_key", lambda n: None)
    client = TestClient(create_app(Controller(Settings(save_transcripts=False))))
    with client:
        r = client.post("/api/test-speech", json={"provider": "elevenlabs"}).json()
        assert r["ok"] is False and "needs an ElevenLabs API key" in r["error"]
