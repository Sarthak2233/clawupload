"""Unified Compute & Routing presets and legacy compatibility compiler."""

from __future__ import annotations

import os
from typing import Any

TASK_ORDER: list[str] = [
    "llm",
    "critic",
    "image",
    "video",
    "voice",
    "lipsync",
    "transcribe",
    "repair",
]

TASK_META: dict[str, dict[str, Any]] = {
    "llm": {
        "label": "Text LLM (Scripts, Titles, Casting)",
        "hint": "Keep on OpenRouter — never boot a GPU for text.",
        "options": ["openrouter", "colab_hub"],
        "fallback_options": ["none"],
    },
    "critic": {
        "label": "Director Vision Critic (Movies)",
        "hint": "Inspects rendered frames while GPU is OFF ($0/hr).",
        "options": ["openrouter", "local"],
        "fallback_options": ["local", "none"],
    },
    "image": {
        "label": "Images / Stills / Canon Packs",
        "hint": "FLUX.1-schnell batch on RunPod, or quick API.",
        "options": ["runpod", "colab_hub", "openrouter"],
        "fallback_options": ["openrouter", "none"],
    },
    "video": {
        "label": "Video Clips (Draft & Final)",
        "hint": "Wan 2.2 14B 4-step on RunPod (~95% cheaper than API).",
        "options": ["runpod", "colab_hub", "openrouter"],
        "fallback_options": ["openrouter", "none"],
    },
    "voice": {
        "label": "Voice / Narration (All Cast)",
        "hint": "Single consistent engine voices every character.",
        "options": ["runpod", "colab_hub", "openrouter", "gtts"],
        "fallback_options": ["openrouter", "gtts", "none"],
    },
    "lipsync": {
        "label": "Lip-Sync (Movies Close-Ups)",
        "hint": "MuseTalk on GPU, or happywan / gemini-omni failover.",
        "options": ["runpod", "colab_hub", "openrouter", "off"],
        "fallback_options": ["openrouter", "none"],
    },
    "transcribe": {
        "label": "Transcribe / Subtitles (Whisper)",
        "hint": "faster-whisper large-v3-turbo in seconds per batch.",
        "options": ["runpod", "colab_hub", "local"],
        "fallback_options": ["local", "none"],
    },
    "repair": {
        "label": "ComfyUI Repairs / Upscale / RIFE",
        "hint": "Runs only on dirty shots after Director Critic review.",
        "options": ["runpod", "off"],
        "fallback_options": ["none"],
    },
}

_PRESETS: dict[str, dict[str, Any]] = {
    "budget_batch_runpod": {
        "label": "Budget Batch (RunPod)",
        "summary": "Text & Critic on OpenRouter · Media/Voice/Lip-Sync/Repairs on Ephemeral RunPod ($0 idle).",
        "compute_provider": "runpod",
        "routes": {
            "llm": {"primary": "openrouter", "fallback": "none"},
            "critic": {"primary": "openrouter", "fallback": "local"},
            "image": {"primary": "runpod", "fallback": "openrouter"},
            "video": {"primary": "runpod", "fallback": "openrouter"},
            "voice": {"primary": "runpod", "fallback": "openrouter"},
            "lipsync": {"primary": "runpod", "fallback": "openrouter"},
            "transcribe": {"primary": "runpod", "fallback": "local"},
            "repair": {"primary": "runpod", "fallback": "none"},
        },
    },
    "api_only_openrouter": {
        "label": "API Only (OpenRouter)",
        "summary": "Zero GPU setup — ideal for single Shorts and 90s pilot tests.",
        "compute_provider": "openrouter",
        "routes": {
            "llm": {"primary": "openrouter", "fallback": "none"},
            "critic": {"primary": "openrouter", "fallback": "local"},
            "image": {"primary": "openrouter", "fallback": "none"},
            "video": {"primary": "openrouter", "fallback": "none"},
            "voice": {"primary": "openrouter", "fallback": "gtts"},
            "lipsync": {"primary": "openrouter", "fallback": "none"},
            "transcribe": {"primary": "local", "fallback": "none"},
            "repair": {"primary": "off", "fallback": "none"},
        },
    },
    "free_colab": {
        "label": "Free Colab Hub",
        "summary": "Drive mailbox to Free T4/TPU with OpenRouter/gTTS failover.",
        "compute_provider": "colab_hub",
        "routes": {
            "llm": {"primary": "openrouter", "fallback": "none"},
            "critic": {"primary": "openrouter", "fallback": "local"},
            "image": {"primary": "colab_hub", "fallback": "openrouter"},
            "video": {"primary": "colab_hub", "fallback": "openrouter"},
            "voice": {"primary": "colab_hub", "fallback": "openrouter"},
            "lipsync": {"primary": "colab_hub", "fallback": "openrouter"},
            "transcribe": {"primary": "colab_hub", "fallback": "local"},
            "repair": {"primary": "off", "fallback": "none"},
        },
    },
}

PRESET_NAMES: list[str] = [*_PRESETS.keys(), "custom"]


def preset_routes(name: str) -> dict[str, dict[str, str]]:
    base = _PRESETS.get(name) or _PRESETS["budget_batch_runpod"]
    return {k: dict(base["routes"][k]) for k in TASK_ORDER}


def preset_catalog() -> list[dict[str, Any]]:
    out = [
        {"id": key, "label": meta["label"], "summary": meta["summary"], "routes": preset_routes(key)}
        for key, meta in _PRESETS.items()
    ]
    out.append(
        {
            "id": "custom",
            "label": "Custom",
            "summary": "Mix any provider per task row (e.g., Stills on OpenRouter, Video on RunPod).",
            "routes": preset_routes("budget_batch_runpod"),
        }
    )
    return out


def compile_effective_routing(raw_state: dict[str, Any] | None = None) -> dict[str, Any]:
    """Resolve unified compute.preset + compute.routes into legacy-compatible fields."""
    st = raw_state or {}
    raw_compute = st.get("compute")
    compute: dict[str, Any] = raw_compute if isinstance(raw_compute, dict) else {}
    preset = str(compute.get("preset") or "budget_batch_runpod").strip().lower()
    if preset not in PRESET_NAMES:
        preset = "budget_batch_runpod"

    base_routes = preset_routes("budget_batch_runpod" if preset == "custom" else preset)
    if preset == "custom":
        raw_routes_obj = compute.get("routes")
        raw_routes: dict[str, Any] = raw_routes_obj if isinstance(raw_routes_obj, dict) else {}
        for task in TASK_ORDER:
            entry = raw_routes.get(task)
            if isinstance(entry, dict):
                if entry.get("primary"):
                    base_routes[task]["primary"] = str(entry["primary"]).strip().lower()
                if entry.get("fallback"):
                    base_routes[task]["fallback"] = str(entry["fallback"]).strip().lower()

    env_provider = os.getenv("CLAWUPLOAD_COMPUTE_PROVIDER", "").strip().lower()
    env_overridden = False
    if env_provider in ("runpod", "colab_hub", "openrouter"):
        provider = env_provider
        env_overridden = True
    elif preset == "custom":
        vid_p = base_routes["video"]["primary"]
        provider = vid_p if vid_p in ("runpod", "colab_hub", "openrouter") else "runpod"
    else:
        provider = str(_PRESETS[preset]["compute_provider"])

    colab_any = any(base_routes[t]["primary"] == "colab_hub" for t in ("llm", "image", "video", "voice", "lipsync", "transcribe"))
    if env_overridden and provider != "colab_hub":
        colab_any = False

    img_p = base_routes["image"]["primary"]
    env_backend = os.getenv("CLAWUPLOAD_CINEMA_VISUAL_BACKEND", "").strip().lower()
    if env_backend in ("placeholder", "colab_hub", "openrouter", "comfyui"):
        legacy_visual = env_backend
        env_overridden = True
    elif colab_any and img_p == "colab_hub":
        legacy_visual = "colab_hub"
    else:
        # RunPod batches run via R2 producer bridge; direct in-process visual calls use OpenRouter.
        legacy_visual = "openrouter"

    legacy = {
        "compute_provider": provider,
        "compute_hub.enabled": colab_any,
        "compute_hub.route.llm": base_routes["llm"]["primary"] == "colab_hub",
        "compute_hub.route.image": base_routes["image"]["primary"] == "colab_hub",
        "compute_hub.route.video": base_routes["video"]["primary"] == "colab_hub",
        "compute_hub.route.voice": base_routes["voice"]["primary"] == "colab_hub",
        "compute_hub.route.lipsync": base_routes["lipsync"]["primary"] == "colab_hub",
        "compute_hub.route.transcribe": base_routes["transcribe"]["primary"] == "colab_hub",
        "cinema.visual_backend": legacy_visual,
    }
    return {
        "preset": preset,
        "compute_provider": provider,
        "env_overridden": env_overridden,
        "routes": base_routes,
        "task_meta": TASK_META,
        "presets": preset_catalog(),
        "legacy": legacy,
    }
