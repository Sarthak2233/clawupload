"""Provider-aware pre-run and repair-batch cost gate (RunPod vs. OpenRouter vs. Colab Hub)."""

from __future__ import annotations

import os
from dataclasses import asdict, dataclass
from typing import Any

from services.cinema.cost_estimator import estimate_movie_cost, resolve_max_movie_cost_usd
from services.compute_hub.models import HubJob
from services.runpod.api_client import pick_gpu_candidate
from services.runpod.batch_planner import build_batch_plan


@dataclass
class CostGateDecision:
    provider: str
    estimated_usd: float
    cap_usd: float
    within_cap: bool
    reason: str
    openrouter_equivalent_usd: float
    savings_pct: float
    breakdown: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def resolve_effective_compute_provider(explicit: str | None = None) -> str:
    if explicit and explicit.strip():
        val = explicit.strip().lower()
        if val in ("runpod", "colab_hub", "openrouter"):
            return val
    env_val = os.getenv("CLAWUPLOAD_COMPUTE_PROVIDER", "").strip().lower()
    if env_val in ("runpod", "colab_hub", "openrouter"):
        return env_val
    try:
        from core.state import state

        preset = str(state.get("compute.preset") or "").strip().lower()
        if preset == "api_only_openrouter":
            return "openrouter"
        if preset == "free_colab":
            return "colab_hub"
        if preset == "budget_batch_runpod":
            return "runpod"
        cp = str(state.get("compute_provider") or "runpod").strip().lower()
        if cp in ("runpod", "colab_hub", "openrouter"):
            return cp
    except Exception:
        pass
    return "runpod"


def _synthesize_movie_jobs(
    *,
    duration_sec: float,
    scene_count: int,
    render_mode: str,
    talking_shot_ratio: float = 0.35,
) -> list[HubJob]:
    dur = max(0.0, float(duration_sec))
    scenes = max(1, int(scene_count))
    video_seconds = dur if render_mode == "all_video" else dur * 0.45
    clip_count = max(1, int(round(video_seconds / 5.0))) if video_seconds > 0 else 0
    lipsync_count = int(round(clip_count * max(0.0, min(1.0, talking_shot_ratio))))
    jobs = [HubJob(job_id=f"st-{i}", project="clawupload", task_type="comfy_still") for i in range(scenes)]
    jobs += [HubJob(job_id=f"tts-{i}", project="clawupload", task_type="tts_batch") for i in range(scenes)]
    jobs += [HubJob(job_id=f"cl-{i}", project="clawupload", task_type="comfy_clip") for i in range(clip_count)]
    jobs += [HubJob(job_id=f"ls-{i}", project="clawupload", task_type="musetalk_lipsync") for i in range(lipsync_count)]
    return jobs


def _resolve_runpod_session_cap(override: float | None) -> float:
    if override is not None:
        return max(0.0, float(override))
    env_val = os.getenv("RUNPOD_MAX_SESSION_USD", "").strip()
    if env_val:
        try:
            return max(0.0, float(env_val))
        except ValueError:
            pass
    try:
        from core.state import state

        return max(0.0, float(state.get("runpod.max_session_usd", 5.0)))
    except Exception:
        return 5.0


def evaluate_movie_cost_gate(
    *,
    duration_sec: float,
    scene_count: int,
    render_mode: str = "hybrid",
    resolution: str = "480p",
    hub_online_lipsync: bool = False,
    video_model: str = "bytedance/seedance-2.5-flash",
    image_model: str = "google/gemini-3.1-flash-lite-image",
    max_movie_cost_usd: float | None = None,
    max_session_usd: float | None = None,
    compute_provider: str | None = None,
    gpu_key: str | None = None,
    spot: bool = True,
    repair_jobs: list[HubJob] | None = None,
) -> CostGateDecision:
    """Evaluate budget gate using the active compute provider's real billing model."""
    provider = resolve_effective_compute_provider(compute_provider)
    mode = "all_video" if str(render_mode).strip().lower() == "all_video" else "hybrid"
    res = "720p" if str(resolution).strip().lower() == "720p" else "480p"

    if provider == "runpod":
        jobs = repair_jobs if repair_jobs is not None else _synthesize_movie_jobs(
            duration_sec=duration_sec,
            scene_count=scene_count,
            render_mode=mode,
        )
        chosen_gpu = gpu_key
        if not chosen_gpu:
            try:
                from core.state import state

                pref = str(state.get("runpod.gpu_preference") or "auto_value")
                spot = bool(state.get("runpod.prefer_spot", spot))
            except Exception:
                pref = "auto_value"
            chosen_gpu = str(pick_gpu_candidate(pref, prefer_spot=spot)["key"])
        cap = _resolve_runpod_session_cap(max_session_usd)
        plan = build_batch_plan(
            jobs,
            gpu_key=chosen_gpu,
            spot=spot,
            storage_mode="ephemeral",
            max_session_usd=cap,
            resolution=res,
        )
        return CostGateDecision(
            provider="runpod",
            estimated_usd=plan.estimated_usd,
            cap_usd=plan.max_session_usd,
            within_cap=plan.within_cap,
            reason="ok" if plan.within_cap else "exceeds_runpod_session_cap",
            openrouter_equivalent_usd=plan.equivalent_openrouter_usd,
            savings_pct=plan.savings_pct,
            breakdown=plan.to_dict(),
        )

    cap = resolve_max_movie_cost_usd(max_movie_cost_usd)
    est = estimate_movie_cost(
        duration_sec=duration_sec,
        scene_count=scene_count,
        render_mode=mode,
        resolution=res,
        hub_online_lipsync=hub_online_lipsync,
        video_model=video_model,
        image_model=image_model,
        max_movie_cost_usd=cap,
    )
    if provider == "colab_hub" and hub_online_lipsync:
        # Colab handles media/lip-sync when live; only failover estimate applies.
        est_usd = round(est.stills_usd * 0.0, 4)
        within = True
        reason = "colab_hub_online"
    else:
        est_usd = est.estimated_usd_with_retakes
        within = est.within_cap
        reason = "ok" if within else "exceeds_openrouter_movie_cap"

    return CostGateDecision(
        provider=provider,
        estimated_usd=est_usd,
        cap_usd=est.max_movie_cost_usd,
        within_cap=within,
        reason=reason,
        openrouter_equivalent_usd=est.estimated_usd_with_retakes,
        savings_pct=0.0 if provider == "openrouter" else 100.0,
        breakdown=est.to_dict(),
    )
