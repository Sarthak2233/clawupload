"""Multimodal Vision Continuity Critic (Phase M9b).

Compares a generated keyframe against character canon pack & location plate images
BEFORE spending paid video credits. Candidate model ``thinkingmachines/inkling-2-mini``
is configurable via ``CLAWUPLOAD_CONTINUITY_VISION_MODEL``.
"""

from __future__ import annotations

import base64
import json
import os
import re
import time
from pathlib import Path
from typing import Any

import requests

from core.constants import API_URL
from core.logger import get_logger
from services.observability.run_trace import emit_model_io

logger = get_logger(__name__)

_JSON_BLOCK_RE = re.compile(r"\{[\s\S]*\}", re.MULTILINE)


def _image_to_data_url(path: str) -> str:
    raw = Path(path).read_bytes()
    mime = "image/png" if path.lower().endswith(".png") else "image/jpeg"
    return f"data:{mime};base64,{base64.b64encode(raw).decode('ascii')}"


def _post_vision(payload: dict[str, Any], api_key: str) -> dict[str, Any]:
    resp = requests.post(
        API_URL,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json=payload,
        timeout=60,
    )
    resp.raise_for_status()
    return resp.json()


def review_keyframe_against_canon(
    image_path: str,
    canon_ref_paths: list[str],
    *,
    expected_prompt: str,
    model: str | None = None,
) -> dict[str, Any]:
    """Return ``{verdict: pass|repair|reject, issues: [...], revised_prompt: str, source: str}``."""
    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        return {
            "verdict": "pass",
            "issues": [],
            "revised_prompt": expected_prompt,
            "source": "skipped_no_api_key",
        }
    if not image_path or not os.path.isfile(image_path):
        return {
            "verdict": "repair",
            "issues": ["missing keyframe file"],
            "revised_prompt": expected_prompt,
            "source": "file_missing",
        }

    chosen_model = (
        (model or "").strip()
        or os.getenv("CLAWUPLOAD_CONTINUITY_VISION_MODEL", "").strip()
        or "google/gemini-3.1-flash-lite"
    )
    content: list[dict[str, Any]] = [
        {
            "type": "text",
            "text": (
                "Compare the candidate keyframe against the reference canon sheet(s). "
                "Check face/hair identity, outfit match, and lighting/location consistency. "
                f"Intended shot prompt: {expected_prompt}\n"
                'Respond strictly as JSON: {"verdict": "pass|repair|reject", '
                '"issues": ["..."], "revised_prompt": "<improved prompt if repair>"}'
            ),
        },
        {"type": "image_url", "image_url": {"url": _image_to_data_url(image_path)}},
    ]
    for ref in [p for p in (canon_ref_paths or []) if p and os.path.isfile(p)][:2]:
        content.append({"type": "image_url", "image_url": {"url": _image_to_data_url(ref)}})

    t0 = time.monotonic()
    try:
        data = _post_vision(
            {"model": chosen_model, "max_tokens": 500, "messages": [{"role": "user", "content": content}]},
            api_key,
        )
        raw = str((data.get("choices") or [{}])[0].get("message", {}).get("content") or "").strip()
        emit_model_io(
            provider="openrouter",
            model=chosen_model,
            prompt=f"vision_critic:{expected_prompt[:300]}",
            response_preview=raw,
            latency_ms=(time.monotonic() - t0) * 1000.0,
            status="ok",
        )
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw).strip()
        parsed: dict[str, Any] | None = None
        try:
            obj = json.loads(text)
            if isinstance(obj, dict):
                parsed = obj
        except json.JSONDecodeError:
            m = _JSON_BLOCK_RE.search(text)
            if m:
                parsed = json.loads(m.group(0))
        if isinstance(parsed, dict):
            verdict = str(parsed.get("verdict") or "pass").strip().lower()
            if verdict not in ("pass", "repair", "reject"):
                verdict = "pass"
            return {
                "verdict": verdict,
                "issues": [str(x) for x in (parsed.get("issues") or [])],
                "revised_prompt": str(parsed.get("revised_prompt") or expected_prompt),
                "source": chosen_model,
            }
    except Exception as exc:
        logger.warning("Vision critic failed (%s); allowing pass to avoid blocking render.", exc)
        emit_model_io(
            provider="openrouter",
            model=chosen_model,
            prompt="vision_critic",
            response_preview=str(exc),
            latency_ms=(time.monotonic() - t0) * 1000.0,
            status="error",
            error_category=type(exc).__name__,
        )

    return {
        "verdict": "pass",
        "issues": [],
        "revised_prompt": expected_prompt,
        "source": "fallback_pass",
    }
