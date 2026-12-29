from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any


def _env_or_state(env_key: str, state_key: str, default: Any) -> Any:
    raw = os.getenv(env_key)
    if raw is not None and raw.strip() != "":
        return raw.strip()
    try:
        from core.state import state

        val = state.get(state_key, None)
        if val is not None and (not isinstance(val, str) or val.strip() != ""):
            return val
    except Exception:
        pass
    return default


def _to_bool(val: Any, default: bool) -> bool:
    if isinstance(val, bool):
        return val
    if val is None:
        return default
    text = str(val).strip().lower()
    if text in ("0", "false", "no", "off"):
        return False
    if text in ("1", "true", "yes", "on"):
        return True
    return default


@dataclass
class ContinuityProfile:
    mode: str  # off | lite | full
    visual_backend: str
    comfyui_base_url: str
    require_script_approval: bool
    require_keyframe_approval: bool
    allow_downgrade: bool

    @classmethod
    def from_env(cls) -> ContinuityProfile:
        mode = str(_env_or_state("CLAWUPLOAD_CONTINUITY_MODE", "cinema.continuity_mode", "lite")).strip().lower()
        if mode not in ("off", "lite", "full"):
            mode = "lite"
        backend = str(_env_or_state("CLAWUPLOAD_CINEMA_VISUAL_BACKEND", "cinema.visual_backend", "")).strip().lower()
        if not backend:
            backend = "placeholder" if mode == "off" else "openrouter" if mode == "lite" else "comfyui"
        req_script = _to_bool(
            _env_or_state("CLAWUPLOAD_REQUIRE_SCRIPT_APPROVAL", "cinema.require_script_approval", True),
            True,
        )
        req_kf = os.getenv("CLAWUPLOAD_REQUIRE_KEYFRAME_APPROVAL", "").lower() in ("1", "true", "yes") or mode == "full"
        allow_down = os.getenv("CLAWUPLOAD_CONTINUITY_ALLOW_DOWNGRADE", "").lower() in ("1", "true", "yes")
        comfy_url = str(_env_or_state("COMFYUI_BASE_URL", "cinema.comfyui_base_url", "")).strip()
        return cls(
            mode=mode,
            visual_backend=backend,
            comfyui_base_url=comfy_url,
            require_script_approval=req_script,
            require_keyframe_approval=req_kf,
            allow_downgrade=allow_down,
        )
