"""Start and finish YouTube OAuth for a channel using the stored client file."""

from __future__ import annotations

from typing import Any
from urllib.parse import parse_qs, urlparse

from google_auth_oauthlib.flow import Flow

from services.storage.channel_credentials import (
    ChannelCredentialError,
    put_youtube_token,
    resolve_oauth_client,
)
from services.youtube.scopes import SCOPES

_PENDING: dict[str, dict[str, Any]] = {}


def extract_code(raw: str) -> str:
    text = (raw or "").strip()
    if not text:
        raise ChannelCredentialError("authorization code required")
    if "code=" in text:
        parsed = urlparse(text)
        query = parse_qs(parsed.query)
        codes = query.get("code") or []
        if codes and codes[0]:
            return codes[0]
    return text


def _redirect_uri(client: dict[str, Any]) -> str:
    section = client.get("installed") or client.get("web") or {}
    uris = [str(u) for u in (section.get("redirect_uris") or []) if str(u).strip()]
    for uri in uris:
        if uri.startswith("http://localhost") or uri.startswith("http://127.0.0.1"):
            return uri
    if uris:
        return uris[0]
    return "http://localhost"


def build_authorization_url(channel: str) -> dict[str, str]:
    client = resolve_oauth_client(channel)
    if not client:
        raise ChannelCredentialError("Upload a Google OAuth client file before connecting YouTube")
    redirect_uri = _redirect_uri(client)
    flow = Flow.from_client_config(client, scopes=SCOPES, redirect_uri=redirect_uri)
    auth_url, state = flow.authorization_url(
        access_type="offline",
        prompt="consent",
        include_granted_scopes="true",
    )
    _PENDING[state] = {
        "channel": channel.strip().upper(),
        "redirect_uri": redirect_uri,
        "client": client,
    }
    return {"auth_url": auth_url, "state": state, "redirect_uri": redirect_uri}


def start_connect(channel: str) -> dict[str, str]:
    return build_authorization_url(channel)


def exchange_code(channel: str, code: str, state: str | None = None) -> dict[str, Any]:
    pending = _PENDING.get(state or "") if state else None
    client = (pending or {}).get("client") or resolve_oauth_client(channel)
    if not client:
        raise ChannelCredentialError("Upload a Google OAuth client file before connecting YouTube")
    redirect_uri = (pending or {}).get("redirect_uri") or _redirect_uri(client)
    flow = Flow.from_client_config(
        client,
        scopes=SCOPES,
        redirect_uri=redirect_uri,
        state=state,
    )
    flow.fetch_token(code=extract_code(code))
    creds = flow.credentials
    import json

    return json.loads(creds.to_json())


def complete_connect(channel: str, code: str, state: str | None = None) -> dict[str, Any]:
    token = exchange_code(channel, code, state)
    put_youtube_token(channel, token)
    if state:
        _PENDING.pop(state, None)
    return token
