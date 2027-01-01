"""Church/sermon glossary used to steer both speech recognition and translation.

File format (one entry per line, editable in the app):

    Korean = English = Japanese
    ! Korean = English = Japanese     <- leading "!" = exact replacement
    @ 성 / 이름 / 직분 = First / Last   <- a person (직분 = optional title, e.g. 목사님)
    # comments start with '#'; the Japanese column is optional

Normal entries are instructions to the translator. Exact entries are
swapped for placeholders before translation and replaced with the given
text afterwards, so the output always uses that exact spelling.
"""
from __future__ import annotations

import re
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
    asr: bool = True  # also used as a spelling hint for speech recognition

    def target(self, lang: str) -> str:
        return {"en": self.en, "ja": self.ja}.get(lang, "")


def parse(text: str) -> list[Entry]:
    entries: list[Entry] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith("@"):
            continue
        exact = line.startswith("!")
        if exact:
            line = line[1:].strip()
        parts = [p.strip() for p in line.split("=")]
        if len(parts) < 2 or not parts[0] or not parts[1]:
            continue
        entries.append(Entry(ko=parts[0], en=parts[1], ja=parts[2] if len(parts) > 2 else "", exact=exact))
    return entries


@dataclass
class Person:
    """Someone named in sermons. Korean names are written family name first (최 유진),
    English ones given name first (Yujin Choi)."""
    ko_last: str
    ko_first: str
    en_first: str
    en_last: str
    title: str = ""  # optional Korean title, e.g. 목사님, 장로님, 집사님

    @property
    def ko_full(self) -> str:
        return self.ko_last + self.ko_first

    @property
    def en_full(self) -> str:
        return " ".join(x for x in (self.en_first, self.en_last) if x)


def _clean(s: str) -> str:
    return " ".join(str(s).replace("=", " ").replace("/", " ").split())


def parse_people(text: str) -> list[Person]:
    people = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line.startswith("@"):
            continue
        ko, _, en = line[1:].partition("=")
        ko_parts = [x.strip() for x in ko.split("/")] + ["", "", ""]
        en_parts = [x.strip() for x in en.split("/")] + ["", ""]
        p = Person(ko_parts[0], ko_parts[1], en_parts[0], en_parts[1], ko_parts[2])
        if p.ko_last and p.ko_first and (p.en_first or p.en_last):
            people.append(p)
    return people


def _title_lookup(entries: list[Entry]) -> dict[str, str]:
    table = {}
    for e in entries:
        table.setdefault(re.sub(r"\s+", "", e.ko), e.en)
    return table


def person_entries(people: list[Person], entries: list[Entry]) -> list[Entry]:
    """Glossary entries for people, so the translator spells their names the same way every
    time: 최유진 → Yujin Choi, 최유진 목사님 / 최 목사님 → Pastor Yujin Choi / Pastor Choi, and
    the given name alone (유진 → Yujin) as a suggestion. Only the full name (with the title)
    is a hint for speech recognition; the rest would crowd the short Whisper prompt."""
    titles = _title_lookup(entries)
    known = set(titles)
    out: list[Entry] = []
    for p in people:
        title = re.sub(r"\s+", "", p.title)
        title_en = titles.get(title) or titles.get(title + "님") or titles.get(title.removesuffix("님"))
        if title and title_en:
            out.append(Entry(f"{p.ko_full} {title}", f"{title_en} {p.en_full}", exact=True))
            out.append(Entry(f"{p.ko_full}", p.en_full, exact=True, asr=False))
            if p.en_last:
                out.append(Entry(f"{p.ko_last} {title}", f"{title_en} {p.en_last}", exact=True, asr=False))
        else:
            out.append(Entry(p.ko_full, p.en_full, exact=True))
        # A given name can also be an ordinary word (은혜, 사랑): only add it when the glossary
        # doesn't already use that word, and never as an exact replacement.
        if p.en_first and len(p.ko_first) >= 2 and p.ko_first not in known:
            out.append(Entry(p.ko_first, p.en_first, asr=False))
    return out


_HEADER = """\
# Korean = English = Japanese   (Japanese optional)
# A leading "!" means exact replacement: always output exactly this text.
"""
_PEOPLE_HEADER = "# People: @ 성 / 이름 / 직분 = First name / Last name   (직분 = optional title)"


def serialize(entries: list[Entry], people: list[Person] | None = None) -> str:
    """Turn entries (e.g. from the table editor) back into the glossary file format."""
    lines = [_HEADER.rstrip("\n")]
    if people:
        lines.append(_PEOPLE_HEADER)
        lines += [person_line(p) for p in people if _clean(p.ko_last) and _clean(p.ko_first)]
        lines.append("")
    for e in entries:
        ko, en, ja = (" ".join(x.replace("=", " ").split()) for x in (e.ko, e.en, e.ja))
        if not ko or not en:
            continue
        line = f"{ko} = {en}" + (f" = {ja}" if ja else "")
        lines.append(("! " if e.exact else "") + line)
    return "\n".join(lines) + "\n"


def person_line(p: Person) -> str:
    ko = " / ".join([_clean(p.ko_last), _clean(p.ko_first)] + ([_clean(p.title)] if _clean(p.title) else []))
    return f"@ {ko} = {_clean(p.en_first)} / {_clean(p.en_last)}"


def people_lines(text: str) -> str:
    """The people part of a glossary file (kept when the terms are reset to the defaults)."""
    people = parse_people(text)
    return "\n".join([_PEOPLE_HEADER] + [person_line(p) for p in people]) + "\n\n" if people else ""


def load_text(path: Path = GLOSSARY_FILE) -> str:
    if path.exists():
        return path.read_text(encoding="utf-8")
    return DEFAULT_GLOSSARY_TEXT


def save_text(text: str, path: Path = GLOSSARY_FILE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def load(path: Path = GLOSSARY_FILE) -> list[Entry]:
    """Everything the pipeline uses: people first (names are what speech recognition gets
    wrong most, and the first entries become its spelling hints), then the terms."""
    text = load_text(path)
    entries = parse(text)
    return person_entries(parse_people(text), entries) + entries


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
        if e.ko in seen or not e.asr:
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
