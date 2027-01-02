"""Talking close-up lip-sync router (Free T4 MuseTalk -> OpenRouter native failover -> cap guard)."""

from __future__ import annotations

import hashlib
import os
import shutil
from dataclasses import dataclass
from typing import Any

from core.logger import get_logger
from services.cinema.cost_estimator import (
    MovieSpendLedger,
    estimate_clip_cost_usd,
    resolve_lipsync_failover_model,
)
from services.compute_hub.client import ComputeHubClient, should_route_to_hub
from services.compute_hub.models import HubJob
from services.observability.run_trace import emit_lipsync, emit_route_decision
from services.video.openrouter_video_generator import generate_silent_video_clip

logger = get_logger(__name__)

_LIPSYNC_SHOT_TYPES = frozenset({"close", "close_up", "closeup", "medium_close", "medium_closeup", "medium"})


@dataclass
class LipsyncResult:
    video_path: str
    provider: str  # musetalk | openrouter model id | none
    status: str  # synced | synced_failover | lipsync_pending | skipped
    voice_timbre_warning: bool = False
    cost_usd: float = 0.0
    reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "video_path": self.video_path,
            "provider": self.provider,
            "status": self.status,
            "voice_timbre_warning": self.voice_timbre_warning,
            "cost_usd": round(self.cost_usd, 6),
            "reason": self.reason,
        }


def is_talking_closeup(shot: dict[str, Any] | None, beat_item: dict[str, Any] | None) -> bool:
    """Only apply lip-sync to close-up / medium shots that carry spoken dialogue turns."""
    turns = (beat_item or {}).get("dialogue")
    has_dialogue = isinstance(turns, list) and any(
        isinstance(t, dict) and str(t.get("text") or "").strip() for t in turns
    )
    if not has_dialogue:
        return False
    shot_type = str((shot or {}).get("shot_type") or (beat_item or {}).get("shot_type") or "medium").strip().lower()
    return shot_type in _LIPSYNC_SHOT_TYPES


def apply_lipsync_for_shot(
    *,
    shot_index: int,
    prompt: str,
    clip_path: str,
    audio_wav_path: str | None,
    first_frame_path: str | None,
    output_path: str,
    duration_sec: float,
    resolution: str = "720p",
    aspect_ratio: str = "16:9",
    spend_ledger: MovieSpendLedger | None = None,
    hub_client: ComputeHubClient | None = None,
    failover_model_override: str | None = None,
) -> LipsyncResult:
    """Try Free Colab T4 MuseTalk ($0); if offline, auto-reroute within $ cap else lipsync_pending."""
    client = hub_client or ComputeHubClient()
    route_on = should_route_to_hub("musetalk_lipsync")

    # Tier 1: Free Colab T4 MuseTalk post-pass ($0, exact Qwen3-TTS voice preserved)
    if route_on and audio_wav_path and os.path.isfile(audio_wav_path) and os.path.isfile(clip_path):
        hb = client.read_heartbeat()
        has_cap = not hb.capabilities or "musetalk_lipsync" in hb.capabilities
        if hb.online and has_cap and hb.profile != "free_tpu_v5e1":
            digest = hashlib.sha256(f"mt|{shot_index}|{clip_path}|{audio_wav_path}".encode("utf-8")).hexdigest()[:12]
            job = HubJob(
                job_id=f"musetalk_{digest}",
                project="clawupload",
                task_type="musetalk_lipsync",
                preferred_gpu_tier="T4_light",
                inputs={"shot_index": int(shot_index)},
            )
            try:
                job.inputs["video_ref"] = client.stage_input_file(job, clip_path, "shot.mp4")
                job.inputs["audio_ref"] = client.stage_input_file(job, audio_wav_path, "dialogue.wav")
                res = client.request_and_wait(job, enqueue_if_offline=False)
                if res.status == "hit" and res.paths:
                    vids = [p for p in res.paths if p.suffix.lower() in (".mp4", ".mov", ".webm")]
                    if vids:
                        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
                        shutil.copy2(vids[0], output_path)
                        emit_route_decision(
                            task_type="musetalk_lipsync",
                            scene_index=shot_index,
                            chosen_backend="musetalk",
                            reason="free_t4_live",
                        )
                        emit_lipsync(
                            shot_index=shot_index,
                            lipsync_provider="musetalk",
                            status="synced",
                            voice_timbre_warning=False,
                            estimated_usd=0.0,
                        )
                        return LipsyncResult(
                            video_path=output_path,
                            provider="musetalk",
                            status="synced",
                            voice_timbre_warning=False,
                            cost_usd=0.0,
                            reason="free_t4_live",
                        )
            except Exception as exc:
                logger.warning("Colab MuseTalk failed on shot %d (%s); evaluating OpenRouter failover.", shot_index, exc)
        else:
            emit_route_decision(
                task_type="musetalk_lipsync",
                scene_index=shot_index,
                chosen_backend="openrouter",
                reason="hub_offline" if not hb.online else "runtime_missing_musetalk",
            )
    elif not route_on:
        emit_route_decision(
            task_type="musetalk_lipsync",
            scene_index=shot_index,
            chosen_backend="openrouter",
            reason="route_toggle_off",
        )

    # Tier 2: OpenRouter native lip-sync failover (resolution-aware cheapest model), strictly inside $ cap
    failover_model = resolve_lipsync_failover_model(resolution, override=failover_model_override)
    dur_int = max(2, min(int(round(duration_sec)), 10))
    est_cost = estimate_clip_cost_usd(failover_model, dur_int, resolution=resolution)
    if spend_ledger is not None and not spend_ledger.can_spend(est_cost, shot_index=shot_index, kind="lipsync_failover"):
        logger.warning(
            "Lip-sync failover skipped for shot %d (est=$%.3f exceeds remaining $%.3f); marking lipsync_pending.",
            shot_index,
            est_cost,
            spend_ledger.remaining_usd,
        )
        emit_lipsync(
            shot_index=shot_index,
            lipsync_provider="none",
            status="lipsync_pending",
            voice_timbre_warning=False,
            estimated_usd=0.0,
        )
        return LipsyncResult(
            video_path=clip_path,
            provider="none",
            status="lipsync_pending",
            voice_timbre_warning=False,
            cost_usd=0.0,
            reason="budget_cap_exceeded",
        )

    reason = f"lipsync_failover_{'480p' if resolution == '480p' else '720p'}"
    emit_route_decision(
        task_type="lipsync_failover",
        scene_index=shot_index,
        chosen_backend="openrouter",
        reason=reason,
        extra={"model": failover_model, "estimated_usd": est_cost},
    )
    try:
        synced_path = generate_silent_video_clip(
            prompt,
            output_path,
            model=failover_model,
            duration=dur_int,
            resolution=resolution,
            aspect_ratio=aspect_ratio,
            first_frame_path=first_frame_path,
            audio_ref_path=audio_wav_path,
            generate_audio=True,
            skip_hub=True,
        )
        if spend_ledger is not None:
            spend_ledger.record(
                shot_index=shot_index,
                kind="lipsync_failover",
                model=failover_model,
                seconds=dur_int,
                estimated_usd=est_cost,
                note="voice_timbre_warning: native audio may differ from Qwen3-TTS",
            )
        emit_lipsync(
            shot_index=shot_index,
            lipsync_provider=failover_model,
            status="synced_failover",
            voice_timbre_warning=True,
            estimated_usd=est_cost,
        )
        return LipsyncResult(
            video_path=synced_path,
            provider=failover_model,
            status="synced_failover",
            voice_timbre_warning=True,
            cost_usd=est_cost,
            reason=reason,
        )
    except Exception as exc:
        logger.warning("OpenRouter lip-sync failover failed for shot %d (%s); keeping silent clip.", shot_index, exc)
        emit_lipsync(
            shot_index=shot_index,
            lipsync_provider="none",
            status="lipsync_pending",
            voice_timbre_warning=False,
            estimated_usd=0.0,
        )
        return LipsyncResult(
            video_path=clip_path,
            provider="none",
            status="lipsync_pending",
            voice_timbre_warning=False,
            cost_usd=0.0,
            reason=f"failover_error:{type(exc).__name__}",
        )
