"""Persistent content-hash voice cache helpers."""

from __future__ import annotations

import os

from core.logger import get_logger

logger = get_logger(__name__)

CACHE_DIR = os.path.join(
    os.path.dirname(__file__), "..", "..", "..", "output", "voice_cache"
)


def ensure_cache_dir() -> None:
    os.makedirs(CACHE_DIR, exist_ok=True)


def clear_voice_cache() -> int:
    """Clear all cached voice wav files. Returns number of files removed."""
    if not os.path.exists(CACHE_DIR):
        return 0

    removed = 0
    for f in os.listdir(CACHE_DIR):
        if f.endswith(".wav"):
            os.remove(os.path.join(CACHE_DIR, f))
            removed += 1

    logger.info("Voice cache cleared (%d file(s) removed)", removed)
    return removed
