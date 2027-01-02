"""Per-channel playlist overrides stored under output/channels/<CH>/playlists.yaml."""

from __future__ import annotations

import os
import tempfile
from copy import deepcopy
from pathlib import Path
from typing import Any

import yaml

from core.config import get_playlists_config
from services.storage.channel_credentials import channels_dir, normalize_channel

_ALLOWED_PLAYLIST_FIELDS = frozenset(
    {
        "name",
        "youtube_playlist",
        "category_id",
        "tags",
        "style",
        "title_template",
        "description_template",
        "topic_domains",
        "topic_selection_strategy",
        "default_topic_count",
        "default_duration_minutes",
    }
)


def channel_playlists_path(channel: str) -> Path:
    ch = normalize_channel(channel)
    return channels_dir() / ch / "playlists.yaml"


def _read_overrides(channel: str) -> dict[str, dict[str, dict[str, Any]]]:
    path = channel_playlists_path(channel)
    if not path.is_file():
        return {"shorts": {}, "long": {}}
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(raw, dict):
        return {"shorts": {}, "long": {}}
    raw_shorts = raw.get("shorts")
    raw_long = raw.get("long")
    shorts: dict[Any, Any] = raw_shorts if isinstance(raw_shorts, dict) else {}
    long_ov: dict[Any, Any] = raw_long if isinstance(raw_long, dict) else {}
    return {
        "shorts": {str(k).strip().upper(): dict(v) for k, v in shorts.items() if isinstance(v, dict)},
        "long": {str(k).strip().lower(): dict(v) for k, v in long_ov.items() if isinstance(v, dict)},
    }


def _atomic_write_yaml(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".pl_", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            yaml.safe_dump(payload, f, sort_keys=False, default_flow_style=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def load_channel_playlists(channel: str | None) -> dict[str, list[dict[str, Any]]]:
    """Return playlists merged with per-channel overrides (never mutates global playlists.yaml)."""
    base = get_playlists_config() or {}
    shorts = [deepcopy(p) for p in (base.get("shorts_playlists") or []) if isinstance(p, dict)]
    long_list = [deepcopy(p) for p in (base.get("long_playlists") or []) if isinstance(p, dict)]
    if not channel or not str(channel).strip():
        return {"shorts": shorts, "long": long_list}

    ov = _read_overrides(channel)
    shorts_map: dict[str, dict[str, Any]] = {}
    for p in shorts:
        key = str(p.get("channel") or "").strip().upper()
        if key:
            shorts_map[key] = p
    for key, patch in ov["shorts"].items():
        if key in shorts_map:
            shorts_map[key].update(patch)
        else:
            entry = {"channel": key, "type": "shorts", **patch}
            shorts.append(entry)
            shorts_map[key] = entry

    long_map: dict[str, dict[str, Any]] = {}
    for p in long_list:
        key = str(p.get("niche") or "").strip().lower()
        if key:
            long_map[key] = p
    for key, patch in ov["long"].items():
        if key in long_map:
            long_map[key].update(patch)
        else:
            entry = {"niche": key, "type": "long", **patch}
            long_list.append(entry)
            long_map[key] = entry

    return {"shorts": shorts, "long": long_list}


def update_channel_playlist(
    channel: str,
    kind: str,
    key: str,
    updates: dict[str, Any],
) -> dict[str, Any]:
    clean_kind = str(kind or "").strip().lower()
    if clean_kind not in ("shorts", "long"):
        raise ValueError("kind must be 'shorts' or 'long'")
    norm_key = str(key or "").strip().upper() if clean_kind == "shorts" else str(key or "").strip().lower()
    if not norm_key:
        raise ValueError("playlist key is required")

    filtered = {k: v for k, v in (updates or {}).items() if k in _ALLOWED_PLAYLIST_FIELDS}
    if not filtered:
        raise ValueError("no allowed playlist fields provided")

    ov = _read_overrides(channel)
    existing = dict(ov[clean_kind].get(norm_key) or {})
    existing.update(filtered)
    ov[clean_kind][norm_key] = existing
    _atomic_write_yaml(channel_playlists_path(channel), ov)

    merged = load_channel_playlists(channel)[clean_kind]
    id_field = "channel" if clean_kind == "shorts" else "niche"
    for item in merged:
        if str(item.get(id_field) or "").strip().upper() == norm_key.upper():
            return item
    return {id_field: norm_key, "type": clean_kind, **existing}
