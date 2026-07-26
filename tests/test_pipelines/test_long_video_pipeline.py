import sys
from unittest.mock import MagicMock, patch

# Create a mock module class that behaves like a package with __path__
class MockPackage(MagicMock):
    @property
    def __path__(self):
        return []

# Register all packages and submodules in sys.modules
mock_modules = [
    "gtts", "pydub", "googleapiclient", "googleapiclient.discovery", 
    "googleapiclient.http", "google_auth_oauthlib", "google_auth_oauthlib.flow", 
    "google.oauth2", "google.oauth2.credentials", "moviepy", "moviepy.editor", 
    "redis", "apscheduler", "celery", "pandas", "feedparser", "bs4", "beautifulsoup4"
]

for name in mock_modules:
    if name not in sys.modules:
        sys.modules[name] = MockPackage()

# Stub out AudioSegment in pydub mock
pydub_mock = sys.modules["pydub"]
if not hasattr(pydub_mock, "AudioSegment"):
    pydub_mock.AudioSegment = MagicMock()

from pipelines.long_video_pipeline import LongVideoPipeline

@patch("pipelines.long_video_pipeline.load_checkpoint")
@patch("pipelines.long_video_pipeline.save_checkpoint")
@patch("pipelines.long_video_pipeline.write_long_script")
@patch("pipelines.long_video_pipeline.save_script_to_temp")
@patch("pipelines.long_video_pipeline.build_scenes")
@patch("pipelines.long_video_pipeline.create_long_video")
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
    mock_load_cp
):
    # Setup mocks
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
        "category_id": "27"
    }
    mock_upload.return_value = "mock_video_id"
    mock_organize.return_value = True

    # Initialize and run pipeline
    pipeline = LongVideoPipeline(
        config={
            "num_scenes": 2,
            "video_clip_ratio": 0.5,
            "default_topic": "Test Topic",
            "youtube_playlist": "Test Playlist"
        },
        target_niche="philosophy"
    )
    
    # We mock _determine_topic to avoid generating topics using OpenRouter
    pipeline._determine_topic = MagicMock(return_value="Test Topic")
    pipeline.finalize_successful_run = MagicMock()
    pipeline.cleanup = MagicMock()

    # Run the pipeline
    pipeline.run()

    # Assertions
    mock_upload.assert_called_once()
    mock_organize.assert_called_once()
