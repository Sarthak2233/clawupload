"""TDD tests for dynamic model resolution, /videos/models probe, I2V payload, and FFmpeg chaining."""

from __future__ import annotations

import json
import subprocess
from unittest.mock import MagicMock, patch

import pytest


def test_dynamic_model_resolution_reads_state_and_env(monkeypatch):
    from core.state import state
    from services.media.image_generator import resolve_image_model
    from services.video.openrouter_video_generator import resolve_video_model

    monkeypatch.delenv("OPENROUTER_IMAGE_MODEL", raising=False)
    monkeypatch.delenv("OPENROUTER_VIDEO_MODEL", raising=False)

    def fake_get(key, default=None):
        return {
            "cinema.image_model": "custom/image-v2",
            "cinema.video_model": "custom/video-v3",
        }.get(key, default)

    with patch.object(state, "get", side_effect=fake_get):
        assert resolve_image_model() == "custom/image-v2"
        assert resolve_video_model() == "custom/video-v3"

    monkeypatch.setenv("OPENROUTER_IMAGE_MODEL", "env/image-override")
    monkeypatch.setenv("OPENROUTER_VIDEO_MODEL", "env/video-override")
    with patch.object(state, "get", side_effect=fake_get):
        assert resolve_image_model() == "env/image-override"
        assert resolve_video_model() == "env/video-override"


def test_video_models_probe_caches_and_falls_back_offline(monkeypatch):
    from services.video import video_models_probe as probe

    probe.clear_probe_cache()
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-test-key")

    mock_resp = MagicMock()
    mock_resp.ok = True
    mock_resp.json.return_value = {
        "data": [
            {
                "id": "bytedance/seedance-2.5-flash",
                "supported_parameters": ["frame_images", "resolution", "aspect_ratio", "duration", "generate_audio"],
            },
            {
                "id": "alibaba/happywan",
                "supported_parameters": ["frame_images", "input_references", "audio_url", "generate_audio"],
            },
        ]
    }
    with patch("services.video.video_models_probe.requests.get", return_value=mock_resp) as mget:
        assert probe.supports_first_frame("bytedance/seedance-2.5-flash") is True
        assert probe.supports_audio_ref("bytedance/seedance-2.5-flash") is False
        assert probe.supports_audio_ref("alibaba/happywan") is True
        assert mget.call_count == 1  # Cached!

    probe.clear_probe_cache()
    with patch("services.video.video_models_probe.requests.get", side_effect=OSError("offline")):
        # Graceful offline fallback to model_capabilities.yaml
        assert probe.supports_first_frame("bytedance/seedance-2.5-flash") is True


def test_submit_video_job_sends_first_frame_base64_without_mixed_refs(tmp_path, monkeypatch):
    from services.video.openrouter_video_generator import submit_video_job

    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-test-key")
    img = tmp_path / "shot0.png"
    img.write_bytes(b"\x89PNG\r\n\x1a\nfake")

    captured: dict = {}

    def fake_post(url, headers=None, json=None, timeout=None):
        captured["url"] = url
        captured["json"] = json
        resp = MagicMock()
        resp.ok = True
        resp.status_code = 200
        resp.json.return_value = {"id": "vid-1", "status": "queued"}
        return resp

    with (
        patch("services.video.openrouter_video_generator.requests.post", side_effect=fake_post),
        patch("services.video.video_models_probe.supports_first_frame", return_value=True),
        patch("services.video.video_models_probe.supports_input_references", return_value=False),
    ):
        submit_video_job(
            "Hero turns slowly",
            model="bytedance/seedance-2.5-flash",
            duration=5,
            resolution="720p",
            aspect_ratio="16:9",
            generate_audio=False,
            first_frame_path=str(img),
            reference_paths=[str(img)],
            require_i2v=True,
        )

    payload = captured["json"]
    assert payload["generate_audio"] is False
    assert "frame_images" in payload
    assert payload["frame_images"][0]["frame_type"] == "first_frame"
    assert payload["frame_images"][0]["url"].startswith("data:image/png;base64,")
    assert "input_references" not in payload  # Never mixed unverified!


def test_submit_video_job_raises_i2v_rejected_on_400_when_required(tmp_path, monkeypatch):
    from services.video.openrouter_video_generator import I2VRejectedError, submit_video_job

    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-test-key")
    img = tmp_path / "shot0.png"
    img.write_bytes(b"\x89PNG\r\n\x1a\nfake")

    bad_resp = MagicMock()
    bad_resp.ok = False
    bad_resp.status_code = 400
    bad_resp.text = json.dumps({"error": {"message": "frame_images unsupported"}})
    bad_resp.json.return_value = {"error": {"message": "frame_images unsupported"}}

    with (
        patch("services.video.openrouter_video_generator.requests.post", return_value=bad_resp),
        patch("services.video.video_models_probe.supports_first_frame", return_value=True),
    ):
        with pytest.raises(I2VRejectedError):
            submit_video_job(
                "Hero walks",
                model="bytedance/seedance-2.5-flash",
                duration=5,
                first_frame_path=str(img),
                require_i2v=True,
                allow_t2v_fallback=False,
            )


def test_studio_media_openrouter_forwards_still_path_as_first_frame(tmp_path):
    from services.studio_media.openrouter import OpenRouterVisualBackend

    still = tmp_path / "scene_000.png"
    still.write_bytes(b"pngdata")
    out_mp4 = tmp_path / "scene_000.mp4"

    with patch(
        "services.video.openrouter_video_generator.generate_silent_video_clip",
        return_value=str(out_mp4),
    ) as mock_gen:
        OpenRouterVisualBackend().generate_clip(
            "Camera holds steady",
            aspect_ratio="16:9",
            duration_sec=5.0,
            output_path=str(out_mp4),
            still_path=str(still),
            video_config={"video_resolution": "720p", "render_mode": "all_video"},
        )
    assert mock_gen.call_args.kwargs["first_frame_path"] == str(still)
    assert mock_gen.call_args.kwargs["require_i2v"] is True


def test_extract_last_frame_runs_ffmpeg_and_returns_png(tmp_path):
    from services.cinema.frame_chaining import extract_last_frame

    clip = tmp_path / "prev.mp4"
    clip.write_bytes(b"mp4bytes")
    out_png = tmp_path / "last.png"

    def fake_run(cmd, **kwargs):
        assert "ffmpeg" in cmd[0]
        assert "-sseof" in cmd
        out_png.write_bytes(b"\x89PNG\r\n\x1a\nframe")
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

    with patch("services.cinema.frame_chaining.subprocess.run", side_effect=fake_run):
        res = extract_last_frame(str(clip), str(out_png))
    assert res == str(out_png)
    assert out_png.is_file()
