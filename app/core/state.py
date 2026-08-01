import json
import os
from pathlib import Path
from typing import Any, Dict

from core.logger import get_logger

logger = get_logger(__name__)

DEFAULT_STATE_PATH = Path("output/studio_state.json")

DEFAULT_STATE = {
    "active_configurations": {
        "shorts": {
            "default_channel": "TECH",
            "default_topics_file": None,
        },
        "long": {
            "default_niche": "philosophy",
            "num_scenes": 22,
            "num_images": 15,
            "video_clip_ratio": 0.3,
        }
    },
    "voice": {
        "provider": "gtts",  # Fallback to gtts by default
        "language": "en",
        "base_speed": 1.0,
        "xtts_service_url": os.getenv("XTTS_SERVICE_URL", "http://xtts-service:8020"),
        "speaker_wav": "/app/voices/my_voice.wav",
    },
    "audio": {
        "include_music": True,
        "music_path": None,
    },
    "runtime_overrides": {
        "pause_all_uploads": False,
        "dry_run": False,
        "max_uploads_per_run": 1,
    },
    "infrastructure": {
        "redis_url": os.getenv("REDIS_URL", "redis://localhost:6379/0"),
        "celery_broker_url": os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/0"),
    },
    "scheduler": {
        "enabled": True,
        "tasks": []
    }
}

class StudioState:
    def __init__(self, state_path: Path = DEFAULT_STATE_PATH):
        self.state_path = state_path
        self._state = self._load()

    def _load(self) -> Dict[str, Any]:
        if not self.state_path.exists():
            logger.info(f"State file {self.state_path} not found. Creating default.")
            self._save(DEFAULT_STATE)
            return DEFAULT_STATE.copy()
        
        try:
            with open(self.state_path, "r") as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Failed to load state file: {e}. Falling back to defaults.")
            return DEFAULT_STATE.copy()

    def _save(self, state: Dict[str, Any]):
        try:
            self.state_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.state_path, "w") as f:
                json.dump(state, f, indent=4)
        except Exception as e:
            logger.error(f"Failed to save state file: {e}")

    def get(self, key_path: str, default: Any = None) -> Any:
        """Get a value using dot notation (e.g., 'active_configurations.shorts.default_domain')"""
        parts = key_path.split(".")
        val = self._state
        for part in parts:
            if isinstance(val, dict) and part in val:
                val = val[part]
            else:
                return default
        return val

    def set(self, key_path: str, value: Any):
        """Set a value using dot notation and persist it."""
        parts = key_path.split(".")
        val = self._state
        for part in parts[:-1]:
            if part not in val or not isinstance(val[part], dict):
                val[part] = {}
            val = val[part]
        
        val[parts[-1]] = value
        self._save(self._state)

    def reset(self):
        """Reset state to defaults."""
        self._state = DEFAULT_STATE.copy()
        self._save(self._state)

    @property
    def all(self) -> Dict[str, Any]:
        return self._state

# Singleton instance for easy access across the app
state = StudioState()
