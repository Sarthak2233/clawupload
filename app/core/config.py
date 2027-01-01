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
    """Back-compat alias for get_shorts_idea_pipeline_config."""
    return get_shorts_idea_pipeline_config()


def get_shorts_idea_pipeline_config() -> dict:
    cfg = get_pipelines_config()
    return cfg.get("shorts_idea") or cfg.get("shorts_rss", {})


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


def _scoped_playlists_override(kind: str, key: str) -> dict | None:
    """Apply output/channels/<CH>/playlists.yaml override when CLAWUPLOAD_CHANNEL_SCOPE is set."""
    scoped = os.getenv("CLAWUPLOAD_CHANNEL_SCOPE", "").strip().upper()
    if not scoped:
        return None
    override_path = os.path.join(
        os.getenv("CLAWUPLOAD_CHANNELS_DIR", "").strip() or os.path.join("output", "channels"),
        scoped,
        "playlists.yaml",
    )
    if not os.path.isfile(override_path):
        return None
    try:
        with open(override_path, "r", encoding="utf-8") as f:
            raw = yaml.safe_load(f) or {}
        bucket = raw.get(kind) if isinstance(raw, dict) else None
        if isinstance(bucket, dict):
            norm = key.strip().upper() if kind == "shorts" else key.strip().lower()
            hit = bucket.get(norm)
            if isinstance(hit, dict):
                return hit
    except Exception:
        return None
    return None


def get_playlist_for_channel(channel: str) -> dict | None:
    """
    Find a shorts playlist profile matching the given channel.
    Channel names are compared case-insensitively (stored uppercase).
    If missing, auto-registers a new channel profile.
    """
    if not channel:
        return None
    cleaned = channel.strip().upper()
    base: dict | None = None
    for playlist in get_shorts_playlists():
        if str(playlist.get("channel", "")).strip().upper() == cleaned:
            base = dict(playlist)
            break
    if base is None:
        base = dict(register_new_channel(cleaned))
    ov = _scoped_playlists_override("shorts", cleaned)
    if ov:
        base.update(ov)
    return base


def get_playlist_for_domain(domain: str) -> dict | None:
    """Legacy alias: treat domain as channel for older call sites."""
    return get_playlist_for_channel(domain)


def register_new_channel(channel: str) -> dict:
    """
    Dynamically register a new shorts channel/playlist profile,
    append it to playlists.yaml, clear cache, and return the profile.
    """
    cleaned = (channel or "").strip().upper() or "GENERAL"
    display_name = cleaned.replace("_", " ").title() + " Shorts"

    new_profile = {
        "name": display_name,
        "type": "shorts",
        "channel": cleaned,
        "youtube_playlist": display_name,
        "category_id": "24",
        "tags": ["Shorts", "Viral", cleaned.title()],
        "style": "viral_fast",
        "pipeline": "shorts_idea",
        "topics_file": f"topics/shorts_{cleaned}.txt",
        "title_template": "{topic} #Shorts #Viral",
        "description_template": "{script}\n\n#Shorts #Viral #Trending #AI",
    }

    path = os.path.join(_configs_dir(), "playlists.yaml")
    try:
        if os.path.isfile(path):
            with open(path, "r") as f:
                cfg = yaml.safe_load(f) or {}
        else:
            cfg = {}

        if "shorts_playlists" not in cfg:
            cfg["shorts_playlists"] = []

        for p in cfg["shorts_playlists"]:
            if str(p.get("channel", "")).strip().upper() == cleaned:
                return p

        cfg["shorts_playlists"].append(new_profile)

        with open(path, "w") as f:
            f.write("# Auto-generated and updated playlist routing profiles\n")
            yaml.safe_dump(cfg, f, sort_keys=False, default_flow_style=False)

        _cached_config.cache_clear()
    except Exception as exc:
        from core.logger import get_logger
        get_logger(__name__).error("Failed to dynamically register channel '%s': %s", cleaned, exc)

    return new_profile


def register_new_niche(niche: str) -> dict:
    """
    Dynamically register a new long-form niche/playlist profile,
    append it to playlists.yaml, clear cache, and return the profile.
    """
    # Format a friendly display name (e.g., "what_if" -> "What If")
    display_name = niche.replace("_", " ").replace("-", " ").strip().title()
    if not display_name:
        display_name = "Untitled Niche"

    new_profile = {
        "name": display_name,
        "type": "long",
        "niche": niche,
        "youtube_playlist": display_name,
        "category_id": "27",  # Education fallback
        "tags": [display_name, "Documentary", "AI"],
        "style": "documentary",
        "pipeline": "long_idea",
        "title_template": f"{{topic}} | {display_name}",
        "description_template": f"{{script_excerpt}}\n\n#{display_name.replace(' ', '')} #Documentary",
        "topic_domains": [niche],
        "topic_selection_strategy": "first",
        "default_topic_count": 5,
        "default_duration_minutes": 5,
    }

    path = os.path.join(_configs_dir(), "playlists.yaml")
    try:
        if os.path.isfile(path):
            with open(path, "r") as f:
                cfg = yaml.safe_load(f) or {}
        else:
            cfg = {}

        if "long_playlists" not in cfg:
            cfg["long_playlists"] = []

        # Double check existence to prevent duplicates
        for p in cfg["long_playlists"]:
            if p.get("niche") == niche:
                return p

        cfg["long_playlists"].append(new_profile)

        # Write back to file
        with open(path, "w") as f:
            f.write("# Auto-generated and updated playlist routing profiles\n")
            yaml.safe_dump(cfg, f, sort_keys=False, default_flow_style=False)

        # Clear the lru config cache
        _cached_config.cache_clear()

    except Exception as exc:
        from core.logger import get_logger
        get_logger(__name__).error("Failed to dynamically register niche '%s': %s", niche, exc)

    return new_profile


def get_playlist_for_niche(niche: str) -> dict | None:
    """
    Find a long-form playlist profile matching the given niche.
    Used for topic_generator driven long-form content.
    If the niche does not exist, automatically registers it.
    """
    if not niche:
        return None
    cleaned_niche = niche.strip().lower()
    base: dict | None = None
    for playlist in get_long_playlists():
        if playlist.get("niche") == cleaned_niche:
            base = dict(playlist)
            break
    if base is None:
        base = dict(register_new_niche(cleaned_niche))
    ov = _scoped_playlists_override("long", cleaned_niche)
    if ov:
        base.update(ov)
    return base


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


def get_all_shorts_channels() -> list[str]:
    """Return all configured shorts channels."""
    return [
        str(p.get("channel")).strip().upper()
        for p in get_shorts_playlists()
        if p.get("channel")
    ]


def get_all_shorts_domains() -> list[str]:
    """Legacy alias for get_all_shorts_channels."""
    return get_all_shorts_channels()


def get_all_long_niches() -> list[str]:
    """Return all configured long-form niches."""
    return [str(p.get("niche")) for p in get_long_playlists() if p.get("niche")]


def resolve_playlist_profile(
    playlist_type: str,
    domain: str | None = None,
    niche: str | None = None,
    channel: str | None = None,
) -> dict:
    """
    Resolve a complete playlist profile for routing.

    For shorts: uses channel (or legacy domain) to find matching profile.
    For long: uses niche to find matching profile.
    """
    if playlist_type == "shorts":
        target = channel or domain
        if target:
            profile = get_playlist_for_channel(target)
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


def get_movie_pipeline_config(profile: str) -> dict:
    cfg = get_pipelines_config()
    key = profile if profile in cfg else "movie_16x9"
    return cfg.get(key, {})


def get_movie_playlists() -> list[dict]:
    return get_playlists_config().get("movie_playlists", [])


def get_playlist_for_universe(universe_id: str) -> dict | None:
    for p in get_movie_playlists():
        if p.get("universe") == universe_id:
            return p
    return None


def resolve_model_setting(
    env_key: str,
    state_key: str,
    yaml_key: str,
    fallback: str,
    *,
    prefer_budget: bool = False,
) -> str:
    """Resolve an OpenRouter model ID dynamically: env > StudioState > YAML > fallback."""
    env_val = os.getenv(env_key, "").strip()
    if env_val:
        return env_val
    try:
        from core.state import state

        st_val = str(state.get(state_key) or "").strip()
        if st_val:
            return st_val
    except Exception:
        pass
    try:
        caps = load_config("model_capabilities") or {}
        if prefer_budget:
            budget_val = str((caps.get("budget_defaults") or {}).get(yaml_key) or "").strip()
            if budget_val:
                return budget_val
        default_val = str((caps.get("defaults") or {}).get(yaml_key) or "").strip()
        if default_val:
            return default_val
    except Exception:
        pass
    return fallback


_ALLOWED_PLAYLIST_FIELDS = {
    "name",
    "youtube_playlist",
    "category_id",
    "tags",
    "music_mood",
    "hashtags",
    "style",
    "topics_file",
    "title_template",
    "description_template",
    "topic_selection_strategy",
    "default_topic_count",
    "default_duration_minutes",
}


def update_playlist_profile(playlist_type: str, key: str, updates: dict[str, Any]) -> dict:
    """Safely update a shorts (by channel) or long (by niche) entry in playlists.yaml."""
    import tempfile

    kind = (playlist_type or "").strip().lower()
    if kind not in ("shorts", "long"):
        raise ValueError("playlist_type must be 'shorts' or 'long'")
    list_key = "shorts_playlists" if kind == "shorts" else "long_playlists"
    match_field = "channel" if kind == "shorts" else "niche"
    target = key.strip().upper() if kind == "shorts" else key.strip().lower()
    if not target:
        raise ValueError(f"{match_field} key required")

    filtered: dict[str, Any] = {}
    for k, v in (updates or {}).items():
        if k not in _ALLOWED_PLAYLIST_FIELDS:
            raise ValueError(f"field {k!r} cannot be edited on playlist profile")
        filtered[k] = v

    path = os.path.join(_configs_dir(), "playlists.yaml")
    if os.path.isfile(path):
        with open(path, "r", encoding="utf-8") as f:
            cfg = yaml.safe_load(f) or {}
    else:
        cfg = {}
    entries = cfg.setdefault(list_key, [])
    found: dict | None = None
    for entry in entries:
        val = str(entry.get(match_field, "")).strip()
        if (val.upper() if kind == "shorts" else val.lower()) == target:
            found = entry
            break
    if found is None:
        found = register_new_channel(target) if kind == "shorts" else register_new_niche(target)
        # Re-load after registration so atomic update writes into latest file
        with open(path, "r", encoding="utf-8") as f:
            cfg = yaml.safe_load(f) or {}
        entries = cfg.setdefault(list_key, [])
        for entry in entries:
            val = str(entry.get(match_field, "")).strip()
            if (val.upper() if kind == "shorts" else val.lower()) == target:
                found = entry
                break

    assert found is not None
    found.update(filtered)
    fd, tmp_name = tempfile.mkstemp(prefix=".playlists_", suffix=".tmp", dir=_configs_dir())
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write("# Auto-generated and updated playlist routing profiles\n")
            yaml.safe_dump(cfg, f, sort_keys=False, default_flow_style=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise
    _cached_config.cache_clear()
    return dict(found)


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
