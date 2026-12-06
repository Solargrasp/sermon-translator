import threading
import time

import numpy as np

from sermon_translator.config import Settings
from sermon_translator.filters import AsrResult
from sermon_translator.segmenter import FRAME_SAMPLES, SAMPLE_RATE, Segmenter


class EnergyVad:
    """Stand-in for webrtcvad: 'speech' = loud frame."""

    def is_speech(self, pcm: bytes, rate: int) -> bool:
        x = np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768
        return float(np.sqrt(np.mean(x * x))) > 0.05


def tone(seconds):
    t = np.arange(int(seconds * SAMPLE_RATE)) / SAMPLE_RATE
    return (0.3 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)


def silence(seconds):
    return np.zeros(int(seconds * SAMPLE_RATE), dtype=np.float32)


def test_segmenter_cuts_at_pauses():
    seg = Segmenter(vad=EnergyVad(), silence_ms=450)
    out = seg.feed(np.concatenate([silence(0.5), tone(1.5), silence(0.6), tone(2.0), silence(0.6)]))
    assert len(out) == 2
    assert 1.5 <= out[0].duration <= 2.2  # speech + pre-roll + a little trailing silence
    assert not out[0].forced_cut


def test_segmenter_short_pause_after_soft_max_and_hard_cut():
    seg = Segmenter(vad=EnergyVad(), silence_ms=450, short_silence_ms=200,
                    soft_max_seconds=4.0, max_chunk_seconds=7.0)
    # 0.25 s pause after 5 s of speech: below silence_ms, but past soft max -> cut
    out = seg.feed(np.concatenate([silence(0.6), tone(5.0), silence(0.25), tone(1.0)]))
    assert len(out) == 1 and not out[0].forced_cut
    # continuous speech is hard-cut at max length
    seg2 = Segmenter(vad=EnergyVad(), max_chunk_seconds=7.0)
    out2 = seg2.feed(np.concatenate([silence(0.6), tone(15.0)]))
    assert len(out2) == 2 and all(s.forced_cut for s in out2)
    assert abs(out2[0].duration - 7.0) < 0.1


def test_segmenter_ignores_blips_and_handles_odd_block_sizes():
    seg = Segmenter(vad=EnergyVad(), min_chunk_seconds=0.6)
    assert seg.feed(np.concatenate([tone(0.2), silence(1.0)])) == []
    audio = np.concatenate([tone(1.0), silence(0.8)])
    out = []
    for i in range(0, len(audio), 333):  # not a multiple of FRAME_SAMPLES
        out += seg.feed(audio[i:i + 333])
    assert len(out) == 1 and len(out[0].audio) % FRAME_SAMPLES == 0


# ---------------- end-to-end pipeline with fake engines ----------------

class FakeAsr:
    name = "fake-asr"

    def __init__(self):
        self.n = 0

    def load(self, status):
        status("loading fake")

    def transcribe(self, audio, prompt):
        self.n += 1
        assert "하나님" in prompt  # glossary prompt is passed through
        return AsrResult(text=f"문장 {self.n}")


class FakeTranslator:
    def __init__(self, name, fail=False):
        self.name = name
        self.fail = fail
        self.contexts = []

    def check(self):
        pass

    def translate(self, text, context, lang, glossary):
        if self.fail:
            raise RuntimeError("network down")
        self.contexts.append(list(context))
        return f"[{lang}] sentence {text.split()[-1]}"


class ListSource:
    def __init__(self, audio, speed=10.0):
        self.audio = audio
        self.speed = speed  # x real time; chunks reach Whisper at a realistic pace
        self.on_finished = None

    def start(self, cb):
        def run():
            for i in range(0, len(self.audio), 480):
                cb(self.audio[i:i + 480])
                time.sleep(0.03 / self.speed)
            if self.on_finished:
                self.on_finished()
        threading.Thread(target=run, daemon=True).start()

    def stop(self):
        pass


def run_pipeline(settings, translators, asr=None, speed=10.0):
    from sermon_translator import pipeline as pl

    pl.Segmenter = lambda **kw: Segmenter(vad=EnergyVad(), **kw)
    events = []
    done = threading.Event()

    def emit(e):
        events.append(e)
        if e["type"] == "status" and e["state"] in ("idle", "error"):
            done.set()

    if not getattr(settings, "_keep_fragment_setting", False):
        settings.min_caption_words = 1  # these tests' fake sentences ("문장 1") are short
    p = pl.Pipeline(settings, emit, asr_factory=lambda s: asr or FakeAsr(),
                    mt_factory=lambda kind, s: translators[kind])
    audio = np.concatenate([silence(0.3), tone(1.0), silence(0.6), tone(1.0), silence(0.6), tone(1.0), silence(0.6)])
    p.start(ListSource(audio, speed))
    assert done.wait(15), events
    return events


def test_pipeline_end_to_end_hybrid_with_japanese():
    s = Settings(target_langs=["en", "ja"])
    claude = FakeTranslator("claude")
    events = run_pipeline(s, {"claude": claude, "ollama": FakeTranslator("ollama")})
    sources = [e for e in events if e["type"] == "source"]
    trans = [e for e in events if e["type"] == "translation"]
    assert [e["text"] for e in sources] == ["문장 1", "문장 2", "문장 3"]
    assert sorted((e["lang"], e["id"]) for e in trans) == sorted((l, i) for l in ("en", "ja") for i in (1, 2, 3))
    assert all(e["engine"] == "claude" and e["latency"] >= 0 for e in trans)
    # translator sees previous segments as context
    assert any(ctx and ctx[-1][0] == "문장 2" for ctx in claude.contexts)
    assert events[-1]["state"] == "idle"


def test_pipeline_falls_back_to_local_when_cloud_fails():
    s = Settings(mode="hybrid", fallback_to_local=True)
    events = run_pipeline(s, {"claude": FakeTranslator("claude", fail=True), "ollama": FakeTranslator("ollama")})
    trans = [e for e in events if e["type"] == "translation"]
    assert len(trans) == 3 and all(e["engine"] == "ollama" for e in trans)
    assert any(e["type"] == "warning" for e in events)


def test_pipeline_full_local_mode_uses_ollama():
    s = Settings(mode="local")
    events = run_pipeline(s, {"claude": FakeTranslator("claude", fail=True), "ollama": FakeTranslator("ollama")})
    trans = [e for e in events if e["type"] == "translation"]
    assert len(trans) == 3 and all(e["engine"] == "ollama" for e in trans)


class SlowAsr(FakeAsr):
    """Takes longer than real time, like a weak laptop CPU."""

    def __init__(self):
        super().__init__()
        self.durations = []

    def transcribe(self, audio, prompt):
        self.durations.append(len(audio) / SAMPLE_RATE)
        time.sleep(0.4)
        return super().transcribe(audio, prompt)


def test_pipeline_catches_up_by_combining_waiting_chunks_and_warns_when_too_slow():
    s = Settings()
    asr = SlowAsr()
    events = run_pipeline(s, {"claude": FakeTranslator("claude"), "ollama": FakeTranslator("ollama")},
                          asr=asr, speed=20.0)
    # chunks 2 and 3 queued up while chunk 1 was processed, so they went through Whisper together
    assert len(asr.durations) == 2 and asr.durations[1] > asr.durations[0] * 1.8
    trans = [e for e in events if e["type"] == "translation"]
    assert len(trans) == 2 and all(e["rtf"] is not None for e in trans)


class AlwaysSpeechVad:
    """Worst case: a detector that calls fan/room noise speech (webrtcvad often does)."""

    def is_speech(self, pcm, rate):
        return True


def test_noise_gate_ignores_steady_room_noise_but_keeps_speech():
    rng = np.random.default_rng(0)
    noise = lambda sec: (rng.standard_normal(int(sec * SAMPLE_RATE)) * 0.01).astype(np.float32)  # noqa: E731
    seg = Segmenter(vad=AlwaysSpeechVad())
    # 20 s of fan noise: without the gate this would become ~3 chunks of "감사합니다"
    assert seg.feed(noise(20.0)) == []
    assert seg.noise_floor > 0.005
    # the pastor speaks over the same noise
    out = seg.feed(np.concatenate([tone(2.0) + noise(2.0), noise(1.0)]))
    assert len(out) == 1 and 1.8 < out[0].duration < 2.8


def test_phantom_thank_you_is_dropped_but_real_speech_kept():
    from sermon_translator.filters import AsrResult, clean
    # typical hallucination on noise: Whisper itself is unsure there was speech
    assert clean(AsrResult("감사합니다.", no_speech_prob=0.45, avg_logprob=-0.4)) is None
    assert clean(AsrResult("Thank you.", no_speech_prob=0.1, avg_logprob=-0.3), speech_ratio=0.4) is None
    assert clean(AsrResult("네.", no_speech_prob=0.7, avg_logprob=-0.2)) is None
    # a clearly spoken "감사합니다" (e.g. ending the sermon) still comes through
    assert clean(AsrResult("감사합니다.", no_speech_prob=0.02, avg_logprob=-0.2), speech_ratio=0.9) == "감사합니다."
    # normal sentences are untouched even when slightly uncertain
    assert clean(AsrResult("하나님께 감사합니다.", no_speech_prob=0.4)) == "하나님께 감사합니다."


def test_speed_warning_when_computer_cannot_keep_up():
    from sermon_translator import pipeline as pl
    events = []
    p = pl.Pipeline(Settings(), events.append, asr_factory=lambda s: None, mt_factory=lambda k, s: None)
    for rtf in (0.5, 0.6, 0.5):
        p._check_speed(rtf)
    assert not events  # keeping up: quiet
    p2 = pl.Pipeline(Settings(), events.append, asr_factory=lambda s: None, mt_factory=lambda k, s: None)
    for rtf in (1.4, 1.6, 1.5):
        p2._check_speed(rtf)
    assert len(events) == 1 and "too slow" in events[0]["message"] and "1.5 s for every 1 s" in events[0]["message"]
    assert events[0]["type"] == "problem" and events[0]["stage"] == "speed"  # banner above captions
    p2._check_speed(1.5)
    assert len(events) == 1  # at most once a minute
    for rtf in (0.3,) * 20:
        p2._check_speed(rtf)
    assert events[-1] == {"type": "problem", "stage": "speed", "message": None}  # keeping up again


def test_speed_tips_match_the_hardware():
    from sermon_translator.pipeline import speed_tips
    igpu = speed_tips("whisper.cpp large-v3-turbo (AMD Radeon(TM) Graphics)", "AMD Radeon(TM) Graphics")
    assert "built-in graphics" in igpu[0] and "Processor" in igpu[0]
    assert "built-in graphics" in speed_tips("whisper.cpp large-v3-turbo (AMD Radeon 780M Graphics)",
                                             "AMD Radeon 780M Graphics")[0]
    card = speed_tips("whisper.cpp large-v3-turbo (AMD Radeon RX 6700)", "AMD Radeon RX 6700")
    assert not any("built-in" in t for t in card) and "smaller Whisper model" in card[0]
    cpu = speed_tips("faster-whisper large-v3-turbo (CPU)")
    assert any("Full Cloud" in t for t in cpu)


def test_quiet_lapel_mic_speech_gets_through_and_filter_relaxes():
    """Regression: 0.2.1's strict filter dropped most speech from a quiet lapel mic with noise
    reduction (near-digital silence between syllables)."""
    rng = np.random.default_rng(5)
    t = np.arange(8 * SAMPLE_RATE) / SAMPLE_RATE
    syllables = (np.sin(2 * np.pi * 4.2 * t) > -0.2).astype(np.float32)
    voice = (0.012 * np.sqrt(2) * np.sin(2 * np.pi * 180 * t) * syllables).astype(np.float32)
    voice += (rng.standard_normal(len(t)) * 0.00005).astype(np.float32)
    seg = Segmenter(vad=EnergyVadQuiet())
    out = seg.feed(np.concatenate([silence(1.0), voice, silence(1.0)]))
    assert sum(s.duration for s in out) > 6.0
    seg.relax()
    assert seg.relaxed and seg.gate_ratio < 2.0 and seg.min_speech_ratio < 0.15


class EnergyVadQuiet:
    """Stand-in detector that, like webrtcvad, hears quiet voiced audio as speech."""

    def is_speech(self, pcm, rate):
        x = np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768
        return float(np.sqrt(np.mean(x * x))) > 0.004


def test_old_saved_vad_setting_is_reset():
    import json
    from sermon_translator.config import Settings as S
    import tempfile, pathlib
    p = pathlib.Path(tempfile.mkdtemp()) / "settings.json"
    p.write_text(json.dumps({"mode": "cloud", "vad_aggressiveness": 3}))  # saved by 0.2.1
    s = S.load(p)
    assert s.vad_aggressiveness == 2 and s.mode == "cloud"
    s.save(p)
    s.vad_aggressiveness = 3
    s.save(p)
    assert S.load(p).vad_aggressiveness == 3  # a deliberate choice after this version is kept


class NeverSpeechVad:
    def is_speech(self, pcm, rate):
        return False


def test_manual_voice_threshold():
    from sermon_translator.pipeline import manual_threshold
    s = Settings(voice_threshold_mode="manual", voice_threshold_db=-40)
    assert abs(manual_threshold(s) - 0.01) < 1e-6
    assert manual_threshold(Settings()) is None

    rng = np.random.default_rng(1)
    noise = (rng.standard_normal(10 * SAMPLE_RATE) * 0.005).astype(np.float32)   # about -46 dB
    # manual -40 dB: noise below the line is ignored, even by a detector that calls everything speech
    seg = Segmenter(vad=AlwaysSpeechVad(), manual_threshold=0.01)
    assert seg.feed(noise) == [] and seg.current_threshold() == 0.01
    # speech above the line counts, even if the speech detector disagrees
    seg2 = Segmenter(vad=NeverSpeechVad(), manual_threshold=0.01)
    out = seg2.feed(np.concatenate([silence(0.5), tone(2.0), silence(0.8)]))
    assert len(out) == 1
    # automatic threshold follows the background
    auto = Segmenter(vad=AlwaysSpeechVad())
    auto.feed(noise)
    assert auto.current_threshold() > 0.005


def test_voice_threshold_changes_apply_during_a_service():
    from fastapi.testclient import TestClient
    from sermon_translator import pipeline as pl
    from sermon_translator.server import Controller, create_app
    controller = Controller(Settings(save_transcripts=False))
    controller.settings.save = lambda *a, **k: None
    controller.pipeline._segmenter = Segmenter(vad=AlwaysSpeechVad())
    controller.pipeline.state = "running"
    client = TestClient(create_app(controller))
    with client:
        r = client.post("/api/voice", json={"voice_threshold_mode": "manual", "voice_threshold_db": -30}).json()
        assert r == {"voice_threshold_mode": "manual", "voice_threshold_db": -30}
        assert abs(controller.pipeline._segmenter.manual_threshold - 10 ** (-30 / 20)) < 1e-9
        client.post("/api/voice", json={"voice_threshold_mode": "auto"})
        assert controller.pipeline._segmenter.manual_threshold is None
        assert client.post("/api/voice", json={"voice_threshold_db": -200}).json()["voice_threshold_db"] == -70


def test_helpers_end_with_everything_they_started():
    import subprocess, sys, time
    from sermon_translator import procs
    if sys.platform == "win32":
        return
    code = "import subprocess,sys,time; subprocess.Popen([sys.executable,'-c','import time; time.sleep(60)']); time.sleep(60)"
    p = procs.spawn([sys.executable, "-c", code])
    time.sleep(0.8)
    procs.stop(p)
    time.sleep(0.5)
    alive = subprocess.run(["ps", "-o", "stat=", "-g", str(p.pid)], capture_output=True, text=True).stdout.split()
    assert all(s.startswith("Z") for s in alive)  # the child (like Ollama's runner) is gone too


class ScriptedAsr(FakeAsr):
    def __init__(self, texts):
        super().__init__()
        self.texts = texts

    def transcribe(self, audio, prompt):
        self.n += 1
        return AsrResult(text=self.texts[self.n - 1] if self.n <= len(self.texts) else "")


def test_short_fragments_wait_for_the_next_piece():
    s = Settings()
    s._keep_fragment_setting = True
    asr = ScriptedAsr(["그래서 우리가", "하나님의 사랑을 기억해야 합니다.", "아멘."])
    events = run_pipeline(s, {"claude": FakeTranslator("claude"), "ollama": FakeTranslator("ollama")}, asr=asr)
    sources = [e["text"] for e in events if e["type"] == "source"]
    # the fragment joins the sentence after it; the lone "아멘." at the end still shows (nothing follows)
    assert sources == ["그래서 우리가 하나님의 사랑을 기억해야 합니다.", "아멘."]


def test_fragment_rule():
    from sermon_translator.pipeline import is_fragment
    assert is_fragment("그래서 우리가", 4) and is_fragment("오늘 말씀은", 4)
    assert not is_fragment("하나님은 우리를 사랑하십니다.", 4)  # a whole sentence, even if short
    assert not is_fragment("정말 그렇습니까?", 4) and not is_fragment("서로 사랑하라.", 4)
    assert not is_fragment("형제 자매 여러분 오늘 함께", 4)  # long enough
    assert not is_fragment("그래서 우리가", 1)  # turned off
