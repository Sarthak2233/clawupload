from __future__ import annotations

import os

import requests


def check_comfyui(base_url: str, *, timeout: float = 2.0) -> bool:
    if not base_url:
        return False
    url = base_url.rstrip("/") + "/system_stats"
    try:
        r = requests.get(url, timeout=timeout)
        return r.ok
    except requests.RequestException:
        return False


def openrouter_configured(channel: str | None = None) -> bool:
    try:
        from services.storage.channel_credentials import resolve_openrouter_key

        if resolve_openrouter_key(channel):
            return True
    except Exception:
        pass
    key = os.getenv("OPENROUTER_API_KEY", "")
    return bool(key) and "your_openrouter" not in key.lower()


def check_colab_hub(hub_dir: str | None = None, *, stale_sec: int | None = None) -> dict[str, object]:
    """Read-only heartbeat + queue summary for the zero-tunnel Colab Batch Compute Hub."""
    from services.compute_hub.client import ComputeHubClient

    return ComputeHubClient(hub_dir=hub_dir, heartbeat_stale_sec=stale_sec).status_summary()