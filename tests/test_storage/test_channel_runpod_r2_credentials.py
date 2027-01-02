"""TDD tests for per-channel RunPod and Cloudflare R2 credential isolation."""

from __future__ import annotations

import os
import stat
from pathlib import Path

import pytest

from services.storage import channel_credentials as cc


@pytest.fixture()
def isolated_creds(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    monkeypatch.setenv("CLAWUPLOAD_CHANNELS_DIR", str(tmp_path / "channels"))
    monkeypatch.setenv("CLAWUPLOAD_CHANNEL_CREDENTIALS_PATH", str(tmp_path / "creds.json"))
    monkeypatch.setenv("CLAWUPLOAD_TOPICS_DIR", str(tmp_path / "topics"))
    monkeypatch.setenv("CLAWUPLOAD_YOUTUBE_TOKEN_DIR", str(tmp_path / "yt_tokens"))
    monkeypatch.delenv("RUNPOD_API_KEY", raising=False)
    monkeypatch.delenv("R2_ENDPOINT", raising=False)
    monkeypatch.delenv("R2_BUCKET", raising=False)
    monkeypatch.delenv("R2_ACCESS_KEY_ID", raising=False)
    monkeypatch.delenv("R2_SECRET_ACCESS_KEY", raising=False)
    cc.clear_applied_channel_env()
    yield tmp_path
    cc.clear_applied_channel_env()


def test_runpod_and_r2_fall_back_to_global_env_when_unset(isolated_creds, monkeypatch):
    monkeypatch.setenv("RUNPOD_API_KEY", "rp_global_123")
    monkeypatch.setenv("R2_ENDPOINT", "https://acct.r2.cloudflarestorage.com")
    monkeypatch.setenv("R2_BUCKET", "global-bucket")
    monkeypatch.setenv("R2_ACCESS_KEY_ID", "ak_global")
    monkeypatch.setenv("R2_SECRET_ACCESS_KEY", "sk_global")

    cc.create_channel("ALPHA")
    assert cc.resolve_runpod_api_key("ALPHA") == "rp_global_123"
    r2 = cc.resolve_r2_config("ALPHA")
    assert r2["bucket"] == "global-bucket"
    assert r2["endpoint"] == "https://acct.r2.cloudflarestorage.com"

    status = cc.redacted_status("ALPHA")
    assert status["runpod_present"] is True
    assert status["runpod_source"] == "env"
    assert status["r2_configured"] is True
    assert status["r2_source"] == "env"
    assert status["r2_bucket"] == "global-bucket"
    assert status["r2_endpoint_host"] == "acct.r2.cloudflarestorage.com"
    assert "rp_global_123" not in str(status)
    assert "sk_global" not in str(status)


def test_runpod_and_r2_channel_override_isolates_channels_and_sets_0600(isolated_creds, monkeypatch):
    monkeypatch.setenv("RUNPOD_API_KEY", "rp_global")
    cc.create_channel("ALPHA")
    cc.create_channel("BETA")

    cc.put_runpod_key("ALPHA", "rp_alpha_secret")
    cc.put_r2_credentials(
        "ALPHA",
        endpoint="https://alpha.r2.cloudflarestorage.com",
        bucket="alpha-box",
        access_key_id="ak_alpha",
        secret_access_key="sk_alpha_secret",
    )

    secret_file = cc.channel_dir("ALPHA") / "runpod_r2.json"
    assert secret_file.is_file()
    mode = stat.S_IMODE(secret_file.stat().st_mode)
    assert mode == 0o600

    assert cc.resolve_runpod_api_key("ALPHA") == "rp_alpha_secret"
    assert cc.resolve_runpod_api_key("BETA") == "rp_global"
    assert cc.resolve_r2_config("ALPHA")["bucket"] == "alpha-box"
    assert cc.resolve_r2_config("BETA")["bucket"] == ""

    a_status = cc.redacted_status("ALPHA")
    assert a_status["runpod_source"] == "channel"
    assert a_status["r2_source"] == "channel"
    assert "rp_alpha_secret" not in str(a_status)
    assert "sk_alpha_secret" not in str(a_status)

    b_status = cc.redacted_status("BETA")
    assert b_status["runpod_source"] == "env"
    assert b_status["r2_configured"] is False
    assert b_status["r2_source"] == "unset"

    # Build isolated subprocess env — BETA must not receive ALPHA's secret
    beta_env = cc.build_channel_process_env("BETA")
    assert beta_env["RUNPOD_API_KEY"] == "rp_global"
    assert "R2_SECRET_ACCESS_KEY" not in beta_env

    # Clearing override reverts cleanly to global .env
    cc.delete_runpod_key("ALPHA")
    cc.delete_r2_credentials("ALPHA")
    assert cc.resolve_runpod_api_key("ALPHA") == "rp_global"
    assert cc.resolve_r2_config("ALPHA")["bucket"] == ""

    # Apply / clear cycle restores process env cleanly
    cc.put_runpod_key("ALPHA", "rp_temp")
    cc.apply_channel_credentials("ALPHA")
    assert os.environ["RUNPOD_API_KEY"] == "rp_temp"
    cc.clear_applied_channel_env()
    assert os.environ.get("RUNPOD_API_KEY") == "rp_global"
