import os

from services.youtube.auth import YouTubeAuthError, validate_youtube_auth_config


def validate_env(*, require_youtube: bool = True) -> None:
    """Raise EnvironmentError if required environment variables are missing."""
    missing = []

    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not api_key or api_key == "your_openrouter_api_key_here":
        missing.append("OPENROUTER_API_KEY")

    if missing:
        raise EnvironmentError(
            f"Missing required environment variables: {', '.join(missing)}. "
            "Set them in your .env file or export them before running."
        )

    if require_youtube:
        try:
            validate_youtube_auth_config()
        except YouTubeAuthError as exc:
            raise EnvironmentError(str(exc)) from exc
