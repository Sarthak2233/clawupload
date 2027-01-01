"""Single source of truth for effective Studio configuration, voice catalog, and model routing.

Resolves precedence consistently across Control API, isolated pipeline workers, status probes,
and frontend UI: non-empty env var > channel_profiles.<CH> > global StudioState > default.
Never includes secret values (API keys, OAuth tokens, bearer passwords) in payloads.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml

from core.config import resolve_model_setting
from core.state import DEFAULT_STATE
from services.audio.voice_generator import (
    DEFAULT_OPENROUTER_TTS_MODEL,
    DEFAULT_VOICE_ENGINE,
    normalize_voice_engine,
    parse_voice_engine,
)
from utils.openrouter import get_openrouter_api_key
from utils.openrouter_pricing import (
    resolve_image_pricing,
    resolve_llm_pricing,
    resolve_tts_pricing,
    resolve_video_pricing,
)

CONFIG_ALLOWLIST: list[str] = [
    "active_configurations.shorts.default_channel",
    "active_configurations.shorts.default_topics_file",
    "active_configurations.shorts.max_duration_seconds",
    "active_configurations.shorts.default_num_scenes",
    "active_configurations.shorts.default_num_images",
    "active_configurations.active_channel_id",
    "active_configurations.long.default_niche",
    "active_configurations.long.num_scenes",
    "active_configurations.long.num_images",
    "active_configurations.long.video_clip_ratio",
    "voice.provider",
    "voice.language",
    "voice.base_speed",
    "voice.speaker_wav",
    "voice.openrouter_fallback_enabled",
    "voice.openrouter_tts_model",
    "voice.openrouter_voice",
    "audio.include_music",
    "audio.music_path",
    "cinema.continuity_mode",
    "cinema.visual_backend",
    "cinema.require_script_approval",
    "cinema.comfyui_base_url",
    "cinema.script_model",
    "cinema.image_model",
    "cinema.video_model",
    "cinema.render_mode",
    "cinema.max_movie_cost_usd",
    "cinema.allow_t2v_fallback",
    "cinema.lipsync_failover_model",
    "cinema.use_langgraph_crew",
    "cinema.max_review_passes",
    "cinema.critic_model",
    "cinema.auto_reedit_gpu",
    "cinema.draft_resolution",
    "cinema.enable_final_upscale",
    "runtime_overrides.pause_all_uploads",
    "runtime_overrides.dry_run",
    "runtime_overrides.max_uploads_per_run",
    "infrastructure.redis_url",
    "infrastructure.celery_broker_url",
    "compute_hub.enabled",
    "compute_hub.skip_local_ai",
    "compute_hub.failover_to_openrouter",
    "compute_hub.budget_mode",
    "compute_hub.tpu_media_policy",
    "compute_hub.tts_engine",
    "compute_hub.allow_free_t4_clips",
    "compute_hub.route.llm",
    "compute_hub.route.image",
    "compute_hub.route.video",
    "compute_hub.route.voice",
    "compute_hub.route.transcribe",
    "compute_hub.route.lipsync",
    "compute_hub.heartbeat_stale_sec",
    "compute_hub.wait_seconds",
    "compute_hub.hub_dir",
    "scheduler.enabled",
    "compute.preset",
    "compute.routes",
    "compute_provider",
    "runpod.enabled",
    "runpod.auto_launch_pod",
    "runpod.storage_mode",
    "runpod.network_volume_id",
    "runpod.gpu_preference",
    "runpod.prefer_spot",
    "runpod.auto_resume_spot",
    "runpod.auto_terminate_on_drain",
    "runpod.r2_keep_outputs_after_sync",
    "runpod.max_session_usd",
    "runpod.max_session_minutes",
    "runpod.idle_timeout_sec",
    "runpod.container_disk_gb",
    "runpod.worker_image",
    "runpod.r2_sync_dir",
]

GLOBAL_CONFIG_KEYS: set[str] = {
    "compute.preset",
    "compute.routes",
    "compute_provider",
    "runpod.enabled",
    "runpod.auto_launch_pod",
    "runpod.storage_mode",
    "runpod.network_volume_id",
    "runpod.gpu_preference",
    "runpod.prefer_spot",
    "runpod.auto_resume_spot",
    "runpod.auto_terminate_on_drain",
    "runpod.r2_keep_outputs_after_sync",
    "runpod.max_session_usd",
    "runpod.max_session_minutes",
    "runpod.idle_timeout_sec",
    "runpod.container_disk_gb",
    "runpod.worker_image",
    "runpod.r2_sync_dir",
    "active_configurations.active_channel_id",
    "cinema.continuity_mode",
    "cinema.visual_backend",
    "cinema.require_script_approval",
    "cinema.comfyui_base_url",
    "cinema.script_model",
    "cinema.image_model",
    "cinema.video_model",
    "cinema.render_mode",
    "cinema.max_movie_cost_usd",
    "cinema.allow_t2v_fallback",
    "cinema.lipsync_failover_model",
    "cinema.use_langgraph_crew",
    "infrastructure.redis_url",
    "infrastructure.celery_broker_url",
    "compute_hub.enabled",
    "compute_hub.skip_local_ai",
    "compute_hub.failover_to_openrouter",
    "compute_hub.budget_mode",
    "compute_hub.tpu_media_policy",
    "compute_hub.tts_engine",
    "compute_hub.allow_free_t4_clips",
    "compute_hub.route.llm",
    "compute_hub.route.image",
    "compute_hub.route.video",
    "compute_hub.route.voice",
    "compute_hub.route.transcribe",
    "compute_hub.route.lipsync",
    "compute_hub.heartbeat_stale_sec",
    "compute_hub.wait_seconds",
    "compute_hub.hub_dir",
    "scheduler.enabled",
}

ENV_OVERRIDE_MAP: dict[str, tuple[str, str]] = {
    "voice.provider": ("CLAWUPLOAD_VOICE_PROVIDER", "str"),
    "voice.openrouter_fallback_enabled": ("CLAWUPLOAD_OPENROUTER_TTS_FALLBACK", "bool"),
    "voice.openrouter_tts_model": ("OPENROUTER_TTS_MODEL", "str"),
    "voice.openrouter_voice": ("OPENROUTER_TTS_VOICE", "str"),
    "audio.include_music": ("CLAWUPLOAD_INCLUDE_MUSIC", "bool"),
    "audio.music_path": ("CLAWUPLOAD_INCLUDE_MUSIC_PATH", "str"),
    "cinema.continuity_mode": ("CLAWUPLOAD_CONTINUITY_MODE", "str"),
    "cinema.visual_backend": ("CLAWUPLOAD_CINEMA_VISUAL_BACKEND", "str"),
    "cinema.require_script_approval": ("CLAWUPLOAD_REQUIRE_SCRIPT_APPROVAL", "bool"),
    "cinema.comfyui_base_url": ("COMFYUI_BASE_URL", "str"),
    "cinema.script_model": ("OPENROUTER_SCRIPT_MODEL", "str"),
    "cinema.image_model": ("OPENROUTER_IMAGE_MODEL", "str"),
    "cinema.video_model": ("OPENROUTER_VIDEO_MODEL", "str"),
    "cinema.max_movie_cost_usd": ("CLAWUPLOAD_MAX_MOVIE_COST_USD", "float"),
    "cinema.lipsync_failover_model": ("CLAWUPLOAD_LIPSYNC_FAILOVER_MODEL", "str"),
    "cinema.max_review_passes": ("CLAWUPLOAD_MAX_REVIEW_PASSES", "int"),
    "cinema.critic_model": ("CLAWUPLOAD_CRITIC_MODEL", "str"),
    "cinema.draft_resolution": ("CLAWUPLOAD_DRAFT_RESOLUTION", "str"),
    "runpod.worker_image": ("CLAWUPLOAD_RUNPOD_WORKER_IMAGE", "str"),
    "infrastructure.redis_url": ("REDIS_URL", "str"),
    "infrastructure.celery_broker_url": ("CELERY_BROKER_URL", "str"),
    "compute_hub.enabled": ("COLAB_HUB_ENABLED", "bool"),
    "compute_hub.skip_local_ai": ("COLAB_HUB_SKIP_LOCAL_AI", "bool"),
    "compute_hub.failover_to_openrouter": ("COLAB_HUB_FAILOVER_TO_OPENROUTER", "bool"),
    "compute_hub.budget_mode": ("COLAB_HUB_BUDGET_MODE", "str"),
    "compute_hub.tpu_media_policy": ("COLAB_HUB_TPU_MEDIA_POLICY", "str"),
    "compute_hub.tts_engine": ("COLAB_HUB_TTS_ENGINE", "str"),
    "compute_hub.allow_free_t4_clips": ("COLAB_HUB_ALLOW_FREE_T4_CLIPS", "bool"),
    "compute_hub.route.llm": ("COLAB_HUB_ROUTE_LLM", "bool"),
    "compute_hub.route.image": ("COLAB_HUB_ROUTE_IMAGE", "bool"),
    "compute_hub.route.video": ("COLAB_HUB_ROUTE_VIDEO", "bool"),
    "compute_hub.route.voice": ("COLAB_HUB_ROUTE_VOICE", "bool"),
    "compute_hub.route.transcribe": ("COLAB_HUB_ROUTE_TRANSCRIBE", "bool"),
    "compute_hub.route.lipsync": ("COLAB_HUB_ROUTE_LIPSYNC", "bool"),
    "compute_hub.heartbeat_stale_sec": ("COLAB_HUB_HEARTBEAT_STALE_SEC", "int"),
    "compute_hub.wait_seconds": ("COLAB_HUB_WAIT_SECONDS", "int"),
    "compute_hub.hub_dir": ("COLAB_HUB_DIR", "str"),
    "compute_provider": ("CLAWUPLOAD_COMPUTE_PROVIDER", "str"),
    "runpod.storage_mode": ("RUNPOD_STORAGE_MODE", "str"),
    "runpod.gpu_preference": ("RUNPOD_GPU_PREFERENCE", "str"),
    "runpod.prefer_spot": ("RUNPOD_PREFER_SPOT", "bool"),
    "runpod.max_session_usd": ("RUNPOD_MAX_SESSION_USD", "float"),
    "runpod.max_session_minutes": ("RUNPOD_MAX_SESSION_MINUTES", "int"),
    "runpod.idle_timeout_sec": ("RUNPOD_IDLE_TIMEOUT_SEC", "int"),
}

_SENTINEL = object()
_PROFILES_YAML = Path(__file__).resolve().parents[3] / "config" / "colab_hub" / "profiles.yaml"


def _default_for(key: str) -> Any:
    val: Any = DEFAULT_STATE
    for part in key.split("."):
        if isinstance(val, dict) and part in val:
            val = val[part]
        else:
            return None
    return val


def _coerce_env(raw: str, kind: str) -> Any:
    text = raw.strip()
    if kind == "bool":
        return text.lower() not in ("0", "false", "no", "off", "")
    if kind == "int":
        try:
            return int(text)
        except ValueError:
            return text
    if kind == "float":
        try:
            return float(text)
        except ValueError:
            return text
    return text


def resolve_setting_with_source(
    key: str,
    channel: str | None = None,
) -> tuple[Any, dict[str, Any]]:
    """Return (effective_value, {source, env_key?}) for a single allowlisted setting."""
    from core.state import state

    ch = (channel or "").strip().upper() or None
    env_spec = ENV_OVERRIDE_MAP.get(key)
    if env_spec is not None:
        env_key, env_kind = env_spec
        raw_env = os.getenv(env_key)
        if raw_env is not None and raw_env.strip() != "":
            return _coerce_env(raw_env, env_kind), {"source": "env", "env_key": env_key}

    if ch and key not in GLOBAL_CONFIG_KEYS:
        scoped = state.get(f"channel_profiles.{ch}.{key}", _SENTINEL)
        if scoped is not _SENTINEL:
            return scoped, {"source": "channel", "env_key": env_spec[0] if env_spec else None}

    stored = state.get(key, _SENTINEL)
    if stored is not _SENTINEL:
        return stored, {"source": "global", "env_key": env_spec[0] if env_spec else None}

    return _default_for(key), {"source": "default", "env_key": env_spec[0] if env_spec else None}


def _openrouter_key_present(channel: str | None = None) -> bool:
    if get_openrouter_api_key():
        return True
    try:
        from services.storage.channel_credentials import resolve_openrouter_key

        return bool(resolve_openrouter_key(channel))
    except Exception:
        return False


def resolve_effective_voice(channel: str | None = None) -> dict[str, Any]:
    """Resolve the unified main voice engine, active backend, and fallback reason."""
    from services.compute_hub.client import (
        ComputeHubClient,
        failover_to_openrouter,
        heartbeat_supports_task,
        should_route_to_hub,
    )

    provider_raw, provider_meta = resolve_setting_with_source("voice.provider", channel)
    selected = normalize_voice_engine(str(provider_raw or DEFAULT_VOICE_ENGINE))
    sel_backend, sel_engine = parse_voice_engine(selected)

    fb_enabled_raw, _ = resolve_setting_with_source("voice.openrouter_fallback_enabled", channel)
    fb_enabled = bool(True if fb_enabled_raw is None else fb_enabled_raw)
    fb_model_raw, _ = resolve_setting_with_source("voice.openrouter_tts_model", channel)
    fb_model = str(fb_model_raw or DEFAULT_OPENROUTER_TTS_MODEL).strip()
    if fb_model.startswith("openrouter:"):
        fb_model = fb_model.removeprefix("openrouter:").strip()
    default_voice_raw, _ = resolve_setting_with_source("voice.openrouter_voice", channel)
    default_voice = str(default_voice_raw or "").strip()

    or_configured = _openrouter_key_present(channel)
    hub_route_on = should_route_to_hub("tts_batch")
    hub_online = False
    hub_tts_ok = False
    try:
        hb = ComputeHubClient().read_heartbeat()
        hub_online = bool(hb.online)
        if hub_online and hub_route_on:
            hub_tts_ok, _ = heartbeat_supports_task(hb, "tts_batch")
    except Exception:
        hub_online = False
        hub_tts_ok = False

    if sel_backend == "gtts":
        eff_backend, eff_model, reason = "gtts", "gtts", "selected_main"
    elif sel_backend == "openrouter":
        if or_configured:
            eff_backend, eff_model, reason = "openrouter", sel_engine, "selected_main"
        else:
            eff_backend, eff_model, reason = "gtts", "gtts", "openrouter_key_missing_gtts_fallback"
    else:
        if hub_tts_ok:
            eff_backend, eff_model, reason = "colab_hub", sel_engine, "selected_main"
        elif fb_enabled and failover_to_openrouter() and or_configured and fb_model:
            eff_backend = "openrouter"
            eff_model = fb_model
            reason = "colab_route_off_openrouter_fallback" if not hub_route_on else "colab_offline_openrouter_fallback"
        elif not fb_enabled:
            eff_backend, eff_model, reason = "gtts", "gtts", "openrouter_fallback_disabled_gtts_fallback"
        elif not or_configured:
            eff_backend, eff_model, reason = "gtts", "gtts", "openrouter_key_missing_gtts_fallback"
        else:
            eff_backend, eff_model, reason = "gtts", "gtts", "colab_offline_gtts_fallback"

    if eff_backend == "colab_hub":
        eff_display = f"colab_hub:{eff_model}"
    elif eff_backend == "openrouter":
        eff_display = f"openrouter:{eff_model}"
    else:
        eff_display = "gtts"

    return {
        "selected": selected,
        "selected_backend": sel_backend,
        "selected_model": sel_engine,
        "selected_source": str(provider_meta["source"]),
        "effective_backend": eff_backend,
        "effective_model": eff_model,
        "effective_voice_provider": eff_display,
        "reason": reason,
        "openrouter_fallback_enabled": fb_enabled,
        "openrouter_tts_model": fb_model,
        "openrouter_voice": default_voice,
        "openrouter_configured": or_configured,
        "colab_hub_online": hub_online,
        "colab_voice_route_enabled": hub_route_on,
    }


def resolve_effective_voice_provider(channel: str | None = None) -> str:
    """Return canonical active voice display ID (e.g. ``colab_hub:qwen3_tts``, ``openrouter:...``, ``gtts``)."""
    return str(resolve_effective_voice(channel)["effective_voice_provider"])


def _load_colab_tts_profiles() -> dict[str, dict[str, Any]]:
    if not _PROFILES_YAML.is_file():
        return {}
    try:
        data = yaml.safe_load(_PROFILES_YAML.read_text(encoding="utf-8")) or {}
        engines = data.get("tts_engines") or {}
        return engines if isinstance(engines, dict) else {}
    except Exception:
        return {}


_COLAB_LABELS = {
    "qwen3_tts": "Qwen3-TTS (Apache 2.0 · Cloning + VoiceDesign)",
    "kokoro": "Kokoro (Apache 2.0 · Presets, <1 GB VRAM)",
    "zonos": "Zonos (Apache 2.0 · Cloning)",
    "xtts_v2": "XTTS v2 (CPML non-commercial · Cloning)",
}


def build_voice_catalog(channel: str | None = None, *, force_refresh: bool = False) -> dict[str, Any]:
    """Return unified selectable catalog of Colab Hub, OpenRouter-flagged, and gTTS voice engines."""
    from services.audio.openrouter_tts import list_openrouter_tts_models
    from services.compute_hub.client import ComputeHubClient, heartbeat_supports_task, should_route_to_hub

    eff = resolve_effective_voice(channel)
    hub_route_on = should_route_to_hub("tts_batch")
    hub_online = False
    hub_tts_ok = False
    try:
        hb = ComputeHubClient().read_heartbeat()
        hub_online = bool(hb.online)
        if hub_online and hub_route_on:
            hub_tts_ok, _ = heartbeat_supports_task(hb, "tts_batch")
    except Exception:
        pass

    models: list[dict[str, Any]] = []
    colab_profiles = _load_colab_tts_profiles()
    for eng in ("qwen3_tts", "kokoro", "zonos", "xtts_v2"):
        meta = colab_profiles.get(eng) or {}
        reason = None
        if not hub_route_on:
            reason = "Colab voice route is turned off (will use fallback)"
        elif not hub_online:
            reason = "Colab Hub offline (will use fallback)"
        elif not hub_tts_ok:
            reason = "Active Colab runtime does not support CUDA TTS (will use fallback)"
        models.append(
            {
                "id": f"colab_hub:{eng}",
                "slug": eng,
                "label": _COLAB_LABELS.get(eng, eng),
                "backend": "colab_hub",
                "badge": "Colab Hub",
                "flag": "Colab Hub",
                "cost_tier": "Free GPU",
                "pricing_source": "colab_hub",
                "license": str(meta.get("license") or ""),
                "cloning": bool(meta.get("cloning", False)),
                "voice_design": bool(meta.get("voice_design", False)),
                "voices": [],
                "available": hub_tts_ok,
                "unavailable_reason": reason,
            }
        )

    or_models, or_src = list_openrouter_tts_models(force_refresh=force_refresh)
    or_ready = _openrouter_key_present(channel)
    for m in or_models:
        item = dict(m)
        item["available"] = or_ready
        item["unavailable_reason"] = None if or_ready else "OPENROUTER_API_KEY not configured"
        models.append(item)

    # Never hide a custom saved OpenRouter slug from the dropdown.
    known_ids = {m["id"] for m in models}
    for saved in (eff["selected"], f"openrouter:{eff['openrouter_tts_model']}" if eff["openrouter_tts_model"] else ""):
        if saved.startswith("openrouter:") and saved not in known_ids:
            slug = saved.removeprefix("openrouter:")
            tp = resolve_tts_pricing(slug)
            models.append(
                {
                    "id": saved,
                    "slug": slug,
                    "label": slug,
                    "backend": "openrouter",
                    "badge": "OpenRouter",
                    "flag": "OpenRouter",
                    "cost_tier": tp.label,
                    "pricing_source": tp.source,
                    "voices": [],
                    "available": or_ready,
                    "unavailable_reason": None if or_ready else "OPENROUTER_API_KEY not configured",
                    "custom": True,
                }
            )
            known_ids.add(saved)

    models.append(
        {
            "id": "gtts",
            "slug": "gtts",
            "label": "gTTS (Free CPU Narration)",
            "backend": "gtts",
            "badge": "Free CPU",
            "flag": "Free CPU",
            "cost_tier": "$0",
            "pricing_source": "free",
            "license": "Free CPU fallback",
            "cloning": False,
            "voice_design": False,
            "voices": [],
            "available": True,
            "unavailable_reason": None,
        }
    )

    return {
        "selected": eff["selected"],
        "effective": eff,
        "openrouter_configured": or_ready,
        "openrouter_catalog_source": or_src,
        "colab_hub_online": hub_online,
        "models": models,
    }


def build_effective_model_map(channel: str | None = None) -> dict[str, dict[str, Any]]:
    """Build live summary of backend, model ID, source, and live unit pricing per task."""
    from services.compute_hub.client import ComputeHubClient, should_route_to_hub

    try:
        hb = ComputeHubClient().read_heartbeat()
        hub_online = bool(hb.online)
        hub_profile = str(hb.profile or "")
    except Exception:
        hub_online = False
        hub_profile = ""

    def _source_for_model(env_key: str, state_key: str) -> str:
        if os.getenv(env_key, "").strip():
            return "env"
        val, meta = resolve_setting_with_source(state_key, channel)
        if isinstance(val, str) and val.strip():
            return str(meta["source"])
        return "yaml_default"

    script_publish = resolve_model_setting(
        "OPENROUTER_SCRIPT_MODEL",
        "cinema.script_model",
        "script_model",
        "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free",
        prefer_budget=False,
    )
    script_cinema = resolve_model_setting(
        "OPENROUTER_SCRIPT_MODEL",
        "cinema.script_model",
        "script_model",
        "google/gemini-3.1-flash-lite",
        prefer_budget=True,
    )
    image_model = resolve_model_setting(
        "OPENROUTER_IMAGE_MODEL",
        "cinema.image_model",
        "image_model",
        "google/gemini-3.1-flash-lite-image",
    )
    video_model = resolve_model_setting(
        "OPENROUTER_VIDEO_MODEL",
        "cinema.video_model",
        "video_model",
        "bytedance/seedance-2.5-flash",
    )
    lipsync_override, lipsync_meta = resolve_setting_with_source("cinema.lipsync_failover_model", channel)
    lipsync_failover = str(lipsync_override or "").strip() or "google/gemini-omni-1.2-flash"
    lipsync_hub = hub_online and should_route_to_hub("musetalk_lipsync") and hub_profile != "free_tpu_v5e1"
    visual_backend, vb_meta = resolve_setting_with_source("cinema.visual_backend", channel)

    voice_info = resolve_effective_voice(channel)
    v_backend = voice_info["effective_backend"]
    v_model = voice_info["effective_model"]

    sp_hub = hub_online and should_route_to_hub("llm_batch")
    img_hub = hub_online and should_route_to_hub("comfy_still")
    vid_hub = hub_online and should_route_to_hub("comfy_clip")

    sp_price = resolve_llm_pricing(script_publish)
    sc_price = resolve_llm_pricing(script_cinema)
    im_price = resolve_image_pricing(image_model)
    vi_price = resolve_video_pricing(video_model, "720p")
    ls_price = resolve_video_pricing(lipsync_failover, "720p")
    vo_price = resolve_tts_pricing(v_model) if v_backend == "openrouter" else None

    return {
        "script_publish": {
            "model": script_publish,
            "backend": "colab_hub" if sp_hub else "openrouter",
            "source": _source_for_model("OPENROUTER_SCRIPT_MODEL", "cinema.script_model"),
            "unit_price_label": "Free GPU" if sp_hub else sp_price.label,
            "pricing_source": "colab_hub" if sp_hub else sp_price.source,
        },
        "script_cinema": {
            "model": script_cinema,
            "backend": "colab_hub" if sp_hub else "openrouter",
            "source": _source_for_model("OPENROUTER_SCRIPT_MODEL", "cinema.script_model"),
            "unit_price_label": "Free GPU" if sp_hub else sc_price.label,
            "pricing_source": "colab_hub" if sp_hub else sc_price.source,
        },
        "image": {
            "model": image_model,
            "backend": "colab_hub" if img_hub else "openrouter",
            "source": _source_for_model("OPENROUTER_IMAGE_MODEL", "cinema.image_model"),
            "unit_price_label": "Free GPU" if img_hub else im_price.label,
            "pricing_source": "colab_hub" if img_hub else im_price.source,
        },
        "video": {
            "model": video_model,
            "backend": "colab_hub" if vid_hub else "openrouter",
            "source": _source_for_model("OPENROUTER_VIDEO_MODEL", "cinema.video_model"),
            "unit_price_label": "Free GPU" if vid_hub else vi_price.label,
            "pricing_source": "colab_hub" if vid_hub else vi_price.source,
        },
        "voice": {
            "model": v_model,
            "configured": voice_info["selected"],
            "reason": voice_info["reason"],
            "backend": v_backend,
            "source": voice_info["selected_source"],
            "unit_price_label": (
                "Free GPU"
                if v_backend == "colab_hub"
                else "$0 CPU"
                if v_backend == "gtts"
                else (vo_price.label if vo_price else "API rate")
            ),
            "pricing_source": (
                "colab_hub"
                if v_backend == "colab_hub"
                else "free"
                if v_backend == "gtts"
                else (vo_price.source if vo_price else "yaml_fallback")
            ),
        },
        "lipsync": {
            "model": "MuseTalk ($0)" if lipsync_hub else lipsync_failover,
            "backend": "colab_hub" if lipsync_hub else "openrouter",
            "source": str(lipsync_meta["source"]) if str(lipsync_override or "").strip() else "yaml_default",
            "unit_price_label": "Free GPU" if lipsync_hub else ls_price.label,
            "pricing_source": "colab_hub" if lipsync_hub else ls_price.source,
        },
        "cinema_visual_backend": {
            "model": str(visual_backend or "placeholder"),
            "backend": str(visual_backend or "placeholder"),
            "source": str(vb_meta["source"]),
            "unit_price_label": "—",
            "pricing_source": "config",
        },
    }


def build_effective_config(channel: str | None = None) -> dict[str, Any]:
    """Return allowlisted values, source provenance, live model map, and sync warnings."""
    from core.state import state

    state.reload()
    ch = (channel or "").strip().upper() or None
    values: dict[str, Any] = {}
    sources: dict[str, dict[str, Any]] = {}
    for key in CONFIG_ALLOWLIST:
        val, meta = resolve_setting_with_source(key, ch)
        if key == "voice.provider":
            val = normalize_voice_engine(str(val or DEFAULT_VOICE_ENGINE))
        values[key] = val
        sources[key] = meta

    voice_info = resolve_effective_voice(ch)
    warnings: list[str] = []
    if str(values.get("cinema.visual_backend") or "placeholder") == "placeholder":
        warnings.append(
            "Cinema visual backend is set to placeholder; switch to colab_hub or openrouter before rendering movies."
        )
    env_locked = [k for k, m in sources.items() if m.get("source") == "env"]
    if env_locked:
        warnings.append(
            f"{len(env_locked)} setting(s) are overridden by environment variables (.env) and ignore UI edits."
        )

    from services.control_plane.routing_presets import compile_effective_routing

    routing = compile_effective_routing(
        {
            "compute": {
                "preset": values.get("compute.preset") or "budget_batch_runpod",
                "routes": values.get("compute.routes") or {},
            }
        }
    )

    return {
        "channel": ch,
        "values": values,
        "sources": sources,
        "routing": routing,
        "model_map": build_effective_model_map(ch),
        "voice_effective": voice_info["effective_voice_provider"],
        "voice": voice_info,
        "warnings": warnings,
    }


def apply_pipeline_state_overrides(
    pipeline: str,
    base_cfg: dict[str, Any],
    channel: str | None = None,
    request_overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Merge channel-scoped StudioState + .env precedence + explicit request args into pipeline cfg."""
    from utils.audio_options import resolve_include_music, resolve_music_path

    cfg = dict(base_cfg or {})
    req = request_overrides or {}
    pipe = (pipeline or "shorts").strip().lower()

    # Never let static YAML video_model shadow StudioState / env resolver.
    cfg.pop("video_model", None)

    v_provider, _ = resolve_setting_with_source("voice.provider", channel)
    v_lang, _ = resolve_setting_with_source("voice.language", channel)
    v_speed, _ = resolve_setting_with_source("voice.base_speed", channel)
    v_wav, _ = resolve_setting_with_source("voice.speaker_wav", channel)
    v_fb_en, _ = resolve_setting_with_source("voice.openrouter_fallback_enabled", channel)
    v_or_model, _ = resolve_setting_with_source("voice.openrouter_tts_model", channel)
    v_or_voice, _ = resolve_setting_with_source("voice.openrouter_voice", channel)
    voice_cfg = dict(cfg.get("voice") or {})
    voice_cfg["provider"] = normalize_voice_engine(str(v_provider or DEFAULT_VOICE_ENGINE))
    if v_lang:
        voice_cfg["language"] = str(v_lang).strip()
    if v_speed is not None:
        voice_cfg["base_speed"] = float(v_speed)
    if v_wav:
        voice_cfg["speaker_wav"] = str(v_wav).strip()
    voice_cfg["openrouter_fallback_enabled"] = bool(True if v_fb_en is None else v_fb_en)
    if v_or_model:
        voice_cfg["openrouter_tts_model"] = str(v_or_model).strip().removeprefix("openrouter:")
    if v_or_voice is not None:
        voice_cfg["openrouter_voice"] = str(v_or_voice).strip()
    cfg["voice"] = voice_cfg

    st_inc, _ = resolve_setting_with_source("audio.include_music", channel)
    st_path, _ = resolve_setting_with_source("audio.music_path", channel)
    inc_req = req.get("include_music")
    path_req = req.get("music_path")
    cfg["include_music"] = resolve_include_music(
        cli_music=bool(inc_req) if inc_req is not None else None,
        env_value=os.getenv("CLAWUPLOAD_INCLUDE_MUSIC"),
        state_value=st_inc,
    )
    resolved_music = resolve_music_path(
        cli_path=str(path_req).strip() if path_req else None,
        env_path=os.getenv("CLAWUPLOAD_INCLUDE_MUSIC_PATH"),
        state_path=str(st_path).strip() if st_path else None,
    )
    if resolved_music:
        cfg["music_path"] = resolved_music

    if pipe == "long":
        n_scenes, _ = resolve_setting_with_source("active_configurations.long.num_scenes", channel)
        n_images, _ = resolve_setting_with_source("active_configurations.long.num_images", channel)
        clip_ratio, _ = resolve_setting_with_source("active_configurations.long.video_clip_ratio", channel)
        cfg["num_scenes"] = int(req["num_scenes"]) if req.get("num_scenes") else int(n_scenes or cfg.get("num_scenes") or 22)
        if req.get("num_images") is not None:
            cfg["num_images"] = int(req["num_images"])
        elif n_images is not None:
            cfg["num_images"] = int(n_images)
        if clip_ratio is not None:
            cfg["video_clip_ratio"] = float(clip_ratio)
    elif pipe == "shorts":
        max_dur, _ = resolve_setting_with_source("active_configurations.shorts.max_duration_seconds", channel)
        def_scenes, _ = resolve_setting_with_source("active_configurations.shorts.default_num_scenes", channel)
        def_images, _ = resolve_setting_with_source("active_configurations.shorts.default_num_images", channel)
        if max_dur:
            cfg["max_duration_seconds"] = float(max_dur)
        cfg["num_scenes"] = int(req["num_scenes"]) if req.get("num_scenes") else int(def_scenes or cfg.get("default_num_scenes") or 6)
        if req.get("num_images") is not None:
            cfg["num_images"] = int(req["num_images"])
        elif def_images is not None:
            cfg["num_images"] = int(def_images)

    return cfg
