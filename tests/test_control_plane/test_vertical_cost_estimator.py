from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from control_api.main import app
from utils import openrouter_pricing as op

AUTH = {"Authorization": "Bearer test-token"}


def test_vertical_cost_estimator_shorts_long_and_movie(monkeypatch):
    monkeypatch.setenv("CONTROL_API_BEARER_TOKEN", "test-token")
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test-key")
    monkeypatch.setenv("CLAWUPLOAD_VOICE_PROVIDER", "openrouter:inworld/tts-2-flash")
    monkeypatch.setenv("COLAB_HUB_ENABLED", "0")

    op.clear_pricing_cache()
    llm_p = op.LlmPricing(
        model="google/gemini-3.1-flash-lite",
        prompt_per_token=3e-7,
        completion_per_token=2.5e-6,
        source="live",
        label="$0.30/M in · $2.50/M out",
    )
    img_p = op.ImagePricing(
        model="google/gemini-3.1-flash-lite-image",
        usd_per_image=0.01,
        source="live",
        label="$0.01/img",
    )
    vid_p = op.VideoPricing(
        model="bytedance/seedance-2.5-flash",
        usd_per_sec=0.02,
        resolution="720p",
        source="live",
        label="$0.02/s",
    )
    tts_p = op.TtsPricing(
        model="inworld/tts-2-flash",
        usd_per_million_chars=15.0,
        input_per_token=None,
        output_per_token=None,
        source="live",
        label="$15/1M chars",
    )

    from services.control_plane.vertical_cost_estimator import estimate_vertical_cost

    with (
        patch("services.control_plane.vertical_cost_estimator.resolve_llm_pricing", return_value=llm_p),
        patch("services.control_plane.vertical_cost_estimator.resolve_image_pricing", return_value=img_p),
        patch("services.control_plane.vertical_cost_estimator.resolve_video_pricing", return_value=vid_p),
        patch("services.control_plane.vertical_cost_estimator.resolve_tts_pricing", return_value=tts_p),
        patch("utils.openrouter_pricing.resolve_video_pricing", return_value=vid_p),
        patch("utils.openrouter_pricing.resolve_image_pricing", return_value=img_p),
    ):
        shorts = estimate_vertical_cost("shorts", num_scenes=6, num_images=4, prompt_chars=1000)
        long_v = estimate_vertical_cost("long", num_scenes=22, num_images=15, prompt_chars=8000)
        movie = estimate_vertical_cost(
            "movie",
            duration_sec=90,
            render_mode="all_video",
            resolution="720p",
        )

    assert shorts["pipeline"] == "shorts"
    tasks_s = {i["task"]: i for i in shorts["items"]}
    assert set(["script", "image", "video", "voice"]).issubset(tasks_s)
    assert tasks_s["image"]["cost_usd"] == pytest.approx(0.04, rel=1e-3)
    assert tasks_s["video"]["cost_usd"] == pytest.approx(0.20, rel=1e-3)
    assert tasks_s["voice"]["cost_usd"] == pytest.approx(0.015, rel=1e-3)
    assert shorts["total_1x_usd"] > 0.25

    assert long_v["total_1x_usd"] > shorts["total_1x_usd"]
    tasks_m = {i["task"]: i for i in movie["items"]}
    assert set(["script", "image", "video", "voice", "lipsync"]).issubset(tasks_m)
    assert movie["total_with_retakes_usd"] >= movie["total_1x_usd"]


def test_vertical_cost_estimator_charges_zero_for_gtts_and_colab_online(monkeypatch):
    monkeypatch.setenv("CLAWUPLOAD_VOICE_PROVIDER", "gtts")
    monkeypatch.setenv("COLAB_HUB_ENABLED", "1")
    from unittest.mock import MagicMock

    from services.control_plane.vertical_cost_estimator import estimate_vertical_cost

    fake_hb = MagicMock(online=True, profile="free_t4", accelerator="cuda", capabilities=["llm_batch", "comfy_still", "comfy_clip", "tts_batch", "musetalk_lipsync"])
    with patch("services.compute_hub.client.ComputeHubClient") as mock_cls:
        mock_cls.return_value.read_heartbeat.return_value = fake_hb
        est = estimate_vertical_cost("shorts", num_scenes=6, num_images=4)

    by_task = {i["task"]: i for i in est["items"]}
    assert by_task["script"]["cost_usd"] == 0.0
    assert by_task["image"]["cost_usd"] == 0.0
    assert by_task["video"]["cost_usd"] == 0.0
    assert by_task["voice"]["cost_usd"] == 0.0
    assert est["total_1x_usd"] == 0.0
    assert est["if_colab_offline_usd"] > 0.0


def test_pricing_estimate_api_route(monkeypatch):
    monkeypatch.setenv("CONTROL_API_BEARER_TOKEN", "test-token")
    c = TestClient(app)
    assert c.get("/v1/pricing/estimate?pipeline=shorts").status_code == 401
    with patch("services.control_plane.vertical_cost_estimator.estimate_vertical_cost") as mock_est:
        mock_est.return_value = {"pipeline": "shorts", "total_1x_usd": 0.12, "items": []}
        r = c.get("/v1/pricing/estimate?pipeline=shorts&num_scenes=6&num_images=4", headers=AUTH)
    assert r.status_code == 200
    assert r.json()["pipeline"] == "shorts"
