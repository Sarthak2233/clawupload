"""Tests for Shorts max-duration abort gate."""

from __future__ import annotations

from unittest.mock import MagicMock, patch


@patch("pipelines.shorts_pipeline.load_checkpoint")
@patch("pipelines.shorts_pipeline.save_checkpoint")
@patch("pipelines.shorts_pipeline.write_short_script", return_value="Long script.")
@patch("pipelines.shorts_pipeline.save_script_to_temp")
@patch("pipelines.shorts_pipeline.build_scenes", return_value=[])
@patch("pipelines.shorts_pipeline.create_video", return_value="/tmp/short.mp4")
@patch("pipelines.shorts_pipeline.upload_to_youtube")
def test_shorts_aborts_when_duration_exceeds_cap(
    mock_upload,
    mock_create,
    mock_scenes,
    mock_save,
    mock_write,
    mock_save_cp,
    mock_load_cp,
):
    from pipelines.shorts_pipeline import ShortsPipeline

    mock_load_cp.return_value = MagicMock(has_stage=lambda stage: False)

    class FakeProbe:
        returncode = 0
        stdout = "75.5\n"

    with patch("pipelines.shorts_pipeline.next_unprocessed_topic", return_value="T"), \
         patch("subprocess.run", return_value=FakeProbe()), \
         patch("pipelines.shorts_pipeline.mark_topic_processed") as mock_mark:
        p = ShortsPipeline(
            config={
                "default_num_scenes": 2,
                "default_num_images": 1,
                "max_duration_seconds": 60,
            },
            target_channel="TECH",
            from_file=True,
        )
        p.finalize_successful_run = MagicMock()
        p.cleanup = MagicMock()
        p.run()

    mock_upload.assert_not_called()
    mock_mark.assert_not_called()
