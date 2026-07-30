"""Tests for voice_cache cleanup and post-success pipeline finalization."""

from __future__ import annotations

from unittest.mock import patch


def test_clear_voice_cache_removes_wav_files(tmp_path, monkeypatch):
    from services.audio import voice_cache as vc

    cache_dir = tmp_path / "voice_cache"
    cache_dir.mkdir()
    (cache_dir / "abc123.wav").write_bytes(b"RIFF")
    (cache_dir / "def456.wav").write_bytes(b"RIFF")
    (cache_dir / "readme.txt").write_text("keep me")

    monkeypatch.setattr(vc, "CACHE_DIR", str(cache_dir))

    removed = vc.clear_voice_cache()

    assert removed == 2
    assert not (cache_dir / "abc123.wav").exists()
    assert not (cache_dir / "def456.wav").exists()
    assert (cache_dir / "readme.txt").exists()
    assert cache_dir.is_dir()


def test_clear_voice_cache_missing_dir_is_noop(tmp_path, monkeypatch):
    from services.audio import voice_cache as vc

    missing = tmp_path / "does_not_exist"
    monkeypatch.setattr(vc, "CACHE_DIR", str(missing))

    removed = vc.clear_voice_cache()

    assert removed == 0
    assert not missing.exists()


def test_clear_voice_cache_empty_dir_is_noop(tmp_path, monkeypatch):
    from services.audio import voice_cache as vc

    cache_dir = tmp_path / "voice_cache"
    cache_dir.mkdir()
    monkeypatch.setattr(vc, "CACHE_DIR", str(cache_dir))

    removed = vc.clear_voice_cache()

    assert removed == 0
    assert cache_dir.is_dir()


def test_finalize_successful_run_clears_checkpoint_and_voice_cache():
    from pipelines.base_pipeline import BasePipeline

    class _Stub(BasePipeline):
        def run(self) -> None:
            pass

    pipeline = _Stub(config={})

    with (
        patch("pipelines.base_pipeline.clear_checkpoint") as mock_cp,
        patch("pipelines.base_pipeline.clear_voice_cache") as mock_vc,
        patch("pipelines.base_pipeline.clear_pipeline_temps") as mock_temps,
    ):
        pipeline.finalize_successful_run()

    mock_cp.assert_called_once_with()
    mock_vc.assert_called_once_with()
    mock_temps.assert_called_once_with()
