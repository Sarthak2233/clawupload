"""TDD tests for talking-closeup lip-sync router (Free T4 MuseTalk -> OpenRouter failover -> cap guard)."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

from services.compute_hub.models import HubHeartbeat, HubResult


def _make_media(tmp_path: Path):
    clip = tmp_path / "shot.mp4"
    wav = tmp_path / "line.wav"
    still = tmp_path / "still.png"
    clip.write_bytes(b"silent-mp4")
    wav.write_bytes(b"RIFFwav")
    still.write_bytes(b"png")
    return str(clip), str(wav), str(still)


def test_is_talking_closeup_skips_wide_shots():
    from services.cinema.lipsync_router import is_talking_closeup

    dialogue_beat = {"dialogue": [{"speaker": "hero", "text": "We leave at dawn."}]}
    silent_beat = {"narration": "City skyline."}

    assert is_talking_closeup({"shot_type": "close"}, dialogue_beat) is True
    assert is_talking_closeup({"shot_type": "medium_close"}, dialogue_beat) is True
    assert is_talking_closeup({"shot_type": "medium"}, dialogue_beat) is True
    assert is_talking_closeup({"shot_type": "wide"}, dialogue_beat) is False
    assert is_talking_closeup({"shot_type": "establishing"}, dialogue_beat) is False
    assert is_talking_closeup({"shot_type": "close"}, silent_beat) is False


def test_lipsync_router_uses_free_t4_musetalk_when_online(tmp_path):
    from services.cinema.cost_estimator import MovieSpendLedger
    from services.cinema.lipsync_router import apply_lipsync_for_shot

    clip, wav, still = _make_media(tmp_path)
    synced_out = tmp_path / "synced.mp4"
    synced_out.write_bytes(b"synced-mp4")
    ledger = MovieSpendLedger(tmp_path / "spend.json", max_movie_cost_usd=20.0)

    mock_client = MagicMock()
    mock_client.read_heartbeat.return_value = HubHeartbeat(
        online=True,
        profile="free_t4",
        capabilities=["musetalk_lipsync", "tts_batch"],
    )
    mock_client.stage_input_file.side_effect = lambda job, src, name: f"inputs/clawupload/{job.job_id}/{name}"
    mock_client.request_and_wait.return_value = HubResult(
        status="hit",
        job_id="mt_1",
        paths=[synced_out],
    )

    with patch("services.cinema.lipsync_router.should_route_to_hub", return_value=True):
        res = apply_lipsync_for_shot(
            shot_index=1,
            prompt="Hero speaks",
            clip_path=clip,
            audio_wav_path=wav,
            first_frame_path=still,
            output_path=str(tmp_path / "out_synced.mp4"),
            duration_sec=5.0,
            resolution="720p",
            aspect_ratio="16:9",
            spend_ledger=ledger,
            hub_client=mock_client,
        )

    assert res.provider == "musetalk"
    assert res.status == "synced"
    assert res.voice_timbre_warning is False
    assert res.cost_usd == 0.0
    assert ledger.spent_usd == 0.0


def test_lipsync_router_failover_720p_picks_gemini_omni_and_warns_timbre(tmp_path):
    from services.cinema.cost_estimator import MovieSpendLedger
    from services.cinema.lipsync_router import apply_lipsync_for_shot

    clip, wav, still = _make_media(tmp_path)
    ledger = MovieSpendLedger(tmp_path / "spend.json", max_movie_cost_usd=20.0)
    mock_client = MagicMock()
    mock_client.read_heartbeat.return_value = HubHeartbeat(online=False, state="offline")

    def fake_gen(prompt, output_path, **kwargs):
        assert kwargs["model"] == "google/gemini-omni-1.2-flash"
        assert kwargs["generate_audio"] is True
        Path(output_path).write_bytes(b"native-lipsync-mp4")
        return output_path

    with (
        patch("services.cinema.lipsync_router.should_route_to_hub", return_value=True),
        patch("services.cinema.lipsync_router.generate_silent_video_clip", side_effect=fake_gen),
    ):
        res = apply_lipsync_for_shot(
            shot_index=2,
            prompt="Hero speaks intensely",
            clip_path=clip,
            audio_wav_path=wav,
            first_frame_path=still,
            output_path=str(tmp_path / "out_720.mp4"),
            duration_sec=5.0,
            resolution="720p",
            aspect_ratio="16:9",
            spend_ledger=ledger,
            hub_client=mock_client,
        )

    assert res.provider == "google/gemini-omni-1.2-flash"
    assert res.status == "synced_failover"
    assert res.voice_timbre_warning is True
    assert res.cost_usd > 0.0
    assert ledger.spent_usd > 0.0


def test_lipsync_router_failover_480p_picks_happywan(tmp_path):
    from services.cinema.cost_estimator import MovieSpendLedger
    from services.cinema.lipsync_router import apply_lipsync_for_shot

    clip, wav, still = _make_media(tmp_path)
    ledger = MovieSpendLedger(tmp_path / "spend.json", max_movie_cost_usd=20.0)
    mock_client = MagicMock()
    mock_client.read_heartbeat.return_value = HubHeartbeat(online=False, state="offline")

    def fake_gen(prompt, output_path, **kwargs):
        assert kwargs["model"] == "alibaba/happywan"
        Path(output_path).write_bytes(b"happywan-mp4")
        return output_path

    with (
        patch("services.cinema.lipsync_router.should_route_to_hub", return_value=True),
        patch("services.cinema.lipsync_router.generate_silent_video_clip", side_effect=fake_gen),
    ):
        res = apply_lipsync_for_shot(
            shot_index=3,
            prompt="Hero replies",
            clip_path=clip,
            audio_wav_path=wav,
            first_frame_path=still,
            output_path=str(tmp_path / "out_480.mp4"),
            duration_sec=5.0,
            resolution="480p",
            aspect_ratio="16:9",
            spend_ledger=ledger,
            hub_client=mock_client,
        )

    assert res.provider == "alibaba/happywan"
    assert res.status == "synced_failover"
    assert res.voice_timbre_warning is True


def test_lipsync_router_stops_at_pending_when_over_budget_cap(tmp_path):
    from services.cinema.cost_estimator import MovieSpendLedger
    from services.cinema.lipsync_router import apply_lipsync_for_shot

    clip, wav, still = _make_media(tmp_path)
    ledger = MovieSpendLedger(tmp_path / "spend.json", max_movie_cost_usd=0.10)
    mock_client = MagicMock()
    mock_client.read_heartbeat.return_value = HubHeartbeat(online=False, state="offline")

    with (
        patch("services.cinema.lipsync_router.should_route_to_hub", return_value=True),
        patch("services.cinema.lipsync_router.generate_silent_video_clip") as mock_gen,
    ):
        res = apply_lipsync_for_shot(
            shot_index=4,
            prompt="Hero whispers",
            clip_path=clip,
            audio_wav_path=wav,
            first_frame_path=still,
            output_path=str(tmp_path / "out_pending.mp4"),
            duration_sec=5.0,
            resolution="720p",
            aspect_ratio="16:9",
            spend_ledger=ledger,
            hub_client=mock_client,
        )

    mock_gen.assert_not_called()
    assert res.status == "lipsync_pending"
    assert res.video_path == clip
    assert res.cost_usd == 0.0
    assert ledger.spent_usd == 0.0
