from unittest.mock import MagicMock, patch

import pytest

from utils import openrouter_pricing as op


@pytest.fixture(autouse=True)
def _clear_pricing_cache():
    op.clear_pricing_cache()
    yield
    op.clear_pricing_cache()


def _resp(payload, status_code=200):
    m = MagicMock()
    m.ok = 200 <= status_code < 300
    m.status_code = status_code
    m.json.return_value = payload
    m.text = ""
    return m


def test_text_and_image_catalog_parses_live_rates_free_and_dynamic():
    models_payload = {
        "data": [
            {
                "id": "nvidia/nemotron-free:free",
                "name": "Nemotron Free",
                "architecture": {"output_modalities": ["text"]},
                "pricing": {"prompt": "0", "completion": "0"},
            },
            {
                "id": "openrouter/auto",
                "name": "Auto Router",
                "architecture": {"output_modalities": ["text"]},
                "pricing": {"prompt": "-1", "completion": "-1"},
            },
            {
                "id": "google/gemini-3.1-flash-lite",
                "name": "Gemini 3.1 Flash Lite",
                "architecture": {"output_modalities": ["text"]},
                "pricing": {"prompt": "0.00000025", "completion": "0.0000015"},
            },
            {
                "id": "google/gemini-3.1-flash-lite-image",
                "name": "Gemini 3.1 Flash Lite Image",
                "architecture": {"output_modalities": ["text", "image"]},
                "pricing": {"prompt": "0.00000025", "completion": "0.0000015", "image_output": "0.0336"},
            },
        ]
    }
    with patch("utils.openrouter_pricing.requests.get", return_value=_resp(models_payload)) as mock_get:
        free_p = op.resolve_llm_pricing("nvidia/nemotron-free:free")
        auto_p = op.resolve_llm_pricing("openrouter/auto")
        flash_p = op.resolve_llm_pricing("google/gemini-3.1-flash-lite")
        img_p = op.resolve_image_pricing("google/gemini-3.1-flash-lite-image")
        # Cache should avoid extra HTTP calls within TTL
        assert mock_get.call_count == 1
        op.resolve_llm_pricing("google/gemini-3.1-flash-lite", force_refresh=True)
        assert mock_get.call_count == 2

    assert free_p.source == "free"
    assert free_p.prompt_per_token == 0.0
    assert free_p.label == "free"

    assert auto_p.source == "dynamic_router"
    assert auto_p.label == "dynamic"

    assert flash_p.source == "live"
    assert flash_p.prompt_per_token == pytest.approx(2.5e-7)
    assert flash_p.completion_per_token == pytest.approx(1.5e-6)
    assert "$0.25" in flash_p.label and "$1.50" in flash_p.label

    assert img_p.source == "live"
    assert img_p.usd_per_image == pytest.approx(0.0336)
    assert "$0.0336/img" in img_p.label


def test_video_catalog_parses_live_rates_and_falls_back_to_yaml():
    video_payload = {
        "data": [
            {
                "id": "bytedance/seedance-2.5-flash",
                "name": "Seedance 2.5 Flash",
                "pricing": {"480p": "0.06726", "720p": "0.143"},
                "supported_resolutions": ["480p", "720p"],
            },
            {
                "id": "alibaba/happywan",
                "name": "HappyWan",
                "pricing": {"per_second": "0.055"},
            },
        ]
    }
    with patch("utils.openrouter_pricing.requests.get", return_value=_resp(video_payload)):
        v720 = op.resolve_video_pricing("bytedance/seedance-2.5-flash", resolution="720p")
        vh = op.resolve_video_pricing("alibaba/happywan", resolution="480p")

    assert v720.source == "live"
    assert v720.usd_per_sec == pytest.approx(0.143)
    assert vh.source == "live"
    assert vh.usd_per_sec == pytest.approx(0.055)

    op.clear_pricing_cache()
    with patch("utils.openrouter_pricing.requests.get", side_effect=OSError("offline")):
        fallback = op.resolve_video_pricing("bytedance/seedance-2.5-flash", resolution="720p")
    assert fallback.source == "yaml_fallback"
    assert fallback.usd_per_sec == pytest.approx(0.143)


def test_tts_catalog_parses_live_and_curated_fallback():
    tts_payload = {
        "data": [
            {
                "id": "inworld/tts-2-flash",
                "name": "Inworld TTS-2 Flash",
                "pricing": {"per_million_characters": 14.5},
                "voices": ["Ashley", "Brian"],
                "supported_formats": ["mp3", "wav"],
            },
            {
                "id": "google/gemini-3.8-flash-lite-tts",
                "name": "Gemini 3.8 Flash Lite TTS",
                "pricing": {"prompt": "0.0000005", "completion": "0.000009"},
                "voices": ["Kore", "Puck"],
            },
        ]
    }
    with patch("utils.openrouter_pricing.requests.get", return_value=_resp(tts_payload)):
        models, src = op.get_tts_catalog()
        p_in = op.resolve_tts_pricing("inworld/tts-2-flash")
        p_gem = op.resolve_tts_pricing("google/gemini-3.8-flash-lite-tts")

    assert src == "live"
    assert len(models) == 2
    assert models[0]["voices"] == ["Ashley", "Brian"]
    assert p_in.source == "live"
    assert p_in.usd_per_million_chars == pytest.approx(14.5)
    assert p_gem.source == "live"
    assert p_gem.input_per_token == pytest.approx(5e-7)
    assert p_gem.output_per_token == pytest.approx(9e-6)

    op.clear_pricing_cache()
    with patch("utils.openrouter_pricing.requests.get", side_effect=OSError("timeout")):
        fb_models, fb_src = op.get_tts_catalog()
    assert fb_src == "curated_fallback"
    assert any(m["slug"] == "inworld/tts-2-flash" for m in fb_models)
