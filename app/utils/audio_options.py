"""Resolve background-music options from CLI / env / StudioState."""

from __future__ import annotations

import os
from typing import Any

from core.constants import MUSIC_BASE_DIR


class MusicPathError(ValueError):
    """Raised when an explicit music path is outside the allowed root or missing."""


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


def allowed_music_root() -> str:
    """Absolute allowed root for explicit background-music files."""
    return os.path.realpath(MUSIC_BASE_DIR)


def enforce_music_path(path: str) -> str:
    """
    Require path to exist under MUSIC_BASE_DIR (assets/music).

    Relative paths are resolved against the music root first.
    Raises MusicPathError if outside the root or not a file.
    """
    raw = str(path).strip()
    if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in {'"', "'"}:
        raw = raw[1:-1].strip()
    if not raw:
        raise MusicPathError(
            "Music path is empty. Set --music-file or CLAWUPLOAD_INCLUDE_MUSIC_PATH "
            f"to a file under {allowed_music_root()}."
        )

    root = allowed_music_root()
    if os.path.isabs(raw):
        resolved = os.path.realpath(raw)
    else:
        resolved = os.path.realpath(os.path.join(root, raw))

    if resolved != root and not resolved.startswith(root + os.sep):
        raise MusicPathError(
            f"Music path must be under {root}. Got: {path!r}. "
            "Use --music-file or CLAWUPLOAD_INCLUDE_MUSIC_PATH with a path "
            "inside assets/music (Docker: /app/assets/music)."
        )
    if not os.path.isfile(resolved):
        raise MusicPathError(
            f"Music file not found: {resolved}. "
            f"Place the track under {root} or fix CLAWUPLOAD_INCLUDE_MUSIC_PATH / --music-file."
        )
    return resolved


def resolve_music_path(
    *,
    cli_path: str | None = None,
    env_path: str | None = None,
    state_path: str | None = None,
    enforce: bool = True,
) -> str | None:
    """
    CLI > env CLAWUPLOAD_INCLUDE_MUSIC_PATH > StudioState audio.music_path.

    When a path is set and enforce=True, returns an absolute path under
    MUSIC_BASE_DIR or raises MusicPathError.
    """
    chosen: str | None = None
    for candidate in (cli_path, env_path, state_path):
        if candidate and str(candidate).strip():
            chosen = str(candidate).strip()
            break
    if chosen is None:
        return None
    if enforce:
        return enforce_music_path(chosen)
    return chosen
