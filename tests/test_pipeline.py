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
    out = seg.feed(np.concatenate([tone(5.0), silence(0.25), tone(1.0)]))
    assert len(out) == 1 and not out[0].forced_cut
    # continuous speech is hard-cut at max length
    seg2 = Segmenter(vad=EnergyVad(), max_chunk_seconds=7.0)
    out2 = seg2.feed(tone(15.0))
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
    def __init__(self, audio):
        self.audio = audio
        self.on_finished = None

    def start(self, cb):
        def run():
            for i in range(0, len(self.audio), 480):
                cb(self.audio[i:i + 480])
            if self.on_finished:
                self.on_finished()
        threading.Thread(target=run, daemon=True).start()

    def stop(self):
        pass


def run_pipeline(settings, translators):
    from sermon_translator import pipeline as pl

    pl.Segmenter = lambda **kw: Segmenter(vad=EnergyVad(), **kw)
    events = []
    done = threading.Event()

    def emit(e):
        events.append(e)
        if e["type"] == "status" and e["state"] in ("idle", "error"):
            done.set()

    p = pl.Pipeline(settings, emit, asr_factory=lambda s: FakeAsr(),
                    mt_factory=lambda kind, s: translators[kind])
    audio = np.concatenate([silence(0.3), tone(1.0), silence(0.6), tone(1.0), silence(0.6), tone(1.0), silence(0.6)])
    p.start(ListSource(audio))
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
