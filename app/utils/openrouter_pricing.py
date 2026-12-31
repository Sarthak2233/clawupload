"""Live OpenRouter model & pricing discovery across Text, Image, Video, and TTS.

Fetches public catalog endpoints into a thread-safe TTL cache (default 30 min) and falls
back cleanly per modality to ``app/configs/model_capabilities.yaml`` when offline,
rate-limited, or missing a specific pricing field. Never logs secrets.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from typing import Any

import requests

from core.config import load_config
from core.logger import get_logger
from utils.openrouter import get_openrouter_api_key

logger = get_logger(__name__)

OPENROUTER_MODELS_URL = "https://openrouter.ai/api/v1/models"
OPENROUTER_VIDEO_MODELS_URL = "https://openrouter.ai/api/v1/videos/models"
OPENROUTER_TTS_MODELS_URL = "https://openrouter.ai/api/v1/audio/speech/models"
_DEFAULT_TTL_SEC = 1800.0
_REQUEST_TIMEOUT_SEC = 8.0

_LOCK = threading.Lock()
_CACHE: dict[str, tuple[float, Any]] = {}


@dataclass(frozen=True)
class LlmPricing:
    model: str
    prompt_per_token: float
    completion_per_token: float
    source: str  # live | free | dynamic_router | yaml_fallback
    label: str


@dataclass(frozen=True)
class ImagePricing:
    model: str
    usd_per_image: float
    source: str  # live | free | yaml_fallback
    label: str


@dataclass(frozen=True)
class VideoPricing:
    model: str
    usd_per_sec: float
    resolution: str
    source: str  # live | free | yaml_fallback
    label: str


@dataclass(frozen=True)
class TtsPricing:
    model: str
    usd_per_million_chars: float | None
    input_per_token: float | None
    output_per_token: float | None
    source: str  # live | free | yaml_fallback
    label: str


def clear_pricing_cache() -> None:
    """Clear all cached OpenRouter catalog responses."""
    with _LOCK:
        _CACHE.clear()


def _load_caps() -> dict[str, Any]:
    try:
        return load_config("model_capabilities") or {}
    except Exception:
        return {}


def _safe_float(val: Any) -> float | None:
    if val is None or val == "":
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def _headers() -> dict[str, str]:
    key = get_openrouter_api_key()
    headers = {"Accept": "application/json"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    return headers


def _extract_model_list(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [m for m in payload if isinstance(m, dict)]
    if isinstance(payload, dict):
        for key in ("data", "models", "items"):
            val = payload.get(key)
            if isinstance(val, list):
                return [m for m in val if isinstance(m, dict)]
    return []


def _fetch_catalog(cache_key: str, url: str, *, force_refresh: bool = False, ttl_sec: float = _DEFAULT_TTL_SEC) -> list[dict[str, Any]] | None:
    now = time.monotonic()
    if not force_refresh:
        with _LOCK:
            cached = _CACHE.get(cache_key)
            if cached is not None and (now - cached[0]) < ttl_sec:
                return cached[1]
    try:
        resp = requests.get(url, headers=_headers(), timeout=_REQUEST_TIMEOUT_SEC)
        if not resp.ok:
            logger.debug("OpenRouter catalog %s returned HTTP %s", cache_key, resp.status_code)
            return None
        items = _extract_model_list(resp.json())
    except Exception as exc:
        logger.debug("OpenRouter catalog %s unavailable: %s", cache_key, exc)
        return None
    with _LOCK:
        _CACHE[cache_key] = (now, items)
    return items


def _fmt_per_m(per_token: float) -> str:
    rate = per_token * 1_000_000.0
    if rate == 0:
        return "$0"
    if rate < 0.01:
        return f"${rate:.4f}"
    if rate < 1.0:
        return f"${rate:.2f}"
    return f"${rate:.2f}"


def get_text_and_image_catalog(*, force_refresh: bool = False) -> tuple[dict[str, dict[str, Any]], str]:
    """Fetch OpenRouter /api/v1/models indexed by model slug."""
    items = _fetch_catalog("models", OPENROUTER_MODELS_URL, force_refresh=force_refresh)
    if items is None:
        return {}, "yaml_fallback"
    by_id: dict[str, dict[str, Any]] = {}
    for entry in items:
        slug = str(entry.get("id") or entry.get("slug") or "").strip()
        if slug:
            by_id[slug] = entry
    return by_id, "live"


def get_video_catalog(*, force_refresh: bool = False) -> tuple[dict[str, dict[str, Any]], str]:
    """Fetch OpenRouter /api/v1/videos/models indexed by model slug."""
    items = _fetch_catalog("video_models", OPENROUTER_VIDEO_MODELS_URL, force_refresh=force_refresh)
    if items is None:
        return {}, "yaml_fallback"
    by_id: dict[str, dict[str, Any]] = {}
    for entry in items:
        slug = str(entry.get("id") or entry.get("slug") or "").strip()
        if slug:
            by_id[slug] = entry
    return by_id, "live"


def _parse_voices(raw: Any) -> list[str]:
    if not isinstance(raw, list):
        return []
    out: list[str] = []
    for item in raw:
        if isinstance(item, str) and item.strip():
            out.append(item.strip())
        elif isinstance(item, dict):
            name = str(item.get("id") or item.get("name") or "").strip()
            if name:
                out.append(name)
    return out


def _format_tts_label(
    *,
    per_m_chars: float | None,
    in_tok: float | None,
    out_tok: float | None,
    fallback_label: str = "",
) -> str:
    if per_m_chars is not None:
        if per_m_chars == 0:
            return "free"
        return f"${per_m_chars:g} / 1M chars"
    if in_tok is not None or out_tok is not None:
        i_val = in_tok or 0.0
        o_val = out_tok or 0.0
        if i_val == 0 and o_val == 0:
            return "free"
        return f"{_fmt_per_m(i_val)}/M in · {_fmt_per_m(o_val)}/M out"
    return fallback_label or "API rate"


def _parse_tts_pricing_dict(pricing: dict[str, Any]) -> tuple[float | None, float | None, float | None]:
    per_m_chars = _safe_float(pricing.get("per_million_characters"))
    if per_m_chars is None:
        per_char = _safe_float(pricing.get("character") or pricing.get("per_character") or pricing.get("characters"))
        if per_char is not None:
            per_m_chars = per_char * 1_000_000.0
    in_tok = _safe_float(pricing.get("prompt") or pricing.get("input") or pricing.get("input_token"))
    out_tok = _safe_float(pricing.get("completion") or pricing.get("output") or pricing.get("audio_output") or pricing.get("output_token"))
    return per_m_chars, in_tok, out_tok


def _curated_tts_entries() -> list[dict[str, Any]]:
    caps = _load_caps()
    curated = (caps.get("tts_defaults") or {}).get("curated_openrouter_models") or []
    char_rates = caps.get("tts_pricing_per_million_chars") or {}
    tok_rates = caps.get("tts_pricing_per_million_tokens") or {}
    out: list[dict[str, Any]] = []
    for entry in curated:
        if not isinstance(entry, dict):
            continue
        slug = str(entry.get("id") or "").strip()
        if not slug:
            continue
        per_m_chars = _safe_float(char_rates.get(slug))
        raw_tok = tok_rates.get(slug)
        tok_entry: dict[str, Any] = raw_tok if isinstance(raw_tok, dict) else {}
        in_raw = _safe_float(tok_entry.get("input"))
        out_raw = _safe_float(tok_entry.get("output"))
        in_tok = (in_raw / 1_000_000.0) if in_raw is not None else None
        out_tok = (out_raw / 1_000_000.0) if out_raw is not None else None
        label = str(entry.get("pricing_label") or _format_tts_label(per_m_chars=per_m_chars, in_tok=in_tok, out_tok=out_tok))
        out.append(
            {
                "slug": slug,
                "name": str(entry.get("label") or slug),
                "voices": _parse_voices(entry.get("voices")),
                "supported_formats": ["mp3", "wav"],
                "per_million_chars": per_m_chars,
                "input_per_token": in_tok,
                "output_per_token": out_tok,
                "pricing_label": label,
                "source": "yaml_fallback",
            }
        )
    return out


def get_tts_catalog(*, force_refresh: bool = False) -> tuple[list[dict[str, Any]], str]:
    """Fetch OpenRouter /api/v1/audio/speech/models with curated YAML fallback."""
    items = _fetch_catalog("tts_models", OPENROUTER_TTS_MODELS_URL, force_refresh=force_refresh)
    if not items:
        return _curated_tts_entries(), "curated_fallback"
    parsed: list[dict[str, Any]] = []
    for entry in items:
        slug = str(entry.get("id") or entry.get("slug") or "").strip()
        if not slug:
            continue
        raw_pricing = entry.get("pricing")
        pricing: dict[str, Any] = raw_pricing if isinstance(raw_pricing, dict) else {}
        per_m_chars, in_tok, out_tok = _parse_tts_pricing_dict(pricing)
        fmt_raw = entry.get("supported_formats") or entry.get("output_formats") or ["mp3"]
        fmts = [str(f).strip().lower() for f in fmt_raw if str(f).strip()] if isinstance(fmt_raw, list) else ["mp3"]
        parsed.append(
            {
                "slug": slug,
                "name": str(entry.get("name") or entry.get("display_name") or slug),
                "voices": _parse_voices(entry.get("voices") or entry.get("supported_voices")),
                "supported_formats": fmts,
                "per_million_chars": per_m_chars,
                "input_per_token": in_tok,
                "output_per_token": out_tok,
                "pricing_label": _format_tts_label(per_m_chars=per_m_chars, in_tok=in_tok, out_tok=out_tok),
                "source": "live",
            }
        )
    return (parsed, "live") if parsed else (_curated_tts_entries(), "curated_fallback")


def resolve_llm_pricing(model_slug: str, *, force_refresh: bool = False) -> LlmPricing:
    slug = (model_slug or "").strip()
    by_id, _ = get_text_and_image_catalog(force_refresh=force_refresh)
    entry = by_id.get(slug)
    if entry and isinstance(entry.get("pricing"), dict):
        pricing = entry["pricing"]
        prompt = _safe_float(pricing.get("prompt"))
        completion = _safe_float(pricing.get("completion"))
        if prompt == -1.0 or completion == -1.0:
            return LlmPricing(slug, 0.0, 0.0, "dynamic_router", "dynamic")
        if prompt is not None and completion is not None:
            if prompt == 0.0 and completion == 0.0:
                return LlmPricing(slug, 0.0, 0.0, "free", "free")
            return LlmPricing(
                slug,
                prompt,
                completion,
                "live",
                f"{_fmt_per_m(prompt)}/M in · {_fmt_per_m(completion)}/M out",
            )
    if slug.endswith(":free"):
        return LlmPricing(slug, 0.0, 0.0, "free", "free")
    return LlmPricing(slug, 0.0, 0.0, "yaml_fallback", "rate unavailable")


def resolve_image_pricing(model_slug: str, *, force_refresh: bool = False) -> ImagePricing:
    slug = (model_slug or "").strip()
    by_id, _ = get_text_and_image_catalog(force_refresh=force_refresh)
    entry = by_id.get(slug)
    if entry and isinstance(entry.get("pricing"), dict):
        pricing = entry["pricing"]
        for key in ("image_output", "imageOutput", "image", "request"):
            rate = _safe_float(pricing.get(key))
            if rate is not None and rate >= 0:
                if rate == 0.0:
                    return ImagePricing(slug, 0.0, "free", "free")
                return ImagePricing(slug, rate, "live", f"${rate:g}/img")
    caps = _load_caps()
    rates = caps.get("still_pricing_usd") or {}
    fallback = _safe_float(rates.get(slug))
    if fallback is None:
        fallback = _safe_float(rates.get("default"))
    usd = fallback if fallback is not None else 0.0336
    return ImagePricing(slug, usd, "yaml_fallback", f"${usd:g}/img")


def _extract_video_rate(pricing: dict[str, Any], res_key: str) -> float | None:
    if res_key in pricing:
        rate = _safe_float(pricing.get(res_key))
        if rate is not None and rate >= 0:
            return rate
    for k in ("per_second", "second", "video_per_second", "usd_per_second", "720p"):
        if k in pricing:
            rate = _safe_float(pricing.get(k))
            if rate is not None and rate >= 0:
                return rate
    resolutions = pricing.get("resolutions")
    if isinstance(resolutions, dict):
        rate = _safe_float(resolutions.get(res_key) or resolutions.get("720p"))
        if rate is not None and rate >= 0:
            return rate
    return None


def resolve_video_pricing(model_slug: str, resolution: str = "720p", *, force_refresh: bool = False) -> VideoPricing:
    slug = (model_slug or "").strip()
    res_key = str(resolution or "720p").strip().lower()
    by_id, _ = get_video_catalog(force_refresh=force_refresh)
    entry = by_id.get(slug)
    if entry and isinstance(entry.get("pricing"), dict):
        rate = _extract_video_rate(entry["pricing"], res_key)
        if rate is not None:
            if rate == 0.0:
                return VideoPricing(slug, 0.0, res_key, "free", "free")
            return VideoPricing(slug, rate, res_key, "live", f"${rate:.4f}/s")
    caps = _load_caps()
    pricing = caps.get("pricing_per_sec") or {}
    model_rates = pricing.get(slug)
    if isinstance(model_rates, dict):
        rate = _safe_float(model_rates.get(res_key) or model_rates.get("720p"))
        if rate is None and model_rates:
            rate = _safe_float(next(iter(model_rates.values())))
        if rate is not None:
            return VideoPricing(slug, rate, res_key, "yaml_fallback", f"${rate:.4f}/s")
    fallback_rate = 0.06726 if res_key == "480p" else 0.143
    return VideoPricing(slug, fallback_rate, res_key, "yaml_fallback", f"${fallback_rate:.4f}/s")


def resolve_tts_pricing(model_slug: str, *, force_refresh: bool = False) -> TtsPricing:
    slug = (model_slug or "").strip()
    if slug.startswith("openrouter:"):
        slug = slug.removeprefix("openrouter:").strip()
    models, src = get_tts_catalog(force_refresh=force_refresh)
    for m in models:
        if m.get("slug") == slug:
            pm = _safe_float(m.get("per_million_chars"))
            it = _safe_float(m.get("input_per_token"))
            ot = _safe_float(m.get("output_per_token"))
            m_src = "live" if (src == "live" and m.get("source") == "live") else "yaml_fallback"
            if pm == 0.0 or (pm is None and it == 0.0 and ot == 0.0):
                m_src = "free"
            return TtsPricing(
                model=slug,
                usd_per_million_chars=pm,
                input_per_token=it,
                output_per_token=ot,
                source=m_src,
                label=str(m.get("pricing_label") or "API rate"),
            )
    caps = _load_caps()
    char_rates = caps.get("tts_pricing_per_million_chars") or {}
    if slug in char_rates:
        pm = float(char_rates[slug])
        return TtsPricing(slug, pm, None, None, "yaml_fallback", f"${pm:g} / 1M chars")
    tok_rates = caps.get("tts_pricing_per_million_tokens") or {}
    if isinstance(tok_rates.get(slug), dict):
        it = (_safe_float(tok_rates[slug].get("input")) or 0.0) / 1_000_000.0
        ot = (_safe_float(tok_rates[slug].get("output")) or 0.0) / 1_000_000.0
        return TtsPricing(slug, None, it, ot, "yaml_fallback", _format_tts_label(per_m_chars=None, in_tok=it, out_tok=ot))
    return TtsPricing(slug, None, None, None, "yaml_fallback", "API rate")
