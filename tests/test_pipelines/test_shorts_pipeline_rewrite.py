"""Tests for Shorts idea pipeline rewrite (topic file / hybrid composer)."""

from __future__ import annotations

from unittest.mock import MagicMock, patch


@patch("pipelines.shorts_pipeline.load_checkpoint")
@patch("pipelines.shorts_pipeline.save_checkpoint")
@patch("pipelines.shorts_pipeline.write_short_script")
@patch("pipelines.shorts_pipeline.save_script_to_temp")
@patch("pipelines.shorts_pipeline.build_scenes")
@patch("pipelines.shorts_pipeline.create_video")
@patch("pipelines.shorts_pipeline.build_upload_metadata")
@patch("pipelines.shorts_pipeline.upload_to_youtube")
@patch("pipelines.shorts_pipeline.organize_video")
@patch("pipelines.shorts_pipeline.mark_topic_processed")
def test_shorts_pipeline_from_file_run(
    mock_mark,
    mock_organize,
    mock_upload,
    mock_metadata,
    mock_create,
    mock_build_scenes,
    mock_save_temp,
    mock_write,
    mock_save_cp,
    mock_load_cp,
):
    from pipelines.shorts_pipeline import ShortsPipeline
    from services.content.scene_builder import Scene

    mock_load_cp.return_value = MagicMock(has_stage=lambda stage: False)
    mock_write.return_value = "Hook. Fact. CTA."
    mock_save_temp.return_value = "tmp.txt"
    mock_build_scenes.return_value = [
        Scene(index=0, text="Hook.", visual_prompt="v", duration=3.0, media_type="image", aspect_ratio="9:16 (vertical)"),
        Scene(index=1, text="Fact.", visual_prompt="v", duration=3.0, media_type="video", aspect_ratio="9:16 (vertical)"),
    ]
    mock_create.return_value = "output/shorts/short.mp4"
    mock_metadata.return_value = {
        "title": "T",
        "description": "D",
        "tags": ["Shorts"],
        "category_id": "28",
    }
    mock_upload.return_value = "vid123"
    mock_organize.return_value = True

    with patch(
        "pipelines.shorts_pipeline.next_unprocessed_topic",
        return_value="Three Vim Shortcuts",
    ):
        pipeline = ShortsPipeline(
            config={
                "default_num_scenes": 2,
                "default_num_images": 1,
                "max_duration_seconds": 180,
                "resolution": [1080, 1920],
                "burn_subtitles": True,
            },
            target_channel="TECH",
            from_file=True,
        )
        pipeline.finalize_successful_run = MagicMock()
        pipeline.cleanup = MagicMock()
        pipeline.run()

    mock_write.assert_called_once()
    mock_build_scenes.assert_called_once()
    kwargs = mock_build_scenes.call_args.kwargs
    assert "9:16" in kwargs.get("aspect_ratio", "")
    mock_create.assert_called_once()
    create_kwargs = mock_create.call_args.kwargs
    assert create_kwargs.get("output_filename") == "short.mp4"
    mock_upload.assert_called_once()
    mock_mark.assert_called_once()
    mock_organize.assert_called_once()


@patch("pipelines.shorts_pipeline.load_checkpoint")
@patch("pipelines.shorts_pipeline.save_checkpoint")
@patch("pipelines.shorts_pipeline.write_short_script")
@patch("pipelines.shorts_pipeline.save_script_to_temp")
@patch("pipelines.shorts_pipeline.build_scenes")
@patch("pipelines.shorts_pipeline.create_video")
@patch("pipelines.shorts_pipeline.build_upload_metadata")
@patch("pipelines.shorts_pipeline.upload_to_youtube")
def test_shorts_pipeline_topic_override_skips_file(
    mock_upload,
    mock_metadata,
    mock_create,
    mock_build_scenes,
    mock_save_temp,
    mock_write,
    mock_save_cp,
    mock_load_cp,
):
    from pipelines.shorts_pipeline import ShortsPipeline

    mock_load_cp.return_value = MagicMock(has_stage=lambda stage: False)
    mock_write.return_value = "Script body."
    mock_build_scenes.return_value = []
    mock_create.return_value = "short.mp4"
    mock_metadata.return_value = {
        "title": "T", "description": "D", "tags": [], "category_id": "24"
    }
    mock_upload.return_value = "id1"

    with patch("pipelines.shorts_pipeline.next_unprocessed_topic") as mock_next, \
         patch("pipelines.shorts_pipeline.mark_topic_processed"), \
         patch("pipelines.shorts_pipeline.organize_video", return_value=True):
        p = ShortsPipeline(
            config={"default_num_scenes": 2, "default_num_images": 1, "max_duration_seconds": 180},
            target_channel="TECH",
            topic_override="Explicit Topic",
            from_file=False,
        )
        p.finalize_successful_run = MagicMock()
        p.cleanup = MagicMock()
        p.run()
        mock_next.assert_not_called()
        assert mock_write.call_args[0][0] == "Explicit Topic"
