from __future__ import annotations

import os
from dataclasses import dataclass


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
        mode = (os.getenv("CLAWUPLOAD_CONTINUITY_MODE") or "lite").strip().lower()
        if mode not in ("off", "lite", "full"):
            mode = "lite"
        backend = (os.getenv("CLAWUPLOAD_CINEMA_VISUAL_BACKEND") or "").strip().lower()
        if not backend:
            backend = "placeholder" if mode == "off" else "openrouter" if mode == "lite" else "comfyui"
        req_script = os.getenv("CLAWUPLOAD_REQUIRE_SCRIPT_APPROVAL", "1").lower() not in ("0", "false", "no")
        req_kf = os.getenv("CLAWUPLOAD_REQUIRE_KEYFRAME_APPROVAL", "").lower() in ("1", "true", "yes") or mode == "full"
        allow_down = os.getenv("CLAWUPLOAD_CONTINUITY_ALLOW_DOWNGRADE", "").lower() in ("1", "true", "yes")
        return cls(
            mode=mode,
            visual_backend=backend,
            comfyui_base_url=os.getenv("COMFYUI_BASE_URL", "").strip(),
            require_script_approval=req_script,
            require_keyframe_approval=req_kf,
            allow_downgrade=allow_down,
        )