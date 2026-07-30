"""Tests for Non-RSS Shorts script generation and channel-complimentary prompt alignment."""

from __future__ import annotations

from unittest.mock import patch, MagicMock
import pytest


def test_get_non_rss_prompt():
    from services.content.script_writer import _get_non_rss_prompt

    system_prompt, user_tmpl = _get_non_rss_prompt()
    assert system_prompt
    assert "{channel_niche}" in user_tmpl
    assert "{content_style}" in user_tmpl
    assert "{topic}" in user_tmpl


@patch("services.content.script_writer.requests.post")
def test_generate_non_rss_script_formats_prompt(mock_post):
    from services.content.script_writer import generate_non_rss_script

    mock_resp = MagicMock()
    mock_resp.json.return_value = {
        "choices": [
            {
                "message": {
                    "content": "In a galaxy far away, stars sing lullabies! Always look up at the night sky. Follow for more space bedtime stories!"
                }
            }
        ]
    }
    mock_post.return_value = mock_resp

    script = generate_non_rss_script(
        channel_niche="KIDS_TALES",
        topic="Space Adventure",
        content_style="Story",
        prompt_override="Keep it magical",
    )

    assert script is not None
    assert "galaxy far away" in script

    # Check that requests.post was called with the formatted prompt containing channel_niche and content_style
    _, kwargs = mock_post.call_args
    messages = kwargs["json"]["messages"]
    user_msg_content = messages[1]["content"]
    assert "KIDS_TALES" in user_msg_content
    assert "Story" in user_msg_content
    assert "Space Adventure" in user_msg_content
    assert "Keep it magical" in user_msg_content
