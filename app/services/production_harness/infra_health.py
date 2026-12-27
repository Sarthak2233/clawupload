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


def openrouter_configured() -> bool:
    key = os.getenv("OPENROUTER_API_KEY", "")
    return bool(key) and "your_openrouter" not in key.lower()