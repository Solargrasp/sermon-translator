"""The live pipeline: audio -> speech chunks -> Korean text -> translation(s) -> captions.

Each stage runs on its own thread so that Whisper can work on chunk N+1 while
chunk N is being translated.
"""
from __future__ import annotations

import collections
import logging
import queue
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Callable

import numpy as np

from . import glossary as glossary_mod
from .asr import create_asr
from .config import Settings
from .filters import clean
from .mt import create_translator
from .mt.prompt import split_notes
from .mt.protect import translate as translate_with_glossary
from .segmenter import SAMPLE_RATE, Segment, Segmenter

log = logging.getLogger(__name__)

Emit = Callable[[dict], None]
# When behind, combine waiting chunks up to this length (one recognition run instead of several).
# Kept short: a 15 s merge turned into one 40-word caption after a long pause.
MAX_MERGED_SECONDS = 8.0
HOLD_SECONDS = 2.5  # how long a short fragment waits for the next piece before showing alone
_STOP = object()


class Pipeline:
    def __init__(self, settings: Settings, emit: Emit,
                 asr_factory=create_asr, mt_factory=create_translator):
        self.settings = settings
        self.emit = emit
        self._asr_factory = asr_factory
        self._mt_factory = mt_factory

        self.state = "idle"  # idle | loading | running | error
        self.message = ""
        self._asr = None
        self._asr_key = None
        self._translator = None
        self._fallback = None
        self._source = None
        self._threads: list[threading.Thread] = []
        self._running = threading.Event()
        self._cancel = threading.Event()
        self._audio_q: queue.Queue = queue.Queue()
        self._asr_q: queue.Queue = queue.Queue()
        self._mt_q: queue.Queue = queue.Queue()
        self._seq = 0
        self._context: dict[str, collections.deque] = {}
        self._glossary = []
        self._speeds: collections.deque = collections.deque(maxlen=5)  # recent speech-recognition speeds
        self._last_speed_warning = float("-inf")  # never warned yet
        self._last_mt_warning = float("-inf")
        self._problems: dict[str, str | None] = {}
        self._lock = threading.Lock()

    # ---- status -------------------------------------------------------
    def _set_state(self, state: str, message: str = "") -> None:
        self.state, self.message = state, message
        self.emit({"type": "status", "state": state, "message": message,
                   "engines": self.engines()})

    def engines(self) -> dict:
        return {
            "asr": getattr(self._asr, "name", None),
            "mt": getattr(self._translator, "name", None),
            "fallback": getattr(self._fallback, "name", None),
        }

    # ---- lifecycle ------------------------------------------------------
    def start(self, source) -> None:
        with self._lock:
            if self.state in ("loading", "running"):
                return
            self._cancel.clear()
            self._set_state("loading", "Preparing…")
        threading.Thread(target=self._start, args=(source,), name="pipeline-start", daemon=True).start()

    def _start(self, source) -> None:
        s = self.settings
        try:
            self._glossary = glossary_mod.load()
            status = lambda msg: self._set_state("loading", msg)  # noqa: E731

            asr_key = (s.asr_backend, s.local_asr_model, s.cloud_asr_provider, s.cloud_asr_model,
                       s.elevenlabs_model, s.source_lang, getattr(s, "local_asr_engine", ""))
            if self._asr is None or self._asr_key != asr_key:
                if self._asr is not None and hasattr(self._asr, "close"):
                    self._asr.close()  # e.g. stop the previous graphics-card engine
                self._asr = None
                asr = self._asr_factory(s)
                try:
                    asr.load(status)
                except Exception as e:
                    fallback = getattr(asr, "fallback", None)
                    if fallback is None:
                        raise
                    log.exception("speech engine failed; using fallback")
                    self.emit({"type": "warning", "message":
                               f"Graphics-card speech recognition couldn't start ({e}). "
                               "Using the processor instead, which is slower."})
                    asr.close()
                    asr = fallback()
                    asr.load(status)
                self._asr, self._asr_key = asr, asr_key

            status("Connecting translator…")
            self._translator = self._mt_factory(s.mt_backend, s)
            self._translator.check()
            if hasattr(self._translator, "on_usage"):
                self._translator.on_usage = self.emit
            if hasattr(self._translator, "warm_up"):
                status("Loading local translation model…")
                self._translator.warm_up()

            self._fallback = None
            # Offline backup for translation only in Hybrid mode (speech recognition is local there).
            if s.mt_backend != "ollama" and s.fallback_to_local and s.asr_backend == "local":
                try:
                    fb = self._mt_factory("ollama", s)
                    fb.check()
                    if hasattr(fb, "on_usage"):
                        fb.on_usage = self.emit
                    self._fallback = fb
                except Exception:
                    log.info("No local fallback translator available")

            self.apply_sermon()
            self._context = {lang: collections.deque(maxlen=s.context_segments) for lang in s.target_langs}
            for stage in list(self._problems):
                self._problem(stage, None)
            self._segmenter = Segmenter(
                vad_aggressiveness=s.vad_aggressiveness, silence_ms=s.silence_ms,
                short_silence_ms=s.short_silence_ms, soft_max_seconds=s.soft_max_seconds,
                max_chunk_seconds=s.max_chunk_seconds, min_chunk_seconds=s.min_chunk_seconds,
                manual_threshold=manual_threshold(s),
            )
            for q in (self._audio_q, self._asr_q, self._mt_q):
                _drain(q)
            if self._cancel.is_set():
                self._set_state("idle", "Stopped")
                return
            self._running.set()
            self._threads = [
                threading.Thread(target=self._segment_loop, name="segment", daemon=True),
                threading.Thread(target=self._asr_loop, name="asr", daemon=True),
                threading.Thread(target=self._mt_loop, name="mt", daemon=True),
            ]
            for t in self._threads:
                t.start()
            self._source = source
            if hasattr(source, "on_finished"):
                source.on_finished = lambda: threading.Thread(target=self._finish_after_drain, daemon=True).start()
            source.start(self._audio_q.put)
            self._set_state("running", "Listening")
        except Exception as e:
            log.exception("Failed to start")
            self._running.clear()
            self._set_state("error", str(e))

    def _finish_after_drain(self) -> None:
        # A file finished playing: wait for in-flight chunks, then stop.
        time.sleep(1.5)
        while not (self._audio_q.empty() and self._asr_q.empty() and self._mt_q.empty()):
            time.sleep(0.2)
        time.sleep(0.5)
        self.stop()

    def stop(self) -> None:
        self._cancel.set()
        if self.state != "running":
            return
        if self._source is not None:
            try:
                self._source.stop()
            except Exception:
                log.exception("Error stopping audio source")
            self._source = None
        self._running.clear()
        self._audio_q.put(_STOP)
        for t in self._threads:
            t.join(timeout=20)
        self._threads = []
        self._set_state("idle", "Stopped")

    # ---- stages ---------------------------------------------------------
    def _segment_loop(self) -> None:
        last_level = 0.0
        last_segment = time.monotonic()
        last_report = time.monotonic()
        loud_seconds = 0.0  # sound clearly above silence since the last detected speech
        while True:
            block = self._audio_q.get()
            if block is _STOP:
                seg = self._segmenter.flush()
                if seg is not None:
                    self._asr_q.put(seg)
                self._asr_q.put(_STOP)
                return
            now = time.monotonic()
            rms = float(np.sqrt(np.mean(np.square(block)))) if len(block) else 0.0
            if rms > 0.01:
                loud_seconds += len(block) / SAMPLE_RATE
            if now - last_level > 0.1:
                last_level = now
                self.emit({"type": "level", "rms": rms, "threshold": self._segmenter.current_threshold(),
                           "manual": self._segmenter.manual_threshold is not None})
            for seg in self._segmenter.feed(block):
                self._asr_q.put(seg)
                last_segment, loud_seconds = now, 0.0
                self._problem("listening", None)
            # Sound keeps coming in but nothing counts as speech: first relax the noise filter for
            # this microphone; if that doesn't help either, tell the operator.
            manual = self._segmenter.manual_threshold is not None
            if now - last_segment > 20 and loud_seconds > 5 and not self._segmenter.relaxed and not manual:
                self._segmenter.relax()
                log.warning("no speech detected for 20 s with sound present (background %.4f); "
                            "using a gentler noise filter", self._segmenter.noise_floor or 0.0)
                last_segment, loud_seconds = now, 0.0
            elif now - last_segment > 30 and loud_seconds > 5:
                self._problem("listening",
                              "Sound is coming in, but no speech has been detected for 30 seconds. "
                              + ("Lower the manual voice threshold (Live → Voice detection): the line on "
                                 "the level meter should be just above the level when nobody is speaking."
                                 if manual else
                                 "If someone is talking, bring the microphone closer or raise its level, "
                                 "or set the voice threshold by hand (Live → Voice detection → Manual)."))
            if now - last_report > 30:
                last_report = now
                log.info("audio: level %.4f, background %.4f, loud for %.1f s since last speech",
                         rms, self._segmenter.noise_floor or 0.0, loud_seconds)

    def _take_segments(self, first: Segment) -> tuple[Segment, bool]:
        """If chunks are waiting (we're behind), combine them into one so Whisper runs once
        instead of several times. Returns (segment, stop_requested)."""
        segs, stop = [first], False
        while sum(s.duration for s in segs) < MAX_MERGED_SECONDS:
            try:
                nxt = self._asr_q.get_nowait()
            except queue.Empty:
                break
            if nxt is _STOP:
                stop = True
                break
            segs.append(nxt)
        if len(segs) == 1:
            return first, stop
        gap = np.zeros(int(0.2 * SAMPLE_RATE), dtype=np.float32)
        parts = []
        for s in segs:
            parts += [s.audio, gap]
        total = sum(s.duration for s in segs)
        ratio = sum(s.speech_ratio * s.duration for s in segs) / total
        return Segment(audio=np.concatenate(parts[:-1]), end_time=segs[-1].end_time,
                       forced_cut=segs[-1].forced_cut, speech_ratio=ratio), stop

    def sermon(self) -> dict:
        s = self.settings
        return {"passage": s.sermon_passage, "topic": s.sermon_topic}

    def apply_sermon(self) -> None:
        """Give the translators today's passage/topic (also during a service: next line on)."""
        for t in (getattr(self, "_translator", None), getattr(self, "_fallback", None)):
            if t is not None:
                t.sermon = self.sermon()

    def _whisper_prompt(self) -> str:
        s = self.settings
        return glossary_mod.whisper_prompt(self._glossary,
                                           lead=glossary_mod.sermon_lead(s.sermon_passage, s.sermon_topic))

    def forget(self, source_texts: set[str]) -> None:
        """A line the operator removed (wrong translation): don't use it as context any more,
        so the mistake isn't carried into the next lines."""
        for ctx in getattr(self, "_context", {}).values():
            keep = [pair for pair in ctx if pair[0] not in source_texts]
            ctx.clear()
            ctx.extend(keep)

    def apply_timing(self) -> None:
        """Use changed chunk timing right away, even during a service."""
        seg = getattr(self, "_segmenter", None)
        if seg is not None:
            s = self.settings
            seg.set_timing(s.silence_ms, s.short_silence_ms, s.soft_max_seconds, s.max_chunk_seconds)

    def apply_voice_settings(self) -> None:
        """Use changed voice-detection settings right away, even during a service."""
        seg = getattr(self, "_segmenter", None)
        if seg is not None:
            seg.manual_threshold = manual_threshold(self.settings)
            self._problem("listening", None)

    def _problem(self, stage: str, message: str | None) -> None:
        """Show (or clear) a lasting problem banner for 'speech' or 'translation'.
        Only sends an event when the state changes, so a failing engine doesn't flood the screen."""
        if self._problems.get(stage) == message:
            return
        self._problems[stage] = message
        if message:
            log.warning(message)
        self.emit({"type": "problem", "stage": stage, "message": message})

    def _check_speed(self, rtf: float) -> None:
        """Show a banner (updated at most once a minute) when this computer can't recognise speech
        in real time, and remove it once it keeps up again."""
        self._speeds.append(rtf)
        avg = sum(self._speeds) / len(self._speeds)
        if len(self._speeds) >= 3 and avg < 0.8:
            self._problem("speed", None)
        if len(self._speeds) < 3 or avg < 0.9 or time.monotonic() - self._last_speed_warning < 60:
            return
        self._last_speed_warning = time.monotonic()
        name = getattr(self._asr, "name", "speech recognition")
        tips = speed_tips(name, getattr(self._asr, "device", ""))
        self._problem("speed",
                      f"This computer is too slow for live speech recognition ({name}): it takes "
                      f"{avg:.1f} s for every 1 s of speech, so captions fall further behind. "
                      f"To fix: {'; '.join(tips)}.")

    def _send(self, item: dict) -> None:
        self._seq += 1
        item["id"] = self._seq
        self.emit({"type": "source", "id": item["id"], "text": item["text"], "ts": time.time()})
        self._mt_q.put(item)

    def _asr_loop(self) -> None:
        previous = ""
        held: dict | None = None  # a short fragment waiting to be joined with the next piece
        while True:
            try:
                seg = self._asr_q.get(timeout=HOLD_SECONDS) if held else self._asr_q.get()
            except queue.Empty:  # nothing followed the fragment: show it on its own after all
                self._send(held)
                held = None
                continue
            if seg is _STOP:
                if held:
                    self._send(held)
                self._mt_q.put(_STOP)
                return
            assert isinstance(seg, Segment)
            seg, stop_after = self._take_segments(seg)
            t0 = time.monotonic()
            try:
                result = self._asr.transcribe(seg.audio, prompt=self._whisper_prompt())
            except Exception as e:
                log.exception("ASR failed")
                self._problem("speech", f"Speech recognition isn't working: {e}")
                continue
            asr_ms = int((time.monotonic() - t0) * 1000)
            self._problem("speech", None)  # working again
            rtf = asr_ms / 1000 / max(seg.duration, 0.1)  # 1.0 = exactly real time
            self._check_speed(rtf)
            if getattr(self._asr, "cloud", False):
                self.emit({"type": "usage", "kind": "cloud_asr", "model": self._asr.model,
                           "seconds": seg.duration})
            text = clean(result, previous, speech_ratio=seg.speech_ratio)
            if text:
                previous = text
                item = {"text": text, "end_time": seg.end_time, "asr_ms": asr_ms,
                        "duration": round(seg.duration, 2), "rtf": round(rtf, 2)}
                if held:  # join the waiting fragment with this piece (one caption)
                    item["text"] = f"{held['text']} {text}"
                    item["asr_ms"] += held["asr_ms"]
                    item["duration"] = round(item["duration"] + held["duration"], 2)
                    held = None
                    self._send(item)
                elif is_fragment(text, self.settings.min_caption_words) and not stop_after:
                    held = item
                else:
                    self._send(item)
            if stop_after:
                if held:
                    self._send(held)
                self._mt_q.put(_STOP)
                return

    def _mt_loop(self) -> None:
        langs = list(self.settings.target_langs)
        with ThreadPoolExecutor(max_workers=max(1, len(langs))) as pool:
            while True:
                item = self._mt_q.get()
                if item is _STOP:
                    return
                waiting = self._mt_q.qsize()
                if waiting >= 3 and time.monotonic() - self._last_mt_warning > 60:
                    self._last_mt_warning = time.monotonic()
                    self.emit({"type": "warning", "message":
                               f"Translation is falling behind ({waiting} lines waiting) with "
                               f"{getattr(self._translator, 'name', 'this translator')}. "
                               "Offline translation on a laptop's processor is slow; Hybrid mode "
                               "(cloud translation) keeps up much better."})
                futures = {lang: pool.submit(self._translate_one, item, lang) for lang in langs}
                for f in futures.values():
                    f.result()

    def _translate_one(self, item: dict, lang: str) -> None:
        context = list(self._context[lang])
        t0 = time.monotonic()
        engine = self._translator
        try:
            out = translate_with_glossary(engine, item["text"], context, lang, self._glossary)
        except Exception as e:
            log.warning("Primary translator failed: %s", e)
            if self._fallback is None:
                self._problem("translation", f"Translation isn't working: {e}")
                return
            engine = self._fallback
            self.emit({"type": "warning", "message": "Cloud translation unavailable, using local translator for this line."})
            try:
                out = translate_with_glossary(engine, item["text"], context, lang, self._glossary)
            except Exception as e2:
                self._problem("translation", f"Translation isn't working: {e2}")
                return
        mt_ms = int((time.monotonic() - t0) * 1000)
        self._problem("translation", None)
        out, note = split_notes(out or "")  # comments for the operator never reach the audience
        if not out:
            return
        self._context[lang].append((item["text"], out))
        self.emit({
            "type": "translation", "id": item["id"], "lang": lang, "text": out, "note": note,
            "source": item["text"], "ts": time.time(),
            "latency": round(time.monotonic() - item["end_time"], 2),
            "asr_ms": item["asr_ms"], "mt_ms": mt_ms, "engine": engine.name, "rtf": item.get("rtf"),
            "fallback": engine is self._fallback,
        })


# Built-in (integrated) graphics: shares the processor's memory and is often slower than a
# separate card, and on older laptops (e.g. Radeon Vega) can be slower than the processor itself.
_INTEGRATED_GPU_RE = re.compile(
    r"radeon\(tm\) graphics|radeon graphics|vega|radeon \d{3}m|intel.*(uhd|iris)", re.I)


# Korean sentence endings (…다, …요, …까, …죠); a piece ending like this is a complete thought.
_SENTENCE_END = re.compile(r"(다|요|까|죠|오|자|네|군|라)[.?!…\"'”’)\s]*$")


def is_fragment(text: str, min_words: int) -> bool:
    """A short piece that doesn't finish a sentence (e.g. "그래서 우리가"): translated alone it
    makes an out-of-place 1-3 word caption, so it waits for the next piece."""
    if min_words <= 1 or len(text.split()) >= min_words:
        return False
    if text.rstrip().endswith(("?", "!")):
        return False
    return not _SENTENCE_END.search(text.strip())


def manual_threshold(settings: Settings) -> float | None:
    """The operator's fixed voice threshold as RMS, or None for automatic."""
    if settings.voice_threshold_mode != "manual":
        return None
    return float(10 ** (settings.voice_threshold_db / 20))


def speed_tips(engine_name: str, device: str = "") -> list[str]:
    """What to change when speech recognition can't keep up, for this engine and hardware."""
    tips = []
    on_gpu_engine = engine_name.startswith("whisper.cpp")
    on_cpu = "CPU" in engine_name
    if on_gpu_engine and not on_cpu and _INTEGRATED_GPU_RE.search(device or engine_name):
        tips.append("this laptop's built-in graphics may be slower than its processor: try "
                    "Settings → Run speech recognition on → \"Processor\"")
    elif on_cpu and sys.platform == "win32":
        tips.append("if this PC has an AMD or Intel Arc graphics card, choose Settings → Run speech "
                    "recognition on → \"Graphics card\"; with an NVIDIA card, install the NVIDIA edition")
    tips.append("choose a smaller Whisper model in Settings (\"medium\", or \"small\" on slow laptops)")
    tips.append("or switch to Full Cloud mode (ElevenLabs or OpenAI), which keeps up on any computer")
    return tips


def _drain(q: queue.Queue) -> None:
    try:
        while True:
            q.get_nowait()
    except queue.Empty:
        pass
