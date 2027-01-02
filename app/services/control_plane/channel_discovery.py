from __future__ import annotations

import os
from pathlib import Path

from core.state import state
from services.storage.channel_credentials import (
    apply_channel_credentials,
    resolve_youtube_token,
    stored_channels,
)
from services.youtube.auth import get_available_env_channels

_PROJECT_ROOT = Path(__file__).resolve().parents[3]


def channel_token_path(channel: str) -> Path:
    ch = (channel or "").strip().upper()
    return _PROJECT_ROOT / f"youtube_token_{ch}.json"


def iter_channel_token_files() -> list[Path]:
    return sorted(_PROJECT_ROOT.glob("youtube_token_*.json"))


def _channel_from_token_file(path: Path) -> str | None:
    stem = path.stem
    prefix = "youtube_token_"
    if not stem.startswith(prefix):
        return None
    suffix = stem[len(prefix) :].strip()
    return suffix.upper() if suffix else None


def discover_channels() -> list[str]:
    """Discover channels from per-channel folders, .env suffixes, and root token files."""
    found = set(get_available_env_channels())
    found.update(stored_channels())
    for path in iter_channel_token_files():
        channel = _channel_from_token_file(path)
        if channel:
            found.add(channel)
    return sorted(found)


def channel_oauth_ready(channel: str) -> bool:
    ch = (channel or "").strip().upper()
    if not ch:
        return False
    if resolve_youtube_token(ch):
        return True
    if os.getenv(f"YOUTUBE_ACCESS_TOKEN_JSON_{ch}"):
        return True
    token_file = os.getenv(f"YOUTUBE_TOKEN_FILE_{ch}")
    if token_file and Path(token_file).expanduser().is_file():
        return True
    return channel_token_path(ch).is_file()


def resolve_active_channel() -> str | None:
    """Studio active_channel_id, then env, then discovered channel, then legacy default."""
    explicit = state.get("active_configurations.active_channel_id") or os.getenv(
        "CLAWUPLOAD_ACTIVE_CHANNEL"
    )
    if explicit and str(explicit).strip():
        return str(explicit).strip().upper()

    discovered = discover_channels()
    for channel in discovered:
        if channel_oauth_ready(channel):
            return channel
    if discovered:
        return discovered[0]
    default = str(state.get("active_configurations.shorts.default_channel") or "").strip().upper()
    return default or None


def apply_runtime_credentials(channel: str | None = None) -> None:
    """Load the active channel's folder credentials (with legacy .env/root fallback)."""
    active = (channel or resolve_active_channel() or "").strip().upper()
    if active:
        apply_channel_credentials(active)
