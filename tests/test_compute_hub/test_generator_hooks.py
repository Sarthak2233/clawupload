from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from services.audio.voice_generator import VoiceConfig, _content_hash, generate_all_scene_voices
from services.compute_hub.models import HubResult
from services.media.image_generator import generate_images, generate_scene_images


def test_shorts_generate_images_uses_hub_hit_and_skips_openrouter(tmp_path):
    hub_img = tmp_path / "hub_still.png"
    hub_img.write_bytes(b"HUBPNG")
    out_dir = tmp_path / "images"

    fake_client = MagicMock()
    fake_client.read_heartbeat.return_value = MagicMock(online=True, profile="free_t4", capabilities=["comfy_still"])
    fake_client.request_and_wait.return_value = HubResult(status="hit", job_id="s1", paths=[hub_img])

    with (
        patch("services.compute_hub.client.ComputeHubClient", return_value=fake_client),
        patch("services.compute_hub.client.should_route_to_hub", return_value=True),
        patch("services.media.image_generator._request_image") as mock_or,
    ):
        generate_images("Line one. Line two.", "Topic", num_images=2, image_dir=str(out_dir))

    mock_or.assert_not_called()
    assert (out_dir / "scene_0.png").read_bytes() == b"HUBPNG"
    assert (out_dir / "scene_1.png").read_bytes() == b"HUBPNG"


def test_long_generate_scene_images_calls_openrouter_when_hub_offline(tmp_path):
    out_dir = tmp_path / "long_imgs"
    scene = SimpleNamespace(index=0, media_type="image", visual_prompt="ancient library")
    fake_client = MagicMock()
    fake_client.request_and_wait.return_value = HubResult(status="offline", job_id="l1")

    with (
        patch("services.compute_hub.client.ComputeHubClient", return_value=fake_client),
        patch("services.compute_hub.client.should_route_to_hub", return_value=True),
        patch("services.media.image_generator._request_image", return_value=True) as mock_or,
    ):
        generate_scene_images([scene], str(out_dir))

    assert mock_or.called
    assert fake_client.request_and_wait.call_args.kwargs["enqueue_if_offline"] is False


def test_voice_content_hash_separates_speakers_and_languages():
    h_hero = _content_hash("Follow me.", "neutral", "medium", "xtts", language="en", speaker_wav="universes/u/hero.wav")
    h_mentor = _content_hash("Follow me.", "neutral", "medium", "xtts", language="en", speaker_wav="universes/u/mentor.wav")
    h_es = _content_hash("Follow me.", "neutral", "medium", "xtts", language="es", speaker_wav="universes/u/hero.wav")
    assert h_hero != h_mentor
    assert h_hero != h_es


def test_generate_all_scene_voices_skips_local_xtts_probe_when_skip_local_ai(tmp_path):
    scenes = [SimpleNamespace(index=0, text="Hello world", emotion="neutral", pace="medium")]
    cfg = VoiceConfig(provider="xtts", xtts_service_url="http://127.0.0.1:59999")
    with (
        patch("services.compute_hub.client.skip_local_ai", return_value=True),
        patch("services.audio.voice_generator._check_xtts_service") as mock_probe,
        patch("services.audio.voice_generator.generate_scene_voice", return_value=str(tmp_path / "a.wav")),
    ):
        paths = generate_all_scene_voices(scenes, str(tmp_path), config=cfg, use_cache=False)
    mock_probe.assert_not_called()
    assert len(paths) == 1


def test_llm_hook_returns_none_when_offline_or_route_disabled(tmp_path):
    from services.compute_hub.llm_hook import try_hub_llm

    with patch("services.compute_hub.llm_hook.should_route_to_hub", return_value=False):
        assert try_hub_llm("sys", "usr", task_label="short") is None

    fake_client = MagicMock()
    fake_client.request_and_wait.return_value = HubResult(status="offline", job_id="llm1")
    with (
        patch("services.compute_hub.llm_hook.should_route_to_hub", return_value=True),
        patch("services.compute_hub.llm_hook.ComputeHubClient", return_value=fake_client),
    ):
        assert try_hub_llm("sys", "usr", task_label="short") is None
        assert fake_client.request_and_wait.call_args.kwargs["enqueue_if_offline"] is False

    resp_file = tmp_path / "llm_response.txt"
    resp_file.write_text("Generated script text", encoding="utf-8")
    fake_client.request_and_wait.return_value = HubResult(status="hit", job_id="llm2", paths=[resp_file])
    with (
        patch("services.compute_hub.llm_hook.should_route_to_hub", return_value=True),
        patch("services.compute_hub.llm_hook.ComputeHubClient", return_value=fake_client),
    ):
        assert try_hub_llm("sys", "usr", task_label="short") == "Generated script text"
