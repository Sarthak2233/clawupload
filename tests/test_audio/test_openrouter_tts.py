import io
from unittest.mock import MagicMock, patch

from pydub import AudioSegment

from services.audio import openrouter_tts as ortts
from utils import openrouter_pricing as op


def _wav_bytes(duration_ms: int = 200) -> bytes:
    buf = io.BytesIO()
    AudioSegment.silent(duration=duration_ms).export(buf, format="wav")
    return buf.getvalue()


def test_list_openrouter_tts_models_tags_openrouter_badge():
    op.clear_pricing_cache()
    payload = {
        "data": [
            {
                "id": "inworld/tts-2-flash",
                "name": "Inworld TTS-2 Flash",
                "pricing": {"per_million_characters": 15.0},
                "voices": ["Ashley", "Dennis"],
                "supported_formats": ["mp3", "wav"],
            }
        ]
    }
    resp = MagicMock(ok=True, status_code=200)
    resp.json.return_value = payload
    with patch("utils.openrouter_pricing.requests.get", return_value=resp):
        models, src = ortts.list_openrouter_tts_models(force_refresh=True)

    assert src == "live"
    assert len(models) == 1
    m = models[0]
    assert m["id"] == "openrouter:inworld/tts-2-flash"
    assert m["backend"] == "openrouter"
    assert m["badge"] == "OpenRouter"
    assert m["voices"] == ["Ashley", "Dennis"]
    assert "$15" in m["cost_tier"]


def test_synthesize_openrouter_tts_writes_wav_from_audio_bytes(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test-secret-key-999999")
    out = tmp_path / "scene_000_voice.wav"
    audio_bytes = _wav_bytes(150)

    mock_resp = MagicMock(ok=True, status_code=200, content=audio_bytes)
    mock_resp.headers = {"Content-Type": "audio/wav"}
    with patch("services.audio.openrouter_tts.requests.post", return_value=mock_resp) as mock_post:
        ok = ortts.synthesize_openrouter_tts(
            "Hello universe.",
            str(out),
            model="openrouter:inworld/tts-2-flash",
            voice="Ashley",
            speed=1.1,
            response_format="wav",
        )

    assert ok is True
    assert out.is_file() and out.stat().st_size > 100
    called_url = mock_post.call_args.args[0]
    called_json = mock_post.call_args.kwargs["json"]
    assert called_url.endswith("/api/v1/audio/speech")
    assert called_json["model"] == "inworld/tts-2-flash"
    assert called_json["input"] == "Hello universe."
    assert called_json["voice"] == "Ashley"
    assert called_json["speed"] == 1.1


def test_synthesize_openrouter_tts_retries_without_speed_on_400(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test-secret-key-999999")
    out = tmp_path / "scene.wav"
    bad = MagicMock(ok=False, status_code=400, text='{"error":"unsupported parameter: speed"}')
    bad.json.return_value = {"error": {"message": "unsupported parameter: speed"}}
    good = MagicMock(ok=True, status_code=200, content=_wav_bytes(100))
    good.headers = {"Content-Type": "audio/wav"}

    with patch("services.audio.openrouter_tts.requests.post", side_effect=[bad, good]) as mock_post:
        ok = ortts.synthesize_openrouter_tts(
            "Test line",
            str(out),
            model="inworld/tts-2-flash",
            speed=1.25,
            response_format="wav",
        )

    assert ok is True
    assert mock_post.call_count == 2
    assert "speed" in mock_post.call_args_list[0].kwargs["json"]
    assert "speed" not in mock_post.call_args_list[1].kwargs["json"]


def test_synthesize_openrouter_tts_returns_false_without_key_or_on_auth_error(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    out = tmp_path / "scene.wav"
    assert ortts.synthesize_openrouter_tts("Hi", str(out), model="inworld/tts-2-flash") is False

    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-secret-xyz")
    unauth = MagicMock(ok=False, status_code=401, text='{"error":"bad key"}')
    unauth.json.return_value = {"error": {"message": "bad key"}}
    with patch("services.audio.openrouter_tts.requests.post", return_value=unauth):
        assert ortts.synthesize_openrouter_tts("Hi", str(out), model="inworld/tts-2-flash") is False
