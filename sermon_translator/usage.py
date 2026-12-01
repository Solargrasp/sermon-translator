"""Usage and cost tracking, per service.

Records token counts from Claude and audio minutes from cloud speech
recognition, then saves one line per service to usage.jsonl. Costs are
ESTIMATES from list prices; the Anthropic Console bill is authoritative.
Nothing here is shown on the live screens.
"""
from __future__ import annotations

import datetime as dt
import json
import threading
import time
import uuid
from pathlib import Path

from .config import CONFIG_DIR

USAGE_FILE = CONFIG_DIR / "usage.jsonl"
PRICES_AS_OF = "2026-11"

# USD per million tokens. Cache writes/reads default to 1.25x / 0.1x input.
CLAUDE_PRICES: dict[str, dict[str, float]] = {
    "claude-opus-5-5": {"input": 4.00, "output": 20.00, "cache_read": 0.20},
    "claude-sonnet-5-5": {"input": 2.00, "output": 10.00, "cache_read": 0.10},
    "claude-haiku-5-5": {"input": 0.10, "output": 0.50},
    "claude-fable-5-2": {"input": 8.00, "output": 40.00, "cache_read": 0.20},
    "claude-opus-5": {"input": 5.00, "output": 25.00},
    "claude-opus-4-8": {"input": 5.00, "output": 25.00},
    "claude-sonnet-5": {"input": 2.00, "output": 10.00},
}
# USD per audio minute (cloud speech recognition, Full Cloud mode).
TRANSCRIBE_PRICES = {"gpt-4o-transcribe": 0.006, "gpt-4o-mini-transcribe": 0.003, "whisper-1": 0.006,
                     # ElevenLabs Scribe: about US$0.22 per hour of audio
                     "scribe_v2": 0.22 / 60, "scribe_v3": 0.20 / 60, "scribe_v1": 0.40 / 60}


def claude_cost(model: str, tokens: dict) -> float | None:
    p = CLAUDE_PRICES.get(model)
    if p is None:
        return None
    cache_write = p.get("cache_write", p["input"] * 1.25)
    cache_read = p.get("cache_read", p["input"] * 0.1)
    return (tokens.get("input", 0) * p["input"] + tokens.get("output", 0) * p["output"]
            + tokens.get("cache_write", 0) * cache_write + tokens.get("cache_read", 0) * cache_read) / 1e6


class UsageLog:
    def __init__(self, path: Path = USAGE_FILE):
        self.path = path
        self._lock = threading.Lock()
        self._session: dict | None = None
        self._t0 = 0.0

    # ---- recording ------------------------------------------------------
    def begin(self, mode: str, engines: dict, langs: list[str]) -> None:
        with self._lock:
            self._t0 = time.monotonic()
            self._session = {
                "id": uuid.uuid4().hex[:12],
                "started": dt.datetime.now().isoformat(timespec="seconds"),
                "mode": mode, "asr_engine": engines.get("asr"), "mt_engine": engines.get("mt"),
                "langs": langs, "lines": 0, "fallback_lines": 0,
                "claude": {},  # model -> token counts
                "cloud_asr": {},  # model -> audio seconds
            }

    def record(self, event: dict) -> None:
        """Handle a pipeline event of type 'usage' or 'translation'."""
        with self._lock:
            s = self._session
            if s is None:
                return
            if event["type"] == "translation":
                s["lines"] += 1
                if event.get("fallback"):
                    s["fallback_lines"] += 1
            elif event.get("kind") == "claude":
                m = s["claude"].setdefault(event["model"], {"calls": 0, "input": 0, "output": 0,
                                                            "cache_write": 0, "cache_read": 0})
                m["calls"] += 1
                for k in ("input", "output", "cache_write", "cache_read"):
                    m[k] += int(event.get(k) or 0)
            elif event.get("kind") == "cloud_asr":
                s["cloud_asr"][event["model"]] = s["cloud_asr"].get(event["model"], 0.0) + float(event["seconds"])

    def end(self) -> dict | None:
        with self._lock:
            s, self._session = self._session, None
        if s is None:
            return None
        s["ended"] = dt.datetime.now().isoformat(timespec="seconds")
        s["duration_s"] = round(time.monotonic() - self._t0)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")
        return s

    @property
    def active(self) -> bool:
        return self._session is not None

    # ---- reporting ------------------------------------------------------
    def report(self) -> dict:
        sessions = []
        if self.path.exists():
            for line in self.path.read_text(encoding="utf-8").splitlines():
                try:
                    sessions.append(_priced(json.loads(line)))
                except Exception:
                    continue
        sessions.reverse()  # newest first
        priced = [s for s in sessions if s["lines"] > 0]
        total = sum(s["cost"] for s in priced)
        hours = sum(s["duration_s"] for s in priced) / 3600
        by_model: dict[str, dict] = {}
        for s in priced:
            for model, t in s["claude"].items():
                b = by_model.setdefault(model, {"sessions": 0, "calls": 0, "input": 0, "output": 0,
                                                "cache_read": 0, "cache_write": 0, "cost": 0.0, "hours": 0.0})
                b["sessions"] += 1
                b["hours"] += s["duration_s"] / 3600
                for k in ("calls", "input", "output", "cache_read", "cache_write"):
                    b[k] += t[k]
                b["cost"] += t.get("cost") or 0.0
        return {
            "prices_as_of": PRICES_AS_OF,
            "sessions": sessions,
            "totals": {
                "sessions": len(priced), "cost": total, "hours": hours,
                "avg_per_session": total / len(priced) if priced else 0.0,
                "per_hour": total / hours if hours else 0.0,
            },
            "by_model": by_model,
        }


def _priced(s: dict) -> dict:
    cost, unpriced = 0.0, []
    for model, t in s.get("claude", {}).items():
        c = claude_cost(model, t)
        t["cost"] = c
        if c is None:
            unpriced.append(model)
        else:
            cost += c
    asr_cost = 0.0
    for model, seconds in s.get("cloud_asr", {}).items():
        rate = TRANSCRIBE_PRICES.get(model)
        if rate is None:
            unpriced.append(model)
        else:
            asr_cost += seconds / 60 * rate
    s["asr_cost"] = asr_cost
    s["cost"] = cost + asr_cost
    s["unpriced"] = unpriced
    return s
