from unittest.mock import MagicMock, patch

from pydub import AudioSegment

from services.cinema.beat_sheet_schema import normalize_beat_sheet, validate_beat_sheet_payload
from services.cinema.dialogue_audio import synthesize_dialogue_timeline
from services.universe.schema import CharacterSheet
from services.universe.voice_fallback_resolver import resolve_voice_plan


def test_beat_sheet_accepts_optional_dialogue_and_location_id():
    payload = {
        "acts": [{"name": "a", "goal": "1"}, {"name": "b", "goal": "2"}, {"name": "c", "goal": "3"}],
        "scenes": [
            {
                "index": 0,
                "narration": "Cole enters the alley.",
                "location_id": "alley",
                "dialogue": [
                    {"speaker": "detective", "text": "You're late.", "emotion": "calm", "pace": "slow"},
                    {"speaker": "informant", "text": "Someone followed me.", "emotion": "intense", "pace": "fast"},
                ],
            }
        ],
    }
    assert validate_beat_sheet_payload(payload, expected_scene_count=1) == []
    norm = normalize_beat_sheet(
        payload,
        premise="p",
        universe_id="noir",
        series_id=None,
        characters=["detective", "informant"],
        outfits={},
        default_aspect_ratio="16:9",
    )
    assert norm["scenes"][0]["location_id"] == "alley"
    assert len(norm["scenes"][0]["dialogue"]) == 2


def test_resolve_voice_plan_prefers_colab_hub_when_gpu_voice_capable(tmp_path):
    wav = tmp_path / "hero.wav"
    wav.write_bytes(b"WAV")
    chars = [CharacterSheet(id="hero", display_name="Hero", speaker_wav=str(wav))]

    fake_hb = MagicMock(
        online=True,
        profile="free_t4",
        accelerator="cuda",
        capabilities=["hello_gpu", "tts_batch", "llm_batch"],
    )
    with (
        patch("services.compute_hub.client.ComputeHubClient") as mock_cls,
        patch("services.compute_hub.client.should_route_to_hub", return_value=True),
        patch("services.control_plane.effective_config.resolve_effective_voice", return_value={"selected_backend": "colab_hub", "effective_backend": "colab_hub", "reason": "selected_main"}),
    ):
        mock_cls.return_value.read_heartbeat.return_value = fake_hb
        plan = resolve_voice_plan(chars)
    assert plan.mode == "multi_tts_hub"

    # TPU cannot run TTS -> falls back to openrouter when enabled, else narrator_gtts
    tpu_hb = MagicMock(
        online=True,
        profile="free_tpu_v5e1",
        accelerator="tpu",
        capabilities=["llm_batch"],
    )
    with (
        patch("services.compute_hub.client.ComputeHubClient") as mock_cls,
        patch("services.compute_hub.client.should_route_to_hub", return_value=True),
        patch("services.control_plane.effective_config.resolve_effective_voice", return_value={"selected_backend": "colab_hub", "effective_backend": "openrouter", "reason": "colab_offline_openrouter_fallback"}),
    ):
        mock_cls.return_value.read_heartbeat.return_value = tpu_hb
        plan_or = resolve_voice_plan(chars)
    assert plan_or.mode == "multi_openrouter_tts"

    with (
        patch("services.compute_hub.client.ComputeHubClient") as mock_cls,
        patch("services.compute_hub.client.should_route_to_hub", return_value=True),
        patch("services.control_plane.effective_config.resolve_effective_voice", return_value={"selected_backend": "colab_hub", "effective_backend": "gtts", "reason": "colab_offline_gtts_fallback"}),
    ):
        mock_cls.return_value.read_heartbeat.return_value = tpu_hb
        plan_tpu = resolve_voice_plan(chars)
    assert plan_tpu.mode == "narrator_gtts"


def test_dialogue_audio_stitches_speaker_turns_with_pauses(tmp_path):
    wav_a = tmp_path / "a.wav"
    wav_b = tmp_path / "b.wav"
    AudioSegment.silent(duration=500).export(wav_a, format="wav")
    AudioSegment.silent(duration=400).export(wav_b, format="wav")

    beat_sheet = {
        "scenes": [
            {
                "index": 0,
                "narration": "ignored when dialogue present",
                "dialogue": [
                    {"speaker": "hero", "text": "Wait.", "emotion": "calm", "pace": "medium"},
                    {"speaker": "mentor", "text": "Go now.", "emotion": "intense", "pace": "fast"},
                ],
            }
        ]
    }
    chars = {
        "hero": CharacterSheet(id="hero", display_name="Hero", speaker_wav=str(wav_a)),
        "mentor": CharacterSheet(id="mentor", display_name="Mentor", speaker_wav=str(wav_b)),
    }

    with patch("services.cinema.dialogue_audio.generate_scene_voice", side_effect=[str(wav_a), str(wav_b)]) as mock_gen:
        out_path, total_s, offsets, durations = synthesize_dialogue_timeline(
            beat_sheet=beat_sheet,
            characters=chars,
            output_dir=str(tmp_path / "out"),
            temp_dir=str(tmp_path / "tmp"),
            turn_pause_ms=300,
            scene_pause_ms=500,
        )

    assert mock_gen.call_count == 2
    assert offsets == [0.0]
    assert round(durations[0], 2) == 1.2  # 500 + 300 + 400 ms
    assert round(total_s, 2) == 1.2
    assert (tmp_path / "out" / "dialogue_master.mp3").is_file() or out_path.endswith(".mp3")
