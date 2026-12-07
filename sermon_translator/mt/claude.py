"""Cloud translation with Claude (used in Hybrid and Full Cloud modes)."""
from __future__ import annotations

import logging

import anthropic

from .. import keys
from ..glossary import Entry
from .prompt import clean_output, system_prompt, user_message

log = logging.getLogger(__name__)

# Models that accept server-side refusal fallbacks.
_FALLBACK_MODELS = {"claude-opus-5-5", "claude-opus-5", "claude-sonnet-5-5",
                    "claude-fable-5-1", "claude-fable-5-2"}


class ClaudeTranslator:
    def __init__(self, model: str = "claude-opus-5-5", effort: str = "low"):
        self.model = model
        self.effort = effort
        self.name = f"Claude ({model})"
        self._client: anthropic.Anthropic | None = None
        self.on_usage = None  # callback(event) for the usage/cost meter
        self.sermon: dict | None = None  # today's passage/topic, typed by the operator

    def _get_client(self) -> anthropic.Anthropic:
        if self._client is None:
            key = keys.get_key("anthropic")
            if not key:
                raise RuntimeError("Cloud translation needs an Anthropic API key (Settings → API keys).")
            # Short timeout: a caption that arrives 20 s late is useless, so fail fast
            # and let the pipeline fall back to local translation.
            self._client = anthropic.Anthropic(api_key=key, timeout=12.0, max_retries=1)
        return self._client

    def check(self) -> None:
        self._get_client()

    def translate(self, text: str, context: list[tuple[str, str]], target_lang: str,
                  glossary: list[Entry]) -> str:
        client = self._get_client()
        kwargs = {}
        if self.model in _FALLBACK_MODELS:
            kwargs = {"betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"}
        response = client.beta.messages.create(
            model=self.model,
            max_tokens=2048,
            output_config={"effort": self.effort},
            # The system prompt is identical for every chunk, so cache it.
            system=[{
                "type": "text",
                "text": system_prompt(target_lang, sermon=self.sermon),
                "cache_control": {"type": "ephemeral"},
            }],
            messages=[{"role": "user", "content": user_message(text, context, target_lang, glossary)}],
            **kwargs,
        )
        if self.on_usage is not None:
            u = response.usage
            self.on_usage({
                "type": "usage", "kind": "claude", "model": response.model,
                "input": u.input_tokens, "output": u.output_tokens,
                "cache_write": getattr(u, "cache_creation_input_tokens", 0) or 0,
                "cache_read": getattr(u, "cache_read_input_tokens", 0) or 0,
            })
        if response.stop_reason == "refusal":
            log.warning("Translation declined for chunk: %r", text)
            return ""
        out = "".join(b.text for b in response.content if b.type == "text")
        return clean_output(out, target_lang)
