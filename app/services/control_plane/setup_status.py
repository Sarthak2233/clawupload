from __future__ import annotations

import os
from typing import Any

from core.state import state
from services.control_plane.channel_discovery import channel_oauth_ready, resolve_active_channel
from services.control_plane.studio_status import build_studio_status
from utils.audio_options import MusicPathError, resolve_include_music, resolve_music_path


CONFIG_FIELDS: list[dict[str, Any]] = [
    # ------------------------------------------------------------------
    # Tab 1: Compute & Routing (single roof; advanced infra tucked away)
    # ------------------------------------------------------------------
    {
        "key": "compute.preset",
        "label": "Compute mode preset",
        "group": "Compute & Routing",
        "kind": "select",
        "options": ["budget_batch_runpod", "api_only_openrouter", "free_colab", "custom"],
        "scope": "global",
        "help": "One preset sets all 8 tasks. Pick custom only if you want per-task overrides.",
    },
    {
        "key": "runpod.gpu_preference",
        "label": "Preferred RunPod GPU tier",
        "group": "Compute & Routing",
        "kind": "select",
        "options": ["auto_value", "fastest", "cheapest"],
        "scope": "global",
        "help": "auto_value: RTX 5090 -> RTX 4090 -> L40S -> H100; fastest: H100 first; cheapest: RTX 4090 first.",
    },
    {
        "key": "runpod.prefer_spot",
        "label": "Prefer Spot GPUs (40-60% cheaper)",
        "group": "Compute & Routing",
        "kind": "bool",
        "scope": "global",
        "help": "Spot-safe per-clip R2 checkpointing keeps every completed clip if preempted.",
    },
    {
        "key": "runpod.max_session_usd",
        "label": "RunPod session spend cap ($)",
        "group": "Compute & Routing",
        "kind": "number",
        "min": 0.5,
        "max": 50.0,
        "step": 0.5,
        "scope": "global",
        "help": "Blocks RunPod launch over cap and auto-terminates pod if reached ($5 default).",
    },
    {
        "key": "cinema.max_movie_cost_usd",
        "label": "OpenRouter movie spend cap ($)",
        "group": "Compute & Routing",
        "kind": "number",
        "min": 0.5,
        "max": 500,
        "step": 0.5,
        "scope": "global",
        "help": "Applies only when rendering via OpenRouter API credits ($20 default).",
    },
    {
        "key": "runpod.auto_launch_pod",
        "label": "Auto-launch RunPod when queuing",
        "group": "Compute & Routing",
        "kind": "bool",
        "scope": "global",
        "help": "Keep OFF for strictly manual control (launch only when you click Launch Batch Pod).",
    },
    {
        "key": "cinema.script_model",
        "label": "Script LLM model override",
        "group": "Compute & Routing",
        "kind": "text",
        "scope": "global",
        "help": "Optional OpenRouter text model ID (blank uses google/gemini-3.1-flash-lite).",
    },
    {
        "key": "cinema.critic_model",
        "label": "Director Vision Critic model override",
        "group": "Compute & Routing",
        "kind": "text",
        "scope": "global",
        "help": "Optional OpenRouter multimodal model for post-render review (blank inherits script model).",
    },
    {
        "key": "cinema.image_model",
        "label": "Image model override (API)",
        "group": "Compute & Routing",
        "kind": "text",
        "scope": "global",
        "help": "Optional OpenRouter image model ID (blank uses google/gemini-3.1-flash-lite-image).",
    },
    {
        "key": "cinema.video_model",
        "label": "Video model override (API)",
        "group": "Compute & Routing",
        "kind": "text",
        "scope": "global",
        "help": "Optional OpenRouter video model ID (blank uses bytedance/seedance-2.5-flash).",
    },
    {
        "key": "cinema.lipsync_failover_model",
        "label": "Lip-sync failover model override (API)",
        "group": "Compute & Routing",
        "kind": "text",
        "scope": "global",
        "help": "Optional override when GPU MuseTalk is offline (happywan @ 480p / gemini-omni-1.2-flash @ 720p).",
    },
    # Advanced Infrastructure (collapsed in UI)
    {
        "key": "runpod.storage_mode",
        "label": "RunPod storage mode",
        "group": "Compute & Routing",
        "kind": "select",
        "options": ["ephemeral", "network_volume"],
        "scope": "global",
        "advanced": True,
        "help": "ephemeral = Container Disk ($0/mo idle via R2). network_volume = ~$7-$9/mo fixed.",
    },
    {
        "key": "runpod.worker_image",
        "label": "Custom RunPod worker image",
        "group": "Compute & Routing",
        "kind": "text",
        "scope": "global",
        "advanced": True,
        "help": "Docker image tag (use PyTorch cu128+ for RTX 5090). Blank uses profiles.yaml default.",
    },
    {
        "key": "runpod.auto_resume_spot",
        "label": "Auto-resume on Spot preemption",
        "group": "Compute & Routing",
        "kind": "bool",
        "scope": "global",
        "advanced": True,
        "help": "Keep OFF to notify and let you resume manually with 1 click.",
    },
    {
        "key": "runpod.r2_keep_outputs_after_sync",
        "label": "Keep outputs in R2 after local sync",
        "group": "Compute & Routing",
        "kind": "bool",
        "scope": "global",
        "advanced": True,
        "help": "Keep OFF to auto-clean R2 transit files and stay inside the 10 GB free tier ($0/mo).",
    },
    {
        "key": "runpod.max_session_minutes",
        "label": "RunPod max session duration (min)",
        "group": "Compute & Routing",
        "kind": "number",
        "min": 10,
        "max": 360,
        "step": 5,
        "scope": "global",
        "advanced": True,
        "help": "Dead-Man Switch terminates pod when wall-clock time hits this limit.",
    },
    {
        "key": "runpod.idle_timeout_sec",
        "label": "RunPod idle auto-terminate timeout (s)",
        "group": "Compute & Routing",
        "kind": "number",
        "min": 30,
        "max": 600,
        "step": 15,
        "scope": "global",
        "advanced": True,
        "help": "Seconds after queue drains before pod self-terminates (DELETE /v2/pods/{id}).",
    },
    {
        "key": "runpod.container_disk_gb",
        "label": "RunPod container disk size (GB)",
        "group": "Compute & Routing",
        "kind": "number",
        "min": 40,
        "max": 200,
        "step": 10,
        "scope": "global",
        "advanced": True,
        "help": "Temporary scratch disk for weights ($0/mo once pod terminates).",
    },
    {
        "key": "runpod.network_volume_id",
        "label": "RunPod network volume ID (optional)",
        "group": "Compute & Routing",
        "kind": "text",
        "scope": "global",
        "advanced": True,
        "help": "Only used when storage_mode = network_volume.",
    },
    {
        "key": "compute_hub.budget_mode",
        "label": "Colab budget mode",
        "group": "Compute & Routing",
        "kind": "select",
        "options": ["auto", "free", "pro"],
        "scope": "global",
        "advanced": True,
        "help": "Applies only when using Free Colab preset or routes.",
    },
    {
        "key": "compute_hub.tpu_media_policy",
        "label": "Colab TPU v5e-1 media policy",
        "group": "Compute & Routing",
        "kind": "select",
        "options": ["openrouter", "defer_to_t4"],
        "scope": "global",
        "advanced": True,
        "help": "TPU runs llm_batch only.",
    },
    {
        "key": "compute_hub.allow_free_t4_clips",
        "label": "Allow Free T4 video clips",
        "group": "Compute & Routing",
        "kind": "bool",
        "scope": "global",
        "advanced": True,
        "help": "Off by default (T4 clips take 5-30 min/clip).",
    },
    {
        "key": "compute_hub.skip_local_ai",
        "label": "Skip local AI probes",
        "group": "Compute & Routing",
        "kind": "bool",
        "scope": "global",
        "advanced": True,
        "help": "Keep ON for CPU-only laptop/VPS.",
    },
    {
        "key": "compute_hub.failover_to_openrouter",
        "label": "Auto-failover Colab to OpenRouter",
        "group": "Compute & Routing",
        "kind": "bool",
        "scope": "global",
        "advanced": True,
        "help": "Jump to OpenRouter defaults when Colab Hub is offline.",
    },
    {
        "key": "compute_hub.heartbeat_stale_sec",
        "label": "Colab heartbeat stale timeout (s)",
        "group": "Compute & Routing",
        "kind": "number",
        "min": 30,
        "max": 3600,
        "scope": "global",
        "advanced": True,
        "help": "Treat Colab as offline if heartbeat.json is older than this.",
    },
    {
        "key": "compute_hub.wait_seconds",
        "label": "Colab wait timeout when live (s)",
        "group": "Compute & Routing",
        "kind": "number",
        "min": 0,
        "max": 1800,
        "scope": "global",
        "advanced": True,
        "help": "Max seconds to wait for an active Colab session before failover.",
    },
    {
        "key": "compute_hub.hub_dir",
        "label": "Colab Drive hub folder path",
        "group": "Compute & Routing",
        "kind": "path",
        "scope": "global",
        "advanced": True,
        "help": "Local/rclone-synced path mirroring MyDrive/ai-compute-hub/.",
    },
    {
        "key": "cinema.comfyui_base_url",
        "label": "Direct ComfyUI URL (optional)",
        "group": "Compute & Routing",
        "kind": "url",
        "scope": "global",
        "advanced": True,
        "help": "Tailscale URL for an external always-on ComfyUI server.",
    },
    {
        "key": "infrastructure.redis_url",
        "label": "Redis URL",
        "group": "Compute & Routing",
        "kind": "url",
        "scope": "global",
        "advanced": True,
        "help": "Broker URL for Shorts Farmer Celery worker.",
    },
    {
        "key": "infrastructure.celery_broker_url",
        "label": "Celery broker URL",
        "group": "Compute & Routing",
        "kind": "url",
        "scope": "global",
        "advanced": True,
        "help": "Usually matches Redis URL.",
    },
    {
        "key": "scheduler.enabled",
        "label": "Global farmer master switch",
        "group": "Compute & Routing",
        "kind": "bool",
        "scope": "global",
        "advanced": True,
        "help": "Master kill-switch for all channel Shorts Farmer timers.",
    },
    # ------------------------------------------------------------------
    # Tab 2: Voice & Audio (creative controls only)
    # ------------------------------------------------------------------
    {
        "key": "voice.provider",
        "label": "Main voice engine / model",
        "group": "Voice & Audio",
        "kind": "select",
        "options_source": "voice_models",
        "scope": "channel",
        "help": "Single engine used across Shorts, Long, and Movie (syncs with Compute & Routing).",
    },
    {
        "key": "voice.openrouter_fallback_enabled",
        "label": "Use OpenRouter TTS if GPU engine is offline",
        "group": "Voice & Audio",
        "kind": "bool",
        "scope": "channel",
        "help": "Applies only when a GPU voice engine is selected and offline (drops to gTTS when off).",
    },
    {
        "key": "voice.openrouter_tts_model",
        "label": "OpenRouter fallback model",
        "group": "Voice & Audio",
        "kind": "select",
        "options_source": "openrouter_voice_models",
        "scope": "channel",
        "help": "Cheap OpenRouter TTS model used for fallback narration.",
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
        "help": "Reference WAV file for voice cloning (Qwen3-TTS / Zonos / XTTS v2).",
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
    # ------------------------------------------------------------------
    # Tab 3: Content Defaults (Shorts, Long-form, Cinema creative knobs)
    # ------------------------------------------------------------------
    {
        "key": "active_configurations.shorts.default_topics_file",
        "label": "Shorts topics file path",
        "group": "Content Defaults",
        "kind": "path",
        "scope": "channel",
        "help": "Optional override path to this channel's topics text file.",
    },
    {
        "key": "active_configurations.shorts.max_duration_seconds",
        "label": "Max Shorts duration (seconds)",
        "group": "Content Defaults",
        "kind": "number",
        "min": 15,
        "max": 180,
        "scope": "channel",
        "help": "Abort upload if final Short exceeds this cap (max 180s).",
    },
    {
        "key": "active_configurations.shorts.default_num_scenes",
        "label": "Default Shorts scenes",
        "group": "Content Defaults",
        "kind": "number",
        "min": 2,
        "max": 20,
        "scope": "channel",
        "help": "Total scenes for Shorts runs when not overridden.",
    },
    {
        "key": "active_configurations.shorts.default_num_images",
        "label": "Default Shorts still images",
        "group": "Content Defaults",
        "kind": "number",
        "min": 0,
        "max": 20,
        "scope": "channel",
        "help": "Number of still image scenes (remainder become video clips).",
    },
    {
        "key": "active_configurations.long.default_niche",
        "label": "Default long-form niche",
        "group": "Content Defaults",
        "kind": "select",
        "options_source": "niches",
        "scope": "channel",
        "help": "Niche playlist used when starting a long video.",
    },
    {
        "key": "active_configurations.long.num_scenes",
        "label": "Long video scene count",
        "group": "Content Defaults",
        "kind": "number",
        "min": 8,
        "max": 60,
        "scope": "channel",
        "help": "How many scenes a long video should plan (min 8).",
    },
    {
        "key": "active_configurations.long.num_images",
        "label": "Long video still count",
        "group": "Content Defaults",
        "kind": "number",
        "min": 4,
        "max": 60,
        "scope": "channel",
        "help": "How many of those scenes are still images (min 4).",
    },
    {
        "key": "active_configurations.long.video_clip_ratio",
        "label": "Long video clip mix",
        "group": "Content Defaults",
        "kind": "number",
        "min": 0,
        "max": 1,
        "step": 0.05,
        "scope": "channel",
        "help": "Share of scenes that become motion clips (0.0 – 1.0).",
    },
    {
        "key": "cinema.render_mode",
        "label": "Movie render mode",
        "group": "Content Defaults",
        "kind": "select",
        "options": ["hybrid", "all_video"],
        "scope": "global",
        "help": "hybrid follows shot list flags; all_video renders an I2V clip for every shot.",
    },
    {
        "key": "cinema.draft_resolution",
        "label": "Movie draft resolution",
        "group": "Content Defaults",
        "kind": "select",
        "options": ["480p", "720p"],
        "scope": "global",
        "help": "480p renders drafts ~2x faster & cheaper before final upscale.",
    },
    {
        "key": "cinema.enable_final_upscale",
        "label": "Upscale approved shots on final pass",
        "group": "Content Defaults",
        "kind": "bool",
        "scope": "global",
        "help": "Queue comfy_upscale + RIFE only after Director Critic approves the cut.",
    },
    {
        "key": "cinema.max_review_passes",
        "label": "Max Director Critic re-edit passes",
        "group": "Content Defaults",
        "kind": "number",
        "min": 0,
        "max": 5,
        "step": 1,
        "scope": "global",
        "help": "Hard outer loop cap preventing runaway re-renders (2 default).",
    },
    {
        "key": "cinema.auto_reedit_gpu",
        "label": "Auto-run GPU repair batches",
        "group": "Content Defaults",
        "kind": "bool",
        "scope": "global",
        "help": "Keep OFF so $0 FFmpeg fixes run immediately and GPU repairs wait for your approval.",
    },
    {
        "key": "cinema.require_script_approval",
        "label": "Require Story approval (Gate A)",
        "group": "Content Defaults",
        "kind": "bool",
        "scope": "global",
        "help": "Pause cinema render until Story stage is approved.",
    },
    {
        "key": "cinema.allow_t2v_fallback",
        "label": "Allow T2V fallback on I2V reject",
        "group": "Content Defaults",
        "kind": "bool",
        "scope": "global",
        "help": "Off by default: pause loudly on HTTP 400 in all_video mode instead of burning unanchored T2V credits.",
    },
    {
        "key": "cinema.use_langgraph_crew",
        "label": "Use checkpointed Cinema Crew Graph (M9)",
        "group": "Content Defaults",
        "kind": "bool",
        "scope": "global",
        "help": "Runs Cinema planning through the SQLite-checkpointed LangGraph crew graph.",
    },
    # ------------------------------------------------------------------
    # Tab 4: Uploads & Safety (channel-scoped)
    # ------------------------------------------------------------------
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
