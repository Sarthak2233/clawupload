import os
from functools import lru_cache
from typing import Any

import yaml

_CONFIGS_DIR = os.path.join(os.path.dirname(__file__), "..", "configs")


def _configs_dir() -> str:
    return os.path.abspath(_CONFIGS_DIR)


def load_config(name: str) -> Any:
    """Load and return the parsed YAML for configs/{name}.yaml."""
    path = os.path.join(_configs_dir(), f"{name}.yaml")
    if not os.path.isfile(path):
        raise FileNotFoundError(f"Config file not found: {path}")
    with open(path, "r") as f:
        return yaml.safe_load(f)


@lru_cache(maxsize=None)
def _cached_config(name: str) -> Any:
    return load_config(name)


def get_playlists_config() -> dict:
    return _cached_config("playlists")


def get_pipelines_config() -> dict:
    return _cached_config("pipelines")


def get_styles_config() -> dict:
    return _cached_config("styles")


def get_prompts_config() -> dict:
    return _cached_config("prompts")


def get_shorts_pipeline_config() -> dict:
    return get_pipelines_config().get("shorts_rss", {})


def get_long_pipeline_config() -> dict:
    return get_pipelines_config().get("long_idea", {})


# ─────────────────────────────────────────────────────────────────────────────
# PLAYLIST PROFILE SELECTORS
# ─────────────────────────────────────────────────────────────────────────────


def get_shorts_playlists() -> list[dict]:
    """Return all shorts playlist profiles."""
    cfg = get_playlists_config()
    return cfg.get("shorts_playlists", [])


def get_long_playlists() -> list[dict]:
    """Return all long-form playlist profiles."""
    cfg = get_playlists_config()
    return cfg.get("long_playlists", [])


def get_playlists_by_type(playlist_type: str) -> list[dict]:
    """Return playlist profiles by type ('shorts' or 'long')."""
    if playlist_type == "shorts":
        return get_shorts_playlists()
    elif playlist_type == "long":
        return get_long_playlists()
    return []


def get_playlist_for_domain(domain: str) -> dict | None:
    """
    Find a shorts playlist profile matching the given domain.
    Used for RSS-based Shorts to route by article domain.
    """
    for playlist in get_shorts_playlists():
        if playlist.get("domain") == domain:
            return playlist
    return None


def get_playlist_for_niche(niche: str) -> dict | None:
    """
    Find a long-form playlist profile matching the given niche.
    Used for topic_generator driven long-form content.
    """
    for playlist in get_long_playlists():
        if playlist.get("niche") == niche:
            return playlist
    return None


def get_default_shorts_profile() -> dict:
    """Return the default shorts profile for fallback."""
    cfg = get_playlists_config()
    defaults = cfg.get("defaults", {})
    return defaults.get("shorts", {
        "category_id": "24",
        "tags": ["Shorts", "Viral", "Trending"],
        "style": "viral_fast",
        "title_template": "{topic} #Shorts #Viral",
        "description_template": "{script}\n\n#Shorts #Viral #Trending #AI",
    })


def get_default_long_profile() -> dict:
    """Return the default long-form profile for fallback."""
    cfg = get_playlists_config()
    defaults = cfg.get("defaults", {})
    return defaults.get("long", {
        "category_id": "27",
        "tags": ["Documentary", "Mind Bending", "Philosophy"],
        "style": "documentary",
        "title_template": "{topic} | Documentary",
        "description_template": "{script_excerpt}\n\n#Documentary #AI",
        "niche": "philosophy",
        "topic_selection_strategy": "first",
        "default_topic_count": 5,
        "default_duration_minutes": 5,
    })


def get_all_shorts_domains() -> list[str]:
    """Return all configured shorts domains."""
    return [p.get("domain") for p in get_shorts_playlists() if p.get("domain")]


def get_all_long_niches() -> list[str]:
    """Return all configured long-form niches."""
    return [p.get("niche") for p in get_long_playlists() if p.get("niche")]


def resolve_playlist_profile(
    playlist_type: str,
    domain: str | None = None,
    niche: str | None = None,
) -> dict:
    """
    Resolve a complete playlist profile for routing.
    
    For shorts: uses domain to find matching profile, falls back to default.
    For long: uses niche to find matching profile, falls back to default.
    """
    if playlist_type == "shorts":
        if domain:
            profile = get_playlist_for_domain(domain)
            if profile:
                return profile
        return get_default_shorts_profile()
    
    elif playlist_type == "long":
        if niche:
            profile = get_playlist_for_niche(niche)
            if profile:
                return profile
        return get_default_long_profile()
    
    return {}


def merge_playlist_with_pipeline_config(
    playlist_profile: dict,
    pipeline_config: dict,
) -> dict:
    """
    Merge playlist profile with pipeline config.
    Pipeline config provides technical settings, playlist provides routing/metadata.
    Playlist profile takes precedence for overlapping keys.
    """
    merged = {**pipeline_config}
    
    if playlist_profile.get("style"):
        merged["default_style"] = playlist_profile["style"]
    
    merged["playlist_profile"] = playlist_profile
    return merged


def validate_env(*, require_youtube: bool = True) -> None:
    """Raise EnvironmentError if required environment variables are missing."""
    from services.youtube.auth import YouTubeAuthError, validate_youtube_auth_config
    
    missing = []
    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not api_key or api_key == "your_openrouter_api_key_here":
        missing.append("OPENROUTER_API_KEY")

    if missing:
        raise EnvironmentError(
            f"Missing required environment variables: {', '.join(missing)}. "
            "Please configure your .env file."
        )

    if require_youtube:
        try:
            validate_youtube_auth_config()
        except YouTubeAuthError as exc:
            raise EnvironmentError(str(exc)) from exc
