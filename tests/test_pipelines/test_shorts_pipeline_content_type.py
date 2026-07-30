"""Tests for ShortsPipeline branching between RSS Digest and Non-RSS modes."""

from __future__ import annotations

from unittest.mock import patch, MagicMock
import pytest


def test_shorts_pipeline_non_rss_branching(monkeypatch):
    from pipelines.shorts_pipeline import ShortsPipeline

    monkeypatch.setenv("CLAWUPLOAD_SHORTS_CONTENT_TYPE", "non_rss")
    monkeypatch.setenv("CLAWUPLOAD_SHORTS_CONTENT_STYLE", "Story")
    monkeypatch.setenv("CLAWUPLOAD_DOMAIN", "KIDS_TALES")

    pipeline = ShortsPipeline(config={}, output_dir="/tmp/test_non_rss")

    assert pipeline.content_type == "non_rss"
    assert pipeline.content_style == "Story"

    with patch("pipelines.shorts_pipeline.generate_non_rss_script", return_value="Magical kids short script!") as mock_gen, \
         patch.object(pipeline, "_select_domain_digest_articles") as mock_rss_select, \
         patch("pipelines.shorts_pipeline.generate_images", return_value=[]), \
         patch("pipelines.shorts_pipeline.images_ready", return_value=True), \
         patch("pipelines.shorts_pipeline.create_video", return_value="/tmp/test.mp4"), \
         patch("pipelines.shorts_pipeline.upload_to_youtube", return_value={"id": "123"}), \
         patch("pipelines.shorts_pipeline.save_script_to_temp"), \
         patch("pipelines.shorts_pipeline.load_checkpoint", return_value=None), \
         patch("pipelines.shorts_pipeline.save_checkpoint"):

        with patch("pipelines.shorts_pipeline.get_voice_config_from_pipeline"):
            try:
                pipeline.run()
            except Exception:
                pass

        # Assert RSS article selection was NEVER called when content_type is non_rss
        mock_rss_select.assert_not_called()
        # Assert generate_non_rss_script WAS called
        mock_gen.assert_called_once()
