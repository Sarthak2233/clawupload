"""Tests for RSS CLI commands."""

from __future__ import annotations
import sys

# Clean up any hijacked packages in sys.modules from other tests
# to force reloading the real packages for this test.
for mod in ["pandas", "feedparser", "bs4", "beautifulsoup4", "cli.main", "services.content.rss_service"]:
    if mod in sys.modules and not isinstance(sys.modules[mod], type(sys)):
        sys.modules.pop(mod, None)

import pandas as pd
from unittest.mock import patch
import pytest
from typer.testing import CliRunner

# Explicitly import services.content.rss_service to register it as an attribute
# on services.content so that mock patch can resolve the name under Python 3.14
import services.content.rss_service

from cli.main import app

runner = CliRunner()


def test_rss_refresh_command_success():
    """Verify that the rss refresh command invokes the service and completes successfully."""
    mock_fresh = pd.DataFrame(
        [
            {
                "article_id": "art_1",
                "topic_key": "general:test",
                "title": "Test Title",
                "link": "https://example.com/test",
                "summary": "Test Summary",
                "published_at": "2026-07-29T12:00:00Z",
                "source": "BBC News",
                "domain": "general",
                "content": "Test Summary",
                "fetched_at": "2026-07-29T12:00:00Z",
                "is_uploaded": False,
                "uploaded_at": None,
                "video_id": None,
            }
        ]
    )
    mock_history = pd.DataFrame(columns=["topic_key", "processed_at", "article_id", "video_id"])

    with patch("services.content.rss_service.refresh_active_article_queue") as mock_refresh:
        mock_refresh.return_value = (mock_fresh, mock_history)

        result = runner.invoke(app, ["rss", "refresh"])

        assert result.exit_code == 0
        assert "Refreshing active RSS article queue" in result.stdout
        assert "RSS refresh complete" in result.stdout
        assert "Fetched 1 new/active articles." in result.stdout
        mock_refresh.assert_called_once_with(None)


def test_rss_refresh_command_failure():
    """Verify that the rss refresh command handles exceptions gracefully and exits with code 1."""
    with patch("services.content.rss_service.refresh_active_article_queue") as mock_refresh:
        mock_refresh.side_effect = Exception("Network Timeout")

        result = runner.invoke(app, ["rss", "refresh"])

        assert result.exit_code == 1
        assert "Failed to refresh RSS queue: Network Timeout" in result.stdout
