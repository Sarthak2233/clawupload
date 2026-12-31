import copy
import json
import os
import tempfile
from pathlib import Path
from typing import Any, Dict

from core.logger import get_logger

logger = get_logger(__name__)

DEFAULT_STATE_PATH = Path("output/studio_state.json")

DEFAULT_DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def default_channel_scheduler(timezone_name: str | None = None) -> Dict[str, Any]:
    """Strictly user-controlled default schedule for a single channel profile."""
    tz = (timezone_name or os.getenv("TZ") or "UTC").strip() or "UTC"
    return {
        "enabled": False,
        "mode": "interval",  # "interval" | "cron"
        "interval_minutes": 360,
        "cron": None,
        "active_window": {
            "enabled": False,
            "start": "09:00",
            "end": "21:00",
            "days": list(DEFAULT_DAYS),
            "timezone": tz,
        },
        "keep_alive": {
            "mode": "manual",  # "manual" (no auto-stop) | "duration" | "until"
            "expires_at": None,
            "duration_hours": None,
        },
        "max_runs_per_day": 0,  # 0 = unlimited unless user sets a cap
        "skip_if_paused": True,
        "runs_today": 0,
        "runs_today_date": None,
        "last_run_at": None,
        "last_error": None,
    }


DEFAULT_STATE: Dict[str, Any] = {
    "active_configurations": {
        "active_channel_id": None,
        "shorts": {
            "default_channel": None,
            "default_topics_file": None,
            "max_duration_seconds": 180,
            "default_num_scenes": 6,
            "default_num_images": 4,
        },
        "long": {
            "default_niche": "philosophy",
            "num_scenes": 22,
            "num_images": 15,
            "video_clip_ratio": 0.3,
        },
    },
    "voice": {
        "provider": "colab_hub:qwen3_tts",
        "language": "en",
        "base_speed": 1.0,
        "speaker_wav": "/app/voices/my_voice.wav",
        "openrouter_fallback_enabled": True,
        "openrouter_tts_model": "inworld/tts-2-flash",
        "openrouter_voice": "",
    },
    "audio": {
        "include_music": True,
        "music_path": None,
    },
    "cinema": {
        "continuity_mode": "lite",
        "visual_backend": "placeholder",
        "require_script_approval": True,
        "comfyui_base_url": "",
        "script_model": "",
        "image_model": "",
        "video_model": "",
        "render_mode": "hybrid",
        "max_movie_cost_usd": 20.0,
        "allow_t2v_fallback": False,
        "lipsync_failover_model": "",
        "use_langgraph_crew": False,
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
    "compute_hub": {
        "enabled": True,
        "skip_local_ai": True,
        "failover_to_openrouter": True,
        "budget_mode": "auto",
        "tpu_media_policy": "openrouter",
        "tts_engine": "qwen3_tts",
        "allow_free_t4_clips": False,
        "route": {
            "llm": True,
            "image": True,
            "video": True,
            "voice": True,
            "transcribe": True,
            "lipsync": True,
        },
        "heartbeat_stale_sec": 180,
        "wait_seconds": 180,
        "hub_dir": os.getenv("COLAB_HUB_DIR", "compute_hub"),
    },
    "scheduler": {
        "enabled": False,  # Global master kill-switch (disabled by default)
        "channels": {},  # Per-channel full independent profiles
    },
    "channel_profiles": {},  # Optional per-channel overrides for voice/audio/shorts/long/runtime
}


def _atomic_write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".studio_state_", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=4)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


class StudioState:
    def __init__(self, state_path: Path = DEFAULT_STATE_PATH):
        self.state_path = state_path
        self._state = self._load()

    def _load(self) -> Dict[str, Any]:
        if not self.state_path.exists():
            logger.info(f"State file {self.state_path} not found. Creating default.")
            fresh = copy.deepcopy(DEFAULT_STATE)
            self._save(fresh)
            return fresh

        try:
            with open(self.state_path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            return loaded if isinstance(loaded, dict) else copy.deepcopy(DEFAULT_STATE)
        except Exception as e:
            logger.error(f"Failed to load state file: {e}. Falling back to defaults.")
            return copy.deepcopy(DEFAULT_STATE)

    def reload(self) -> Dict[str, Any]:
        """Re-read state from disk (used by scheduler loop and cross-process readers)."""
        self._state = self._load()
        return self._state

    def _save(self, state_data: Dict[str, Any]) -> None:
        try:
            _atomic_write_json(self.state_path, state_data)
        except Exception as e:
            logger.error(f"Failed to save state file: {e}")

    def get(self, key_path: str, default: Any = None) -> Any:
        """Get a value using dot notation (e.g., 'active_configurations.active_channel_id')."""
        parts = key_path.split(".")
        val: Any = self._state
        for part in parts:
            if isinstance(val, dict) and part in val:
                val = val[part]
            else:
                return default
        return val

    def set(self, key_path: str, value: Any) -> None:
        """Set a value using dot notation and persist atomically."""
        parts = key_path.split(".")
        val = self._state
        for part in parts[:-1]:
            if part not in val or not isinstance(val[part], dict):
                val[part] = {}
            val = val[part]
        val[parts[-1]] = value
        self._save(self._state)

    def get_channel_setting(self, channel: str | None, key_path: str, default: Any = None) -> Any:
        """Read a channel-scoped override under channel_profiles.<CH>.<key_path>, else global."""
        if channel and channel.strip():
            ch = channel.strip().upper()
            sentinel = object()
            scoped = self.get(f"channel_profiles.{ch}.{key_path}", sentinel)
            if scoped is not sentinel:
                return scoped
        return self.get(key_path, default)

    def set_channel_setting(self, channel: str, key_path: str, value: Any) -> None:
        """Persist a setting under channel_profiles.<CH>.<key_path>."""
        ch = channel.strip().upper()
        self.set(f"channel_profiles.{ch}.{key_path}", value)

    def reset(self) -> None:
        """Reset state to defaults."""
        self._state = copy.deepcopy(DEFAULT_STATE)
        self._save(self._state)

    @property
    def all(self) -> Dict[str, Any]:
        return self._state


# Singleton instance for easy access across the app
state = StudioState()
