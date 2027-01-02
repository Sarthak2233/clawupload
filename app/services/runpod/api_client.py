"""Strict RunPod REST API v2 client (https://api.runpod.io/v2).

REST v1 and GraphQL are retired. Ephemeral pods ALWAYS force ``volumeInGb=0`` and use
``DELETE /v2/pods/{id}`` (Terminate) instead of ``stop`` to avoid the $0.20/GB/mo stopped
volume billing trap. Never injects OpenRouter or YouTube OAuth secrets into Pod env.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import requests
import yaml

from core.logger import get_logger

logger = get_logger(__name__)

RUNPOD_API_V2_BASE = "https://api.runpod.io/v2"
_PROFILES_PATH = Path(__file__).resolve().parents[3] / "config" / "runpod" / "profiles.yaml"
_FORBIDDEN_POD_ENV_RE = re.compile(
    r"(OPENROUTER|YOUTUBE|CLIENT_SECRET|CONTROL_API_BEARER|OAUTH|REFRESH_TOKEN)",
    re.IGNORECASE,
)


class RunPodApiError(RuntimeError):
    """Raised on RunPod API errors or wallet-safety invariant violations."""


def load_runpod_profiles() -> dict[str, Any]:
    if not _PROFILES_PATH.is_file():
        return {}
    return yaml.safe_load(_PROFILES_PATH.read_text(encoding="utf-8")) or {}


@dataclass
class PodSpec:
    name: str
    image: str
    gpu_id: str
    storage_mode: str = "ephemeral"  # ephemeral | network_volume
    container_disk_gb: int = 80
    volume_in_gb: int = 0
    network_volume_id: str = ""
    spot: bool = True
    env: dict[str, str] = field(default_factory=dict)


def _validate_pod_env(env: dict[str, str]) -> None:
    for key in env:
        if _FORBIDDEN_POD_ENV_RE.search(key):
            raise RunPodApiError(f"Forbidden secret key in Pod env: {key}")


def default_gpu_availability() -> list[dict[str, Any]]:
    """Baseline GPU availability table from config/runpod/profiles.yaml."""
    prof = load_runpod_profiles()
    gpus = prof.get("gpus") or {}
    out: list[dict[str, Any]] = []
    for key, meta in gpus.items():
        if not isinstance(meta, dict):
            continue
        out.append(
            {
                "key": key,
                "runpod_id": str(meta.get("runpod_id") or key),
                "label": str(meta.get("label") or key),
                "vram_gb": int(meta.get("vram_gb") or 24),
                "spot_hourly_usd": float(meta.get("spot_hourly_usd") or 1.0),
                "ondemand_hourly_usd": float(meta.get("ondemand_hourly_usd") or 1.5),
                "hourly_usd": float(meta.get("spot_hourly_usd") or 1.0),
                "available": True,
                "spot": True,
            }
        )
    return out


def pick_gpu_candidate(
    gpu_preference: str = "auto_value",
    *,
    prefer_spot: bool = True,
    availability: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Select the best available GPU matching preference order (auto_value | fastest | cheapest)."""
    prof = load_runpod_profiles()
    orders = prof.get("gpu_preference_orders") or {}
    order: list[str] = list(
        orders.get(gpu_preference) or orders.get("auto_value") or ["rtx_5090", "rtx_4090", "l40s", "h100_80gb"]
    )
    if gpu_preference in (prof.get("gpus") or {}):
        order = [gpu_preference] + [k for k in order if k != gpu_preference]

    pool = availability if availability is not None else default_gpu_availability()
    by_key = {str(item.get("key")): item for item in pool if item.get("available", True)}
    for key in order:
        if key in by_key:
            chosen = dict(by_key[key])
            if "spot_hourly_usd" in chosen and "ondemand_hourly_usd" in chosen:
                chosen["hourly_usd"] = (
                    float(chosen["spot_hourly_usd"]) if prefer_spot else float(chosen["ondemand_hourly_usd"])
                )
            chosen["spot"] = bool(prefer_spot)
            return chosen
    if pool:
        return dict(pool[0])
    return {
        "key": "l40s",
        "runpod_id": "NVIDIA L40S",
        "label": "L40S (48 GB · Best Balance)",
        "vram_gb": 48,
        "hourly_usd": 0.79 if prefer_spot else 1.19,
        "spot": bool(prefer_spot),
        "available": True,
    }


class RunPodApiClient:
    """HTTP client targeting RunPod REST API v2 exclusively."""

    def __init__(self, api_key: str, *, base_url: str = RUNPOD_API_V2_BASE, timeout: float = 30.0) -> None:
        self.api_key = (api_key or "").strip()
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def _headers(self) -> dict[str, str]:
        if not self.api_key:
            raise RunPodApiError("RUNPOD_API_KEY is not configured")
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    def list_pods(self) -> list[dict[str, Any]]:
        resp = requests.get(f"{self.base_url}/pods", headers=self._headers(), timeout=self.timeout)
        if not resp.ok:
            raise RunPodApiError(f"GET /v2/pods failed ({resp.status_code})")
        data = resp.json()
        if isinstance(data, list):
            return [p for p in data if isinstance(p, dict)]
        if isinstance(data, dict):
            return [p for p in (data.get("pods") or data.get("data") or []) if isinstance(p, dict)]
        return []

    def get_pod(self, pod_id: str) -> dict[str, Any] | None:
        resp = requests.get(f"{self.base_url}/pods/{pod_id}", headers=self._headers(), timeout=self.timeout)
        if resp.status_code == 404:
            return None
        if not resp.ok:
            raise RunPodApiError(f"GET /v2/pods/{pod_id} failed ({resp.status_code})")
        data = resp.json()
        return data if isinstance(data, dict) else None

    def create_pod(self, spec: PodSpec) -> dict[str, Any]:
        _validate_pod_env(spec.env)
        is_ephemeral = spec.storage_mode != "network_volume"
        payload: dict[str, Any] = {
            "name": spec.name,
            "image": spec.image,
            "gpu": {"id": spec.gpu_id},
            "cloudType": "ALL",
            "containerDiskInGb": int(spec.container_disk_gb),
            # Strict ephemeral rule: volumeInGb MUST be 0 to avoid $0.20/GB/mo stopped-volume fees.
            "volumeInGb": 0 if is_ephemeral else int(max(0, spec.volume_in_gb)),
            "interruptible": bool(spec.spot),
            "env": dict(spec.env),
        }
        if not is_ephemeral and spec.network_volume_id:
            payload["networkVolumeId"] = spec.network_volume_id

        resp = requests.post(
            f"{self.base_url}/pods",
            headers=self._headers(),
            json=payload,
            timeout=self.timeout,
        )
        if not resp.ok:
            raise RunPodApiError(f"POST /v2/pods failed ({resp.status_code}): {str(resp.text)[:300]}")
        data = resp.json()
        return data if isinstance(data, dict) else {}

    def stop_pod(self, pod_id: str, *, storage_mode: str = "ephemeral") -> bool:
        """Stop is forbidden for ephemeral pods (must terminate via DELETE to reach $0/mo)."""
        if storage_mode == "ephemeral":
            raise ValueError("Ephemeral pods must call terminate_pod() (DELETE /v2/pods/{id}), never stop_pod().")
        resp = requests.post(
            f"{self.base_url}/pods/{pod_id}/stop",
            headers=self._headers(),
            timeout=self.timeout,
        )
        if resp.status_code == 404:
            return True
        if not resp.ok:
            raise RunPodApiError(f"POST /v2/pods/{pod_id}/stop failed ({resp.status_code})")
        return True

    def terminate_pod(self, pod_id: str) -> bool:
        """Idempotently terminate a pod (DELETE /v2/pods/{id} -> $0/hr and $0/mo)."""
        resp = requests.delete(
            f"{self.base_url}/pods/{pod_id}",
            headers=self._headers(),
            timeout=self.timeout,
        )
        if resp.status_code == 404:
            return True
        if not resp.ok:
            raise RunPodApiError(f"DELETE /v2/pods/{pod_id} failed ({resp.status_code})")
        logger.info("Terminated RunPod pod %s ($0/hr, $0/mo).", pod_id)
        return True
