"""Single source of truth for effective Studio configuration, provenance, and model routing.

Resolves precedence consistently across Control API, isolated pipeline workers, status probes,
and frontend UI: non-empty env var > channel_profiles.<CH> > global StudioState > default.
Never includes secret values (API keys, OAuth tokens, bearer passwords) in payloads.
"""

from __future__ import annotations

import os
from typing import Any

from core.config import resolve_model_setting
from core.state import DEFAULT_STATE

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
    "voice.xtts_service_url",
    "voice.speaker_wav",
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
]

GLOBAL_CONFIG_KEYS: set[str] = {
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

# Non-secret env var overrides that take precedence over StudioState.
ENV_OVERRIDE_MAP: dict[str, tuple[str, str]] = {
    "voice.xtts_service_url": ("XTTS_SERVICE_URL", "str"),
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
}

_SENTINEL = object()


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


def resolve_effective_voice_provider(
    channel: str | None = None,
    *,
    xtts_online: bool | None = None,
) -> str:
    """Resolve effective narration provider in exact agreement with voice_generator.py."""
    from services.audio.voice_generator import _check_xtts_service
    from services.compute_hub.client import (
        ComputeHubClient,
        heartbeat_supports_task,
        should_route_to_hub,
        skip_local_ai,
        tts_engine,
    )

    provider_raw, _ = resolve_setting_with_source("voice.provider", channel)
    provider = str(provider_raw or "gtts").strip().lower()

    hub_tts_ok = False
    if should_route_to_hub("tts_batch"):
        hb = ComputeHubClient().read_heartbeat()
        if hb.online:
            hub_tts_ok, _ = heartbeat_supports_task(hb, "tts_batch")
    if hub_tts_ok:
        chosen = provider if provider in ("qwen3_tts", "kokoro", "zonos") else tts_engine()
        return f"colab_hub_{chosen}"

    if provider == "gtts":
        return "gtts_fallback"

    if provider == "xtts" and not skip_local_ai():
        if xtts_online is None:
            xtts_url, _ = resolve_setting_with_source("voice.xtts_service_url", channel)
            xtts_online = _check_xtts_service(str(xtts_url)) if xtts_url else False
        if xtts_online:
            return "xtts"

    return "gtts_fallback"


def build_effective_model_map(channel: str | None = None) -> dict[str, dict[str, Any]]:
    """Build live summary of which backend, model ID, and source will execute per task."""
    from services.compute_hub.client import ComputeHubClient, should_route_to_hub, tts_engine

    hb = ComputeHubClient().read_heartbeat()
    hub_online = bool(hb.online)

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
        "google/gemini-2.5-flash",
        prefer_budget=True,
    )
    image_model = resolve_model_setting(
        "OPENROUTER_IMAGE_MODEL",
        "cinema.image_model",
        "image_model",
        "google/gemini-2.5-flash-image",
    )
    video_model = resolve_model_setting(
        "OPENROUTER_VIDEO_MODEL",
        "cinema.video_model",
        "video_model",
        "bytedance/seedance-1-5-pro",
    )
    lipsync_override, lipsync_meta = resolve_setting_with_source("cinema.lipsync_failover_model", channel)
    lipsync_failover = str(lipsync_override or "").strip() or "google/gemini-omni-1.2-flash (720p) / alibaba/happywan (480p)"
    lipsync_hub = hub_online and should_route_to_hub("musetalk_lipsync") and hb.profile != "free_tpu_v5e1"
    visual_backend, vb_meta = resolve_setting_with_source("cinema.visual_backend", channel)
    voice_eff = resolve_effective_voice_provider(channel)
    voice_pref, voice_meta = resolve_setting_with_source("voice.provider", channel)

    return {
        "script_publish": {
            "model": script_publish,
            "backend": "colab_hub" if (hub_online and should_route_to_hub("llm_batch")) else "openrouter",
            "source": _source_for_model("OPENROUTER_SCRIPT_MODEL", "cinema.script_model"),
        },
        "script_cinema": {
            "model": script_cinema,
            "backend": "colab_hub" if (hub_online and should_route_to_hub("llm_batch")) else "openrouter",
            "source": _source_for_model("OPENROUTER_SCRIPT_MODEL", "cinema.script_model"),
        },
        "image": {
            "model": image_model,
            "backend": "colab_hub" if (hub_online and should_route_to_hub("comfy_still")) else "openrouter",
            "source": _source_for_model("OPENROUTER_IMAGE_MODEL", "cinema.image_model"),
        },
        "video": {
            "model": video_model,
            "backend": "colab_hub" if (hub_online and should_route_to_hub("comfy_clip")) else "openrouter",
            "source": _source_for_model("OPENROUTER_VIDEO_MODEL", "cinema.video_model"),
        },
        "voice": {
            "model": voice_eff,
            "configured": str(voice_pref or "gtts"),
            "hub_tts_engine": tts_engine(),
            "backend": "colab_hub" if voice_eff.startswith("colab_hub_") else voice_eff,
            "source": str(voice_meta["source"]),
        },
        "lipsync": {
            "model": "MuseTalk ($0)" if lipsync_hub else lipsync_failover,
            "backend": "colab_hub" if lipsync_hub else "openrouter",
            "source": str(lipsync_meta["source"]) if str(lipsync_override or "").strip() else "yaml_default",
        },
        "cinema_visual_backend": {
            "model": str(visual_backend or "placeholder"),
            "backend": str(visual_backend or "placeholder"),
            "source": str(vb_meta["source"]),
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
        values[key] = val
        sources[key] = meta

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

    return {
        "channel": ch,
        "values": values,
        "sources": sources,
        "model_map": build_effective_model_map(ch),
        "voice_effective": resolve_effective_voice_provider(ch),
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

    # Voice configuration (channel > global > default)
    v_provider, _ = resolve_setting_with_source("voice.provider", channel)
    v_lang, _ = resolve_setting_with_source("voice.language", channel)
    v_speed, _ = resolve_setting_with_source("voice.base_speed", channel)
    v_url, _ = resolve_setting_with_source("voice.xtts_service_url", channel)
    v_wav, _ = resolve_setting_with_source("voice.speaker_wav", channel)
    voice_cfg = dict(cfg.get("voice") or {})
    if v_provider:
        voice_cfg["provider"] = str(v_provider).strip().lower()
    if v_lang:
        voice_cfg["language"] = str(v_lang).strip()
    if v_speed is not None:
        voice_cfg["base_speed"] = float(v_speed)
    if v_url:
        voice_cfg["xtts_service_url"] = str(v_url).strip()
    if v_wav:
        voice_cfg["speaker_wav"] = str(v_wav).strip()
    cfg["voice"] = voice_cfg

    # Audio configuration (request > env > channel > global)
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
    else:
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
