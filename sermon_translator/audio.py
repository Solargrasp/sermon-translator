"""Audio sources: a live input device, or an audio file played back in real time (for testing)."""
from __future__ import annotations

import logging
import threading
import time
from typing import Callable

import numpy as np

from .segmenter import SAMPLE_RATE

log = logging.getLogger(__name__)

Callback = Callable[[np.ndarray], None]  # float32 mono 16 kHz blocks


def list_input_devices() -> list[dict]:
    try:
        import sounddevice as sd
    except Exception:  # PortAudio missing
        return []
    devices = []
    try:
        default_in = sd.default.device[0]
        for idx, d in enumerate(sd.query_devices()):
            if d.get("max_input_channels", 0) > 0:
                devices.append({"index": idx, "name": d["name"], "default": idx == default_in})
    except Exception:
        log.exception("Could not list audio devices")
    return devices


def _resample(x: np.ndarray, src_rate: int, dst_rate: int = SAMPLE_RATE) -> np.ndarray:
    if src_rate == dst_rate or len(x) == 0:
        return x
    n_out = int(round(len(x) * dst_rate / src_rate))
    t_src = np.arange(len(x)) / src_rate
    t_dst = np.arange(n_out) / dst_rate
    return np.interp(t_dst, t_src, x).astype(np.float32)


class MicSource:
    """Captures from a microphone or soundboard line-in."""

    def __init__(self, device: int | None = None):
        self.device = device
        self._stream = None

    def start(self, callback: Callback) -> None:
        import sounddevice as sd

        def on_audio(indata, frames, time_info, status):
            if status:
                log.debug("audio status: %s", status)
            mono = indata.mean(axis=1) if indata.shape[1] > 1 else indata[:, 0]
            callback(_resample(mono.astype(np.float32), self._rate))

        # Prefer capturing at 16 kHz directly; fall back to the device's native rate.
        rates = [SAMPLE_RATE]
        try:
            native = int(sd.query_devices(self.device, "input")["default_samplerate"])
            if native != SAMPLE_RATE:
                rates.append(native)
        except Exception:
            pass
        last_err = None
        for rate in rates:
            try:
                self._rate = rate
                self._stream = sd.InputStream(
                    device=self.device, channels=1, samplerate=rate,
                    dtype="float32", blocksize=int(rate * 0.03), callback=on_audio,
                )
                self._stream.start()
                log.info("Audio input started at %d Hz", rate)
                return
            except Exception as e:  # unsupported rate on this device
                last_err = e
        raise RuntimeError(f"Could not open audio input: {last_err}")

    def stop(self) -> None:
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            finally:
                self._stream = None


class FileSource:
    """Plays an audio/video file into the pipeline in real time, to simulate a live sermon."""

    def __init__(self, path: str, speed: float = 1.0):
        self.path = path
        self.speed = speed
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.on_finished: Callable[[], None] | None = None

    @staticmethod
    def decode(path: str) -> np.ndarray:
        import av

        chunks = []
        with av.open(path) as container:
            resampler = av.AudioResampler(format="flt", layout="mono", rate=SAMPLE_RATE)
            for frame in container.decode(audio=0):
                for out in resampler.resample(frame):
                    chunks.append(out.to_ndarray().reshape(-1))
            for out in resampler.resample(None):
                chunks.append(out.to_ndarray().reshape(-1))
        return np.concatenate(chunks).astype(np.float32) if chunks else np.zeros(0, np.float32)

    def start(self, callback: Callback) -> None:
        audio = self.decode(self.path)
        block = int(SAMPLE_RATE * 0.03)

        def run():
            t0 = time.monotonic()
            for i in range(0, len(audio), block):
                if self._stop.is_set():
                    return
                callback(audio[i:i + block])
                target = t0 + (i + block) / SAMPLE_RATE / self.speed
                delay = target - time.monotonic()
                if delay > 0:
                    time.sleep(delay)
            callback(np.zeros(SAMPLE_RATE, dtype=np.float32))  # trailing silence closes the last chunk
            if self.on_finished:
                self.on_finished()

        self._thread = threading.Thread(target=run, name="file-source", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
