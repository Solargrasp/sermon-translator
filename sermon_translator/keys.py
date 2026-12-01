"""API key storage.

Keys are kept in the operating system's credential store (macOS Keychain,
Windows Credential Manager) via `keyring`. Environment variables override
stored keys, which is handy for development.

In portable mode (USB drive) keys are stored in a file in the portable data
folder instead, so they travel with the drive.
"""
from __future__ import annotations

import json
import logging
import os

from .config import CONFIG_DIR, PORTABLE

SERVICE = "sermon-translator"
ENV_VARS = {"anthropic": "ANTHROPIC_API_KEY", "openai": "OPENAI_API_KEY", "elevenlabs": "ELEVENLABS_API_KEY"}
_FALLBACK_FILE = CONFIG_DIR / "keys.json"

log = logging.getLogger(__name__)


def _keyring():
    if PORTABLE:
        return None  # the computer's key store doesn't move with the USB drive
    try:
        import keyring
        from keyring.backends import fail

        if isinstance(keyring.get_keyring(), fail.Keyring):
            return None
        return keyring
    except Exception:
        return None


def _read_fallback() -> dict:
    try:
        return json.loads(_FALLBACK_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _write_fallback(data: dict) -> None:
    _FALLBACK_FILE.parent.mkdir(parents=True, exist_ok=True)
    _FALLBACK_FILE.write_text(json.dumps(data), encoding="utf-8")
    try:
        os.chmod(_FALLBACK_FILE, 0o600)
    except OSError:
        pass


def get_key(name: str) -> str | None:
    env = os.environ.get(ENV_VARS[name])
    if env:
        return env
    kr = _keyring()
    if kr is not None:
        try:
            return kr.get_password(SERVICE, name)
        except Exception:
            log.exception("keyring read failed")
    return _read_fallback().get(name)


def set_key(name: str, value: str | None) -> None:
    if name not in ENV_VARS:
        raise ValueError(f"unknown key {name}")
    value = (value or "").strip() or None
    kr = _keyring()
    if kr is not None:
        try:
            if value:
                kr.set_password(SERVICE, name, value)
            else:
                try:
                    kr.delete_password(SERVICE, name)
                except Exception:
                    pass
            return
        except Exception:
            log.exception("keyring write failed; using local file")
    data = _read_fallback()
    if value:
        data[name] = value
    else:
        data.pop(name, None)
    _write_fallback(data)


def has_key(name: str) -> bool:
    return bool(get_key(name))
