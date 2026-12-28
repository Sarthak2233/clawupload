import json
import os
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

from core.logger import get_logger
from services.youtube.scopes import SCOPES, scopes_for_credentials

logger = get_logger(__name__)

_PROJECT_ROOT = Path(__file__).resolve().parents[3]
_CLIENT_SECRETS_PATH = _PROJECT_ROOT / "client_secrets.json"
_DEFAULT_TOKEN_FILE = _PROJECT_ROOT / "youtube_token.json"


class YouTubeAuthError(Exception):
    """Raised when YouTube OAuth credentials cannot be loaded or refreshed."""


def _strip_quotes(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
        return value[1:-1]
    return value


def _parse_token_payload(raw: str) -> dict:
    """Parse authorized-user JSON from env or file contents."""
    raw = _strip_quotes(raw.strip())
    if not raw:
        raise YouTubeAuthError("YouTube token payload is empty.")

    if raw.startswith("{"):
        try:
            info = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise YouTubeAuthError(
                "YOUTUBE_ACCESS_TOKEN / YOUTUBE_ACCESS_TOKEN_JSON must be valid JSON "
                "with keys: token, refresh_token, client_id, client_secret, token_uri, scopes."
            ) from exc
    elif raw.startswith("ya29."):
        client_id = os.getenv("YOUTUBE_CLIENT_ID")
        client_secret = os.getenv("YOUTUBE_CLIENT_SECRET")
        if not client_id or not client_secret:
            raise YouTubeAuthError(
                "Raw access token detected (ya29...). Provide full OAuth JSON via "
                "YOUTUBE_ACCESS_TOKEN_JSON or set YOUTUBE_CLIENT_ID and YOUTUBE_CLIENT_SECRET "
                "together with a refresh_token in JSON format."
            )
        info = {
            "token": raw,
            "refresh_token": os.getenv("YOUTUBE_REFRESH_TOKEN"),
            "token_uri": "https://oauth2.googleapis.com/token",
            "client_id": client_id,
            "client_secret": client_secret,
            "scopes": SCOPES,
        }
    else:
        raise YouTubeAuthError(
            "Unrecognized YouTube credential format. Expected JSON object or ya29 access token."
        )

    if "token" not in info and "access_token" in info:
        info["token"] = info["access_token"]

    if not info.get("token"):
        raise YouTubeAuthError("YouTube credential JSON is missing 'token'.")

    return info


def _read_token_file(path: str) -> dict:
    token_path = Path(path).expanduser()
    if not token_path.is_file():
        raise YouTubeAuthError(f"YouTube token file not found: {token_path}")
    return _parse_token_payload(token_path.read_text(encoding="utf-8"))


def get_available_env_channels() -> list[str]:
    """Discover available channel names from YOUTUBE_ACCESS_TOKEN_JSON_<CHANNEL> and DEVELOPER_API_KEY_YOUTUBE_<CHANNEL>."""
    channels: set[str] = set()
    for key in os.environ:
        if key.startswith("YOUTUBE_ACCESS_TOKEN_JSON_"):
            suffix = key[len("YOUTUBE_ACCESS_TOKEN_JSON_"):].strip()
            if suffix:
                channels.add(suffix)
        elif key.startswith("DEVELOPER_API_KEY_YOUTUBE_"):
            suffix = key[len("DEVELOPER_API_KEY_YOUTUBE_"):].strip()
            if suffix:
                channels.add(suffix)
    return sorted(channels)


def _load_token_from_env(channel: str | None = None) -> dict | None:
    target_channel = channel or os.getenv("CLAWUPLOAD_ACTIVE_CHANNEL")
    if target_channel:
        target_channel = target_channel.strip().upper()
        env_name = f"YOUTUBE_ACCESS_TOKEN_JSON_{target_channel}"
        raw = os.getenv(env_name)
        if not raw:
            # Strict mode: no fallback to un-suffixed YOUTUBE_ACCESS_TOKEN_JSON
            return None
        logger.debug("Loading YouTube credentials from %s", env_name)
        info = _parse_token_payload(raw)
        dev_key = os.getenv(f"DEVELOPER_API_KEY_YOUTUBE_{target_channel}")
        if dev_key:
            info["developer_api_key"] = dev_key
        return info

    for env_name in ("YOUTUBE_ACCESS_TOKEN_JSON", "YOUTUBE_ACCESS_TOKEN"):
        raw = os.getenv(env_name)
        if raw:
            logger.debug("Loading YouTube credentials from %s", env_name)
            info = _parse_token_payload(raw)
            dev_key = os.getenv("DEVELOPER_API_KEY_YOUTUBE")
            if dev_key:
                info["developer_api_key"] = dev_key
            return info
    return None



def _load_token_from_file_env(channel: str | None = None) -> dict | None:
    target_channel = channel or os.getenv("CLAWUPLOAD_ACTIVE_CHANNEL")
    if target_channel:
        target_channel = target_channel.strip().upper()
        env_name = f"YOUTUBE_TOKEN_FILE_{target_channel}"
        file_path = os.getenv(env_name)
        if file_path:
            logger.debug("Loading YouTube credentials from %s", env_name)
            return _read_token_file(file_path)
        channel_file = _DEFAULT_TOKEN_FILE.parent / f"youtube_token_{target_channel}.json"
        if channel_file.is_file():
            logger.debug("Loading YouTube credentials from %s", channel_file)
            return _read_token_file(str(channel_file))
        # Strict mode: no fallback to un-suffixed YOUTUBE_TOKEN_FILE / youtube_token.json
        return None

    file_path = os.getenv("YOUTUBE_TOKEN_FILE")
    if file_path:
        logger.debug("Loading YouTube credentials from YOUTUBE_TOKEN_FILE")
        return _read_token_file(file_path)
    if _DEFAULT_TOKEN_FILE.is_file():
        logger.debug("Loading YouTube credentials from %s", _DEFAULT_TOKEN_FILE)
        return _read_token_file(str(_DEFAULT_TOKEN_FILE))
    return None


def _scopes_for_credentials(info: dict) -> list[str]:
    """Back-compat alias for scopes_for_credentials."""
    return scopes_for_credentials(info)


def _credentials_from_info(info: dict) -> Credentials:
    scopes = scopes_for_credentials(info)
    logger.debug("Using YouTube OAuth scopes: %s", scopes)
    return Credentials.from_authorized_user_info(info, scopes)


def _persist_channel_token(channel: str | None, creds: Credentials) -> None:
    if not channel:
        return
    try:
        from services.storage.channel_credentials import put_youtube_token

        put_youtube_token(channel, json.loads(creds.to_json()))
    except Exception as exc:
        logger.debug("Could not persist refreshed YouTube token for %s: %s", channel, exc)


def _refresh_if_needed(creds: Credentials) -> tuple[Credentials, bool]:
    if creds.valid:
        return creds, False
    if creds.expired and creds.refresh_token:
        logger.info("Refreshing expired YouTube OAuth token …")
        creds.refresh(Request())
        return creds, True
    if creds.expired:
        raise YouTubeAuthError(
            "YouTube access token expired and no refresh_token is available. "
            "Re-run OAuth setup and save full token JSON to YOUTUBE_ACCESS_TOKEN_JSON."
        )
    return creds, False


def validate_youtube_auth_config(channel: str | None = None) -> None:
    """
    Validate that YouTube upload credentials are configured.
    Call at startup before running expensive pipeline steps.
    """
    if _load_token_from_env(channel) or _load_token_from_file_env(channel):
        return
    if _CLIENT_SECRETS_PATH.is_file():
        return
    raise YouTubeAuthError(
        "YouTube upload credentials not configured. Set one of:\n"
        "  - YOUTUBE_ACCESS_TOKEN_JSON_<CHANNEL> (full OAuth JSON — recommended)\n"
        "  - YOUTUBE_TOKEN_FILE or youtube_token.json at project root\n"
        "  - client_secrets.json for interactive OAuth setup\n"
        "Note: DEVELOPER_API_KEY_YOUTUBE_<CHANNEL> / API keys cannot upload videos; OAuth is required."
    )


def get_credentials(channel: str | None = None) -> Credentials:
    """
    Build YouTube API credentials.

    Priority:
    1. YOUTUBE_ACCESS_TOKEN_JSON_<CHANNEL> or YOUTUBE_ACCESS_TOKEN_JSON (JSON string)
    2. YOUTUBE_TOKEN_FILE or youtube_token.json at project root
    3. client_secrets.json + interactive OAuth flow (local setup only)
    """
    target_channel = channel or os.getenv("CLAWUPLOAD_ACTIVE_CHANNEL")
    if target_channel:
        target_channel = target_channel.strip().upper()
    try:
        from services.control_plane.channel_discovery import apply_runtime_credentials

        apply_runtime_credentials(target_channel)
    except Exception:
        pass
    info = None
    if target_channel:
        try:
            from services.storage.channel_credentials import resolve_youtube_token

            info = resolve_youtube_token(target_channel)
        except Exception:
            info = None
    info = info or _load_token_from_env(channel) or _load_token_from_file_env(channel)
    if info:
        try:
            creds = _credentials_from_info(info)
            creds, refreshed = _refresh_if_needed(creds)
            if refreshed and creds.refresh_token:
                _persist_channel_token(target_channel, creds)
            return creds
        except Exception as exc:
            logger.error("Failed to load YouTube credentials: %s", exc)
            raise YouTubeAuthError(str(exc)) from exc

    if not _CLIENT_SECRETS_PATH.is_file():
        raise YouTubeAuthError(
            f"client_secrets.json not found at {_CLIENT_SECRETS_PATH}. "
            "Set YOUTUBE_ACCESS_TOKEN_JSON or provide client_secrets.json."
        )

    logger.info("Starting interactive OAuth flow (local setup) …")
    flow = InstalledAppFlow.from_client_secrets_file(str(_CLIENT_SECRETS_PATH), SCOPES)
    creds = flow.run_local_server(port=0)
    target_channel = channel or os.getenv("CLAWUPLOAD_ACTIVE_CHANNEL")
    if target_channel:
        target_channel = target_channel.strip().upper()
        token_out = _DEFAULT_TOKEN_FILE.parent / f"youtube_token_{target_channel}.json"
        env_key = f"YOUTUBE_ACCESS_TOKEN_JSON_{target_channel}"
    else:
        token_out = _DEFAULT_TOKEN_FILE
        env_key = "YOUTUBE_ACCESS_TOKEN_JSON"
    token_out.write_text(creds.to_json(), encoding="utf-8")
    logger.info("Saved OAuth token to %s — copy contents to %s or place in output/channels/<CH>/youtube_token.json.", token_out, env_key)
    return creds
