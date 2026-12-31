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
        "label": "Main voice engine / model",
        "group": "Voice & Audio",
        "kind": "select",
        "options_source": "voice_models",
        "scope": "channel",
        "help": "Whatever you select runs as the main voice engine across Shorts, Long, and Movie.",
    },
    {
        "key": "voice.openrouter_fallback_enabled",
        "label": "Use OpenRouter TTS if Colab is offline",
        "group": "Voice & Audio",
        "kind": "bool",
        "scope": "channel",
        "help": "Applies only when a Colab Hub engine is main and Colab is offline/fails (drops to gTTS when off).",
    },
    {
        "key": "voice.openrouter_tts_model",
        "label": "OpenRouter fallback model",
        "group": "Voice & Audio",
        "kind": "select",
        "options_source": "openrouter_voice_models",
        "scope": "channel",
        "help": "Cheap OpenRouter TTS model used when Colab Hub is offline or turned off.",
    },
    {
        "key": "voice.openrouter_voice",
        "label": "Default OpenRouter voice ID",
        "group": "Voice & Audio",
        "kind": "text",
        "scope": "channel",
        "help": "Optional preset voice name for narration when using OpenRouter TTS.",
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
        "key": "voice.speaker_wav",
        "label": "Speaker sample file",
        "group": "Voice & Audio",
        "kind": "path",
        "scope": "channel",
        "help": "Reference WAV file for Colab Hub voice cloning (Qwen3-TTS / Zonos / XTTS v2).",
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
        "label": "Dry run (Movie / Control API only)",
        "group": "Uploads & Safety",
        "kind": "bool",
        "scope": "channel",
        "help": "Movie / Control API only. Shorts & Long ignore dry_run — use 'Pause uploads' to keep those local.",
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
        "options": ["placeholder", "colab_hub", "openrouter", "comfyui"],
        "scope": "global",
        "help": "Colab batch hub (OpenRouter fallback), OpenRouter, placeholder, or ComfyUI.",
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
        "help": "Optional OpenRouter video model ID (blank uses bytedance/seedance-2.5-flash).",
    },
    {
        "key": "cinema.render_mode",
        "label": "Movie render mode",
        "group": "Cinema & Models",
        "kind": "select",
        "options": ["hybrid", "all_video"],
        "scope": "global",
        "help": "hybrid follows shot list flags; all_video renders an I2V clip for every shot.",
    },
    {
        "key": "cinema.max_movie_cost_usd",
        "label": "Max movie spend cap (USD)",
        "group": "Cinema & Models",
        "kind": "number",
        "min": 0.5,
        "max": 500,
        "step": 0.5,
        "scope": "global",
        "help": "Hard pre-run and per-shot cap protecting OpenRouter credits ($20 default).",
    },
    {
        "key": "cinema.allow_t2v_fallback",
        "label": "Allow T2V fallback on I2V reject",
        "group": "Cinema & Models",
        "kind": "bool",
        "scope": "global",
        "help": "Off by default: pause loudly on HTTP 400 in all_video mode instead of burning unanchored T2V credits.",
    },
    {
        "key": "cinema.lipsync_failover_model",
        "label": "Lip-sync failover model override",
        "group": "Cinema & Models",
        "kind": "text",
        "scope": "global",
        "help": "Optional override when T4 MuseTalk is offline (blank picks happywan @ 480p / gemini-omni-1.2-flash @ 720p).",
    },
    {
        "key": "cinema.use_langgraph_crew",
        "label": "Use checkpointed Cinema Crew Graph (M9)",
        "group": "Cinema & Models",
        "kind": "bool",
        "scope": "global",
        "help": "When enabled, Cinema planning runs through the SQLite-checkpointed LangGraph crew graph (cast reconciliation + continuity supervisor).",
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
    # Colab Compute Hub (global)
    {
        "key": "compute_hub.enabled",
        "label": "Use Colab Compute Hub first",
        "group": "Compute Hub (Colab)",
        "kind": "bool",
        "scope": "global",
        "help": "Check Google Drive batch hub outputs before falling back to OpenRouter.",
    },
    {
        "key": "compute_hub.skip_local_ai",
        "label": "Skip local AI probes",
        "group": "Compute Hub (Colab)",
        "kind": "bool",
        "scope": "global",
        "help": "Do not probe local XTTS/Ollama/ComfyUI; use Colab hub or OpenRouter + gTTS.",
    },
    {
        "key": "compute_hub.failover_to_openrouter",
        "label": "Auto-failover to OpenRouter",
        "group": "Compute Hub (Colab)",
        "kind": "bool",
        "scope": "global",
        "help": "Jump directly to budget OpenRouter defaults when Colab hub is offline, unsupported, failed, or timed out.",
    },
    {
        "key": "compute_hub.budget_mode",
        "label": "Colab budget mode",
        "group": "Compute Hub (Colab)",
        "kind": "select",
        "options": ["auto", "free", "pro"],
        "scope": "global",
        "help": "auto matches live Colab hardware; free keeps T4 clips opt-in; pro unlocks L4/A100 14B video workflows.",
    },
    {
        "key": "compute_hub.tpu_media_policy",
        "label": "TPU v5e-1 media policy",
        "group": "Compute Hub (Colab)",
        "kind": "select",
        "options": ["openrouter", "defer_to_t4"],
        "scope": "global",
        "help": "TPU runs llm_batch only. Choose openrouter for instant failover or defer_to_t4 to queue media for your next Free T4 session.",
    },
    {
        "key": "compute_hub.allow_free_t4_clips",
        "label": "Allow Free T4 video clips",
        "group": "Compute Hub (Colab)",
        "kind": "bool",
        "scope": "global",
        "help": "Off by default (T4 clips take 5-30 min/clip). Turn on only for overnight batches.",
    },
    {
        "key": "compute_hub.route.llm",
        "label": "Route LLM to Colab Hub",
        "group": "Compute Hub (Colab)",
        "kind": "bool",
        "scope": "global",
        "help": "On: try Colab Hub (GPU Ollama or TPU v5e-1) first. Off: OpenRouter direct.",
    },
    {
        "key": "compute_hub.route.image",
        "label": "Route Images to Colab Hub",
        "group": "Compute Hub (Colab)",
        "kind": "bool",
        "scope": "global",
        "help": "On: try Colab Hub (SDXL-Lightning / FLUX) first. Off: OpenRouter direct.",
    },
    {
        "key": "compute_hub.route.video",
        "label": "Route Video Clips to Colab Hub",
        "group": "Compute Hub (Colab)",
        "kind": "bool",
        "scope": "global",
        "help": "On: try Colab Hub (LTX-2B / Wan 14B) first. Off: OpenRouter direct.",
    },
    {
        "key": "compute_hub.route.voice",
        "label": "Route Voice/TTS to Colab Hub",
        "group": "Compute Hub (Colab)",
        "kind": "bool",
        "scope": "global",
        "help": "When a Colab Hub engine is selected in Voice & Audio: ON tries Colab first, OFF jumps to fallback. Ignored if OpenRouter or gTTS is your main engine.",
    },
    {
        "key": "compute_hub.route.transcribe",
        "label": "Route Whisper to Colab Hub",
        "group": "Compute Hub (Colab)",
        "kind": "bool",
        "scope": "global",
        "help": "On: route transcription jobs to Colab GPU Hub when online.",
    },
    {
        "key": "compute_hub.route.lipsync",
        "label": "Route Lip-Sync (MuseTalk) to Colab Hub",
        "group": "Compute Hub (Colab)",
        "kind": "bool",
        "scope": "global",
        "help": "On: run free T4 MuseTalk post-pass on talking close-ups; if offline, auto-reroute within $ cap.",
    },
    {
        "key": "compute_hub.heartbeat_stale_sec",
        "label": "Hub heartbeat stale timeout (s)",
        "group": "Compute Hub (Colab)",
        "kind": "number",
        "min": 30,
        "max": 3600,
        "scope": "global",
        "help": "Treat Colab as offline if heartbeat.json is older than this.",
    },
    {
        "key": "compute_hub.wait_seconds",
        "label": "Hub wait timeout when live (s)",
        "group": "Compute Hub (Colab)",
        "kind": "number",
        "min": 0,
        "max": 1800,
        "scope": "global",
        "help": "Max seconds to wait for an active Colab session before failover.",
    },
    {
        "key": "compute_hub.hub_dir",
        "label": "Compute hub folder path",
        "group": "Compute Hub (Colab)",
        "kind": "path",
        "scope": "global",
        "help": "Local/rclone-synced path mirroring MyDrive/ai-compute-hub/.",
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
    active = (channel or resolve_active_channel() or "").strip().upper() or None
    status = build_studio_status(active)
    infra = status.get("infra") or {}
    from services.storage.channel_credentials import resolve_openrouter_key

    openrouter = bool(resolve_openrouter_key(active))
    oauth = channel_oauth_ready(active) if active else False
    keys_ok = openrouter and oauth
    voice_info = infra.get("voice") or {}
    voice_provider = str(infra.get("effective_voice_provider") or voice_info.get("effective_voice_provider") or "gtts")
    voice_ok = bool(voice_provider)
    music_ok, music_hint = _music_ok(active)
    if voice_provider.startswith("colab_hub:"):
        voice_hint = f"Using Colab Hub voice ({voice_provider.removeprefix('colab_hub:')})."
    elif voice_provider.startswith("openrouter:"):
        voice_hint = f"Using OpenRouter TTS ({voice_provider.removeprefix('openrouter:')})."
    else:
        voice_hint = "Using free CPU gTTS."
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
            "hint": voice_hint,
        },
        {
            "id": "music",
            "label": "Background music (optional)",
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
