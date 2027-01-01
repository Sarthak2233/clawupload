"""Zero-egress Cloudflare R2 / S3 transit mailbox with local mirror support.

Reuses ``HubJob`` / ``HubResult`` / ``HubHeartbeat`` so Free Colab T4 and Ephemeral
RunPod Pods share one exact queue protocol. Automatically supports Spot preemption resume
(skip jobs with existing ``done/<job_id>.json``) and post-sync cleanup (stay in R2's 10 GB free tier).
"""

from __future__ import annotations

import json
import re
import shutil
import tempfile
from pathlib import Path
from typing import Any, Protocol

from core.logger import get_logger
from services.compute_hub.models import HubHeartbeat, HubJob, utc_now_iso

logger = get_logger(__name__)

_SECRET_KEY_RE = re.compile(
    r"(API_KEY|ACCESS_TOKEN|REFRESH_TOKEN|CLIENT_SECRET|BEARER_TOKEN|PRIVATE_KEY|PASSWORD|SECRET)",
    re.IGNORECASE,
)


class SecretInMailboxError(ValueError):
    """Raised when caller tries to write secret material into an R2/Drive job manifest."""


def _assert_no_secrets(obj: Any, path: str = "root") -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            if _SECRET_KEY_RE.search(str(k)):
                raise SecretInMailboxError(f"Forbidden secret key '{k}' at {path}")
            _assert_no_secrets(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            _assert_no_secrets(item, f"{path}[{idx}]")


class MailboxProtocol(Protocol):
    def enqueue_job(self, job: HubJob, *, skip_if_done: bool = True) -> bool: ...
    def list_pending_jobs(self) -> list[HubJob]: ...
    def list_done_jobs(self) -> list[HubJob]: ...
    def is_job_done(self, job_id: str) -> bool: ...
    def upload_output(self, job: HubJob, local_path: Path, name: str) -> str: ...
    def mark_done(self, job: HubJob, *, output_names: list[str]) -> None: ...
    def list_outputs(self, job: HubJob) -> list[str]: ...
    def sync_outputs_to_local(self, job: HubJob, dest_dir: Path, *, cleanup_remote: bool = True) -> list[Path]: ...
    def write_heartbeat(self, payload: dict[str, Any]) -> None: ...
    def read_heartbeat(self) -> HubHeartbeat: ...


class LocalMailbox:
    """Directory-backed mailbox (for offline staging, dev, and deterministic tests)."""

    def __init__(self, root: Path | str) -> None:
        self.root = Path(root)
        self.writable = True
        for sub in ("jobs/pending", "jobs/running", "jobs/done", "jobs/failed", "inputs", "outputs"):
            try:
                (self.root / sub).mkdir(parents=True, exist_ok=True)
            except PermissionError:
                if self.writable:
                    logger.warning(
                        "LocalMailbox path %s is not writable; read-only fallback active (fix ownership or use R2).",
                        self.root,
                    )
                self.writable = False
                break

    def _atomic_json(self, path: Path, payload: dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile("w", delete=False, dir=str(path.parent), encoding="utf-8") as tmp:
            json.dump(payload, tmp, indent=2)
            tmp_path = Path(tmp.name)
        tmp_path.replace(path)

    def is_job_done(self, job_id: str) -> bool:
        return (self.root / "jobs" / "done" / f"{job_id}.json").is_file()

    def enqueue_job(self, job: HubJob, *, skip_if_done: bool = True) -> bool:
        payload = job.to_dict()
        _assert_no_secrets(payload)
        if skip_if_done and self.is_job_done(job.job_id):
            return False
        self._atomic_json(self.root / "jobs" / "pending" / f"{job.job_id}.json", payload)
        return True

    def list_pending_jobs(self) -> list[HubJob]:
        pending_dir = self.root / "jobs" / "pending"
        if not pending_dir.is_dir():
            return []
        out: list[HubJob] = []
        for path in sorted(pending_dir.glob("*.json")):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                out.append(
                    HubJob(
                        job_id=str(data["job_id"]),
                        project=str(data.get("project") or "clawupload"),
                        task_type=str(data.get("task_type") or "comfy_still"),
                        inputs=dict(data.get("inputs") or {}),
                        preferred_gpu_tier=str(data.get("preferred_gpu_tier") or "T4_light"),
                        asset_files=list(data.get("asset_files") or []),
                        created_at=str(data.get("created_at") or utc_now_iso()),
                    )
                )
            except Exception as exc:
                logger.warning("Skipping invalid pending job %s: %s", path.name, exc)
        return out

    def list_done_jobs(self) -> list[HubJob]:
        done_dir = self.root / "jobs" / "done"
        if not done_dir.is_dir():
            return []
        out: list[HubJob] = []
        for path in sorted(done_dir.glob("*.json")):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                out.append(
                    HubJob(
                        job_id=str(data["job_id"]),
                        project=str(data.get("project") or "clawupload"),
                        task_type=str(data.get("task_type") or "comfy_still"),
                    )
                )
            except Exception as exc:
                logger.warning("Skipping invalid done job %s: %s", path.name, exc)
        return out

    def upload_output(self, job: HubJob, local_path: Path, name: str) -> str:
        dst = self.root / job.output_rel_dir() / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(local_path, dst)
        return f"{job.output_rel_dir()}/{name}"

    def mark_done(self, job: HubJob, *, output_names: list[str]) -> None:
        self._atomic_json(
            self.root / "jobs" / "done" / f"{job.job_id}.json",
            {
                "job_id": job.job_id,
                "project": job.project,
                "task_type": job.task_type,
                "outputs": list(output_names),
                "completed_at": utc_now_iso(),
            },
        )
        pending_file = self.root / "jobs" / "pending" / f"{job.job_id}.json"
        if pending_file.is_file():
            pending_file.unlink()

    def list_outputs(self, job: HubJob) -> list[str]:
        out_dir = self.root / job.output_rel_dir()
        if not out_dir.is_dir():
            return []
        return sorted(p.name for p in out_dir.iterdir() if p.is_file())

    def sync_outputs_to_local(self, job: HubJob, dest_dir: Path, *, cleanup_remote: bool = True) -> list[Path]:
        out_dir = self.root / job.output_rel_dir()
        if not out_dir.is_dir():
            return []
        dest_dir.mkdir(parents=True, exist_ok=True)
        pulled: list[Path] = []
        for src in sorted(out_dir.iterdir()):
            if not src.is_file():
                continue
            dst = dest_dir / src.name
            shutil.copy2(src, dst)
            pulled.append(dst)
            if cleanup_remote:
                src.unlink()
        if cleanup_remote and out_dir.is_dir() and not any(out_dir.iterdir()):
            out_dir.rmdir()
        return pulled

    def write_heartbeat(self, payload: dict[str, Any]) -> None:
        _assert_no_secrets(payload)
        self._atomic_json(self.root / "heartbeat.json", payload)

    def read_heartbeat(self) -> HubHeartbeat:
        path = self.root / "heartbeat.json"
        if not path.is_file():
            return HubHeartbeat(online=False)
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return HubHeartbeat(
                online=bool(data.get("online", False)),
                state=str(data.get("state") or "offline"),
                gpu=data.get("gpu"),
                profile=data.get("profile"),
                accelerator=data.get("accelerator"),
                vram_gb=data.get("vram_gb"),
                capabilities=list(data.get("capabilities") or []),
                engines=dict(data.get("engines") or {}),
                pending=int(data.get("pending") or 0),
                current_job=data.get("current_job"),
                updated_at=data.get("updated_at"),
            )
        except Exception:
            return HubHeartbeat(online=False)


class R2Mailbox:
    """S3-compatible Cloudflare R2 transit mailbox (10 GB free tier, $0 egress)."""

    def __init__(self, *, endpoint: str, bucket: str, access_key_id: str, secret_access_key: str) -> None:
        import boto3

        self.bucket = bucket
        self.s3 = boto3.client(
            "s3",
            endpoint_url=endpoint,
            aws_access_key_id=access_key_id,
            aws_secret_access_key=secret_access_key,
            region_name="auto",
        )

    def _put_json(self, key: str, payload: dict[str, Any]) -> None:
        self.s3.put_object(
            Bucket=self.bucket,
            Key=key,
            Body=json.dumps(payload, indent=2).encode("utf-8"),
            ContentType="application/json",
        )

    def _key_exists(self, key: str) -> bool:
        try:
            self.s3.head_object(Bucket=self.bucket, Key=key)
            return True
        except Exception:
            return False

    def is_job_done(self, job_id: str) -> bool:
        return self._key_exists(f"jobs/done/{job_id}.json")

    def enqueue_job(self, job: HubJob, *, skip_if_done: bool = True) -> bool:
        payload = job.to_dict()
        _assert_no_secrets(payload)
        if skip_if_done and self.is_job_done(job.job_id):
            return False
        self._put_json(f"jobs/pending/{job.job_id}.json", payload)
        return True

    def list_pending_jobs(self) -> list[HubJob]:
        resp = self.s3.list_objects_v2(Bucket=self.bucket, Prefix="jobs/pending/")
        out: list[HubJob] = []
        for obj in resp.get("Contents") or []:
            key = str(obj.get("Key") or "")
            if not key.endswith(".json"):
                continue
            body = self.s3.get_object(Bucket=self.bucket, Key=key)["Body"].read().decode("utf-8")
            data = json.loads(body)
            out.append(
                HubJob(
                    job_id=str(data["job_id"]),
                    project=str(data.get("project") or "clawupload"),
                    task_type=str(data.get("task_type") or "comfy_still"),
                    inputs=dict(data.get("inputs") or {}),
                    preferred_gpu_tier=str(data.get("preferred_gpu_tier") or "T4_light"),
                    asset_files=list(data.get("asset_files") or []),
                    created_at=str(data.get("created_at") or utc_now_iso()),
                )
            )
        return out

    def list_done_jobs(self) -> list[HubJob]:
        resp = self.s3.list_objects_v2(Bucket=self.bucket, Prefix="jobs/done/")
        out: list[HubJob] = []
        for obj in resp.get("Contents") or []:
            key = str(obj.get("Key") or "")
            if not key.endswith(".json"):
                continue
            body = self.s3.get_object(Bucket=self.bucket, Key=key)["Body"].read().decode("utf-8")
            data = json.loads(body)
            out.append(
                HubJob(
                    job_id=str(data["job_id"]),
                    project=str(data.get("project") or "clawupload"),
                    task_type=str(data.get("task_type") or "comfy_still"),
                )
            )
        return out

    def upload_output(self, job: HubJob, local_path: Path, name: str) -> str:
        key = f"{job.output_rel_dir()}/{name}"
        self.s3.upload_file(str(local_path), self.bucket, key)
        return key

    def mark_done(self, job: HubJob, *, output_names: list[str]) -> None:
        self._put_json(
            f"jobs/done/{job.job_id}.json",
            {
                "job_id": job.job_id,
                "project": job.project,
                "task_type": job.task_type,
                "outputs": list(output_names),
                "completed_at": utc_now_iso(),
            },
        )
        self.s3.delete_object(Bucket=self.bucket, Key=f"jobs/pending/{job.job_id}.json")

    def list_outputs(self, job: HubJob) -> list[str]:
        prefix = f"{job.output_rel_dir()}/"
        resp = self.s3.list_objects_v2(Bucket=self.bucket, Prefix=prefix)
        return sorted(
            str(o["Key"]).removeprefix(prefix)
            for o in (resp.get("Contents") or [])
            if str(o.get("Key") or "").startswith(prefix)
        )

    def sync_outputs_to_local(self, job: HubJob, dest_dir: Path, *, cleanup_remote: bool = True) -> list[Path]:
        prefix = f"{job.output_rel_dir()}/"
        names = self.list_outputs(job)
        dest_dir.mkdir(parents=True, exist_ok=True)
        pulled: list[Path] = []
        for name in names:
            key = f"{prefix}{name}"
            dst = dest_dir / name
            self.s3.download_file(self.bucket, key, str(dst))
            pulled.append(dst)
            if cleanup_remote:
                self.s3.delete_object(Bucket=self.bucket, Key=key)
        return pulled

    def write_heartbeat(self, payload: dict[str, Any]) -> None:
        _assert_no_secrets(payload)
        self._put_json("heartbeat.json", payload)

    def read_heartbeat(self) -> HubHeartbeat:
        try:
            body = self.s3.get_object(Bucket=self.bucket, Key="heartbeat.json")["Body"].read().decode("utf-8")
            data = json.loads(body)
            return HubHeartbeat(
                online=bool(data.get("online", False)),
                state=str(data.get("state") or "offline"),
                gpu=data.get("gpu"),
                profile=data.get("profile"),
                accelerator=data.get("accelerator"),
                vram_gb=data.get("vram_gb"),
                capabilities=list(data.get("capabilities") or []),
                engines=dict(data.get("engines") or {}),
                pending=int(data.get("pending") or 0),
                current_job=data.get("current_job"),
                updated_at=data.get("updated_at"),
            )
        except Exception:
            return HubHeartbeat(online=False)


def build_mailbox(*, local_dir: Path | str = "compute_hub", r2_config: dict[str, str] | None = None) -> MailboxProtocol:
    """Use Cloudflare R2 when all 4 credentials are configured, else local directory mirror."""
    cfg = r2_config or {}
    if all(cfg.get(k) for k in ("endpoint", "bucket", "access_key_id", "secret_access_key")):
        return R2Mailbox(
            endpoint=cfg["endpoint"],
            bucket=cfg["bucket"],
            access_key_id=cfg["access_key_id"],
            secret_access_key=cfg["secret_access_key"],
        )
    return LocalMailbox(local_dir)
