"""Channel-keyed credential store with per-channel folders."""

from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_PROJECT_ROOT = Path(__file__).resolve().parents[3]
_seen_store: str | None = None
_base_openrouter: str | None = None
_applied = False
_applied_token_key: str | None = None
_applied_token_original: str | None = None
_applied_extra_env: dict[str, str | None] = {}

_ENV_KEY_RE = re.compile(r"^[A-Z][A-Z0-9_]{0,63}$")
_FORBIDDEN_ENV_KEYS = {
    "PATH",
    "PYTHONPATH",
    "PYTHONHOME",
    "LD_PRELOAD",
    "LD_LIBRARY_PATH",
    "HOME",
    "SHELL",
    "CONTROL_API_BEARER_TOKEN",
    "CONTROL_API_ALLOW_INSECURE",
    "CLAWUPLOAD_CHANNEL_SCOPE",
    "CLAWUPLOAD_CHANNELS_DIR",
    "CLAWUPLOAD_CHANNEL_CREDENTIALS_PATH",
    "CLAWUPLOAD_YOUTUBE_TOKEN_DIR",
    "CLAWUPLOAD_TOPICS_DIR",
}


class ChannelCredentialError(ValueError):
    pass


def store_path() -> Path:
    override = os.getenv("CLAWUPLOAD_CHANNEL_CREDENTIALS_PATH", "").strip()
    if override:
        return Path(override)
    return _PROJECT_ROOT / "output" / "channel_credentials.json"


def channels_dir() -> Path:
    override = os.getenv("CLAWUPLOAD_CHANNELS_DIR", "").strip()
    if override:
        return Path(override)
    return _PROJECT_ROOT / "output" / "channels"


def topics_dir() -> Path:
    override = os.getenv("CLAWUPLOAD_TOPICS_DIR", "").strip()
    if override:
        return Path(override)
    return _PROJECT_ROOT / "topics"


def channel_dir(channel: str) -> Path:
    return channels_dir() / normalize_channel(channel)


def token_file_path(channel: str) -> Path:
    override = os.getenv("CLAWUPLOAD_YOUTUBE_TOKEN_DIR", "").strip()
    root = Path(override) if override else _PROJECT_ROOT
    return root / f"youtube_token_{normalize_channel(channel)}.json"


def normalize_channel(channel: str) -> str:
    ch = (channel or "").strip().upper()
    if not ch:
        raise ChannelCredentialError("channel required")
    if not ch.replace("_", "").isalnum():
        raise ChannelCredentialError("channel must be letters, numbers, or underscore")
    return ch


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sync_base_env() -> None:
    global _seen_store, _base_openrouter, _applied
    path = str(store_path())
    if path != _seen_store:
        _restore_applied_token()
        _seen_store = path
        _applied = False
        _base_openrouter = os.environ.get("OPENROUTER_API_KEY")
    elif not _applied:
        _base_openrouter = os.environ.get("OPENROUTER_API_KEY")


def _restore_applied_token() -> None:
    global _applied_token_key, _applied_token_original
    if not _applied_token_key:
        return
    if _applied_token_original is None:
        os.environ.pop(_applied_token_key, None)
    else:
        os.environ[_applied_token_key] = _applied_token_original
    _applied_token_key = None
    _applied_token_original = None


def _restore_applied_extra_env() -> None:
    for key, original in list(_applied_extra_env.items()):
        if original is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = original
    _applied_extra_env.clear()


def load_store() -> dict[str, Any]:
    path = store_path()
    if not path.is_file():
        return {"channels": {}}
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    data.setdefault("channels", {})
    return data


def save_store(data: dict[str, Any]) -> None:
    path = store_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def get_record(channel: str) -> dict[str, Any]:
    ch = normalize_channel(channel)
    rec = (load_store().get("channels") or {}).get(ch) or {}
    return dict(rec)


def _write_record(channel: str, updates: dict[str, Any]) -> dict[str, Any]:
    ch = normalize_channel(channel)
    data = load_store()
    rec = dict((data.get("channels") or {}).get(ch) or {})
    rec.update(updates)
    rec["updated_at"] = _now()
    data.setdefault("channels", {})[ch] = rec
    save_store(data)
    return rec


def _client_section(payload: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ChannelCredentialError("OAuth client file must be a JSON object")
    section = payload.get("installed") or payload.get("web")
    if not isinstance(section, dict):
        raise ChannelCredentialError("OAuth client file must contain an installed or web client")
    if not str(section.get("client_id") or "").strip() or not str(section.get("client_secret") or "").strip():
        raise ChannelCredentialError("OAuth client file is missing client_id or client_secret")
    return payload


def _token_dict(payload: Any) -> dict[str, Any]:
    if isinstance(payload, str):
        payload = json.loads(payload)
    if not isinstance(payload, dict):
        raise ChannelCredentialError("YouTube token must be a JSON object")
    if not payload.get("refresh_token") and not payload.get("token"):
        raise ChannelCredentialError("YouTube token is missing token or refresh_token")
    return payload


def _read_json(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def _ensure_channel_dir(channel: str) -> Path:
    path = channel_dir(channel)
    path.mkdir(parents=True, exist_ok=True)
    return path


def put_oauth_client(channel: str, payload: dict[str, Any]) -> dict[str, Any]:
    client = _client_section(payload)
    folder = _ensure_channel_dir(channel)
    (folder / "client_secrets.json").write_text(json.dumps(client, indent=2), encoding="utf-8")
    return _write_record(channel, {"oauth_client": client})


def put_youtube_token(channel: str, payload: Any) -> dict[str, Any]:
    token = _token_dict(payload)
    folder = _ensure_channel_dir(channel)
    (folder / "youtube_token.json").write_text(json.dumps(token, indent=2), encoding="utf-8")
    rec = _write_record(channel, {"youtube_token": token})
    path = token_file_path(channel)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(token), encoding="utf-8")
    return rec


def put_openrouter_key(channel: str, key: str) -> dict[str, Any]:
    value = (key or "").strip()
    if not value:
        raise ChannelCredentialError("OpenRouter key required")
    folder = _ensure_channel_dir(channel)
    (folder / "openrouter.key").write_text(value, encoding="utf-8")
    return _write_record(channel, {"openrouter_api_key": value})


def _validate_env_key(key: str) -> str:
    cleaned = (key or "").strip().upper()
    if not _ENV_KEY_RE.match(cleaned):
        raise ChannelCredentialError(f"invalid env key name: {key!r}")
    if cleaned in _FORBIDDEN_ENV_KEYS:
        raise ChannelCredentialError(f"env key {cleaned!r} cannot be overridden per channel")
    return cleaned


def resolve_channel_env(channel: str) -> dict[str, str]:
    ch = normalize_channel(channel)
    data = _read_json(channel_dir(ch) / "env.json")
    if not data:
        return {}
    out: dict[str, str] = {}
    for k, v in data.items():
        if isinstance(k, str) and _ENV_KEY_RE.match(k) and k not in _FORBIDDEN_ENV_KEYS and v is not None:
            val = str(v).strip()
            if val:
                out[k] = val
    return out


def put_channel_env(channel: str, updates: dict[str, str]) -> dict[str, Any]:
    ch = normalize_channel(channel)
    if not isinstance(updates, dict) or not updates:
        raise ChannelCredentialError("env updates required")
    folder = _ensure_channel_dir(ch)
    current = resolve_channel_env(ch)
    for raw_k, raw_v in updates.items():
        key = _validate_env_key(raw_k)
        value = str(raw_v or "").strip()
        if not value:
            current.pop(key, None)
        else:
            current[key] = value
    (folder / "env.json").write_text(json.dumps(current, indent=2), encoding="utf-8")
    return _write_record(ch, {"env_keys": sorted(current.keys())})


def delete_channel_env_key(channel: str, key: str) -> dict[str, Any]:
    ch = normalize_channel(channel)
    cleaned = _validate_env_key(key)
    folder = _ensure_channel_dir(ch)
    current = resolve_channel_env(ch)
    current.pop(cleaned, None)
    (folder / "env.json").write_text(json.dumps(current, indent=2), encoding="utf-8")
    return _write_record(ch, {"env_keys": sorted(current.keys())})


def build_channel_process_env(channel: str, base_env: dict[str, str] | None = None) -> dict[str, str]:
    """Build an isolated env dict for a child subprocess running a single channel."""
    ch = normalize_channel(channel)
    migrate_channel_folder(ch)
    env = dict(os.environ if base_env is None else base_env)
    env["CLAWUPLOAD_ACTIVE_CHANNEL"] = ch
    env["CLAWUPLOAD_CHANNEL_SCOPE"] = ch
    env.pop("YOUTUBE_ACCESS_TOKEN_JSON", None)
    for k in list(env.keys()):
        if k.startswith("YOUTUBE_ACCESS_TOKEN_JSON_"):
            del env[k]
    openrouter = resolve_openrouter_key(ch)
    if openrouter:
        env["OPENROUTER_API_KEY"] = openrouter
    else:
        env.pop("OPENROUTER_API_KEY", None)
    token = resolve_youtube_token(ch)
    if token:
        env[f"YOUTUBE_ACCESS_TOKEN_JSON_{ch}"] = json.dumps(token)
    for k, v in resolve_channel_env(ch).items():
        env[k] = v
    return env


def _has_current_setup_token(channel: str) -> bool:
    ch = normalize_channel(channel)
    if os.getenv(f"YOUTUBE_ACCESS_TOKEN_JSON_{ch}"):
        return True
    return token_file_path(ch).is_file()


def resolve_oauth_client(channel: str) -> dict[str, Any] | None:
    ch = normalize_channel(channel)
    folder = channel_dir(ch)
    folder_client = _read_json(folder / "client_secrets.json")
    if folder_client and (folder_client.get("installed") or folder_client.get("web")):
        return folder_client
    rec = get_record(ch)
    client = rec.get("oauth_client")
    if isinstance(client, dict) and (client.get("installed") or client.get("web")):
        return client
    if folder.is_dir() and not _has_current_setup_token(ch):
        return None
    fallback = _PROJECT_ROOT / "client_secrets.json"
    data = _read_json(fallback)
    if data and (data.get("installed") or data.get("web")):
        return data
    return None


def _parse_token(raw: Any) -> dict[str, Any] | None:
    if not raw:
        return None
    try:
        return _token_dict(raw)
    except (ChannelCredentialError, json.JSONDecodeError, TypeError):
        return None


def resolve_youtube_token(channel: str) -> dict[str, Any] | None:
    ch = normalize_channel(channel)
    folder_token = _parse_token(_read_json(channel_dir(ch) / "youtube_token.json"))
    if folder_token:
        return folder_token
    rec = get_record(ch)
    stored = _parse_token(rec.get("youtube_token"))
    if stored:
        return stored
    env_raw = os.getenv(f"YOUTUBE_ACCESS_TOKEN_JSON_{ch}")
    env_token = _parse_token(env_raw) if env_raw else None
    if env_token:
        return env_token
    path = token_file_path(ch)
    if path.is_file():
        return _parse_token(path.read_text(encoding="utf-8"))
    return None


def resolve_openrouter_key(channel: str | None) -> str:
    _sync_base_env()
    if channel:
        key_path = channel_dir(channel) / "openrouter.key"
        if key_path.is_file():
            value = key_path.read_text(encoding="utf-8").strip()
            if value:
                return value
        rec = get_record(channel)
        key = str(rec.get("openrouter_api_key") or "").strip()
        if key:
            return key
    return str(_base_openrouter or "").strip()


def create_channel(channel: str) -> dict[str, Any]:
    ch = normalize_channel(channel)
    _ensure_channel_dir(ch)
    topics = topics_dir()
    topics.mkdir(parents=True, exist_ok=True)
    topic_file = topics / f"shorts_{ch}.txt"
    if not topic_file.exists():
        topic_file.write_text("", encoding="utf-8")
    _write_record(ch, {})
    return redacted_status(ch)


def migrate_channel_folder(channel: str) -> None:
    ch = normalize_channel(channel)
    folder = _ensure_channel_dir(ch)
    client_path = folder / "client_secrets.json"
    token_path = folder / "youtube_token.json"
    if not client_path.is_file():
        client = resolve_oauth_client(ch)
        if client:
            client_path.write_text(json.dumps(client, indent=2), encoding="utf-8")
    if not token_path.is_file():
        token = resolve_youtube_token(ch)
        if token:
            token_path.write_text(json.dumps(token, indent=2), encoding="utf-8")
    key_path = folder / "openrouter.key"
    if not key_path.is_file():
        rec = get_record(ch)
        key = str(rec.get("openrouter_api_key") or "").strip()
        if key:
            key_path.write_text(key, encoding="utf-8")


def clear_applied_channel_env() -> None:
    """Undo process-env writes from the last apply_channel_credentials call."""
    global _applied
    _restore_applied_token()
    _restore_applied_extra_env()
    if _base_openrouter is None:
        os.environ.pop("OPENROUTER_API_KEY", None)
    else:
        os.environ["OPENROUTER_API_KEY"] = _base_openrouter
    _applied = False


def apply_channel_credentials(channel: str) -> None:
    """Load one channel's keys into process env without leaking another channel's record."""
    global _applied, _applied_token_key, _applied_token_original
    _sync_base_env()
    ch = normalize_channel(channel)
    migrate_channel_folder(ch)
    os.environ["CLAWUPLOAD_ACTIVE_CHANNEL"] = ch
    openrouter = resolve_openrouter_key(ch)
    if openrouter:
        os.environ["OPENROUTER_API_KEY"] = openrouter
    elif _base_openrouter:
        os.environ["OPENROUTER_API_KEY"] = _base_openrouter
    else:
        os.environ.pop("OPENROUTER_API_KEY", None)
    _restore_applied_token()
    _restore_applied_extra_env()
    token = resolve_youtube_token(ch)
    if token:
        key = f"YOUTUBE_ACCESS_TOKEN_JSON_{ch}"
        _applied_token_key = key
        _applied_token_original = os.environ.get(key)
        os.environ[key] = json.dumps(token)
    for k, v in resolve_channel_env(ch).items():
        _applied_extra_env[k] = os.environ.get(k)
        os.environ[k] = v
    _applied = True


def redacted_status(channel: str) -> dict[str, Any]:
    ch = normalize_channel(channel)
    rec = get_record(ch)
    token = resolve_youtube_token(ch)
    client = resolve_oauth_client(ch)
    extra_keys = sorted(resolve_channel_env(ch).keys())
    return {
        "channel": ch,
        "oauth_client_present": bool(client),
        "youtube_token_present": bool(token),
        "youtube_refreshable": bool(token and token.get("refresh_token")),
        "openrouter_present": bool(resolve_openrouter_key(ch)),
        "env_keys": extra_keys,
        "updated_at": rec.get("updated_at"),
    }


def stored_channels() -> list[str]:
    found = set((load_store().get("channels") or {}).keys())
    root = channels_dir()
    if root.is_dir():
        for path in root.iterdir():
            if path.is_dir():
                found.add(path.name.upper())
    return sorted(found)
