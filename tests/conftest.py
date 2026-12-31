"""Keep credential tests from writing the live channel folder."""

from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def _isolate_channel_credential_files(monkeypatch, tmp_path):
    monkeypatch.setenv("CLAWUPLOAD_CHANNELS_DIR", str(tmp_path / "channels"))
    monkeypatch.setenv("CLAWUPLOAD_CHANNEL_CREDENTIALS_PATH", str(tmp_path / "channel_credentials.json"))
    monkeypatch.setenv("CLAWUPLOAD_YOUTUBE_TOKEN_DIR", str(tmp_path / "youtube-tokens"))
    monkeypatch.setenv("CLAWUPLOAD_CONTROL_RUNS_PATH", str(tmp_path / "control_runs.json"))
    monkeypatch.setenv("CLAWUPLOAD_TRACE_DIR", str(tmp_path / "traces"))
    monkeypatch.setenv("CLAWUPLOAD_CINEMA_BEAT_STUB", "1")
    yield
    from services.storage.channel_credentials import clear_applied_channel_env

    clear_applied_channel_env()
