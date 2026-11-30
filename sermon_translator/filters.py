"""Filters for Whisper output.

Whisper was trained on lots of subtitled video, so on silence, music or noise
it tends to "hear" YouTube boilerplate such as 시청해주셔서 감사합니다. These
checks drop those before they reach the screen.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

HALLUCINATION_PATTERNS = [
    r"시청해\s*주셔서\s*감사",
    r"구독(과|하고|\s*,)?\s*좋아요",
    r"좋아요(와|\s*,)?\s*구독",
    r"구독\s*부탁",
    r"알림\s*설정",
    r"다음\s*(영상|시간)에\s*(서\s*)?만나",
    r"자막\s*(제공|제작|by)",
    r"한글\s*자막",
    r"MBC\s*뉴스",
    r"KBS\s*뉴스",
    r"SBS\s*뉴스",
    r"영상\s*편집",
    r"^\s*\.+\s*$",
]
_HALLUCINATION_RE = re.compile("|".join(HALLUCINATION_PATTERNS), re.IGNORECASE)

# Filler-only segments are not worth translating.
_FILLER_RE = re.compile(r"^[\s,.?!…~\-]*((음|어|아|에|그|저|흠|응)[\s,.?!…~\-]*)+$")


@dataclass
class AsrResult:
    text: str
    no_speech_prob: float = 0.0
    avg_logprob: float = 0.0
    compression_ratio: float = 1.0


def _is_repetitive(text: str) -> bool:
    # e.g. "아멘 아멘 아멘 아멘 아멘 아멘" from a stuck decoder, or "ㅋㅋㅋㅋㅋㅋㅋ"
    words = text.split()
    if len(words) >= 6 and len(set(words)) <= max(1, len(words) // 4):
        return True
    return bool(re.search(r"(.{1,6})\1{5,}", text.replace(" ", "")))


def clean(result: AsrResult, previous_text: str = "") -> str | None:
    """Return cleaned text, or None if the segment should be dropped."""
    text = re.sub(r"\s+", " ", result.text).strip()
    if not text:
        return None
    if _HALLUCINATION_RE.search(text):
        return None
    if result.no_speech_prob > 0.6 and result.avg_logprob < -1.0:
        return None
    if result.compression_ratio > 2.4 or _is_repetitive(text):
        return None
    if _FILLER_RE.match(text):
        return None
    if previous_text and text == previous_text and len(text) > 8:
        return None  # decoder echoed the previous chunk
    return text
