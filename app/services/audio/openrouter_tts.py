"""OpenRouter Text-to-Speech client (POST /api/v1/audio/speech).

Reuses shared OpenRouter auth headers and error classification from ``utils.openrouter``
and live model discovery/pricing from ``utils.openrouter_pricing``.
Converts returned audio streams to canonical WAV so downstream caching, composer,
and Cinema dialogue timelines remain format-consistent.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path
from typing import Any

import requests
from pydub import AudioSegment

from core.logger import get_logger
from utils.openrouter import classify_openrouter_failure, get_openrouter_api_key, openrouter_headers
from utils.openrouter_pricing import get_tts_catalog

logger = get_logger(__name__)

OPENROUTER_TTS_URL = "https://openrouter.ai/api/v1/audio/speech"


def normalize_openrouter_slug(raw: str) -> str:
    slug = (raw or "").strip()
    if slug.startswith("openrouter:"):
        slug = slug.removeprefix("openrouter:").strip()
    return slug


def list_openrouter_tts_models(*, force_refresh: bool = False) -> tuple[list[dict[str, Any]], str]:
    """Return OpenRouter TTS models tagged with ``backend='openrouter'`` and ``badge='OpenRouter'``."""
    raw_models, src = get_tts_catalog(force_refresh=force_refresh)
    api_key_ready = bool(get_openrouter_api_key())
    tagged: list[dict[str, Any]] = []
    for m in raw_models:
        slug = str(m.get("slug") or "").strip()
        if not slug:
            continue
        tagged.append(
            {
                "id": f"openrouter:{slug}",
                "slug": slug,
                "label": str(m.get("name") or slug),
                "backend": "openrouter",
                "badge": "OpenRouter",
                "flag": "OpenRouter",
                "cost_tier": str(m.get("pricing_label") or "API rate"),
                "pricing_source": "live" if (src == "live" and m.get("source") == "live") else "yaml_fallback",
                "voices": list(m.get("voices") or []),
                "supported_formats": list(m.get("supported_formats") or ["mp3"]),
                "available": api_key_ready,
                "unavailable_reason": None if api_key_ready else "OPENROUTER_API_KEY not configured",
                "cloning": False,
                "license": "Commercial API (via OpenRouter)",
            }
        )
    return tagged, src


def _write_bytes_as_wav(raw_bytes: bytes, output_path: str, fmt_hint: str = "mp3") -> bool:
    if not raw_bytes:
        return False
    suffix = f".{fmt_hint.strip('.').lower()}" if fmt_hint else ".mp3"
    tmp_path = ""
    try:
        os.makedirs(str(Path(output_path).parent), exist_ok=True)
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(raw_bytes)
            tmp_path = tmp.name
        audio = AudioSegment.from_file(tmp_path)
        audio.export(output_path, format="wav")
        return os.path.isfile(output_path) and os.path.getsize(output_path) > 0
    except Exception as exc:
        logger.error("Failed converting OpenRouter TTS audio (%s) to WAV: %s", suffix, exc)
        return False
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass


def _extract_audio_bytes(resp: requests.Response, fmt_hint: str, timeout: float) -> tuple[bytes | None, str]:
    ctype = str((resp.headers or {}).get("Content-Type") or "").lower()
    if "application/json" in ctype:
        try:
            data = resp.json()
        except Exception:
            return None, fmt_hint
        url = ""
        if isinstance(data, dict):
            url = str(data.get("audio_url") or data.get("url") or "").strip()
        if not url:
            return None, fmt_hint
        dl = requests.get(url, timeout=timeout)
        if not dl.ok:
            return None, fmt_hint
        return dl.content, fmt_hint
    if "wav" in ctype:
        return resp.content, "wav"
    if "ogg" in ctype:
        return resp.content, "ogg"
    return resp.content, fmt_hint


def _post_tts(payload: dict[str, Any], timeout: float) -> requests.Response:
    return requests.post(
        OPENROUTER_TTS_URL,
        headers=openrouter_headers(),
        json=payload,
        timeout=timeout,
    )


def synthesize_openrouter_tts(
    text: str,
    output_path: str,
    *,
    model: str,
    voice: str | None = None,
    speed: float = 1.0,
    response_format: str = "mp3",
    timeout: float = 90.0,
) -> bool:
    """Synthesize speech via OpenRouter ``POST /api/v1/audio/speech`` and write WAV to ``output_path``."""
    api_key = get_openrouter_api_key()
    if not api_key:
        logger.warning("OpenRouter TTS skipped: OPENROUTER_API_KEY is not configured.")
        return False
    slug = normalize_openrouter_slug(model)
    if not slug or not (text or "").strip():
        return False

    payload: dict[str, Any] = {
        "model": slug,
        "input": text,
        "response_format": response_format or "mp3",
    }
    if voice and voice.strip():
        payload["voice"] = voice.strip()
    if abs(float(speed) - 1.0) > 1e-3:
        payload["speed"] = round(float(speed), 3)

    try:
        resp = _post_tts(payload, timeout)
        if resp.status_code == 400 and "speed" in payload:
            body_text = str(getattr(resp, "text", "") or "").lower()
            if "speed" in body_text or "unsupported" in body_text or "parameter" in body_text:
                logger.info("OpenRouter TTS model %s rejected 'speed'; retrying without speed.", slug)
                retry_payload = {k: v for k, v in payload.items() if k != "speed"}
                resp = _post_tts(retry_payload, timeout)
        if not resp.ok:
            raw_err = str(getattr(resp, "text", "") or "")[:300]
            cat = classify_openrouter_failure(resp.status_code, raw_err)
            logger.warning("OpenRouter TTS failed (%s, %s, model=%s): %s", resp.status_code, cat, slug, raw_err)
            return False
        raw_bytes, fmt_hint = _extract_audio_bytes(resp, response_format or "mp3", timeout)
        if not raw_bytes:
            logger.warning("OpenRouter TTS returned empty audio (model=%s).", slug)
            return False
        return _write_bytes_as_wav(raw_bytes, output_path, fmt_hint=fmt_hint)
    except Exception as exc:
        logger.warning("OpenRouter TTS request error (model=%s): %s", slug, exc)
        return False
