from __future__ import annotations

import hashlib
import shutil
from pathlib import Path
from typing import Any

from core.logger import get_logger
from services.compute_hub.client import ComputeHubClient, failover_to_openrouter, should_route_to_hub
from services.compute_hub.models import HubJob
from services.studio_media.openrouter import OpenRouterVisualBackend
from services.studio_media.protocol import VisualBackend

logger = get_logger(__name__)


def _deterministic_job_id(prefix: str, prompt: str, extra: str = "") -> str:
    digest = hashlib.sha256(f"{prefix}|{prompt}|{extra}".encode("utf-8")).hexdigest()[:12]
    return f"{prefix}_{digest}"


class ColabHubVisualBackend:
    """Colab Batch Compute Hub first, direct OpenRouter fallback on offline/unsupported/failed/timeout."""

    def __init__(
        self,
        *,
        client: ComputeHubClient | None = None,
        fallback: VisualBackend | None = None,
        allow_failover: bool | None = None,
    ) -> None:
        self.client = client or ComputeHubClient()
        self.fallback = fallback or OpenRouterVisualBackend()
        self.allow_failover = failover_to_openrouter() if allow_failover is None else bool(allow_failover)

    def _copy_first(self, paths: list[Path], output_path: str, *, suffix_filter: tuple[str, ...]) -> str | None:
        candidates = [p for p in paths if p.suffix.lower() in suffix_filter]
        chosen = candidates[0] if candidates else (paths[0] if paths else None)
        if not chosen:
            return None
        dst = Path(output_path)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(chosen, dst)
        return str(dst)

    def _stage_refs(self, job: HubJob, refs: list[str], *, max_refs: int = 4) -> list[str]:
        staged: list[str] = []
        for idx, ref in enumerate(refs[:max_refs]):
            if not ref or not Path(ref).is_file():
                continue
            try:
                ext = Path(ref).suffix.lower() or ".png"
                staged.append(self.client.stage_input_file(job, ref, f"ref_{idx}{ext}"))
            except Exception as exc:
                logger.debug("Skipping ref staging for %s: %s", ref, exc)
        return staged

    def generate_still(
        self,
        prompt: str,
        *,
        aspect_ratio: str,
        refs: list[str],
        output_path: str,
        video_config: dict | None = None,
    ) -> str:
        if not should_route_to_hub("comfy_still"):
            return self.fallback.generate_still(
                prompt,
                aspect_ratio=aspect_ratio,
                refs=refs,
                output_path=output_path,
                video_config=video_config,
            )

        ref_sig = "|".join(Path(r).name for r in (refs or []) if r)
        job_id = _deterministic_job_id("still", prompt, f"{aspect_ratio}|{ref_sig}")
        job = HubJob(
            job_id=job_id,
            project="clawupload",
            task_type="comfy_still",
            preferred_gpu_tier="T4_light",
            inputs={
                "prompt": prompt,
                "aspect_ratio": aspect_ratio,
                "ref_count": len(refs or []),
            },
        )
        hb = self.client.read_heartbeat()
        if hb.online and refs:
            staged = self._stage_refs(job, refs)
            if staged:
                job.inputs["ref_paths"] = staged

        res = self.client.request_and_wait(job, enqueue_if_offline=False)
        if res.status == "hit":
            copied = self._copy_first(res.paths, output_path, suffix_filter=(".png", ".jpg", ".jpeg", ".webp"))
            if copied:
                logger.info("Used Colab Hub still output for job=%s -> %s", job_id, copied)
                return copied
        if not self.allow_failover:
            raise RuntimeError(f"Colab Hub unavailable for still {job_id} ({res.status}: {res.error or 'no output'})")
        logger.info("Colab Hub still %s (%s); failing over to OpenRouter.", job_id, res.status)
        return self.fallback.generate_still(
            prompt,
            aspect_ratio=aspect_ratio,
            refs=refs,
            output_path=output_path,
            video_config=video_config,
        )

    def generate_clip(
        self,
        prompt: str,
        *,
        aspect_ratio: str,
        duration_sec: float,
        output_path: str,
        still_path: str | None = None,
        video_config: dict | None = None,
        **kwargs: Any,
    ) -> str:
        if not should_route_to_hub("comfy_clip"):
            return self.fallback.generate_clip(
                prompt,
                aspect_ratio=aspect_ratio,
                duration_sec=duration_sec,
                output_path=output_path,
                still_path=still_path,
                video_config=video_config,
                **kwargs,
            )

        job_id = _deterministic_job_id("clip", prompt, f"{aspect_ratio}:{int(duration_sec)}")
        job = HubJob(
            job_id=job_id,
            project="clawupload",
            task_type="comfy_clip",
            preferred_gpu_tier="L4_media",
            inputs={
                "prompt": prompt,
                "aspect_ratio": aspect_ratio,
                "duration_sec": float(duration_sec),
                "has_still_ref": bool(still_path),
            },
        )
        hb = self.client.read_heartbeat()
        if hb.online and still_path and Path(still_path).is_file():
            try:
                ext = Path(still_path).suffix.lower() or ".png"
                job.inputs["still_ref"] = self.client.stage_input_file(job, still_path, f"still_ref{ext}")
            except Exception as exc:
                logger.debug("Skipping still_ref staging for %s: %s", still_path, exc)

        res = self.client.request_and_wait(job, enqueue_if_offline=False)
        if res.status == "hit":
            copied = self._copy_first(res.paths, output_path, suffix_filter=(".mp4", ".mov", ".webm"))
            if copied:
                logger.info("Used Colab Hub clip output for job=%s -> %s", job_id, copied)
                return copied
        if not self.allow_failover:
            raise RuntimeError(f"Colab Hub unavailable for clip {job_id} ({res.status}: {res.error or 'no output'})")
        logger.info("Colab Hub clip %s (%s); failing over to OpenRouter.", job_id, res.status)
        return self.fallback.generate_clip(
            prompt,
            aspect_ratio=aspect_ratio,
            duration_sec=duration_sec,
            output_path=output_path,
            still_path=still_path,
            video_config=video_config,
            **kwargs,
        )
