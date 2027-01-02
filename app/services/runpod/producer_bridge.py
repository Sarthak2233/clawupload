"""Producer-side bridge enqueuing movie batches & dirty-shot repairs to R2 / LocalMailbox."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from services.cinema.edit_notes import action_to_task_type
from services.compute_hub.models import HubJob
from services.runpod.r2_mailbox import MailboxProtocol, build_mailbox


def _dest_subdir(filename: str) -> str:
    lower = filename.lower()
    if lower.endswith((".wav", ".mp3", ".m4a", ".flac")):
        return "voice_turns"
    if lower.endswith((".mp4", ".mov", ".webm")):
        return "clips"
    return "images"


def enqueue_movie_batch(
    *,
    run_id: str,
    beat_sheet: dict[str, Any],
    shot_list: dict[str, Any],
    dirty_shots: set[int] | None = None,
    edit_notes: list[dict[str, Any]] | None = None,
    resolution: str = "480p",
    render_mode: str = "hybrid",
    mailbox: MailboxProtocol | None = None,
    local_dir: str = "compute_hub",
    r2_config: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Queue full draft batch or dirty-only specialized ComfyUI repair jobs (zero secrets)."""
    mb = mailbox or build_mailbox(local_dir=local_dir, r2_config=r2_config)
    enqueued_ids: list[str] = []
    skipped_ids: list[str] = []

    if dirty_shots is not None and edit_notes:
        dirty_set = {int(s) for s in dirty_shots}
        for pos, note in enumerate(edit_notes):
            s_idx = int(note.get("shot_index", -1))
            if s_idx not in dirty_set or str(note.get("layer") or "") == "ffmpeg_cpu":
                continue
            task = action_to_task_type(str(note.get("action") or "comfy_clip"))
            job = HubJob(
                job_id=f"{run_id}-repair-{s_idx:03d}-{pos}",
                project="clawupload",
                task_type=task,
                preferred_gpu_tier="runpod_batch",
                inputs={
                    "run_id": run_id,
                    "shot_index": s_idx,
                    "resolution": resolution,
                    "prompt_patch": str(note.get("prompt_patch") or ""),
                    "params": dict(note.get("params") or {}),
                },
            )
            if mb.enqueue_job(job, skip_if_done=True):
                enqueued_ids.append(job.job_id)
            else:
                skipped_ids.append(job.job_id)
        return {"enqueued": len(enqueued_ids), "skipped": len(skipped_ids), "job_ids": enqueued_ids}

    scenes = beat_sheet.get("scenes") or []
    shots = shot_list.get("scenes") or []
    dirty_filter = {int(s) for s in dirty_shots} if dirty_shots is not None else None

    for pos, shot in enumerate(shots):
        s_idx = int(shot.get("index", pos))
        if dirty_filter is not None and s_idx not in dirty_filter:
            continue
        beat = scenes[min(pos, len(scenes) - 1)] if scenes else {}
        prompt = str(beat.get("visual_prompt") or beat.get("narration") or "")

        still_job = HubJob(
            job_id=f"{run_id}-still-{s_idx:03d}",
            project="clawupload",
            task_type="comfy_still",
            preferred_gpu_tier="runpod_batch",
            inputs={
                "run_id": run_id,
                "shot_index": s_idx,
                "prompt": prompt,
                "resolution": resolution,
                "output_name": f"scene_{s_idx:03d}.png",
            },
        )
        if mb.enqueue_job(still_job, skip_if_done=True):
            enqueued_ids.append(still_job.job_id)
        else:
            skipped_ids.append(still_job.job_id)

        want_clip = render_mode == "all_video" or shot.get("media") == "video"
        if want_clip:
            clip_job = HubJob(
                job_id=f"{run_id}-clip-{s_idx:03d}",
                project="clawupload",
                task_type="comfy_clip",
                preferred_gpu_tier="runpod_batch",
                inputs={
                    "run_id": run_id,
                    "shot_index": s_idx,
                    "prompt": prompt,
                    "resolution": resolution,
                    "first_frame": f"scene_{s_idx:03d}.png",
                    "output_name": f"scene_{s_idx:03d}.mp4",
                },
            )
            if mb.enqueue_job(clip_job, skip_if_done=True):
                enqueued_ids.append(clip_job.job_id)
            else:
                skipped_ids.append(clip_job.job_id)

    return {"enqueued": len(enqueued_ids), "skipped": len(skipped_ids), "job_ids": enqueued_ids}


def sync_movie_outputs(
    *,
    run_id: str,
    dest_root: Path | str,
    mailbox: MailboxProtocol | None = None,
    local_dir: str = "compute_hub",
    r2_config: dict[str, str] | None = None,
    cleanup_remote: bool = True,
) -> dict[str, Any]:
    """Pull completed jobs for run_id into temp/movies/<run_id>/{images,clips,voice_turns}."""
    mb = mailbox or build_mailbox(local_dir=local_dir, r2_config=r2_config)
    root = Path(dest_root)
    synced_files: list[str] = []
    prefix = f"{run_id}-"
    for job in mb.list_done_jobs():
        if not job.job_id.startswith(prefix):
            continue
        staging = root / "_sync_tmp" / job.job_id
        downloaded = mb.sync_outputs_to_local(job, staging, cleanup_remote=cleanup_remote)
        for src in downloaded:
            target_dir = root / _dest_subdir(src.name)
            target_dir.mkdir(parents=True, exist_ok=True)
            target = target_dir / src.name
            src.replace(target)
            synced_files.append(str(target))
        try:
            if staging.is_dir():
                staging.rmdir()
        except OSError:
            pass
    return {"run_id": run_id, "files_synced": len(synced_files), "files": synced_files}
