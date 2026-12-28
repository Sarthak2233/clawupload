from __future__ import annotations

import os
from typing import Any

from core.state import state
from services.control_plane.channel_discovery import channel_oauth_ready, resolve_active_channel
from services.control_plane.studio_status import build_studio_status
from utils.audio_options import MusicPathError, resolve_include_music, resolve_music_path


CONFIG_FIELDS: list[dict[str, Any]] = [
    # Shorts (channel-scoped)
    {
        "key": "active_configurations.shorts.default_topics_file",
        "label": "Topics file path",
        "group": "Shorts",
        "kind": "path",
        "scope": "channel",
        "help": "Optional override path to this channel's topics text file.",
    },
    {
        "key": "active_configurations.shorts.max_duration_seconds",
        "label": "Max Shorts duration (seconds)",
        "group": "Shorts",
        "kind": "number",
        "min": 15,
        "max": 180,
        "scope": "channel",
        "help": "Abort upload if final Short exceeds this cap (max 180s).",
    },
    {
        "key": "active_configurations.shorts.default_num_scenes",
        "label": "Default Shorts scenes",
        "group": "Shorts",
        "kind": "number",
        "min": 2,
        "max": 20,
        "scope": "channel",
        "help": "Total scenes for Shorts runs when not overridden.",
    },
    {
        "key": "active_configurations.shorts.default_num_images",
        "label": "Default Shorts still images",
        "group": "Shorts",
        "kind": "number",
        "min": 0,
        "max": 20,
        "scope": "channel",
        "help": "Number of still image scenes (remainder become video clips).",
    },
    # Long-form (channel-scoped)
    {
        "key": "active_configurations.long.default_niche",
        "label": "Default long-form niche",
        "group": "Long-form",
        "kind": "select",
        "options_source": "niches",
        "scope": "channel",
        "help": "Niche playlist used when starting a long video.",
    },
    {
        "key": "active_configurations.long.num_scenes",
        "label": "Long video scene count",
        "group": "Long-form",
        "kind": "number",
        "min": 8,
        "max": 60,
        "scope": "channel",
        "help": "How many scenes a long video should plan (min 8).",
    },
    {
        "key": "active_configurations.long.num_images",
        "label": "Long video still count",
        "group": "Long-form",
        "kind": "number",
        "min": 4,
        "max": 60,
        "scope": "channel",
        "help": "How many of those scenes are still images (min 4).",
    },
    {
        "key": "active_configurations.long.video_clip_ratio",
        "label": "Long video clip mix",
        "group": "Long-form",
        "kind": "number",
        "min": 0,
        "max": 1,
        "step": 0.05,
        "scope": "channel",
        "help": "Share of scenes that become motion clips (0.0 – 1.0).",
    },
    # Voice & Audio (channel-scoped)
    {
        "key": "voice.provider",
        "label": "Preferred voice engine",
        "group": "Voice & Audio",
        "kind": "select",
        "options": ["xtts", "gtts"],
        "scope": "channel",
        "help": "XTTS when laptop voice server is online; otherwise gTTS.",
    },
    {
        "key": "voice.language",
        "label": "Voice language",
        "group": "Voice & Audio",
        "kind": "text",
        "scope": "channel",
        "help": "Language code such as en.",
    },
    {
        "key": "voice.base_speed",
        "label": "Voice speed",
        "group": "Voice & Audio",
        "kind": "number",
        "min": 0.5,
        "max": 1.6,
        "step": 0.05,
        "scope": "channel",
        "help": "1.0 is normal speaking speed.",
    },
    {
        "key": "voice.xtts_service_url",
        "label": "Laptop voice server URL",
        "group": "Voice & Audio",
        "kind": "url",
        "scope": "channel",
        "help": "Tailscale URL of the XTTS service on your laptop.",
    },
    {
        "key": "voice.speaker_wav",
        "label": "Speaker sample file",
        "group": "Voice & Audio",
        "kind": "path",
        "scope": "channel",
        "help": "WAV file used as the XTTS voice reference.",
    },
    {
        "key": "audio.include_music",
        "label": "Include background music",
        "group": "Voice & Audio",
        "kind": "bool",
        "scope": "channel",
        "help": "Mix a music bed under narration.",
    },
    {
        "key": "audio.music_path",
        "label": "Background music track",
        "group": "Voice & Audio",
        "kind": "select",
        "options_source": "music",
        "scope": "channel",
        "help": "Optional explicit file under assets/music/ (empty = mood auto-pick).",
    },
    # Uploads & Safety (channel-scoped)
    {
        "key": "runtime_overrides.pause_all_uploads",
        "label": "Pause uploads",
        "group": "Uploads & Safety",
        "kind": "bool",
        "scope": "channel",
        "help": "Keep finished videos local for this channel until unpaused.",
    },
    {
        "key": "runtime_overrides.dry_run",
        "label": "Dry run",
        "group": "Uploads & Safety",
        "kind": "bool",
        "scope": "channel",
        "help": "Plan and render without uploading.",
    },
    {
        "key": "runtime_overrides.max_uploads_per_run",
        "label": "Max uploads per run",
        "group": "Uploads & Safety",
        "kind": "number",
        "min": 1,
        "max": 20,
        "scope": "channel",
        "help": "Cap how many videos one run may upload.",
    },
    # Cinema & Models (global defaults, env overrides still win)
    {
        "key": "cinema.continuity_mode",
        "label": "Continuity mode",
        "group": "Cinema & Models",
        "kind": "select",
        "options": ["off", "lite", "full"],
        "scope": "global",
        "help": "Visual Continuity Engine mode (env CLAWUPLOAD_CONTINUITY_MODE overrides).",
    },
    {
        "key": "cinema.visual_backend",
        "label": "Cinema visual backend",
        "group": "Cinema & Models",
        "kind": "select",
        "options": ["placeholder", "openrouter", "comfyui"],
        "scope": "global",
        "help": "Offline placeholder, cloud OpenRouter, or local ComfyUI.",
    },
    {
        "key": "cinema.require_script_approval",
        "label": "Require Story approval",
        "group": "Cinema & Models",
        "kind": "bool",
        "scope": "global",
        "help": "Pause cinema render until Story stage is approved.",
    },
    {
        "key": "cinema.comfyui_base_url",
        "label": "ComfyUI URL",
        "group": "Cinema & Models",
        "kind": "url",
        "scope": "global",
        "help": "Tailscale URL for local ComfyUI server (full mode only).",
    },
    {
        "key": "cinema.script_model",
        "label": "Script LLM model override",
        "group": "Cinema & Models",
        "kind": "text",
        "scope": "global",
        "help": "Optional OpenRouter model ID (blank uses default).",
    },
    {
        "key": "cinema.image_model",
        "label": "Image model override",
        "group": "Cinema & Models",
        "kind": "text",
        "scope": "global",
        "help": "Optional OpenRouter image model ID (blank uses model_capabilities.yaml).",
    },
    {
        "key": "cinema.video_model",
        "label": "Video model override",
        "group": "Cinema & Models",
        "kind": "text",
        "scope": "global",
        "help": "Optional OpenRouter video model ID.",
    },
    # Infrastructure (global)
    {
        "key": "infrastructure.redis_url",
        "label": "Redis URL",
        "group": "Infrastructure",
        "kind": "url",
        "scope": "global",
        "help": "Broker URL for Shorts Farmer Celery worker.",
    },
    {
        "key": "infrastructure.celery_broker_url",
        "label": "Celery broker URL",
        "group": "Infrastructure",
        "kind": "url",
        "scope": "global",
        "help": "Usually matches Redis URL.",
    },
    {
        "key": "scheduler.enabled",
        "label": "Global farmer master switch",
        "group": "Infrastructure",
        "kind": "bool",
        "scope": "global",
        "help": "Master kill-switch for all channel Shorts Farmer timers.",
    },
]


def _keys_hint(openrouter: bool, oauth: bool, active: str | None) -> str:
    if openrouter and oauth:
        return "Keys look ready."
    missing: list[str] = []
    if not openrouter:
        missing.append("an OpenRouter key")
    if not oauth:
        channel = active or "the active channel"
        missing.append(f"a YouTube token for {channel}")
    return "Add " + " and ".join(missing) + "."


def _music_ok(channel: str | None) -> tuple[bool, str]:
    include = resolve_include_music(
        env_value=os.getenv("CLAWUPLOAD_INCLUDE_MUSIC"),
        state_value=state.get_channel_setting(channel, "audio.include_music", True),
    )
    if not include:
        return True, "Music is off for the next run."
    try:
        path = resolve_music_path(
            env_path=os.getenv("CLAWUPLOAD_INCLUDE_MUSIC_PATH"),
            state_path=state.get_channel_setting(channel, "audio.music_path"),
        )
    except MusicPathError as exc:
        return False, str(exc)
    if path:
        return True, f"Using {path}"
    return False, "Turn music off, or choose a music file under assets/music/."


def build_setup_checklist(channel: str | None = None) -> dict[str, Any]:
    status = build_studio_status()
    infra = status.get("infra") or {}
    active = (channel or resolve_active_channel() or "").strip().upper() or None
    from services.storage.channel_credentials import resolve_openrouter_key

    openrouter = bool(resolve_openrouter_key(active))
    oauth = channel_oauth_ready(active) if active else False
    keys_ok = openrouter and oauth
    voice_provider = infra.get("effective_voice_provider") or "gtts_fallback"
    voice_ok = bool(voice_provider)
    music_ok, music_hint = _music_ok(active)
    items = [
        {
            "id": "unlock",
            "label": "Unlock this studio",
            "ok": True,
            "hint": "Bearer password accepted for this session.",
        },
        {
            "id": "keys",
            "label": "OpenRouter and YouTube keys",
            "ok": keys_ok,
            "hint": _keys_hint(openrouter, oauth, active),
        },
        {
            "id": "channel",
            "label": "Active channel",
            "ok": bool(active),
            "hint": f"Current channel: {active}" if active else "Pick or create a channel in Setup.",
        },
        {
            "id": "voice",
            "label": "Voice for the next run",
            "ok": voice_ok,
            "hint": (
                "Laptop XTTS is online."
                if infra.get("xtts_online")
                else "Laptop voice is offline; the next run will use gTTS."
            ),
        },
        {
            "id": "music",
            "label": "Background music",
            "ok": music_ok,
            "hint": music_hint,
        },
    ]
    ready = keys_ok and bool(active) and voice_ok
    return {
        "items": items,
        "ready_to_produce": ready,
        "active_channel": active,
        "voice_provider": voice_provider,
    }
