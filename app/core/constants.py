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


MUSIC_BASE_DIR: str = _base("/app/assets/music", "assets/music")
TEMP_IMAGES_DIR: str = _base("/app/temp/images", "temp/images")
TEMP_AUDIO_DIR: str = _base("/app/temp/audio", "temp/audio")
TEMP_CLIPS_DIR: str = _base("/app/temp/clips", "temp/clips")
TEMP_SCRIPTS_DIR: str = _base("/app/temp/scripts", "temp/scripts")
OUTPUT_SHORTS_DIR: str = _base("/app/output/shorts", "output/shorts")
OUTPUT_LONG_DIR: str = _base("/app/output/long", "output/long")
OUTPUT_DIR: str = _base("/app/output", "output")

# Fonts
FONT_BOLD: str = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_REGULAR: str = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
