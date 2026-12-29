from pathlib import Path
from unittest.mock import MagicMock, patch

from services.compute_hub.models import HubResult


def test_colab_hub_backend_copies_asset_on_hit_and_stages_refs_when_online(tmp_path):
    from services.studio_media.colab_hub import ColabHubVisualBackend

    src = tmp_path / "hub_out.png"
    src.write_bytes(b"HUB_IMAGE")
    ref = tmp_path / "ref.png"
    ref.write_bytes(b"REF")
    dst = tmp_path / "local" / "scene.png"

    fake_client = MagicMock()
    fake_client.read_heartbeat.return_value = MagicMock(online=True, profile="free_t4", capabilities=["comfy_still"])
    fake_client.stage_input_file.return_value = "inputs/clawupload/still_x/ref_0.png"
    fake_client.request_and_wait.return_value = HubResult(status="hit", job_id="j1", paths=[src])
    fallback = MagicMock()

    backend = ColabHubVisualBackend(client=fake_client, fallback=fallback)
    with patch("services.studio_media.colab_hub.should_route_to_hub", return_value=True):
        out = backend.generate_still("sunset", aspect_ratio="9:16", refs=[str(ref)], output_path=str(dst))

    assert out == str(dst)
    assert Path(dst).read_bytes() == b"HUB_IMAGE"
    fake_client.stage_input_file.assert_called_once()
    assert fake_client.request_and_wait.call_args.kwargs["enqueue_if_offline"] is False
    fallback.generate_still.assert_not_called()


def test_colab_hub_backend_skips_hub_when_route_toggle_off(tmp_path):
    from services.studio_media.colab_hub import ColabHubVisualBackend

    dst = tmp_path / "scene.png"
    fake_client = MagicMock()
    fallback = MagicMock()
    fallback.generate_still.return_value = str(dst)

    backend = ColabHubVisualBackend(client=fake_client, fallback=fallback)
    with patch("services.studio_media.colab_hub.should_route_to_hub", return_value=False):
        out = backend.generate_still("ocean", aspect_ratio="16:9", refs=[], output_path=str(dst))

    assert out == str(dst)
    fake_client.request_and_wait.assert_not_called()
    fallback.generate_still.assert_called_once()


def test_colab_hub_backend_fails_over_on_offline_or_unsupported_without_staging(tmp_path):
    from services.studio_media.colab_hub import ColabHubVisualBackend

    ref = tmp_path / "ref.png"
    ref.write_bytes(b"REF")
    dst = tmp_path / "scene.png"
    fake_client = MagicMock()
    fake_client.read_heartbeat.return_value = MagicMock(online=False)
    fake_client.request_and_wait.return_value = HubResult(status="offline", job_id="j2")
    fallback = MagicMock()
    fallback.generate_still.return_value = str(dst)

    backend = ColabHubVisualBackend(client=fake_client, fallback=fallback)
    with patch("services.studio_media.colab_hub.should_route_to_hub", return_value=True):
        out = backend.generate_still("ocean", aspect_ratio="16:9", refs=[str(ref)], output_path=str(dst))

    assert out == str(dst)
    fake_client.stage_input_file.assert_not_called()
    fallback.generate_still.assert_called_once()


def test_colab_hub_clip_fails_over_on_timeout(tmp_path):
    from services.studio_media.colab_hub import ColabHubVisualBackend

    dst = tmp_path / "clip.mp4"
    fake_client = MagicMock()
    fake_client.read_heartbeat.return_value = MagicMock(online=True)
    fake_client.request_and_wait.return_value = HubResult(status="timeout", job_id="j3")
    fallback = MagicMock()
    fallback.generate_clip.return_value = str(dst)

    backend = ColabHubVisualBackend(client=fake_client, fallback=fallback)
    with patch("services.studio_media.colab_hub.should_route_to_hub", return_value=True):
        out = backend.generate_clip("waves", aspect_ratio="9:16", duration_sec=5.0, output_path=str(dst))

    assert out == str(dst)
    fallback.generate_clip.assert_called_once()
