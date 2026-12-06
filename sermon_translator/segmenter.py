"""Turns a continuous 16 kHz audio stream into speech chunks for Whisper.

Latency strategy:
  * A chunk normally ends at a natural pause (`silence_ms`).
  * Once a chunk is longer than `soft_max_seconds`, even a short pause
    (`short_silence_ms`) ends it, because long Korean sentences would
    otherwise delay captions.
  * `max_chunk_seconds` is a hard cut for speakers who never pause.
"""
from __future__ import annotations

import collections
import time
from dataclasses import dataclass, field

import numpy as np

SAMPLE_RATE = 16000
FRAME_MS = 30
FRAME_SAMPLES = SAMPLE_RATE * FRAME_MS // 1000  # 480
PRE_ROLL_FRAMES = 10  # keep 300 ms before speech starts so first syllables aren't clipped

# Noise gate. webrtcvad alone often mistakes fans, hum and room noise for speech, and
# Whisper turns those chunks into phantom phrases ("감사합니다" -> "Thank you").
# A frame only counts as speech if it is also clearly louder than the room's background.
NOISE_GATE_RATIO = 2.0     # speech must be ~6 dB above the background level
ABSOLUTE_MIN_RMS = 0.0015  # ~ -56 dBFS: quieter than this is never speech
MIN_SPEECH_RATIO = 0.15    # a chunk that is almost all background is dropped
# Used after relax(): when sound keeps coming in but nothing passes as speech, the
# microphone (e.g. a wireless lapel mic with its own noise reduction) needs a gentler filter.
RELAXED = {"gate": 1.4, "min_ratio": 0.05, "vad_mode": 1}
CALIBRATION_FRAMES = 17    # first 0.5 s measures the room
NOISE_FLOOR_RISE = 1.003   # per 30 ms frame: background estimate can double in ~7 s


@dataclass
class Segment:
    audio: np.ndarray  # float32 mono 16 kHz
    end_time: float = field(default_factory=time.monotonic)  # when the last audio arrived
    forced_cut: bool = False  # True if cut mid-speech by max length
    speech_ratio: float = 1.0  # share of frames that were speech

    @property
    def duration(self) -> float:
        return len(self.audio) / SAMPLE_RATE


class Segmenter:
    def __init__(
        self,
        vad_aggressiveness: int = 2,
        silence_ms: int = 450,
        short_silence_ms: int = 200,
        soft_max_seconds: float = 4.0,
        max_chunk_seconds: float = 7.0,
        min_chunk_seconds: float = 0.6,
        vad=None,
        manual_threshold: float | None = None,
    ):
        if vad is None:
            import webrtcvad

            vad = webrtcvad.Vad(vad_aggressiveness)
        self._vad = vad
        self.set_timing(silence_ms, short_silence_ms, soft_max_seconds, max_chunk_seconds)
        self.min_speech_frames = int(min_chunk_seconds * 1000 / FRAME_MS)

        self._pending = np.zeros(0, dtype=np.float32)
        self._pre_roll: collections.deque[np.ndarray] = collections.deque(maxlen=PRE_ROLL_FRAMES)
        self._frames: list[np.ndarray] = []
        self._speech_frames = 0
        self._trailing_silence = 0
        self._in_speech = False
        self.noise_floor: float | None = None  # running estimate of background loudness (RMS)
        # Manual voice threshold (RMS) set by the operator: sound louder than this is voice,
        # nothing else is checked. None = automatic (background learning + speech detector).
        self.manual_threshold = manual_threshold
        self.gate_ratio = NOISE_GATE_RATIO
        self.min_speech_ratio = MIN_SPEECH_RATIO
        self.relaxed = False
        self._calibration: list[float] = []

    def current_threshold(self) -> float:
        """The loudness (RMS) above which sound currently counts as voice."""
        if self.manual_threshold is not None:
            return self.manual_threshold
        if self.noise_floor is None:
            return ABSOLUTE_MIN_RMS
        return max(self.noise_floor * self.gate_ratio, ABSOLUTE_MIN_RMS)

    def _is_speech(self, frame: np.ndarray) -> bool:
        rms = float(np.sqrt(np.mean(np.square(frame))))
        if self.manual_threshold is not None:
            return rms >= self.manual_threshold
        if self.noise_floor is None:
            # Calibrate on the first half second: take a low percentile, so even if the pastor
            # is already talking, the gaps between words set the level.
            self._calibration.append(rms)
            if len(self._calibration) < CALIBRATION_FRAMES:
                return False
            self.noise_floor = max(float(np.percentile(self._calibration, 20)), 1e-5)
        # Track the background ("minimum statistics"): fall quickly toward quieter sound,
        # creep up slowly otherwise. Pauses between words keep it at the real room level.
        if rms < self.noise_floor:
            self.noise_floor += (rms - self.noise_floor) * 0.1
        else:
            self.noise_floor = min(self.noise_floor * NOISE_FLOOR_RISE, rms)
        if rms < max(self.noise_floor * self.gate_ratio, ABSOLUTE_MIN_RMS):
            return False
        pcm = (np.clip(frame, -1.0, 1.0) * 32767).astype(np.int16).tobytes()
        return self._vad.is_speech(pcm, SAMPLE_RATE)

    def relax(self) -> None:
        """Switch to a gentler filter for this session (called when speech isn't getting through)."""
        if self.relaxed:
            return
        self.relaxed = True
        self.gate_ratio = RELAXED["gate"]
        self.min_speech_ratio = RELAXED["min_ratio"]
        if hasattr(self._vad, "set_mode"):
            self._vad.set_mode(RELAXED["vad_mode"])

    def feed(self, samples: np.ndarray) -> list[Segment]:
        """Add audio (float32, 16 kHz mono). Returns any completed segments."""
        out: list[Segment] = []
        self._pending = np.concatenate([self._pending, samples.astype(np.float32, copy=False)])
        n_frames = len(self._pending) // FRAME_SAMPLES
        for i in range(n_frames):
            frame = self._pending[i * FRAME_SAMPLES:(i + 1) * FRAME_SAMPLES]
            seg = self._process_frame(frame)
            if seg is not None:
                out.append(seg)
        self._pending = self._pending[n_frames * FRAME_SAMPLES:]
        return out

    def _process_frame(self, frame: np.ndarray) -> Segment | None:
        speech = self._is_speech(frame)
        if not self._in_speech:
            if speech:
                self._in_speech = True
                self._frames = list(self._pre_roll)
                self._frames.append(frame)
                self._speech_frames = 1
                self._trailing_silence = 0
            else:
                self._pre_roll.append(frame)
            return None

        self._frames.append(frame)
        if speech:
            self._speech_frames += 1
            self._trailing_silence = 0
        else:
            self._trailing_silence += 1

        length = len(self._frames)
        needed_silence = self.silence_frames if length < self.soft_max_frames else self.short_silence_frames
        if self._trailing_silence >= needed_silence:
            return self._finish(forced=False)
        if length >= self.max_frames:
            return self._finish(forced=True)
        return None

    def set_timing(self, silence_ms: int, short_silence_ms: int, soft_max_seconds: float,
                   max_chunk_seconds: float) -> None:
        """Where chunks are cut. Can change while running (applies from the current chunk on)."""
        self.silence_frames = max(1, int(silence_ms) // FRAME_MS)
        self.short_silence_frames = max(1, min(int(short_silence_ms), int(silence_ms)) // FRAME_MS)
        self.soft_max_frames = int(soft_max_seconds * 1000 / FRAME_MS)
        self.max_frames = max(self.soft_max_frames + 1, int(max_chunk_seconds * 1000 / FRAME_MS))

    def _finish(self, forced: bool) -> Segment | None:
        frames, speech_frames = self._frames, self._speech_frames
        # When did the speaker actually stop? (the trailing silence already elapsed)
        speech_end = time.monotonic() - (0 if forced else self._trailing_silence * FRAME_MS / 1000)
        # keep a little trailing silence but drop the rest
        if not forced and self._trailing_silence > 3:
            frames = frames[: len(frames) - (self._trailing_silence - 3)]
        self._frames = []
        self._speech_frames = 0
        self._trailing_silence = 0
        self._in_speech = forced  # a forced cut means speech is still going
        self._pre_roll.clear()
        if speech_frames < self.min_speech_frames:
            return None
        ratio = speech_frames / max(1, len(frames))
        if ratio < self.min_speech_ratio:
            return None  # mostly background noise: don't let Whisper "hear" words in it
        return Segment(audio=np.concatenate(frames), end_time=speech_end, forced_cut=forced,
                       speech_ratio=round(ratio, 2))

    def flush(self) -> Segment | None:
        if self._in_speech and self._frames:
            return self._finish(forced=True)
        return None
