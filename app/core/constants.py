import os

# Video
RESOLUTION = (1080, 1920)
FPS = 30

# API
MAX_TOKENS_INPUT = 150_000
API_URL = "https://openrouter.ai/api/v1/chat/completions"
OPENROUTER_VIDEOS_URL = "https://openrouter.ai/api/v1/videos"


# Paths — use /app/... inside Docker; fall back to workspace-relative paths locally
def _base(container_path: str, local_relative: str) -> str:
    if os.path.isdir("/app"):
        return container_path
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    return os.path.join(root, local_relative)


def active_channel_scope() -> str | None:
    """Return normalized channel scope when running inside an isolated channel worker."""
    raw = os.getenv("CLAWUPLOAD_CHANNEL_SCOPE", "").strip().upper()
    if not raw or not raw.replace("_", "").isalnum():
        return None
    return raw


def _scoped_temp(subdir: str) -> str:
    scope = active_channel_scope()
    if scope:
        return _base(f"/app/temp/channels/{scope}/{subdir}", os.path.join("temp", "channels", scope, subdir))
    return _base(f"/app/temp/{subdir}", os.path.join("temp", subdir))


def _scoped_output(subdir: str) -> str:
    scope = active_channel_scope()
    if scope:
        return _base(f"/app/output/channels/{scope}/{subdir}", os.path.join("output", "channels", scope, subdir))
    return _base(f"/app/output/{subdir}", os.path.join("output", subdir))


MUSIC_BASE_DIR: str = _base("/app/assets/music", "assets/music")
OUTPUT_DIR: str = _base("/app/output", "output")

TEMP_IMAGES_DIR: str = _scoped_temp("images")
TEMP_AUDIO_DIR: str = _scoped_temp("audio")
TEMP_CLIPS_DIR: str = _scoped_temp("clips")
TEMP_SCRIPTS_DIR: str = _scoped_temp("scripts")
OUTPUT_SHORTS_DIR: str = _scoped_output("shorts")
OUTPUT_LONG_DIR: str = _scoped_output("long")

# Fonts
FONT_BOLD: str = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_REGULAR: str = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
