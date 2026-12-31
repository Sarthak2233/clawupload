"""Live capability probe for OpenRouter /api/v1/videos/models with 15-minute TTL cache."""

from __future__ import annotations

import threading
import time
from typing import Any

import requests

from core.config import load_config
from core.logger import get_logger
from services.observability.run_trace import emit_model_io
from utils.openrouter import get_openrouter_api_key, openrouter_headers

logger = get_logger(__name__)

OPENROUTER_VIDEO_MODELS_URL = "https://openrouter.ai/api/v1/videos/models"
_TTL_SECONDS = 900.0
_LOCK = threading.Lock()
_CACHE: dict[str, Any] = {"fetched_at": 0.0, "models": {}}


def clear_probe_cache() -> None:
    with _LOCK:
        _CACHE["fetched_at"] = 0.0
        _CACHE["models"] = {}


def _registry_models() -> dict[str, dict[str, Any]]:
    try:
        caps = load_config("model_capabilities") or {}
        raw = caps.get("models") or {}
        return {str(k): dict(v or {}) for k, v in raw.items()}
    except Exception:
        return {}


def _fetch_live_models() -> dict[str, dict[str, Any]]:
    now = time.monotonic()
    with _LOCK:
        if _CACHE["models"] and (now - float(_CACHE["fetched_at"])) < _TTL_SECONDS:
            return dict(_CACHE["models"])

    api_key = get_openrouter_api_key()
    if not api_key:
        return {}

    t0 = time.monotonic()
    try:
        resp = requests.get(
            OPENROUTER_VIDEO_MODELS_URL,
            headers=openrouter_headers(title="ClawUpload Video Probe"),
            timeout=15,
        )
        latency_ms = (time.monotonic() - t0) * 1000.0
        if not resp.ok:
            emit_model_io(
                provider="openrouter",
                model="videos/models",
                params={"endpoint": OPENROUTER_VIDEO_MODELS_URL},
                response_preview=f"HTTP {resp.status_code}",
                latency_ms=latency_ms,
                http_status=resp.status_code,
                status="error",
                error_category="probe_http",
            )
            return {}
        data = resp.json()
        rows = data.get("data") if isinstance(data, dict) else []
        parsed: dict[str, dict[str, Any]] = {}
        for item in rows or []:
            if not isinstance(item, dict) or not item.get("id"):
                continue
            mid = str(item["id"])
            params = {str(p).lower() for p in (item.get("supported_parameters") or [])}
            parsed[mid] = {
                "supported_parameters": sorted(params),
                "i2v": "frame_images" in params or bool(item.get("supports_frame_images")),
                "image_ref": "input_references" in params or bool(item.get("supports_input_references")),
                "audio_ref": any(k in params for k in ("audio_url", "audio_ref", "input_audio")),
                "generate_audio": "generate_audio" in params,
            }
        with _LOCK:
            _CACHE["fetched_at"] = time.monotonic()
            _CACHE["models"] = parsed
        emit_model_io(
            provider="openrouter",
            model="videos/models",
            params={"endpoint": OPENROUTER_VIDEO_MODELS_URL},
            response_preview=f"cached {len(parsed)} video model(s)",
            latency_ms=latency_ms,
            http_status=resp.status_code,
            status="ok",
        )
        return dict(parsed)
    except Exception as exc:
        logger.debug("OpenRouter video model probe unreachable (%s); using registry fallback.", exc)
        return {}


def get_model_capabilities(model: str) -> dict[str, Any]:
    live = _fetch_live_models()
    if model in live:
        return live[model]
    reg = _registry_models()
    if model in reg:
        return reg[model]
    return {}


def supports_first_frame(model: str) -> bool:
    caps = get_model_capabilities(model)
    return bool(caps.get("i2v", False))


def supports_input_references(model: str) -> bool:
    caps = get_model_capabilities(model)
    return bool(caps.get("image_ref", False))


def supports_audio_ref(model: str) -> bool:
    caps = get_model_capabilities(model)
    return bool(caps.get("audio_ref", False))


def supports_generate_audio(model: str) -> bool:
    caps = get_model_capabilities(model)
    return bool(caps.get("generate_audio", False))
