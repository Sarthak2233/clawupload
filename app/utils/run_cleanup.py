"""Clear ephemeral pipeline working files after a successful upload."""

from __future__ import annotations

import os
import shutil

from core import constants
from core.logger import get_logger

logger = get_logger(__name__)


def _wipe_dir_contents(path: str) -> int:
    """Remove everything under path; recreate an empty directory. Returns entries removed."""
    if not os.path.isdir(path):
        return 0

    removed = 0
    for name in os.listdir(path):
        target = os.path.join(path, name)
        try:
            if os.path.isdir(target) and not os.path.islink(target):
                shutil.rmtree(target, ignore_errors=True)
            else:
                os.remove(target)
            removed += 1
        except OSError as exc:
            logger.warning("Failed to remove %s: %s", target, exc)
    return removed


def clear_pipeline_temps() -> int:
    """Wipe temp media/scripts and ephemeral working output videos.

    Called after a successful upload so the next topic cannot reuse stale
    scene-index-keyed images/clips/audio from a previous run.
    """
    removed = 0
    scoped = constants.active_channel_scope() is not None
    temp_dirs = (
        (
            constants._scoped_temp("images"),
            constants._scoped_temp("audio"),
            constants._scoped_temp("clips"),
            constants._scoped_temp("scripts"),
        )
        if scoped
        else (
            constants.TEMP_IMAGES_DIR,
            constants.TEMP_AUDIO_DIR,
            constants.TEMP_CLIPS_DIR,
            constants.TEMP_SCRIPTS_DIR,
        )
    )
    for path in temp_dirs:
        n = _wipe_dir_contents(path)
        if n:
            logger.info("Cleared temp dir %s (%d entr%s)", path, n, "y" if n == 1 else "ies")
        removed += n
        os.makedirs(path, exist_ok=True)

    working = (
        (
            (constants._scoped_output("long"), "long.mp4"),
            (constants._scoped_output("shorts"), "short.mp4"),
        )
        if scoped
        else (
            (constants.OUTPUT_LONG_DIR, "long.mp4"),
            (constants.OUTPUT_SHORTS_DIR, "short.mp4"),
        )
    )
    for directory, filename in working:
        target = os.path.join(directory, filename)
        if os.path.isfile(target):
            try:
                os.remove(target)
                removed += 1
                logger.info("Removed working output %s", target)
            except OSError as exc:
                logger.warning("Failed to remove %s: %s", target, exc)

    return removed
