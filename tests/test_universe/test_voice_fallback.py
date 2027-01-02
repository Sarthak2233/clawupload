from unittest.mock import MagicMock, patch

from services.universe.schema import CharacterSheet
from services.universe.voice_fallback_resolver import resolve_voice_plan


def test_colab_offline_without_openrouter_falls_back_to_gtts():
    with (
        patch("services.compute_hub.client.should_route_to_hub", return_value=True),
        patch("services.compute_hub.client.ComputeHubClient") as mock_cls,
        patch(
            "services.control_plane.effective_config.resolve_effective_voice",
            return_value={
                "selected_backend": "colab_hub",
                "effective_backend": "gtts",
                "openrouter_configured": False,
                "reason": "colab_offline_gtts_fallback",
            },
        ),
    ):
        mock_cls.return_value.read_heartbeat.return_value = MagicMock(online=False)
        plan = resolve_voice_plan([])
    assert plan.mode == "narrator_gtts"
    assert plan.fallback_reason == "colab_offline_gtts_fallback"


def test_missing_voice_narrator_when_colab_online():
    chars = [CharacterSheet(id="a", display_name="A", speaker_wav=None)]
    fake_hb = MagicMock(online=True, profile="free_t4", accelerator="cuda", capabilities=["tts_batch"])
    with (
        patch("services.compute_hub.client.should_route_to_hub", return_value=True),
        patch("services.compute_hub.client.ComputeHubClient") as mock_cls,
        patch(
            "services.control_plane.effective_config.resolve_effective_voice",
            return_value={"selected_backend": "colab_hub", "effective_backend": "colab_hub", "reason": "selected_main"},
        ),
    ):
        mock_cls.return_value.read_heartbeat.return_value = fake_hb
        with patch("os.path.isfile", return_value=False):
            plan = resolve_voice_plan(chars)
    assert plan.mode == "narrator_gtts"
    assert plan.fallback_reason == "missing_speaker_wav:a"
