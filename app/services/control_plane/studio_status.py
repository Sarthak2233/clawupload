from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

from core.state import state
from services.audio.voice_generator import _check_xtts_service
from services.compute_hub.client import ComputeHubClient, skip_local_ai
from services.control_plane.effective_config import (
    resolve_effective_voice_provider,
    resolve_setting_with_source,
)

_VIDEO_EXTS = {".mp4", ".mov", ".webm", ".mkv"}


def _count_csv_rows(paths: list[Path]) -> int:
    total = 0
    for p in paths:
        try:
            with p.open("r", encoding="utf-8", errors="ignore", newline="") as f:
                reader = csv.DictReader(f)
                total += sum(1 for row in reader if (row.get("topic_hash") or row.get("video_id") or "").strip())
        except OSError:
            continue
    return total


def _count_activity(output_root: Path | None = None) -> tuple[int, int]:
    root = output_root or Path("output")
    shorts_dir = root / "shorts"
    long_dir = root / "long"
    local_shorts = (
        sum(1 for p in shorts_dir.iterdir() if p.is_file() and p.suffix.lower() in _VIDEO_EXTS)
        if shorts_dir.is_dir()
        else 0
    )
    local_long = (
        sum(1 for p in long_dir.iterdir() if p.is_file() and p.suffix.lower() in _VIDEO_EXTS)
        if long_dir.is_dir()
        else 0
    )
    short_csvs = [
        p
        for p in sorted(root.glob("topics_processed_*.csv"))
        if not p.name.startswith("topics_processed_long_")
    ]
    long_csvs = sorted(root.glob("topics_processed_long_*.csv"))
    return max(local_shorts, _count_csv_rows(short_csvs)), max(local_long, _count_csv_rows(long_csvs))


def build_studio_status(channel: str | None = None) -> dict[str, Any]:
    """JSON status for Control API and client Status screen."""
    redis_url, _ = resolve_setting_with_source("infrastructure.redis_url", channel)
    redis_ok = False
    try:
        import redis

        r = redis.from_url(str(redis_url), socket_timeout=2)
        r.ping()
        redis_ok = True
    except Exception:
        redis_ok = False

    hub_client = ComputeHubClient()
    hub_summary = hub_client.status_summary()

    local_ai_skipped = skip_local_ai()
    xtts_url, _ = resolve_setting_with_source("voice.xtts_service_url", channel)
    xtts_url_str = str(xtts_url or "")
    xtts_ok = False if local_ai_skipped else (_check_xtts_service(xtts_url_str) if xtts_url_str else False)
    effective_voice = resolve_effective_voice_provider(channel, xtts_online=xtts_ok)

    paused, _ = resolve_setting_with_source("runtime_overrides.pause_all_uploads", channel)
    max_uploads, _ = resolve_setting_with_source("runtime_overrides.max_uploads_per_run", channel)

    shorts_count, long_count = _count_activity()

    return {
        "runtime": {
            "pause_all_uploads": bool(paused),
            "max_uploads_per_run": int(max_uploads or 1),
            "scheduler_enabled": state.get("scheduler.enabled"),
        },
        "infra": {
            "redis_url": redis_url,
            "redis_online": redis_ok,
            "xtts_service_url": xtts_url_str,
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
