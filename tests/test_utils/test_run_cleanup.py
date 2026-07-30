"""Tests for post-success pipeline temp / working-output cleanup."""

from __future__ import annotations

def test_clear_pipeline_temps_wipes_media_dirs_and_working_outputs(tmp_path, monkeypatch):
    from utils import run_cleanup

    images = tmp_path / "images"
    audio = tmp_path / "audio"
    clips = tmp_path / "clips"
    scripts = tmp_path / "scripts"
    out_long = tmp_path / "output" / "long"
    out_shorts = tmp_path / "output" / "shorts"

    (images / "long").mkdir(parents=True)
    audio.mkdir()
    clips.mkdir()
    scripts.mkdir()
    out_long.mkdir(parents=True)
    out_shorts.mkdir(parents=True)

    (images / "scene_0.png").write_bytes(b"img")
    (images / "long" / "scene_001.png").write_bytes(b"img")
    (audio / "voiceover.mp3").write_bytes(b"aud")
    (clips / "scene_000.mp4").write_bytes(b"clip")
    (scripts / "long_script.txt").write_text("old topic")
    (out_long / "long.mp4").write_bytes(b"partial")
    (out_shorts / "short.mp4").write_bytes(b"partial")
    keep = out_long / "archive"
    keep.mkdir()
    (keep / "kept.mp4").write_bytes(b"keep")

    monkeypatch.setattr(run_cleanup.constants, "TEMP_IMAGES_DIR", str(images))
    monkeypatch.setattr(run_cleanup.constants, "TEMP_AUDIO_DIR", str(audio))
    monkeypatch.setattr(run_cleanup.constants, "TEMP_CLIPS_DIR", str(clips))
    monkeypatch.setattr(run_cleanup.constants, "TEMP_SCRIPTS_DIR", str(scripts))
    monkeypatch.setattr(run_cleanup.constants, "OUTPUT_LONG_DIR", str(out_long))
    monkeypatch.setattr(run_cleanup.constants, "OUTPUT_SHORTS_DIR", str(out_shorts))

    removed = run_cleanup.clear_pipeline_temps()

    assert removed >= 6
    assert not (images / "scene_0.png").exists()
    assert not (images / "long" / "scene_001.png").exists()
    assert not (audio / "voiceover.mp3").exists()
    assert not (clips / "scene_000.mp4").exists()
    assert not (scripts / "long_script.txt").exists()
    assert not (out_long / "long.mp4").exists()
    assert not (out_shorts / "short.mp4").exists()
    assert (keep / "kept.mp4").exists()
    assert images.is_dir()
    assert audio.is_dir()


def test_clear_pipeline_temps_missing_dirs_is_noop(tmp_path, monkeypatch):
    from utils import run_cleanup

    missing = tmp_path / "gone"
    monkeypatch.setattr(run_cleanup.constants, "TEMP_IMAGES_DIR", str(missing / "images"))
    monkeypatch.setattr(run_cleanup.constants, "TEMP_AUDIO_DIR", str(missing / "audio"))
    monkeypatch.setattr(run_cleanup.constants, "TEMP_CLIPS_DIR", str(missing / "clips"))
    monkeypatch.setattr(run_cleanup.constants, "TEMP_SCRIPTS_DIR", str(missing / "scripts"))
    monkeypatch.setattr(run_cleanup.constants, "OUTPUT_LONG_DIR", str(missing / "long"))
    monkeypatch.setattr(run_cleanup.constants, "OUTPUT_SHORTS_DIR", str(missing / "shorts"))

    assert run_cleanup.clear_pipeline_temps() == 0


def test_finalize_successful_run_clears_temps(monkeypatch):
    from pipelines.base_pipeline import BasePipeline

    class _Stub(BasePipeline):
        def run(self) -> None:
            pass

    calls: list[str] = []

    monkeypatch.setattr(
        "pipelines.base_pipeline.clear_checkpoint",
        lambda: calls.append("checkpoint"),
    )
    monkeypatch.setattr(
        "pipelines.base_pipeline.clear_voice_cache",
        lambda: calls.append("voice"),
    )
    monkeypatch.setattr(
        "pipelines.base_pipeline.clear_pipeline_temps",
        lambda: calls.append("temps") or 0,
    )

    _Stub(config={}).finalize_successful_run()

    assert calls == ["checkpoint", "voice", "temps"]
