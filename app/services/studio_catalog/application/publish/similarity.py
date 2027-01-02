from __future__ import annotations

import re

from services.studio_catalog.application.publish.canonical import _normalize

_STOPWORDS = {
    "a",
    "an",
    "the",
    "on",
    "in",
    "at",
    "of",
    "to",
    "and",
    "or",
    "with",
    "for",
    "from",
    "by",
    "is",
    "as",
}


def normalize_prompt_for_similarity(text: str) -> str:
    return _normalize(text or "")


def _tokens(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", normalize_prompt_for_similarity(text))
    return {w for w in words if w not in _STOPWORDS and len(w) > 1}


def _stem(token: str) -> str:
    for suffix in ("ting", "ing", "top"):
        if token.endswith(suffix) and len(token) - len(suffix) >= 3:
            return token[: -len(suffix)]
    return token


def prompt_similarity(a: str, b: str) -> float:
    """Deterministic overlap in 0–1. Uses overlap coefficient on lightly stemmed tokens."""
    left = {_stem(t) for t in _tokens(a)}
    right = {_stem(t) for t in _tokens(b)}
    if not left or not right:
        return 0.0
    inter = len(left & right)
    return inter / min(len(left), len(right))


def extract_visual_tags(prompt: str) -> list[str]:
    seen: list[str] = []
    for token in sorted(_tokens(prompt)):
        if token not in seen:
            seen.append(token)
    return seen
