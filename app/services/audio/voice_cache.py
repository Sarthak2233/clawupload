"""Persistent content-hash voice cache helpers."""

from __future__ import annotations

import os

from core.logger import get_logger

logger = get_logger(__name__)

_BASE_OUTPUT = os.path.join(os.path.dirname(__file__), "..", "..", "..", "output")
CACHE_DIR = os.path.join(_BASE_OUTPUT, "voice_cache")


def _active_cache_dir() -> str:
    scope = os.getenv("CLAWUPLOAD_CHANNEL_SCOPE", "").strip().upper()
    if scope and scope.replace("_", "").isalnum():
        return os.path.join(_BASE_OUTPUT, "channels", scope, "voice_cache")
    return CACHE_DIR


def ensure_cache_dir() -> None:
    os.makedirs(_active_cache_dir(), exist_ok=True)


def clear_voice_cache() -> int:
    """Clear all cached voice wav files. Returns number of files removed."""
    target = _active_cache_dir()
    if not os.path.exists(target):
        return 0

    removed = 0
    for f in os.listdir(target):
        if f.endswith(".wav"):
            os.remove(os.path.join(target, f))
            removed += 1

    logger.info("Voice cache cleared (%d file(s) removed)", removed)
    return removed
