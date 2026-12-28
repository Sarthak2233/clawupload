from unittest.mock import patch

from typer.testing import CliRunner

from cli.main import app


def test_cli_setup_reuses_shared_checklist():
    runner = CliRunner()
    fake_checklist = {
        "active_channel": "KIDS",
        "ready_to_produce": True,
        "items": [
            {"id": "unlock", "label": "Unlock this studio", "ok": True, "hint": "Bearer accepted."},
            {"id": "keys", "label": "OpenRouter and YouTube keys", "ok": True, "hint": "Keys look ready."},
            {"id": "channel", "label": "Active channel", "ok": True, "hint": "Current channel: KIDS"},
            {"id": "voice", "label": "Voice for the next run", "ok": True, "hint": "Using gTTS."},
            {"id": "music", "label": "Background music", "ok": True, "hint": "Music is off."},
        ],
    }
    with (
        patch("services.control_plane.channel_discovery.apply_runtime_credentials") as mock_apply,
        patch("services.control_plane.channel_discovery.discover_channels", return_value=["KIDS"]),
        patch("services.control_plane.setup_status.build_setup_checklist", return_value=fake_checklist) as mock_build,
    ):
        res = runner.invoke(app, ["setup", "--channel", "kids"])

    assert res.exit_code == 0
    mock_apply.assert_called_once_with("KIDS")
    mock_build.assert_called_once_with("KIDS")
    assert "channel=KIDS" in res.stdout
    assert "OpenRouter and YouTube keys" in res.stdout
    assert "Ready to produce." in res.stdout
    assert "YOUTUBE_ACCESS_TOKEN_JSON" not in res.stdout
