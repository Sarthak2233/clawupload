import importlib.util
import sys
from contextlib import contextmanager
from unittest.mock import MagicMock, patch


class MockPackage(MagicMock):
    @property
    def __path__(self):
        return []


mock_modules = ["gtts", "redis", "apscheduler", "celery"]
for name in mock_modules:
    if name not in sys.modules and importlib.util.find_spec(name) is None:
        sys.modules[name] = MockPackage()

from pipelines.long_video_pipeline import LongVideoPipeline


@patch("pipelines.long_video_pipeline.publish_catalog_session")
@patch("pipelines.long_video_pipeline.load_checkpoint")
@patch("pipelines.long_video_pipeline.save_checkpoint")
@patch("pipelines.long_video_pipeline.write_long_script")
@patch("pipelines.long_video_pipeline.save_script_to_temp")
@patch("pipelines.long_video_pipeline.build_scenes")
@patch("pipelines.long_video_pipeline.create_video")
@patch("pipelines.long_video_pipeline.generate_long_youtube_title")
@patch("pipelines.long_video_pipeline.build_upload_metadata")
@patch("pipelines.long_video_pipeline.upload_to_youtube")
@patch("pipelines.long_video_pipeline.organize_video")
def test_long_video_pipeline_runs_without_name_error(
    mock_organize,
    mock_upload,
    mock_metadata,
    mock_gen_title,
    mock_create_video,
    mock_build_scenes,
    mock_save_temp,
    mock_write_script,
    mock_save_cp,
    mock_load_cp,
    mock_catalog_session,
):
    @contextmanager
    def _noop_session(**_kwargs):
        yield "test-run-id"

    mock_catalog_session.side_effect = _noop_session
    mock_load_cp.return_value = MagicMock(has_stage=lambda stage: False)
    mock_write_script.return_value = "This is a mock script for testing."
    mock_save_temp.return_value = "mock_path.txt"
    mock_build_scenes.return_value = []
    mock_create_video.return_value = "mock_video.mp4"
    mock_gen_title.return_value = "Auto Generated Title"
    mock_metadata.return_value = {
        "title": "Mock Title",
        "description": "Mock Description",
        "tags": ["mock"],
        "category_id": "27",
    }
    mock_upload.return_value = "mock_video_id"
    mock_organize.return_value = True

    pipeline = LongVideoPipeline(
        config={
            "num_scenes": 2,
            "video_clip_ratio": 0.5,
            "default_topic": "Test Topic",
            "youtube_playlist": "Test Playlist",
        },
        target_niche="philosophy",
    )
    pipeline._determine_topic = MagicMock(return_value="Test Topic")
    pipeline.finalize_successful_run = MagicMock()
    pipeline.cleanup = MagicMock()

    pipeline.run()

    mock_upload.assert_called_once()
    mock_organize.assert_called_once()