"""Prompt shared by all translation backends."""
from __future__ import annotations

import re

from ..config import LANGUAGE_NAMES
from ..glossary import Entry

MAX_TERMS_PER_REQUEST = 60  # far more than a few sentences ever contain

SKIP_TOKEN = "[skip]"


def system_prompt(target_lang: str, glossary: list[Entry] | None = None) -> str:
    """Instructions that are the same for every chunk (so they can be cached). The glossary is
    not included here: only the terms that occur in each chunk are sent, with the chunk."""
    lang = LANGUAGE_NAMES.get(target_lang, target_lang)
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

Glossary: when the message lists glossary terms, always use those renderings for them.

Output rules:
- Output only the {lang} caption text for the new chunk: no quotes, labels, notes or explanations.
- If the new chunk contains only filler sounds, a fragment with no translatable meaning, or \
obvious speech-recognition noise, output exactly {SKIP_TOKEN}"""


def relevant_terms(glossary: list[Entry], texts: list[str], target_lang: str) -> list[Entry]:
    """Glossary entries whose Korean term occurs in these texts (spacing ignored, since speech
    recognition often adds or drops spaces). Longest terms first; at most MAX_TERMS_PER_REQUEST.
    This keeps every request small however big the glossary gets."""
    haystack = re.sub(r"\s+", "", " ".join(texts))
    seen, hits = set(), []
    for e in sorted(glossary, key=lambda e: len(e.ko), reverse=True):
        key = re.sub(r"\s+", "", e.ko)
        if key and key not in seen and e.target(target_lang) and key in haystack:
            seen.add(key)
            hits.append(e)
    return hits[:MAX_TERMS_PER_REQUEST]


def user_message(new_text: str, context: list[tuple[str, str]], target_lang: str,
                 glossary: list[Entry] | None = None) -> str:
    code = target_lang.upper()
    parts = []
    terms = relevant_terms(glossary or [], [new_text] + [src for src, _ in context], target_lang)
    if terms:
        parts.append("Glossary terms in this passage (always use these renderings):")
        parts += [f"- {e.ko} → {e.target(target_lang)}" for e in terms]
        parts.append("")
    if context:
        parts.append("Previous chunks (already shown as captions):")
        for src, tr in context:
            parts.append(f"KO: {src}\n{code}: {tr}")
        parts.append("")
    parts.append(f"New chunk to translate:\nKO: {new_text}")
    return "\n".join(parts)


def clean_output(text: str, target_lang: str) -> str:
    """Strip labels/quotes a model sometimes adds; map the skip token to ''."""
    t = text.strip()
    prefix = f"{target_lang.upper()}:"
    if t.upper().startswith(prefix):
        t = t[len(prefix):].strip()
    if len(t) >= 2 and t[0] == t[-1] and t[0] in "\"'“”":
        t = t[1:-1].strip()
    if SKIP_TOKEN in t and len(t) <= len(SKIP_TOKEN) + 2:
        return ""
    return t
