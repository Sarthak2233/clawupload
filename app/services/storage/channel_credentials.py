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
_base_runpod: str | None = None
_base_r2: dict[str, str] = {}
_applied = False
_applied_token_key: str | None = None
_applied_token_original: str | None = None
_applied_extra_env: dict[str, str | None] = {}

_R2_ENV_MAP: dict[str, str] = {
    "endpoint": "R2_ENDPOINT",
    "bucket": "R2_BUCKET",
    "access_key_id": "R2_ACCESS_KEY_ID",
    "secret_access_key": "R2_SECRET_ACCESS_KEY",
}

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
    global _seen_store, _base_openrouter, _base_runpod, _base_r2, _applied
    path = str(store_path())
    if path != _seen_store:
        _restore_applied_token()
        _seen_store = path
        _applied = False
        _base_openrouter = os.environ.get("OPENROUTER_API_KEY")
        _base_runpod = os.environ.get("RUNPOD_API_KEY")
        _base_r2 = {f: os.environ.get(ek, "") for f, ek in _R2_ENV_MAP.items()}
    elif not _applied:
        _base_openrouter = os.environ.get("OPENROUTER_API_KEY")
        _base_runpod = os.environ.get("RUNPOD_API_KEY")
        _base_r2 = {f: os.environ.get(ek, "") for f, ek in _R2_ENV_MAP.items()}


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


def _write_secret_json_0600(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
        os.chmod(path, 0o600)
    except Exception:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass
        raise


def _read_runpod_r2(channel: str) -> dict[str, Any]:
    return _read_json(channel_dir(normalize_channel(channel)) / "runpod_r2.json") or {}


def put_runpod_key(channel: str, api_key: str) -> dict[str, Any]:
    ch = normalize_channel(channel)
    value = (api_key or "").strip()
    if not value:
        raise ChannelCredentialError("RunPod API key required")
    data = _read_runpod_r2(ch)
    data["runpod_api_key"] = value
    _write_secret_json_0600(channel_dir(ch) / "runpod_r2.json", data)
    return _write_record(ch, {"runpod_present": True})


def delete_runpod_key(channel: str) -> dict[str, Any]:
    ch = normalize_channel(channel)
    path = channel_dir(ch) / "runpod_r2.json"
    data = _read_runpod_r2(ch)
    data.pop("runpod_api_key", None)
    if data:
        _write_secret_json_0600(path, data)
    elif path.is_file():
        path.unlink()
    return _write_record(ch, {"runpod_present": False})


def put_r2_credentials(
    channel: str,
    *,
    endpoint: str,
    bucket: str,
    access_key_id: str,
    secret_access_key: str,
) -> dict[str, Any]:
    ch = normalize_channel(channel)
    ep = (endpoint or "").strip()
    bk = (bucket or "").strip()
    ak = (access_key_id or "").strip()
    sk = (secret_access_key or "").strip()
    if not (ep and bk and ak and sk):
        raise ChannelCredentialError("endpoint, bucket, access_key_id, and secret_access_key are all required")
    data = _read_runpod_r2(ch)
    data["r2"] = {
        "endpoint": ep,
        "bucket": bk,
        "access_key_id": ak,
        "secret_access_key": sk,
    }
    _write_secret_json_0600(channel_dir(ch) / "runpod_r2.json", data)
    return _write_record(ch, {"r2_bucket": bk})


def delete_r2_credentials(channel: str) -> dict[str, Any]:
    ch = normalize_channel(channel)
    path = channel_dir(ch) / "runpod_r2.json"
    data = _read_runpod_r2(ch)
    data.pop("r2", None)
    if data:
        _write_secret_json_0600(path, data)
    elif path.is_file():
        path.unlink()
    return _write_record(ch, {"r2_bucket": ""})


def resolve_runpod_api_key(channel: str | None) -> str:
    """Resolve RunPod API key: channel runpod_r2.json -> channel env.json -> global .env."""
    _sync_base_env()
    if channel:
        ch = normalize_channel(channel)
        stored = str(_read_runpod_r2(ch).get("runpod_api_key") or "").strip()
        if stored:
            return stored
        env_override = str(resolve_channel_env(ch).get("RUNPOD_API_KEY") or "").strip()
        if env_override:
            return env_override
    return str(_base_runpod or "").strip()


def resolve_runpod_source(channel: str | None) -> str:
    _sync_base_env()
    if channel:
        ch = normalize_channel(channel)
        if str(_read_runpod_r2(ch).get("runpod_api_key") or "").strip():
            return "channel"
        if str(resolve_channel_env(ch).get("RUNPOD_API_KEY") or "").strip():
            return "channel"
    return "env" if str(_base_runpod or "").strip() else "unset"


def resolve_r2_config(channel: str | None) -> dict[str, str]:
    """Per-field R2 config resolution: channel runpod_r2.json -> channel env.json -> global .env."""
    _sync_base_env()
    ch_r2: dict[str, Any] = {}
    ch_env: dict[str, str] = {}
    if channel:
        ch = normalize_channel(channel)
        raw_r2 = _read_runpod_r2(ch).get("r2")
        ch_r2 = raw_r2 if isinstance(raw_r2, dict) else {}
        ch_env = resolve_channel_env(ch)
    out: dict[str, str] = {}
    for field, env_key in _R2_ENV_MAP.items():
        val = str(ch_r2.get(field) or ch_env.get(env_key) or _base_r2.get(field) or "").strip()
        out[field] = val
    return out


def resolve_r2_source(channel: str | None) -> str:
    _sync_base_env()
    if channel:
        ch = normalize_channel(channel)
        raw_r2 = _read_runpod_r2(ch).get("r2")
        if isinstance(raw_r2, dict) and all(str(raw_r2.get(f) or "").strip() for f in _R2_ENV_MAP):
            return "channel"
        ch_env = resolve_channel_env(ch)
        if all(str(ch_env.get(ek) or "").strip() for ek in _R2_ENV_MAP.values()):
            return "channel"
    if all(str(_base_r2.get(f) or "").strip() for f in _R2_ENV_MAP):
        return "env"
    cfg = resolve_r2_config(channel)
    if all(cfg.get(f) for f in _R2_ENV_MAP):
        return "channel"
    return "unset"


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
    rp_key = resolve_runpod_api_key(ch)
    if rp_key:
        env["RUNPOD_API_KEY"] = rp_key
    else:
        env.pop("RUNPOD_API_KEY", None)
    r2_cfg = resolve_r2_config(ch)
    for field, env_key in _R2_ENV_MAP.items():
        if r2_cfg.get(field):
            env[env_key] = r2_cfg[field]
        else:
            env.pop(env_key, None)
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
    global _applied, _seen_store, _base_openrouter, _base_runpod, _base_r2
    _restore_applied_token()
    _restore_applied_extra_env()
    if _applied:
        if _base_openrouter is None:
            os.environ.pop("OPENROUTER_API_KEY", None)
        else:
            os.environ["OPENROUTER_API_KEY"] = _base_openrouter
        if _base_runpod is None:
            os.environ.pop("RUNPOD_API_KEY", None)
        else:
            os.environ["RUNPOD_API_KEY"] = _base_runpod
        for field, env_key in _R2_ENV_MAP.items():
            base_val = _base_r2.get(field, "")
            if base_val:
                os.environ[env_key] = base_val
            else:
                os.environ.pop(env_key, None)
        _applied = False
    _seen_store = None
    _base_openrouter = None
    _base_runpod = None
    _base_r2 = {}


def apply_channel_credentials(channel: str) -> None:
    """Load one channel's keys into process env without leaking another channel's record."""
    global _applied, _applied_token_key, _applied_token_original
    _sync_base_env()
    ch = normalize_channel(channel)
    migrate_channel_folder(ch)
    openrouter = resolve_openrouter_key(ch)
    rp_key = resolve_runpod_api_key(ch)
    r2_cfg = resolve_r2_config(ch)
    os.environ["CLAWUPLOAD_ACTIVE_CHANNEL"] = ch
    if openrouter:
        os.environ["OPENROUTER_API_KEY"] = openrouter
    elif _base_openrouter:
        os.environ["OPENROUTER_API_KEY"] = _base_openrouter
    else:
        os.environ.pop("OPENROUTER_API_KEY", None)
    if rp_key:
        os.environ["RUNPOD_API_KEY"] = rp_key
    elif _base_runpod:
        os.environ["RUNPOD_API_KEY"] = _base_runpod
    else:
        os.environ.pop("RUNPOD_API_KEY", None)
    for field, env_key in _R2_ENV_MAP.items():
        if r2_cfg.get(field):
            os.environ[env_key] = r2_cfg[field]
        elif _base_r2.get(field):
            os.environ[env_key] = _base_r2[field]
        else:
            os.environ.pop(env_key, None)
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
    from urllib.parse import urlparse

    ch = normalize_channel(channel)
    rec = get_record(ch)
    token = resolve_youtube_token(ch)
    client = resolve_oauth_client(ch)
    extra_keys = sorted(resolve_channel_env(ch).keys())
    r2 = resolve_r2_config(ch)
    r2_configured = all(bool(r2.get(f)) for f in _R2_ENV_MAP)
    ep_host = ""
    if r2.get("endpoint"):
        try:
            ep_host = urlparse(r2["endpoint"]).hostname or ""
        except Exception:
            ep_host = ""
    return {
        "channel": ch,
        "oauth_client_present": bool(client),
        "youtube_token_present": bool(token),
        "youtube_refreshable": bool(token and token.get("refresh_token")),
        "openrouter_present": bool(resolve_openrouter_key(ch)),
        "runpod_present": bool(resolve_runpod_api_key(ch)),
        "runpod_source": resolve_runpod_source(ch),
        "r2_configured": r2_configured,
        "r2_source": resolve_r2_source(ch),
        "r2_bucket": r2.get("bucket", ""),
        "r2_endpoint_host": ep_host,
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
