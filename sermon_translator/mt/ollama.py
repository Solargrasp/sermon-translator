"""Offline translation with a local LLM served by Ollama (https://ollama.com)."""
from __future__ import annotations

import re

import httpx

from ..glossary import Entry
from .prompt import clean_output, system_prompt, user_message

_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL)


class OllamaTranslator:
    def __init__(self, model: str = "qwen2.5:7b", url: str = "http://localhost:11434"):
        self.model = model
        self.url = url.rstrip("/")
        self.name = f"Ollama ({model}, local)"
        self._http = httpx.Client(timeout=httpx.Timeout(30.0, connect=2.0))
        self.sermon: dict | None = None  # today's passage/topic, typed by the operator
        self.on_drive = False  # True when Ollama runs from the USB drive (portable mode)

    def check(self) -> None:
        try:
            r = self._http.get(f"{self.url}/api/tags")
            r.raise_for_status()
        except Exception:
            if self.on_drive:
                raise RuntimeError("Offline translation on this drive didn't start. "
                                   "Try Settings → Portable mode → Prepare this drive again.") from None
            raise RuntimeError(
                "Ollama is not running. Install it from ollama.com and start it, "
                f"then run:  ollama pull {self.model}"
            ) from None
        names = {m.get("name", "") for m in r.json().get("models", [])}
        if self.model not in names and f"{self.model}:latest" not in names:
            if self.on_drive:
                raise RuntimeError(f"The translation model {self.model} isn't on this drive yet. "
                                   "Use Settings → Portable mode → Prepare this drive.")
            raise RuntimeError(f"Ollama model '{self.model}' is not installed. Run:  ollama pull {self.model}")

    def warm_up(self) -> None:
        # Load the model into memory now, not on the first sermon sentence.
        self._http.post(f"{self.url}/api/generate",
                        json={"model": self.model, "prompt": "", "keep_alive": "60m"})

    def translate(self, text: str, context: list[tuple[str, str]], target_lang: str,
                  glossary: list[Entry]) -> str:
        r = self._http.post(f"{self.url}/api/chat", json={
            "model": self.model,
            "stream": False,
            "keep_alive": "60m",
            "options": {"temperature": 0.2},
            "messages": [
                {"role": "system", "content": system_prompt(target_lang, sermon=self.sermon)},
                {"role": "user", "content": user_message(text, context, target_lang, glossary)},
            ],
        })
        r.raise_for_status()
        out = r.json().get("message", {}).get("content", "")
        return clean_output(_THINK_RE.sub("", out), target_lang)
