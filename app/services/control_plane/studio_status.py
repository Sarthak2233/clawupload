from __future__ import annotations

import os
from typing import Any

from core.state import state

from services.audio.voice_generator import _check_xtts_service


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

    xtts_url = state.get("voice.xtts_service_url") or os.getenv("XTTS_SERVICE_URL", "")
    xtts_ok = _check_xtts_service(xtts_url) if xtts_url else False
    effective_voice = "xtts" if xtts_ok else "gtts_fallback"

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
        },
        "activity": {
            "generated_shorts": shorts_count,
            "generated_long": long_count,
        },
    }