from __future__ import annotations

import hashlib


def cinema_shot_canonical_hash(
    *,
    visual_prompt: str,
    universe_id: str,
    aspect_ratio: str,
    profile: str,
    character_id: str | None = None,
    outfit_preset: str | None = None,
    style_prefix: str | None = None,
) -> str:
    parts = [
        universe_id,
        profile,
        aspect_ratio,
        (style_prefix or "")[:200],
        (character_id or ""),
        (outfit_preset or ""),
        visual_prompt.strip()[:500],
    ]
    payload = "|".join(parts)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()