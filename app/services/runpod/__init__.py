"""Ultra-budget Ephemeral RunPod batch compute plane (REST API v2 + R2 mailbox + watchdog)."""

from services.runpod.api_client import PodSpec, RunPodApiClient, RunPodApiError, pick_gpu_candidate
from services.runpod.batch_planner import BatchPlan, build_batch_plan, sort_jobs_by_stage
from services.runpod.r2_mailbox import LocalMailbox, R2Mailbox, SecretInMailboxError, build_mailbox
from services.runpod.watchdog import RunPodWatchdog, build_default_watchdog

__all__ = [
    "BatchPlan",
    "LocalMailbox",
    "PodSpec",
    "R2Mailbox",
    "RunPodApiClient",
    "RunPodApiError",
    "RunPodWatchdog",
    "SecretInMailboxError",
    "build_batch_plan",
    "build_default_watchdog",
    "build_mailbox",
    "pick_gpu_candidate",
    "sort_jobs_by_stage",
]
