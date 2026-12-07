"""Church/sermon glossary used to steer both speech recognition and translation.

File format (one entry per line, editable in the app):

    Korean = English = Japanese
    ! Korean = English = Japanese     <- leading "!" = exact replacement
    # comments start with '#'; the Japanese column is optional

Normal entries are instructions to the translator. Exact entries are
swapped for placeholders before translation and replaced with the given
text afterwards, so the output always uses that exact spelling.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .config import CONFIG_DIR

GLOSSARY_FILE = CONFIG_DIR / "glossary.txt"

DEFAULT_GLOSSARY_TEXT = """\
# Korean = English = Japanese
# Edit freely. These terms are given to Whisper (so it spells them right)
# and to the translator (so it translates them consistently).
# Start a line with "!" to force an exact replacement, e.g.
# ! 새생명교회 = New Life Church
하나님 = God = 神様
하느님 = God = 神様
주님 = the Lord = 主
예수님 = Jesus = イエス様
예수 그리스도 = Jesus Christ = イエス・キリスト
성령님 = the Holy Spirit = 聖霊様
성령 = the Holy Spirit = 聖霊
은혜 = grace = 恵み
말씀 = the Word = 御言葉
복음 = the gospel = 福音
십자가 = the cross = 十字架
구원 = salvation = 救い
회개 = repentance = 悔い改め
믿음 = faith = 信仰
부활 = resurrection = 復活
천국 = the kingdom of heaven = 天国
축복 = blessing = 祝福
죄 = sin = 罪
성경 = the Bible = 聖書
예배 = worship service = 礼拝
찬양 = praise = 賛美
기도 = prayer = 祈り
간증 = testimony = 証し
새벽기도 = early morning prayer = 早天祈祷会
성도 여러분 = church family = 聖徒の皆さん
담임목사님 = Senior Pastor = 主任牧師
목사님 = Pastor = 牧師
전도사님 = Ministry Pastor = 伝道師
장로님 = Elder = 長老
권사님 = Kwonsa (Deaconess) = 勧士
집사님 = Deacon = 執事
아멘 = Amen = アーメン
할렐루야 = Hallelujah = ハレルヤ
"""

# Phrases that bias Whisper toward correct spelling of sermon vocabulary.
_PROMPT_LEAD = "오늘 말씀은 요한복음 3장 16절입니다. 사랑하는 성도 여러분, "


@dataclass
class Entry:
    ko: str
    en: str
    ja: str = ""
    exact: bool = False

    def target(self, lang: str) -> str:
        return {"en": self.en, "ja": self.ja}.get(lang, "")


def parse(text: str) -> list[Entry]:
    entries: list[Entry] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        exact = line.startswith("!")
        if exact:
            line = line[1:].strip()
        parts = [p.strip() for p in line.split("=")]
        if len(parts) < 2 or not parts[0] or not parts[1]:
            continue
        entries.append(Entry(ko=parts[0], en=parts[1], ja=parts[2] if len(parts) > 2 else "", exact=exact))
    return entries


_HEADER = """\
# Korean = English = Japanese   (Japanese optional)
# A leading "!" means exact replacement: always output exactly this text.
"""


def serialize(entries: list[Entry]) -> str:
    """Turn entries (e.g. from the table editor) back into the glossary file format."""
    lines = [_HEADER.rstrip("\n")]
    for e in entries:
        ko, en, ja = (" ".join(x.replace("=", " ").split()) for x in (e.ko, e.en, e.ja))
        if not ko or not en:
            continue
        line = f"{ko} = {en}" + (f" = {ja}" if ja else "")
        lines.append(("! " if e.exact else "") + line)
    return "\n".join(lines) + "\n"


def load_text(path: Path = GLOSSARY_FILE) -> str:
    if path.exists():
        return path.read_text(encoding="utf-8")
    return DEFAULT_GLOSSARY_TEXT


def save_text(text: str, path: Path = GLOSSARY_FILE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def load(path: Path = GLOSSARY_FILE) -> list[Entry]:
    return parse(load_text(path))


def sermon_lead(passage: str = "", topic: str = "") -> str:
    """Opening sentence of the Whisper prompt. With the sermon's passage (and topic) it primes
    speech recognition for that book's names and words. Only Korean text is used here: an
    English prompt would nudge Whisper towards writing English."""
    hangul = lambda s: s and any("가" <= ch <= "힣" for ch in s)  # noqa: E731
    if not hangul(passage) and not hangul(topic):
        return _PROMPT_LEAD
    lead = f"오늘 말씀은 {passage}입니다. " if hangul(passage) else "오늘 말씀을 함께 나누겠습니다. "
    if hangul(topic):
        lead += f"제목은 \"{topic[:60]}\"입니다. "
    return lead + "사랑하는 성도 여러분, "


def whisper_prompt(entries: list[Entry], max_chars: int = 200, lead: str | None = None) -> str:
    """Initial prompt for Whisper: natural Korean sentence + key vocabulary.

    Whisper only looks at the last ~224 tokens of the prompt, so keep it short.
    """
    prompt = lead or _PROMPT_LEAD
    seen = set()
    for e in entries:
        if e.ko in seen:
            continue
        seen.add(e.ko)
        addition = e.ko + ", "
        if len(prompt) + len(addition) > max_chars:
            break
        prompt += addition
    return prompt.rstrip(", ") + "."


def translator_rules(entries: list[Entry], lang: str) -> str:
    lines = [f"- {e.ko} → {e.target(lang)}" for e in entries if e.target(lang)]
    return "\n".join(lines)
