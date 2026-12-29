from __future__ import annotations

import os
from typing import Any

from core.state import state

from services.audio.voice_generator import _check_xtts_service
from services.compute_hub.client import (
    ComputeHubClient,
    heartbeat_supports_task,
    should_route_to_hub,
    skip_local_ai,
    tts_engine,
)


def build_studio_status() -> dict[str, Any]:
    """JSON status for Control API and client Status screen."""
    redis_url = state.get("infrastructure.redis_url")
    redis_ok = False
    try:
        import redis

        r = redis.from_url(redis_url, socket_timeout=2)
        r.ping()
        redis_ok = True
    except Exception:
        redis_ok = False

    hub_client = ComputeHubClient()
    hub_summary = hub_client.status_summary()
    hb = hub_client.read_heartbeat()
    hub_tts_ok = False
    if hb.online and should_route_to_hub("tts_batch"):
        hub_tts_ok, _ = heartbeat_supports_task(hb, "tts_batch")

    local_ai_skipped = skip_local_ai()
    xtts_url = state.get("voice.xtts_service_url") or os.getenv("XTTS_SERVICE_URL", "")
    xtts_ok = False if local_ai_skipped else (_check_xtts_service(xtts_url) if xtts_url else False)
    if hub_tts_ok:
        effective_voice = f"colab_hub_{tts_engine()}"
    elif xtts_ok:
        effective_voice = "xtts"
    else:
        effective_voice = "gtts_fallback"

    shorts_count = len(os.listdir("output/shorts")) if os.path.exists("output/shorts") else 0
    long_count = len(os.listdir("output/long")) if os.path.exists("output/long") else 0

    return {
        "runtime": {
            "pause_all_uploads": state.get("runtime_overrides.pause_all_uploads"),
            "max_uploads_per_run": state.get("runtime_overrides.max_uploads_per_run"),
            "scheduler_enabled": state.get("scheduler.enabled"),
        },
        "infra": {
            "redis_url": redis_url,
            "redis_online": redis_ok,
            "xtts_service_url": xtts_url,
            "xtts_online": xtts_ok,
            "effective_voice_provider": effective_voice,
            "skip_local_ai": local_ai_skipped,
            "colab_hub": hub_summary,
        },
        "activity": {
            "generated_shorts": shorts_count,
            "generated_long": long_count,
        },
    }
