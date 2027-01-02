"""Stage-batched Ephemeral RunPod worker with R2 checkpointing & Dead-Man Switch.

Polls Cloudflare R2 ``jobs/pending/``, executes in strict stage order
(stills -> voice -> clips -> lipsync -> whisper), uploads every output immediately
for Spot preemption safety, and self-terminates via ``DELETE /v2/pods/{id}`` when
idle, over ``max_session_minutes``, or over ``max_session_usd``.
"""

from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

RUNPOD_API_V2_BASE = "https://api.runpod.io/v2"
STAGE_ORDER = [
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


def should_terminate(
    *,
    elapsed_sec: float,
    idle_sec: float,
    estimated_usd: float,
    max_session_minutes: float = 90.0,
    idle_timeout_sec: float = 120.0,
    max_session_usd: float = 5.0,
) -> str | None:
    """Return termination reason string when any Dead-Man Switch condition triggers."""
    if elapsed_sec >= max_session_minutes * 60.0:
        return "max_session_minutes"
    if estimated_usd >= max_session_usd:
        return "max_session_usd"
    if idle_sec >= idle_timeout_sec:
        return "idle_timeout"
    return None


def self_terminate(pod_id: str, api_key: str) -> bool:
    import requests

    if not pod_id or not api_key:
        return False
    try:
        resp = requests.delete(
            f"{RUNPOD_API_V2_BASE}/pods/{pod_id}",
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=20,
        )
        return resp.ok or resp.status_code == 404
    except Exception:
        return False


def _utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _s3_client():
    import boto3

    return boto3.client(
        "s3",
        endpoint_url=os.environ["R2_ENDPOINT"],
        aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"],
        aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
        region_name="auto",
    )


def _write_heartbeat(s3: Any, bucket: str, payload: dict[str, Any]) -> None:
    s3.put_object(
        Bucket=bucket,
        Key="heartbeat.json",
        Body=json.dumps(payload, indent=2).encode("utf-8"),
        ContentType="application/json",
    )


def _run_whisper(job: dict[str, Any], work_dir: Path) -> list[Path]:
    from faster_whisper import WhisperModel

    inputs = job.get("inputs") or {}
    audio_path = str(inputs.get("audio_path") or "")
    model = WhisperModel(str(inputs.get("model") or "large-v3-turbo"), device="cuda", compute_type="float16")
    segments, _ = model.transcribe(audio_path)
    out = work_dir / f"{job['job_id']}_transcript.json"
    out.write_text(
        json.dumps([{"start": s.start, "end": s.end, "text": s.text} for s in segments], indent=2),
        encoding="utf-8",
    )
    return [out]


def _dispatch_comfyui_http(job: dict[str, Any], work_dir: Path, base_url: str) -> list[Path]:
    """Queue a ComfyUI API workflow on headless 127.0.0.1:8188 inside the RunPod container."""
    import requests

    inputs = job.get("inputs") or {}
    wf_path = Path(str(inputs.get("workflow_json") or f"/workspace/workflows/{job.get('task_type')}.json"))
    if not wf_path.is_file():
        raise RuntimeError(f"ComfyUI workflow template missing inside worker image: {wf_path}")
    raw = wf_path.read_text(encoding="utf-8")
    raw = raw.replace("{{PROMPT}}", str(inputs.get("prompt") or inputs.get("prompt_patch") or ""))
    raw = raw.replace("{{FIRST_FRAME}}", str(inputs.get("first_frame") or ""))
    payload = {"prompt": json.loads(raw)}
    r = requests.post(f"{base_url.rstrip('/')}/prompt", json=payload, timeout=60)
    r.raise_for_status()
    prompt_id = str(r.json()["prompt_id"])
    deadline = time.monotonic() + 600.0
    while time.monotonic() < deadline:
        hr = requests.get(f"{base_url.rstrip('/')}/history/{prompt_id}", timeout=15)
        if hr.ok and prompt_id in hr.json():
            entry = hr.json()[prompt_id]
            for node_out in (entry.get("outputs") or {}).values():
                items = node_out.get("images") or node_out.get("gifs") or node_out.get("videos") or []
                if items:
                    it = items[0]
                    vr = requests.get(
                        f"{base_url.rstrip('/')}/view",
                        params={"filename": it["filename"], "subfolder": it.get("subfolder", ""), "type": it.get("type", "output")},
                        timeout=60,
                    )
                    vr.raise_for_status()
                    out_name = str(inputs.get("output_name") or f"{job['job_id']}_{it['filename']}")
                    dest = work_dir / out_name
                    dest.write_bytes(vr.content)
                    return [dest]
            break
        time.sleep(2.0)
    raise RuntimeError(f"ComfyUI did not return output for {job['job_id']}")


def _execute_job(job: dict[str, Any], work_dir: Path) -> list[Path]:
    """Dispatch stage handler to installed GPU backend inside the RunPod container."""
    task = str(job.get("task_type") or "")
    if task == "whisper_transcribe":
        return _run_whisper(job, work_dir)
    comfy_tasks = {
        "comfy_still",
        "comfy_inpaint",
        "comfy_ipadapter",
        "comfy_controlnet",
        "comfy_clip",
        "comfy_upscale",
    }
    if task in comfy_tasks:
        comfy_url = os.getenv("COMFYUI_BASE_URL", "").strip()
        if comfy_url:
            return _dispatch_comfyui_http(job, work_dir, comfy_url)
        raise RuntimeError(
            f"Stage '{task}' requires ComfyUI running (set COMFYUI_BASE_URL=http://127.0.0.1:8188 in worker image). "
            "See docs/RUNPOD_SETUP_AND_SAVINGS.md."
        )
    if task in ("tts_batch", "tts_voice_design", "musetalk_lipsync", "rife_interpolate"):
        raise RuntimeError(
            f"Stage '{task}' requires its companion backend installed in the worker image "
            "(qwen-tts for tts_*, MuseTalk for musetalk_lipsync, RIFE for rife_interpolate). "
            "See docs/RUNPOD_SETUP_AND_SAVINGS.md."
        )
    raise ValueError(f"Unsupported RunPod task_type: {task}")


def main() -> int:
    pod_id = os.getenv("RUNPOD_POD_ID", "").strip()
    api_key = os.getenv("RUNPOD_API_KEY", "").strip()
    bucket = os.getenv("R2_BUCKET", "").strip()
    hourly_usd = float(os.getenv("RUNPOD_HOURLY_USD", "0.79"))
    max_minutes = float(os.getenv("RUNPOD_MAX_SESSION_MINUTES", "90"))
    idle_timeout = float(os.getenv("RUNPOD_IDLE_TIMEOUT_SEC", "120"))
    max_usd = float(os.getenv("RUNPOD_MAX_SESSION_USD", "5.0"))

    if not bucket:
        print("[worker] R2_BUCKET missing; self-terminating safely.")
        self_terminate(pod_id, api_key)
        return 1

    s3 = _s3_client()
    started = time.monotonic()
    last_work = time.monotonic()
    work_dir = Path("/tmp/clawupload_work")
    work_dir.mkdir(parents=True, exist_ok=True)
    completed = 0

    try:
        while True:
            elapsed = time.monotonic() - started
            idle = time.monotonic() - last_work
            est_usd = (elapsed / 3600.0) * hourly_usd
            reason = should_terminate(
                elapsed_sec=elapsed,
                idle_sec=idle,
                estimated_usd=est_usd,
                max_session_minutes=max_minutes,
                idle_timeout_sec=idle_timeout,
                max_session_usd=max_usd,
            )
            if reason:
                print(f"[worker] Dead-Man Switch triggered: {reason} (spent ~${est_usd:.4f}).")
                _write_heartbeat(
                    s3,
                    bucket,
                    {
                        "online": False,
                        "state": "terminating",
                        "reason": reason,
                        "completed": completed,
                        "estimated_usd": round(est_usd, 4),
                        "updated_at": _utc_iso(),
                    },
                )
                break

            resp = s3.list_objects_v2(Bucket=bucket, Prefix="jobs/pending/")
            keys = sorted(o["Key"] for o in (resp.get("Contents") or []) if o["Key"].endswith(".json"))
            if not keys:
                _write_heartbeat(
                    s3,
                    bucket,
                    {
                        "online": True,
                        "state": "idle",
                        "pending": 0,
                        "completed": completed,
                        "estimated_usd": round(est_usd, 4),
                        "updated_at": _utc_iso(),
                    },
                )
                time.sleep(15)
                continue

            jobs: list[tuple[str, dict[str, Any]]] = []
            for key in keys:
                raw = s3.get_object(Bucket=bucket, Key=key)["Body"].read().decode("utf-8")
                jobs.append((key, json.loads(raw)))
            rank = {t: i for i, t in enumerate(STAGE_ORDER)}
            jobs.sort(key=lambda pair: rank.get(str(pair[1].get("task_type")), len(STAGE_ORDER)))

            key, job = jobs[0]
            job_id = str(job["job_id"])
            project = str(job.get("project") or "clawupload")
            _write_heartbeat(
                s3,
                bucket,
                {
                    "online": True,
                    "state": "running",
                    "current_job": job_id,
                    "pending": len(jobs),
                    "completed": completed,
                    "estimated_usd": round(est_usd, 4),
                    "updated_at": _utc_iso(),
                },
            )
            outputs = _execute_job(job, work_dir)
            out_names: list[str] = []
            for out_path in outputs:
                s3.upload_file(str(out_path), bucket, f"outputs/{project}/{job_id}/{out_path.name}")
                out_names.append(out_path.name)
            s3.put_object(
                Bucket=bucket,
                Key=f"jobs/done/{job_id}.json",
                Body=json.dumps({"job_id": job_id, "outputs": out_names, "completed_at": _utc_iso()}).encode("utf-8"),
                ContentType="application/json",
            )
            s3.delete_object(Bucket=bucket, Key=key)
            completed += 1
            last_work = time.monotonic()
    finally:
        self_terminate(pod_id, api_key)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
