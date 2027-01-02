"""TDD tests for RunPod REST API v2 client (zero v1/GraphQL, strict ephemeral volumeInGb=0)."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from services.runpod.api_client import (
    PodSpec,
    RunPodApiClient,
    RunPodApiError,
    pick_gpu_candidate,
)


def _mock_resp(payload=None, status_code=200):
    m = MagicMock()
    m.ok = 200 <= status_code < 300
    m.status_code = status_code
    m.json.return_value = payload if payload is not None else {}
    m.text = ""
    return m


def test_create_ephemeral_pod_uses_v2_and_forces_zero_volume_disk():
    client = RunPodApiClient(api_key="rp_test_key")
    spec = PodSpec(
        name="clawupload-batch-001",
        image="runpod/pytorch:2.4.0-py3.11-cuda12.4.1-devel-ubuntu22.04",
        gpu_id="NVIDIA L40S",
        storage_mode="ephemeral",
        container_disk_gb=80,
        volume_in_gb=100,  # caller tried passing non-zero volume disk!
        spot=True,
        env={"R2_BUCKET": "my-bucket", "R2_ENDPOINT": "https://x.r2.cloudflarestorage.com"},
    )
    with patch("services.runpod.api_client.requests.post", return_value=_mock_resp({"id": "pod_abc"})) as mock_post:
        created = client.create_pod(spec)

    assert created["id"] == "pod_abc"
    url = mock_post.call_args.args[0]
    body = mock_post.call_args.kwargs["json"]
    headers = mock_post.call_args.kwargs["headers"]
    assert url == "https://api.runpod.io/v2/pods"
    assert headers["Authorization"] == "Bearer rp_test_key"
    assert body["volumeInGb"] == 0  # strictly enforced to eliminate $0.20/GB/mo trap
    assert body["containerDiskInGb"] == 80
    assert body["interruptible"] is True


def test_create_pod_rejects_forbidden_secrets_in_pod_env():
    client = RunPodApiClient(api_key="rp_test_key")
    spec = PodSpec(
        name="clawupload-bad",
        image="runpod/pytorch:2.4.0",
        gpu_id="NVIDIA L40S",
        env={"OPENROUTER_API_KEY": "sk-or-must-not-leak"},
    )
    with pytest.raises(RunPodApiError):
        client.create_pod(spec)


def test_terminate_pod_uses_delete_v2_and_handles_404_idempotently():
    client = RunPodApiClient(api_key="rp_test_key")
    with patch("services.runpod.api_client.requests.delete", return_value=_mock_resp({}, 204)) as mock_del:
        assert client.terminate_pod("pod_123") is True
    assert mock_del.call_args.args[0] == "https://api.runpod.io/v2/pods/pod_123"

    with patch("services.runpod.api_client.requests.delete", return_value=_mock_resp({}, 404)):
        assert client.terminate_pod("pod_gone") is True


def test_stop_pod_forbidden_on_ephemeral_mode():
    client = RunPodApiClient(api_key="rp_test_key")
    with pytest.raises(ValueError, match="terminate"):
        client.stop_pod("pod_123", storage_mode="ephemeral")


def test_pick_gpu_candidate_respects_preference_order():
    avail = [
        {"key": "h100_80gb", "spot": True, "available": True, "hourly_usd": 1.99},
        {"key": "l40s", "spot": True, "available": True, "hourly_usd": 0.79},
        {"key": "rtx_5090", "spot": True, "available": True, "hourly_usd": 0.69},
        {"key": "rtx_4090", "spot": True, "available": True, "hourly_usd": 0.34},
    ]
    assert pick_gpu_candidate("auto_value", prefer_spot=True, availability=avail)["key"] == "rtx_5090"
    assert pick_gpu_candidate("fastest", prefer_spot=True, availability=avail)["key"] == "h100_80gb"
    assert pick_gpu_candidate("cheapest", prefer_spot=True, availability=avail)["key"] == "rtx_4090"
