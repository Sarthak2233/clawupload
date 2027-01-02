"""TDD tests for RunPod stage-batched planner and cost cap gate."""

from __future__ import annotations

from services.compute_hub.models import HubJob
from services.runpod.batch_planner import build_batch_plan, sort_jobs_by_stage


def test_sort_jobs_by_stage_orders_stills_voice_clips_lipsync_whisper():
    jobs = [
        HubJob(job_id="w1", project="clawupload", task_type="whisper_transcribe"),
        HubJob(job_id="l1", project="clawupload", task_type="musetalk_lipsync"),
        HubJob(job_id="c1", project="clawupload", task_type="comfy_clip"),
        HubJob(job_id="v1", project="clawupload", task_type="tts_batch"),
        HubJob(job_id="s1", project="clawupload", task_type="comfy_still"),
    ]
    ordered = sort_jobs_by_stage(jobs)
    assert [j.task_type for j in ordered] == [
        "comfy_still",
        "tts_batch",
        "comfy_clip",
        "musetalk_lipsync",
        "whisper_transcribe",
    ]


def test_build_batch_plan_estimates_ephemeral_download_and_enforces_cap():
    jobs = [HubJob(job_id=f"c{i}", project="clawupload", task_type="comfy_clip") for i in range(132)]
    jobs += [HubJob(job_id=f"s{i}", project="clawupload", task_type="comfy_still") for i in range(82)]
    jobs += [HubJob(job_id=f"v{i}", project="clawupload", task_type="tts_batch") for i in range(20)]

    plan = build_batch_plan(
        jobs,
        gpu_key="l40s",
        spot=True,
        storage_mode="ephemeral",
        max_session_usd=5.0,
    )
    assert plan.job_count == 234
    assert plan.download_minutes > 0
    assert plan.estimated_usd < plan.equivalent_openrouter_usd
    assert plan.savings_pct > 70.0
    assert plan.within_cap is True

    tight = build_batch_plan(
        jobs,
        gpu_key="h100_80gb",
        spot=False,
        storage_mode="ephemeral",
        max_session_usd=1.0,
    )
    assert tight.within_cap is False


def test_rtx_5090_profile_and_480p_vs_720p_split():
    jobs = [HubJob(job_id=f"c{i}", project="clawupload", task_type="comfy_clip") for i in range(132)]
    p480 = build_batch_plan(jobs, gpu_key="rtx_5090", spot=True, resolution="480p", max_session_usd=10.0)
    p720 = build_batch_plan(jobs, gpu_key="rtx_5090", spot=True, resolution="720p", max_session_usd=10.0)
    assert p480.resolution == "480p"
    assert p720.resolution == "720p"
    assert p480.render_minutes < p720.render_minutes
    assert p480.estimated_usd < p720.estimated_usd

    repair_jobs = [
        HubJob(job_id="u1", project="clawupload", task_type="comfy_upscale"),
        HubJob(job_id="ip1", project="clawupload", task_type="comfy_ipadapter"),
        HubJob(job_id="in1", project="clawupload", task_type="comfy_inpaint"),
    ]
    ordered = sort_jobs_by_stage(repair_jobs)
    assert [j.task_type for j in ordered] == ["comfy_inpaint", "comfy_ipadapter", "comfy_upscale"]
