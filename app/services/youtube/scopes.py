"""Supported YouTube OAuth scopes and token-scope intersection."""

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube",
    "https://www.googleapis.com/auth/youtube.force-ssl",
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/youtube.channel-memberships.creator",
    "https://www.googleapis.com/auth/youtube.download",
    "https://www.googleapis.com/auth/youtube.third-party-link.creator",
    "https://www.googleapis.com/auth/youtubepartner-channel-audit",
    "https://www.googleapis.com/auth/youtubepartner",
]

def scopes_for_credentials(info: dict) -> list[str]:
    """
    Prefer scopes from the token JSON, intersected with the supported whitelist.
    Falls back to SCOPES when the token has none of the allowed scopes.
    """
    token_scopes = info.get("scopes") or []
    if isinstance(token_scopes, str):
        token_scopes = token_scopes.split()
    allowed = set(SCOPES)
    chosen = [s for s in token_scopes if s in allowed]
    return chosen or list(SCOPES)
