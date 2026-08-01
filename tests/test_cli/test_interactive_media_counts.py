"""Tests for interactive media count prompts and CLI flags in cmd_run."""

from __future__ import annotations

import pytest
from unittest.mock import patch, MagicMock
from typer.testing import CliRunner
from cli.main import app

runner = CliRunner()


def test_cli_run_shorts_num_images_flag():
    """Verify --num-images flag sets num_images in ShortsPipeline config."""
    with patch("pipelines.shorts_pipeline.ShortsPipeline") as mock_pipeline:
        mock_pipeline.return_value.run = MagicMock()

        result = runner.invoke(
            app,
            [
                "run", "--pipeline", "shorts", "--channel", "TECH",
                "--from-file", "--num-images", "4", "--num-videos", "2",
            ],
        )
        assert result.exit_code == 0, result.stdout
        cfg = mock_pipeline.call_args[1]["config"]
        assert cfg["num_images"] == 4
        assert cfg["num_scenes"] == 6


def test_cli_run_long_num_images_and_num_videos_flags():
    """Verify --num-images and --num-videos flags compute correct num_scenes for LongVideoPipeline."""
    with patch("pipelines.long_video_pipeline.LongVideoPipeline") as mock_pipeline:
        mock_pipeline.return_value.run = MagicMock()

        result = runner.invoke(
            app,
            ["run", "--pipeline", "long", "--channel", "TECH", "--num-images", "12", "--num-videos", "8"],
        )
        assert result.exit_code == 0
        cfg = mock_pipeline.call_args[1]["config"]
        assert cfg["num_scenes"] == 20
        assert cfg["num_images"] == 12
        assert cfg["video_clip_ratio"] == pytest.approx(8 / 20)
