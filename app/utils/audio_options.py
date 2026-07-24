"""Resolve background-music options from CLI / env / StudioState."""

from __future__ import annotations

from typing import Any


def _parse_bool(value: Any) -> bool | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in {"1", "true", "yes", "on"}:
        return True
    if text in {"0", "false", "no", "off"}:
        return False
    return None


def resolve_include_music(
    *,
    cli_music: bool | None = None,
    env_value: str | None = None,
    state_value: Any = None,
    default: bool = True,
) -> bool:
    """CLI > env CLAWUPLOAD_INCLUDE_MUSIC > StudioState > default."""
    if cli_music is not None:
        return bool(cli_music)
    env_parsed = _parse_bool(env_value)
    if env_parsed is not None:
        return env_parsed
    state_parsed = _parse_bool(state_value)
    if state_parsed is not None:
        return state_parsed
    return default


def resolve_music_path(
    *,
    cli_path: str | None = None,
    env_path: str | None = None,
    state_path: str | None = None,
) -> str | None:
    """CLI > env CLAWUPLOAD_INCLUDE_MUSIC_PATH > StudioState audio.music_path."""
    for candidate in (cli_path, env_path, state_path):
        if candidate and str(candidate).strip():
            return str(candidate).strip()
    return None
