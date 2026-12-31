from unittest.mock import MagicMock, patch

from pydub import AudioSegment

from services.audio.voice_generator import (
    VoiceConfig,
    _content_hash,
    generate_scene_voice,
    normalize_voice_engine,
    parse_voice_engine,
)
from services.cinema.dialogue_audio import synthesize_dialogue_timeline
from services.compute_hub.models import HubResult
from services.universe.schema import CharacterSheet


def test_normalize_and_parse_voice_engine():
    assert normalize_voice_engine("colab_hub:qwen3_tts") == "colab_hub:qwen3_tts"
    assert normalize_voice_engine("qwen3_tts") == "colab_hub:qwen3_tts"
    assert normalize_voice_engine("kokoro") == "colab_hub:kokoro"
    assert normalize_voice_engine("zonos") == "colab_hub:zonos"
    assert normalize_voice_engine("xtts_v2") == "colab_hub:xtts_v2"
    assert normalize_voice_engine("xtts") == "colab_hub:xtts_v2"
    assert normalize_voice_engine("inworld/tts-2-flash") == "openrouter:inworld/tts-2-flash"
    assert normalize_voice_engine("openrouter:inworld/tts-2") == "openrouter:inworld/tts-2"
    assert normalize_voice_engine("gtts_fallback") == "gtts"
    assert normalize_voice_engine("gtts") == "gtts"

    assert parse_voice_engine("colab_hub:kokoro") == ("colab_hub", "kokoro")
    assert parse_voice_engine("openrouter:inworld/tts-2-flash") == ("openrouter", "inworld/tts-2-flash")
    assert parse_voice_engine("gtts") == ("gtts", "gtts")


def test_selected_openrouter_runs_directly_and_skips_colab(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test-key-123456")
    cfg = VoiceConfig(provider="openrouter:inworld/tts-2-flash", openrouter_voice="Ashley")

    def _fake_or(text, output_path, **_kw):
        AudioSegment.silent(duration=120).export(output_path, format="wav")
        return True

    with (
        patch("services.compute_hub.client.ComputeHubClient") as mock_hub,
        patch("services.audio.openrouter_tts.synthesize_openrouter_tts", side_effect=_fake_or) as mock_or,
        patch("services.audio.voice_generator._generate_gtts") as mock_gtts,
    ):
        path = generate_scene_voice("Direct OR.", 0, str(tmp_path), config=cfg, use_cache=False)

    assert path is not None
    mock_hub.assert_not_called()
    mock_or.assert_called_once()
    assert mock_or.call_args.kwargs["model"] == "inworld/tts-2-flash"
    assert mock_or.call_args.kwargs["voice"] == "Ashley"
    mock_gtts.assert_not_called()


def test_selected_openrouter_falls_back_to_gtts_on_error(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test-key-123456")
    cfg = VoiceConfig(provider="openrouter:inworld/tts-2-flash")

    def _fake_gtts(text, output_path, language="en"):
        AudioSegment.silent(duration=120).export(output_path, format="wav")
        return True

    with (
        patch("services.audio.openrouter_tts.synthesize_openrouter_tts", return_value=False),
        patch("services.audio.voice_generator._generate_gtts", side_effect=_fake_gtts) as mock_gtts,
    ):
        path = generate_scene_voice("Fallback.", 1, str(tmp_path), config=cfg, use_cache=False)

    assert path is not None
    mock_gtts.assert_called_once()


def test_selected_gtts_skips_colab_and_openrouter(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test-key-123456")
    cfg = VoiceConfig(provider="gtts")

    def _fake_gtts(text, output_path, language="en"):
        AudioSegment.silent(duration=100).export(output_path, format="wav")
        return True

    with (
        patch("services.compute_hub.client.ComputeHubClient") as mock_hub,
        patch("services.audio.openrouter_tts.synthesize_openrouter_tts") as mock_or,
        patch("services.audio.voice_generator._generate_gtts", side_effect=_fake_gtts) as mock_gtts,
    ):
        path = generate_scene_voice("Free CPU.", 2, str(tmp_path), config=cfg, use_cache=False)

    assert path is not None
    mock_hub.assert_not_called()
    mock_or.assert_not_called()
    mock_gtts.assert_called_once()


def test_selected_colab_hub_engine_fails_over_to_openrouter_then_gtts(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test-key-123456")
    cfg = VoiceConfig(
        provider="colab_hub:kokoro",
        openrouter_fallback_enabled=True,
        openrouter_tts_model="inworld/tts-2-flash",
    )
    fake_client = MagicMock()
    fake_client.read_heartbeat.return_value = MagicMock(online=False)
    fake_client.request_and_wait.return_value = HubResult(status="offline", job_id="v1")

    def _fake_or(text, output_path, **_kw):
        AudioSegment.silent(duration=120).export(output_path, format="wav")
        return True

    with (
        patch("services.compute_hub.client.ComputeHubClient", return_value=fake_client),
        patch("services.compute_hub.client.should_route_to_hub", return_value=True),
        patch("services.compute_hub.client.failover_to_openrouter", return_value=True),
        patch("services.audio.openrouter_tts.synthesize_openrouter_tts", side_effect=_fake_or) as mock_or,
    ):
        path = generate_scene_voice("Colab offline.", 3, str(tmp_path), config=cfg, use_cache=False)

    assert path is not None
    sent_job = fake_client.request_and_wait.call_args.args[0]
    assert sent_job.inputs["engine"] == "kokoro"
    mock_or.assert_called_once()
    assert mock_or.call_args.kwargs["model"] == "inworld/tts-2-flash"

    # With fallback disabled -> skips OpenRouter and calls gTTS directly
    cfg_no_fb = VoiceConfig(provider="colab_hub:kokoro", openrouter_fallback_enabled=False)

    def _fake_gtts(text, output_path, language="en"):
        AudioSegment.silent(duration=100).export(output_path, format="wav")
        return True

    with (
        patch("services.compute_hub.client.ComputeHubClient", return_value=fake_client),
        patch("services.compute_hub.client.should_route_to_hub", return_value=True),
        patch("services.audio.openrouter_tts.synthesize_openrouter_tts") as mock_or2,
        patch("services.audio.voice_generator._generate_gtts", side_effect=_fake_gtts) as mock_gtts,
    ):
        path2 = generate_scene_voice("No OR fb.", 4, str(tmp_path), config=cfg_no_fb, use_cache=False)

    assert path2 is not None
    mock_or2.assert_not_called()
    mock_gtts.assert_called_once()


def test_content_hash_separates_voice_preset():
    h1 = _content_hash("Hello", "neutral", "medium", "openrouter:inworld/tts-2-flash", voice_preset="Ashley")
    h2 = _content_hash("Hello", "neutral", "medium", "openrouter:inworld/tts-2-flash", voice_preset="Dennis")
    assert h1 != h2


def test_dialogue_audio_uses_one_selected_engine_across_characters(tmp_path):
    wav_a = tmp_path / "a.wav"
    wav_b = tmp_path / "b.wav"
    AudioSegment.silent(duration=200).export(wav_a, format="wav")
    AudioSegment.silent(duration=200).export(wav_b, format="wav")

    beat_sheet = {
        "scenes": [
            {
                "index": 0,
                "dialogue": [
                    {"speaker": "hero", "text": "Stay close.", "emotion": "calm", "pace": "medium"},
                    {"speaker": "rival", "text": "Watch out.", "emotion": "intense", "pace": "fast"},
                ],
            }
        ]
    }
    chars = {
        "hero": CharacterSheet(id="hero", display_name="Hero", speaker_wav=str(wav_a), voice_preset="Ashley", voice_engine="kokoro"),
        "rival": CharacterSheet(id="rival", display_name="Rival", speaker_wav=str(wav_b), voice_preset="Dennis", voice_engine="zonos"),
    }
    base_cfg = VoiceConfig(provider="openrouter:inworld/tts-2-flash", openrouter_voice="Narrator")

    with patch("services.cinema.dialogue_audio.generate_scene_voice", side_effect=[str(wav_a), str(wav_b)]) as mock_gen:
        synthesize_dialogue_timeline(
            beat_sheet=beat_sheet,
            characters=chars,
            output_dir=str(tmp_path),
            temp_dir=str(tmp_path / "turns"),
            voice_config=base_cfg,
        )

    assert mock_gen.call_count == 2
    cfg0 = mock_gen.call_args_list[0].kwargs["config"]
    cfg1 = mock_gen.call_args_list[1].kwargs["config"]
    # Same single engine for both characters; only speaker identity differs
    assert cfg0.provider == "openrouter:inworld/tts-2-flash"
    assert cfg1.provider == "openrouter:inworld/tts-2-flash"
    assert cfg0.voice_preset == "Ashley"
    assert cfg1.voice_preset == "Dennis"
    assert cfg0.speaker_wav == str(wav_a)
    assert cfg1.speaker_wav == str(wav_b)
