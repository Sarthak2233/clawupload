from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from core.config import resolve_model_setting
from services.production_harness.continuity_profile import ContinuityProfile
from services.production_harness.infra_health import check_colab_hub, check_comfyui, openrouter_configured

_ROOT = Path(__file__).resolve().parents[2]
_CAPS_PATH = _ROOT / "configs" / "model_capabilities.yaml"


@dataclass
class VisualContinuityPlan:
    requested_mode: str
    effective_mode: str
    effective_backend: str
    pairings: list[dict[str, str]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    can_start_render: bool = True
    blocked_reason: str | None = None
    comfyui_online: bool = False
    openrouter_configured: bool = False


def _load_caps() -> dict[str, Any]:
    if not _CAPS_PATH.is_file():
        return {}
    with open(_CAPS_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def _model_caps_ok(caps: dict[str, Any]) -> tuple[bool, list[str]]:
    warnings: list[str] = []
    models = caps.get("models") or {}
    img = resolve_model_setting(
        "OPENROUTER_IMAGE_MODEL",
        "cinema.image_model",
        "image_model",
        "google/gemini-3.1-flash-lite-image",
    )
    vid = resolve_model_setting(
        "OPENROUTER_VIDEO_MODEL",
        "cinema.video_model",
        "video_model",
        "bytedance/seedance-2.5-flash",
    )
    img_meta = models.get(img, {})
    vid_meta = models.get(vid, {})
    if not img_meta.get("image_ref") and not img_meta.get("i2v"):
        warnings.append(f"Image model {img} has no ref conditioning in capability registry")
    if not vid_meta.get("i2v"):
        warnings.append(f"Video model {vid} may not support I2V; lite continuity relies on stills + reuse")
    return len(warnings) == 0, warnings


class CapabilityResolver:
    def __init__(self, profile: ContinuityProfile | None = None):
        self.profile = profile or ContinuityProfile.from_env()

    def resolve(self) -> VisualContinuityPlan:
        p = self.profile
        comfy_up = check_comfyui(p.comfyui_base_url) if p.mode == "full" or p.visual_backend == "comfyui" else False
        hub_info = check_colab_hub()
        hub_up = bool(hub_info.get("online"))
        or_ok = openrouter_configured()
        caps = _load_caps()
        _, cap_warnings = _model_caps_ok(caps)

        plan = VisualContinuityPlan(
            requested_mode=p.mode,
            effective_mode=p.mode,
            effective_backend=p.visual_backend,
            comfyui_online=comfy_up,
            openrouter_configured=or_ok,
        )
        plan.pairings.append(
            {
                "component": "colab_hub",
                "requested": str(hub_info.get("hub_dir") or "compute_hub"),
                "actual": f"online ({hub_info.get('gpu') or 'gpu'})" if hub_up else "offline",
                "status": "ok" if hub_up else "unavailable",
            }
        )
        plan.pairings.append(
            {
                "component": "openrouter",
                "requested": "cloud_fallback",
                "actual": "configured" if or_ok else "missing_key",
                "status": "ok" if or_ok else "unavailable",
            }
        )
        plan.pairings.append(
            {
                "component": "comfyui",
                "requested": p.comfyui_base_url or "none",
                "actual": "online" if comfy_up else "offline",
                "status": "ok" if comfy_up else "unavailable",
            }
        )

        if p.visual_backend == "colab_hub":
            if hub_up:
                plan.effective_backend = "colab_hub"
            elif or_ok:
                plan.effective_backend = "openrouter"
                plan.warnings.append("Colab Compute Hub offline; failing over to OpenRouter API.")
            else:
                plan.effective_backend = "placeholder"
                plan.warnings.append("Colab Hub offline and OPENROUTER_API_KEY missing; using placeholder visuals.")
        elif p.mode == "full":
            if not comfy_up:
                plan.warnings.append("ComfyUI unreachable; full continuity unavailable.")
                if p.allow_downgrade:
                    plan.effective_mode = "lite"
                    plan.effective_backend = "openrouter"
                    plan.warnings.append("Downgraded to lite per CLAWUPLOAD_CONTINUITY_ALLOW_DOWNGRADE.")
                else:
                    plan.can_start_render = False
                    plan.blocked_reason = "full_mode_requires_comfyui"
            else:
                plan.effective_backend = "comfyui"
        elif p.mode == "lite":
            if not or_ok:
                plan.warnings.append("OPENROUTER_API_KEY missing; only placeholder visuals available.")
                plan.effective_backend = "placeholder"
            plan.warnings.extend(cap_warnings)
        else:
            plan.effective_backend = "placeholder"

        return plan

    def to_api_payload(self, *, voice: dict[str, Any] | None = None) -> dict[str, Any]:
        plan = self.resolve()
        caps = _load_caps()
        models = caps.get("models") or {}
        image_model = resolve_model_setting(
            "OPENROUTER_IMAGE_MODEL",
            "cinema.image_model",
            "image_model",
            "google/gemini-3.1-flash-lite-image",
        )
        video_model = resolve_model_setting(
            "OPENROUTER_VIDEO_MODEL",
            "cinema.video_model",
            "video_model",
            "bytedance/seedance-2.5-flash",
        )
        return {
            "voice": voice or {},
            "visual_continuity": {
                "requested_mode": plan.requested_mode,
                "effective_mode": plan.effective_mode,
                "effective_backend": plan.effective_backend,
                "comfyui_online": plan.comfyui_online,
                "openrouter_configured": plan.openrouter_configured,
                "pairings": plan.pairings,
                "warnings": plan.warnings,
                "can_start_movie_render": plan.can_start_render,
                "blocked_reason": plan.blocked_reason,
            },
            "openrouter_models": {
                "image": image_model,
                "video": video_model,
                "capabilities": {
                    "image": models.get(image_model, {}),
                    "video": models.get(video_model, {}),
                },
            },
        }