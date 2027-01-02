"""Auto-generate YouTube titles for long-form uploads."""

from __future__ import annotations

import os
import re

import requests

from core.constants import API_URL
from core.logger import get_logger

logger = get_logger(__name__)

def _get_openrouter_api_key() -> str:
    return os.getenv("OPENROUTER_API_KEY", "").strip()


YOUTUBE_TITLE_MAX = 100

_TITLE_SYSTEM = (
    "You write YouTube titles for long-form documentary-style videos. "
    "Return ONE title only: no quotes, markdown, hashtags, or explanation. "
    f"Maximum {YOUTUBE_TITLE_MAX} characters. Ground the title in the narration."
)


def clean_youtube_title(raw: str) -> str:
    """Normalize an LLM title to a single YouTube-safe line."""
    text = (raw or "").strip()
    text = text.strip("\"'`")
    text = re.sub(r"\s+", " ", text)
    # Drop leading list markers / Title: prefixes
    text = re.sub(r"^(title\s*:|#\s*\d+[\).\]]\s*)", "", text, flags=re.IGNORECASE).strip()
    if len(text) > YOUTUBE_TITLE_MAX:
        text = text[: YOUTUBE_TITLE_MAX - 1].rsplit(" ", 1)[0] + "…"
        text = text[:YOUTUBE_TITLE_MAX]
    return text


def finalize_long_title(
    generated: str | None,
    topic: str,
    playlist_profile: dict,
) -> str:
    """
    Prefer an auto-generated title; append playlist branding when it fits.
    Fall back to the playlist title_template with the raw topic.
    """
    template = playlist_profile.get("title_template", "{topic} | Documentary")
    brand = None
    if " | " in template:
        brand = template.split(" | ", 1)[1].strip() or None

    if generated:
        core = clean_youtube_title(generated)
        if not core:
            generated = None
        else:
            if brand:
                candidate = f"{core} | {brand}"
                if len(candidate) <= YOUTUBE_TITLE_MAX:
                    return candidate
            return core[:YOUTUBE_TITLE_MAX]

    try:
        title = template.format(
            topic=(topic or "Documentary")[:80],
            script="",
            script_excerpt="",
        )
    except (KeyError, ValueError):
        title = f"{(topic or 'Documentary')[:80]} | Documentary"
    return clean_youtube_title(title) or "Documentary"


def generate_long_youtube_title(
    script: str,
    topic: str = "",
    niche: str | None = None,
) -> str | None:
    """Ask OpenRouter for a YouTube title grounded in the long script."""
    api_key = _get_openrouter_api_key()
    if not api_key:
        logger.warning("OPENROUTER_API_KEY missing; cannot auto-generate long title")
        return None

    excerpt = " ".join((script or "").split())
    if len(excerpt) > 1200:
        excerpt = excerpt[:1197].rsplit(" ", 1)[0] + "..."

    user_parts = [
        f"Topic hint: {topic or 'n/a'}",
        f"Niche: {niche or 'n/a'}",
        "Narration:",
        excerpt or "(empty script)",
        "Write one YouTube title for this documentary video.",
    ]
    from core.config import resolve_model_setting

    payload = {
        "model": os.getenv("OPENROUTER_TITLE_MODEL", "").strip()
        or resolve_model_setting(
            "OPENROUTER_SCRIPT_MODEL",
            "cinema.script_model",
            "script_model",
            "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free",
        ),
        "messages": [
            {"role": "system", "content": _TITLE_SYSTEM},
            {"role": "user", "content": "\n".join(user_parts)},
        ],
    }
    try:
        response = requests.post(
            url=API_URL,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=45,
        )
        data = response.json()
        if "choices" in data:
            raw = data["choices"][0]["message"]["content"]
            cleaned = clean_youtube_title(raw)
            return cleaned or None
        logger.error("Title API unexpected response: %s", data)
        return None
    except Exception as exc:
        logger.error("Long YouTube title generation failed: %s", exc)
        return None
