from __future__ import annotations

import hashlib
import json
import re


def _normalize(text: str) -> str:
    t = text.strip().lower()
    t = re.sub(r"\s+", " ", t)
    return t


def scene_visual_hash(
    *,
    visual_prompt: str,
    aspect_ratio: str,
    pipeline: str,
    profile: str,
    channel: str | None = None,
    niche: str | None = None,
    model_id: str | None = None,
) -> str:
    # Channel and niche stay on the query for caps/logging; exact reuse is global.
    _ = (channel, niche)
    payload = {
        "visual_prompt": _normalize(visual_prompt),
        "aspect_ratio": aspect_ratio,
        "pipeline": pipeline,
        "profile": profile,
        "model_id": model_id or "",
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()