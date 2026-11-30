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


@dataclass
class Segment:
    audio: np.ndarray  # float32 mono 16 kHz
    end_time: float = field(default_factory=time.monotonic)  # when the last audio arrived
    forced_cut: bool = False  # True if cut mid-speech by max length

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
    ):
        if vad is None:
            import webrtcvad

            vad = webrtcvad.Vad(vad_aggressiveness)
        self._vad = vad
        self.silence_frames = max(1, silence_ms // FRAME_MS)
        self.short_silence_frames = max(1, short_silence_ms // FRAME_MS)
        self.soft_max_frames = int(soft_max_seconds * 1000 / FRAME_MS)
        self.max_frames = int(max_chunk_seconds * 1000 / FRAME_MS)
        self.min_speech_frames = int(min_chunk_seconds * 1000 / FRAME_MS)

        self._pending = np.zeros(0, dtype=np.float32)
        self._pre_roll: collections.deque[np.ndarray] = collections.deque(maxlen=PRE_ROLL_FRAMES)
        self._frames: list[np.ndarray] = []
        self._speech_frames = 0
        self._trailing_silence = 0
        self._in_speech = False

    def _is_speech(self, frame: np.ndarray) -> bool:
        pcm = (np.clip(frame, -1.0, 1.0) * 32767).astype(np.int16).tobytes()
        return self._vad.is_speech(pcm, SAMPLE_RATE)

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
        return Segment(audio=np.concatenate(frames), end_time=speech_end, forced_cut=forced)

    def flush(self) -> Segment | None:
        if self._in_speech and self._frames:
            return self._finish(forced=True)
        return None
