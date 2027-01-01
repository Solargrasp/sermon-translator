"""Prompt shared by all translation backends."""
from __future__ import annotations

import re

from ..config import LANGUAGE_NAMES
from ..glossary import Entry

MAX_TERMS_PER_REQUEST = 60  # far more than a few sentences ever contain

SKIP_TOKEN = "[skip]"


def sermon_section(sermon: dict | None) -> str:
    """What the operator typed about today's sermon, for the translator's background."""
    sermon = sermon or {}
    lines = [f"- {label}: {sermon[k]}" for k, label in (("passage", "Scripture passage"), ("topic", "Topic"))
             if sermon.get(k)]
    if not lines:
        return ""
    return ("\n\nAbout this sermon (from the church's operator):\n" + "\n".join(lines) + "\n"
            "Use this as background: it helps you recognise quotations from the passage (render them "
            "in standard Bible wording), names, and the theme. Translate only what the pastor actually "
            "says; never add the passage or topic to a caption yourself.")


def system_prompt(target_lang: str, glossary: list[Entry] | None = None, sermon: dict | None = None) -> str:
    """Instructions that are the same for every chunk (so they can be cached). The glossary is
    not included here: only the terms that occur in each chunk are sent, with the chunk.
    `sermon`: optional {"passage", "topic"} the operator typed for today's sermon."""
    lang = LANGUAGE_NAMES.get(target_lang, target_lang)
    return _instructions(lang) + sermon_section(sermon)


def _instructions(lang: str) -> str:
    return f"""You are a live interpreter for a Korean Christian church service. A pastor is \
preaching in Korean; your translation is shown as live captions to {lang}-speaking members of \
the congregation, a few seconds behind the speaker.

You receive the sermon in short chunks produced by speech recognition. For each new chunk, output \
the {lang} translation of that chunk only.

How the input behaves:
- Chunks are cut by pauses, not by sentences. A chunk may start or end mid-sentence. Korean puts \
the verb last, so the end of a sentence may arrive in the next chunk. Translate what is there so \
it reads naturally after the previous captions, without inventing words the pastor has not said yet.
- Speech recognition makes mistakes, especially with names, Bible books and homophones. Use the \
context to infer what the pastor most likely said, and translate that.
- Placeholders like [[1]] stand for names and terms that are inserted automatically after you \
translate. Copy every placeholder into your translation exactly as written, once each, where that \
term belongs in the {lang} sentence. Never translate, explain or drop a placeholder. Translate the \
Korean particles attached to it as usual (e.g. "[[1]]에서" → "at [[1]]").

Style:
- Warm, reverent, natural spoken {lang}, as a skilled church interpreter would say it. Keep the \
pastor's tone, emphasis, and direct address to the congregation.
- When the pastor reads or quotes Scripture, use the wording style of a standard modern {lang} \
Bible translation, and write references in the conventional {lang} form (e.g. John 3:16).
- Keep "Amen" and "Hallelujah" as they are.

Glossary: when the message lists glossary terms, use those renderings whenever the word has \
that meaning in the sermon. Some short terms are also everyday words (e.g. 셋 can be Seth or the \
number three, 아이 can be Ai or a child, 단 can be Dan or "only"): follow the obvious meaning of \
the sentence, and use the glossary rendering only when the term is meant.

Output rules:
- Output only the {lang} caption text for the new chunk: no quotes, labels, notes or explanations. \
The caption is projected for the congregation, so it must never contain comments about the \
translation or the speech recognition.
- If there is something the operator should know (e.g. a word that was probably misheard), put it \
on a separate last line that starts with "NOTE:". Only the operator sees that line.
- If the new chunk contains only filler sounds, a fragment with no translatable meaning, or \
obvious speech-recognition noise (random symbols, garbled text), output exactly {SKIP_TOKEN}. Never \
describe the problem in the caption (no "The speech recogniser picked up…"): either translate, or \
output {SKIP_TOKEN}, optionally with a NOTE: line."""


def relevant_terms(glossary: list[Entry], texts: list[str], target_lang: str) -> list[Entry]:
    """Glossary entries whose Korean term occurs in these texts (spacing ignored, since speech
    recognition often adds or drops spaces). Longest terms first; at most MAX_TERMS_PER_REQUEST.
    This keeps every request small however big the glossary gets."""
    joined = " ".join(texts)
    haystack = re.sub(r"\s+", "", joined)
    words = set(re.findall(r"[가-힣A-Za-z0-9]+", joined))
    seen, hits = set(), []
    for e in sorted(glossary, key=lambda e: len(e.ko), reverse=True):
        key = re.sub(r"\s+", "", e.ko)
        if not key or key in seen or not e.target(target_lang):
            continue
        # Short terms (함 Ham, 셋 Seth, 에서 Esau) hide inside everyday words (함께, 셋째, 집에서),
        # so they only count as a whole word, optionally followed by a particle (아벨이, 롯의).
        found = _as_word(key, words) if len(key) <= 2 else key in haystack
        if found:
            seen.add(key)
            hits.append(e)
    return hits[:MAX_TERMS_PER_REQUEST]


# Particles and copulas that may follow a name or noun ("께" alone is left out: 함께).
_PARTICLES = set("이 가 은 는 을 를 의 에 와 과 도 만 아 야 여 로 랑".split()) | set(
    "에게 께서 에서 으로 처럼 보다 까지 부터 이여 이라 라는 이라는 이다 입니다 이며 이고 이나 한테 "
    "이랑 에게서 으로서 로서 이었 였고 이었고 의게 님 님이 님은 님을 님의 님께 님께서".split())


def _as_word(key: str, words: set[str]) -> bool:
    return any(w == key or (w.startswith(key) and w[len(key):] in _PARTICLES) for w in words)


def user_message(new_text: str, context: list[tuple[str, str]], target_lang: str,
                 glossary: list[Entry] | None = None) -> str:
    code = target_lang.upper()
    parts = []
    terms = relevant_terms(glossary or [], [new_text] + [src for src, _ in context], target_lang)
    if terms:
        parts.append("Glossary terms in this passage (use these renderings when the word has this meaning):")
        parts += [f"- {e.ko} → {e.target(target_lang)}" for e in terms]
        parts.append("")
    if context:
        parts.append("Previous chunks (already shown as captions):")
        for src, tr in context:
            parts.append(f"KO: {src}\n{code}: {tr}")
        parts.append("")
    parts.append(f"New chunk to translate:\nKO: {new_text}")
    return "\n".join(parts)


_NOTE_LINE = re.compile(r"^\s*(?:\*\*)?(?:NOTE|Note|Translator'?s note|TN|Operator note|참고|메모)\s*(?:\*\*)?\s*[:：]\s*(?:\*\*)?\s*(.*)$")
# Bracketed asides about the translation itself, e.g. "(likely misheard as 은혜)".
_NOTE_ASIDE = re.compile(
    r"\s*[(\[]\s*(?:note|translator'?s? note|tn|likely|possibly|probably|presumably|assuming|"
    r"this (?:may|might|could)|speech recognition|misheard|mis-heard|transcri|unclear|inaudible|"
    r"the original|literally|lit\.|original:|korean:|ko:)[^)\]]*[)\]]", re.IGNORECASE)


def split_notes(text: str) -> tuple[str, str]:
    """Separate the caption from comments meant for the operator. Returns (caption, note).
    Notes are NOTE: lines, anything after a blank line, and bracketed asides about the
    translation; they must never reach the projector or phones."""
    notes, caption_lines = [], []
    blocks = re.split(r"\n\s*\n", text.strip(), maxsplit=1)
    for line in blocks[0].splitlines():
        m = _NOTE_LINE.match(line)
        (notes.append(m.group(1).strip()) if m else caption_lines.append(line.strip()))
    if len(blocks) > 1:
        notes += [(_NOTE_LINE.match(l).group(1) if _NOTE_LINE.match(l) else l).strip()
                  for l in blocks[1].splitlines() if l.strip()]
    caption = " ".join(l for l in caption_lines if l)
    for m in _NOTE_ASIDE.finditer(caption):
        notes.append(m.group(0).strip().strip("()[]").strip())
    caption = re.sub(r"\s{2,}", " ", _NOTE_ASIDE.sub("", caption)).strip()
    # Whole sentences about the speech recognition or the input ("The speech recogniser picked
    # up *($*…") are comments too, even when the model forgets the NOTE: label.
    kept = []
    for sentence in re.split(r"(?<=[.!?…])\s+", caption):
        (notes.append(sentence) if _META.search(sentence) else kept.append(sentence))
    caption = " ".join(kept).strip()
    if not re.search(r"[^\W\d_]{2,}", caption):
        caption = ""  # only symbols or stray letters left, e.g. "*($*U(*"
    return caption, " ".join(n for n in notes if n)


# Words a sermon caption never needs but a model's comment about its input does.
_META = re.compile(
    r"speech[- ]?recogni|recogni[sz]er|\btranscri(?:pt|b|ption)|\bmis-?heard|mistranscri|garbled|"
    r"\bchunks?\b|\b(?:un)?translatable\b|unintelligible|nonsensical|placeholder|\bASR\b|"
    r"(?:cannot|can't|can not|unable to) (?:be )?translat|no (?:meaningful|clear|discernible) "
    r"(?:content|text|speech|words|meaning)|\bthe (?:input|source text|korean (?:text|input))\b|"
    r"\b(?:it|this) (?:seems|appears|looks) (?:like |to be )?(?:the |a |an )?(?:audio|recording|input|noise)|"
    r"^(?:I'm sorry|Sorry,|I cannot|I can't|As an AI)", re.IGNORECASE)


def clean_output(text: str, target_lang: str) -> str:
    """Strip labels/quotes a model sometimes adds; map the skip token to ''. Operator notes are
    kept on a trailing "NOTE:" line for the pipeline to separate (see split_notes)."""
    caption, note = split_notes(text)
    t = _clean_caption(caption, target_lang)
    return f"{t}\nNOTE: {note}" if note and t else t  # a skipped chunk needs no explanation


def _clean_caption(text: str, target_lang: str) -> str:
    t = text.strip()
    prefix = f"{target_lang.upper()}:"
    if t.upper().startswith(prefix):
        t = t[len(prefix):].strip()
    if len(t) >= 2 and t[0] == t[-1] and t[0] in "\"'“”":
        t = t[1:-1].strip()
    if SKIP_TOKEN in t and len(t) <= len(SKIP_TOKEN) + 2:
        return ""
    return t
