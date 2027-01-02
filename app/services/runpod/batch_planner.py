"""Stage-ordered batch planner and RunPod vs. OpenRouter cost/time estimator."""

from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass
from typing import Any

from services.compute_hub.models import HubJob
from services.runpod.api_client import load_runpod_profiles

_DEFAULT_STAGE_ORDER = [
    "comfy_still",
    "comfy_inpaint",
    "comfy_ipadapter",
    "tts_batch",
    "tts_voice_design",
    "comfy_clip",
    "comfy_controlnet",
    "musetalk_lipsync",
    "comfy_upscale",
    "rife_interpolate",
    "whisper_transcribe",
]
_SEC_KEY_MAP = {
    "comfy_still": "sec_per_still",
    "comfy_inpaint": "sec_per_inpaint",
    "comfy_ipadapter": "sec_per_ipadapter",
    "tts_batch": "sec_per_tts_line",
    "tts_voice_design": "sec_per_tts_line",
    "comfy_clip": "sec_per_5s_clip",
    "comfy_controlnet": "sec_per_controlnet",
    "musetalk_lipsync": "sec_per_lipsync_clip",
    "comfy_upscale": "sec_per_upscale",
    "rife_interpolate": "sec_per_rife",
    "whisper_transcribe": "sec_per_whisper_job",
}


def sort_jobs_by_stage(jobs: list[HubJob]) -> list[HubJob]:
    """Order jobs so each GPU model loads once per stage with zero VRAM thrashing."""
    prof = load_runpod_profiles()
    order: list[str] = list(prof.get("stage_order") or _DEFAULT_STAGE_ORDER)
    rank = {name: i for i, name in enumerate(order)}
    return sorted(jobs, key=lambda j: (rank.get(j.task_type, len(order)), j.created_at, j.job_id))


@dataclass
class BatchPlan:
    gpu_key: str
    gpu_label: str
    spot: bool
    storage_mode: str
    hourly_usd: float
    job_count: int
    stage_counts: dict[str, int]
    download_minutes: float
    render_minutes: float
    total_minutes: float
    estimated_usd: float
    equivalent_openrouter_usd: float
    savings_pct: float
    max_session_usd: float
    within_cap: bool
    resolution: str = "480p"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _clip_seconds_for_resolution(meta: dict[str, Any], res_key: str) -> float:
    split_key = f"sec_per_5s_clip_{res_key}"
    if split_key in meta:
        return float(meta[split_key])
    return float(meta.get("sec_per_5s_clip", 60.0))


def build_batch_plan(
    jobs: list[HubJob],
    *,
    gpu_key: str = "rtx_5090",
    spot: bool = True,
    storage_mode: str = "ephemeral",
    max_session_usd: float = 5.0,
    resolution: str = "480p",
) -> BatchPlan:
    prof = load_runpod_profiles()
    gpus = prof.get("gpus") or {}
    meta = gpus.get(gpu_key) or gpus.get("rtx_5090") or gpus.get("l40s") or {}
    defaults = prof.get("defaults") or {}
    or_rates = prof.get("openrouter_comparison_usd") or {}

    res_key = "720p" if str(resolution or "480p").strip().lower() == "720p" else "480p"
    hourly = float(meta.get("spot_hourly_usd", 0.69) if spot else meta.get("ondemand_hourly_usd", 1.39))
    counts = Counter(j.task_type for j in jobs)
    render_sec = 0.0
    or_usd = 0.0
    for task_type, n in counts.items():
        if task_type == "comfy_clip":
            render_sec += n * _clip_seconds_for_resolution(meta, res_key)
            or_key = "comfy_clip_480p" if res_key == "480p" and "comfy_clip_480p" in or_rates else "comfy_clip"
            or_usd += n * float(or_rates.get(or_key, 0.3363 if res_key == "480p" else 0.715))
        else:
            sec_key = _SEC_KEY_MAP.get(task_type, "sec_per_still")
            render_sec += n * float(meta.get(sec_key, 5.0))
            or_usd += n * float(or_rates.get(task_type, 0.02))

    if jobs:
        dl_min = float(
            defaults.get("download_minutes_ephemeral", 2.5)
            if storage_mode != "network_volume"
            else defaults.get("download_minutes_network_volume", 0.5)
        )
    else:
        dl_min = 0.0

    render_min = render_sec / 60.0
    total_min = dl_min + render_min
    est_usd = round((total_min / 60.0) * hourly, 4)
    or_usd_r = round(or_usd * 1.055, 4)  # include 5.5% OpenRouter deposit fee
    savings_pct = round(((or_usd_r - est_usd) / or_usd_r) * 100.0, 1) if or_usd_r > 0 else 0.0
    cap = float(max_session_usd)

    return BatchPlan(
        gpu_key=gpu_key,
        gpu_label=str(meta.get("label") or gpu_key),
        spot=bool(spot),
        storage_mode=storage_mode,
        hourly_usd=round(hourly, 4),
        job_count=len(jobs),
        stage_counts=dict(counts),
        download_minutes=round(dl_min, 2),
        render_minutes=round(render_min, 2),
        total_minutes=round(total_min, 2),
        estimated_usd=est_usd,
        equivalent_openrouter_usd=or_usd_r,
        savings_pct=max(0.0, savings_pct),
        max_session_usd=round(cap, 2),
        within_cap=est_usd <= cap,
        resolution=res_key,
    )
