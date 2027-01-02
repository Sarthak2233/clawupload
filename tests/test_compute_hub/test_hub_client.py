import json
from datetime import datetime, timedelta, timezone

import pytest

from core.state import StudioState
from services.compute_hub.client import (
    ComputeHubClient,
    SecretInManifestError,
    budget_mode,
    hub_enabled,
    should_route_to_hub,
    tpu_media_policy,
)
from services.compute_hub.models import HubJob


def _write_heartbeat(
    root,
    *,
    age_sec: float = 0,
    state: str = "working",
    gpu: str = "L4",
    profile: str | None = None,
    accelerator: str | None = None,
    capabilities: list[str] | None = None,
    vram_gb: float | None = None,
):
    ts = (datetime.now(timezone.utc) - timedelta(seconds=age_sec)).isoformat()
    payload = {"updated_at": ts, "state": state, "gpu": gpu, "pending": 1}
    if profile is not None:
        payload["profile"] = profile
    if accelerator is not None:
        payload["accelerator"] = accelerator
    if capabilities is not None:
        payload["capabilities"] = capabilities
    if vram_gb is not None:
        payload["vram_gb"] = vram_gb
    hb = root / "heartbeat.json"
    hb.parent.mkdir(parents=True, exist_ok=True)
    hb.write_text(json.dumps(payload), encoding="utf-8")


def test_heartbeat_fresh_stale_and_missing(tmp_path):
    client = ComputeHubClient(hub_dir=tmp_path, heartbeat_stale_sec=180)
    assert client.read_heartbeat().online is False

    _write_heartbeat(
        tmp_path,
        age_sec=10,
        gpu="T4",
        state="idle",
        profile="free_t4",
        accelerator="cuda",
        vram_gb=15.0,
        capabilities=["hello_gpu", "llm_batch", "tts_batch", "comfy_still"],
    )
    hb = client.read_heartbeat()
    assert hb.online is True
    assert hb.gpu == "T4"
    assert hb.profile == "free_t4"
    assert hb.accelerator == "cuda"
    assert hb.vram_gb == 15.0
    assert "tts_batch" in hb.capabilities

    _write_heartbeat(tmp_path, age_sec=300, gpu="L4", state="working")
    assert client.read_heartbeat().online is False


def test_submit_and_reject_secret_keys(tmp_path):
    client = ComputeHubClient(hub_dir=tmp_path)
    bad = HubJob(
        job_id="bad1",
        project="clawupload",
        task_type="comfy_still",
        inputs={"prompt": "ok", "OPENROUTER_API_KEY": "sk-secret"},
    )
    with pytest.raises(SecretInManifestError):
        client.submit_job(bad)

    bad2 = HubJob(
        job_id="bad2",
        project="clawupload",
        task_type="llm_batch",
        inputs={"YOUTUBE_ACCESS_TOKEN_JSON": "{}"},
    )
    with pytest.raises(SecretInManifestError):
        client.submit_job(bad2)

    good = HubJob(
        job_id="ok1",
        project="clawupload",
        task_type="comfy_still",
        inputs={"prompt": "lighthouse at dusk", "aspect_ratio": "9:16"},
    )
    path = client.submit_job(good)
    assert path.is_file()
    assert path.parent == tmp_path / "jobs" / "pending"
    assert not list((tmp_path / "jobs" / "pending").glob("*.tmp"))


def test_offline_fail_fast_does_not_queue_orphan_by_default(tmp_path):
    client = ComputeHubClient(hub_dir=tmp_path, heartbeat_stale_sec=180)
    job = HubJob(job_id="j_off", project="clawupload", task_type="comfy_still", inputs={"prompt": "cat"})
    res = client.request_and_wait(job, wait_seconds=5, poll_interval=0.05)
    assert res.status == "offline"
    assert not (tmp_path / "jobs" / "pending" / "clawupload_j_off.json").exists()


def test_offline_enqueue_when_explicit(tmp_path):
    client = ComputeHubClient(hub_dir=tmp_path, heartbeat_stale_sec=180)
    job = HubJob(job_id="j_exp", project="clawupload", task_type="comfy_still", inputs={"prompt": "cat"})
    res = client.request_and_wait(job, wait_seconds=5, poll_interval=0.05, enqueue_if_offline=True)
    assert res.status == "offline"
    assert (tmp_path / "jobs" / "pending" / "clawupload_j_exp.json").is_file()


def test_existing_output_hit_works_even_when_colab_offline(tmp_path):
    client = ComputeHubClient(hub_dir=tmp_path)
    out_dir = tmp_path / "outputs" / "clawupload" / "j_cached"
    out_dir.mkdir(parents=True)
    asset = out_dir / "still.png"
    asset.write_bytes(b"PNGDATA")

    job = HubJob(job_id="j_cached", project="clawupload", task_type="comfy_still", inputs={"prompt": "cat"})
    res = client.request_and_wait(job, wait_seconds=1, poll_interval=0.05)
    assert res.status == "hit"
    assert asset in res.paths


def test_failed_job_marker_returns_failed_immediately(tmp_path):
    _write_heartbeat(tmp_path, age_sec=5, gpu="L4", state="working")
    client = ComputeHubClient(hub_dir=tmp_path, heartbeat_stale_sec=180)
    failed = tmp_path / "jobs" / "failed"
    failed.mkdir(parents=True)
    (failed / "clawupload_j_fail.json").write_text(json.dumps({"error": "OOM"}), encoding="utf-8")

    job = HubJob(job_id="j_fail", project="clawupload", task_type="comfy_clip", inputs={"prompt": "run"})
    res = client.request_and_wait(job, wait_seconds=5, poll_interval=0.05)
    assert res.status == "failed"
    assert "OOM" in (res.error or "")


def test_timeout_cleans_pending_but_preserves_running(tmp_path):
    _write_heartbeat(tmp_path, age_sec=5, gpu="T4", state="working")
    client = ComputeHubClient(hub_dir=tmp_path, heartbeat_stale_sec=180)
    job = HubJob(job_id="j_to", project="clawupload", task_type="comfy_still", inputs={"prompt": "slow"})
    res = client.request_and_wait(job, wait_seconds=0.12, poll_interval=0.04)
    assert res.status == "timeout"
    assert not (tmp_path / "jobs" / "pending" / "clawupload_j_to.json").exists()

    running = tmp_path / "jobs" / "running"
    running.mkdir(parents=True, exist_ok=True)
    job_run = HubJob(job_id="j_run", project="clawupload", task_type="comfy_still", inputs={"prompt": "busy"})
    run_file = running / job_run.filename()
    run_file.write_text("{}", encoding="utf-8")
    res2 = client.request_and_wait(job_run, wait_seconds=0.08, poll_interval=0.04)
    assert res2.status == "timeout"
    assert run_file.is_file()


def test_tpu_v5e1_allows_llm_and_defers_or_rejects_media(tmp_path, monkeypatch):
    _write_heartbeat(
        tmp_path,
        age_sec=5,
        gpu="TPU v5e-1",
        profile="free_tpu_v5e1",
        accelerator="tpu",
        vram_gb=16.0,
        capabilities=["llm_batch", "hello_gpu", "python_script"],
    )
    client = ComputeHubClient(hub_dir=tmp_path)

    # Media deferred to T4 when policy=defer_to_t4
    monkeypatch.setenv("COLAB_HUB_TPU_MEDIA_POLICY", "defer_to_t4")
    still_job = HubJob(job_id="tpu_img", project="clawupload", task_type="comfy_still", inputs={"prompt": "sky"})
    res_defer = client.request_and_wait(still_job, wait_seconds=0.1, poll_interval=0.02)
    assert res_defer.status == "deferred_t4"
    assert (tmp_path / "jobs" / "pending" / still_job.filename()).is_file()

    # Media skipped straight to OpenRouter when policy=openrouter
    monkeypatch.setenv("COLAB_HUB_TPU_MEDIA_POLICY", "openrouter")
    still_job2 = HubJob(job_id="tpu_img2", project="clawupload", task_type="comfy_still", inputs={"prompt": "sea"})
    res_skip = client.request_and_wait(still_job2, wait_seconds=0.1, poll_interval=0.02)
    assert res_skip.status == "unsupported"
    assert not (tmp_path / "jobs" / "pending" / still_job2.filename()).exists()


def test_free_t4_skips_comfy_clip_unless_opted_in(tmp_path, monkeypatch):
    _write_heartbeat(
        tmp_path,
        age_sec=5,
        gpu="Tesla T4",
        profile="free_t4",
        accelerator="cuda",
        vram_gb=15.0,
        capabilities=["hello_gpu", "llm_batch", "tts_batch", "comfy_still", "comfy_clip"],
    )
    client = ComputeHubClient(hub_dir=tmp_path)
    monkeypatch.setenv("COLAB_HUB_ALLOW_FREE_T4_CLIPS", "0")
    clip = HubJob(job_id="clip_t4", project="clawupload", task_type="comfy_clip", inputs={"prompt": "rain"})
    res = client.request_and_wait(clip, wait_seconds=0.08, poll_interval=0.02)
    assert res.status == "unsupported"
    assert not (tmp_path / "jobs" / "pending" / clip.filename()).exists()

    monkeypatch.setenv("COLAB_HUB_ALLOW_FREE_T4_CLIPS", "1")
    res_allowed = client.request_and_wait(clip, wait_seconds=0.08, poll_interval=0.02)
    assert res_allowed.status == "timeout"


def test_env_overrides_studio_state_and_empty_env_reads_state(tmp_path, monkeypatch):
    fake_state = StudioState(state_path=tmp_path / "studio_state.json")
    fake_state.set("compute_hub.enabled", False)
    fake_state.set("compute_hub.budget_mode", "free")
    fake_state.set("compute_hub.tpu_media_policy", "defer_to_t4")
    fake_state.set("compute_hub.route.image", False)
    fake_state.set("compute_hub.route.llm", True)

    monkeypatch.setattr("services.compute_hub.client._get_state", lambda: fake_state)
    monkeypatch.setenv("COLAB_HUB_ENABLED", "")
    monkeypatch.setenv("COLAB_HUB_BUDGET_MODE", "")
    monkeypatch.setenv("COLAB_HUB_TPU_MEDIA_POLICY", "")
    monkeypatch.setenv("COLAB_HUB_ROUTE_IMAGE", "")
    monkeypatch.setenv("COLAB_HUB_ROUTE_LLM", "")

    assert hub_enabled() is False
    assert budget_mode() == "free"
    assert tpu_media_policy() == "defer_to_t4"
    assert should_route_to_hub("comfy_still") is False
    assert should_route_to_hub("llm_batch") is False  # global disabled wins

    fake_state.set("compute_hub.enabled", True)
    assert should_route_to_hub("llm_batch") is True
    assert should_route_to_hub("comfy_still") is False

    # Non-empty env overrides StudioState
    monkeypatch.setenv("COLAB_HUB_ROUTE_IMAGE", "1")
    monkeypatch.setenv("COLAB_HUB_BUDGET_MODE", "pro")
    assert should_route_to_hub("comfy_still") is True
    assert budget_mode() == "pro"


def test_stage_input_file_allows_safe_assets_and_blocks_traversal(tmp_path, monkeypatch):
    hub_dir = tmp_path / "hub"
    assets_root = tmp_path / "voices"
    assets_root.mkdir(parents=True)
    wav = assets_root / "hero.wav"
    wav.write_bytes(b"RIFFWAVE")
    secret = tmp_path / ".env"
    secret.write_text("OPENROUTER_API_KEY=nope", encoding="utf-8")

    monkeypatch.setattr("services.compute_hub.client._ALLOWED_STAGE_ROOTS", (assets_root,))
    client = ComputeHubClient(hub_dir=hub_dir)
    job = HubJob(job_id="v1", project="clawupload", task_type="tts_batch", inputs={})

    rel = client.stage_input_file(job, wav, "speaker.wav")
    assert rel == "inputs/clawupload/v1/speaker.wav"
    assert (hub_dir / rel).read_bytes() == b"RIFFWAVE"

    with pytest.raises(ValueError):
        client.stage_input_file(job, wav, "../escape.wav")
    with pytest.raises(ValueError):
        client.stage_input_file(job, secret, "env.txt")


def test_stop_sentinel_and_clear_pending_and_writable(tmp_path):
    client = ComputeHubClient(hub_dir=tmp_path)
    client.ensure_dirs()
    assert client.is_dir_writable() is True

    client.submit_job(HubJob(job_id="a", project="clawupload", task_type="comfy_still", inputs={"prompt": "1"}))
    client.submit_job(HubJob(job_id="b", project="clawupload", task_type="comfy_still", inputs={"prompt": "2"}))
    assert client.clear_pending() == 2

    client.write_stop_sentinel()
    assert client.status_summary()["stop_requested"] is True
    client.clear_stop_sentinel()
    assert client.status_summary()["stop_requested"] is False
