from abc import ABC, abstractmethod
import shutil
import os

from core.logger import get_logger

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

    def cleanup(self) -> None:
        """Remove all registered temporary directories."""
        for path in self._temp_dirs:
            if os.path.isdir(path):
                shutil.rmtree(path, ignore_errors=True)
                logger.info("Cleaned up temp dir: %s", path)
        self._temp_dirs.clear()
