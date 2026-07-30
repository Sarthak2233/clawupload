from abc import ABC, abstractmethod
import shutil
import os

from core.logger import get_logger
from services.audio.voice_cache import clear_voice_cache
from utils.checkpoint import clear_checkpoint
from utils.run_cleanup import clear_pipeline_temps

logger = get_logger(__name__)


class BasePipeline(ABC):
    """Abstract base for all pipelines. Provides cleanup hooks."""

    def __init__(self, config: dict):
        self.config = config
        self._temp_dirs: list[str] = []

    @abstractmethod
    def run(self) -> None:
        """Execute the full pipeline."""

    def register_temp_dir(self, path: str) -> None:
        """Register a directory for cleanup after the run."""
        self._temp_dirs.append(path)

    def finalize_successful_run(self) -> None:
        """Clear checkpoint, voice cache, and temp media after a successful upload."""
        clear_checkpoint()
        clear_voice_cache()
        clear_pipeline_temps()

    def cleanup(self) -> None:
        """Remove all registered temporary directories."""
        for path in self._temp_dirs:
            if os.path.isdir(path):
                shutil.rmtree(path, ignore_errors=True)
                logger.info("Cleaned up temp dir: %s", path)
        self._temp_dirs.clear()
