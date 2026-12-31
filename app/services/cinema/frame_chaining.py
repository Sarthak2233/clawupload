"""FFmpeg last-frame extractor for shot-to-shot I2V chaining within the same location."""

from __future__ import annotations

import os
import subprocess

from core.logger import get_logger

logger = get_logger(__name__)


def extract_last_frame(video_path: str, output_png: str, *, timeout: int = 30) -> str | None:
    """Extract the final frame of a video clip to output_png; returns None on failure."""
    if not video_path or not os.path.isfile(video_path):
        return None
    os.makedirs(os.path.dirname(output_png) or ".", exist_ok=True)
    cmd = [
        "ffmpeg",
        "-y",
        "-loglevel",
        "error",
        "-sseof",
        "-0.15",
        "-i",
        video_path,
        "-frames:v",
        "1",
        "-q:v",
        "2",
        output_png,
    ]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
        if res.returncode == 0 and os.path.isfile(output_png) and os.path.getsize(output_png) > 0:
            return output_png
        logger.warning("extract_last_frame failed (rc=%s) for %s: %s", res.returncode, video_path, res.stderr[:300])
    except Exception as exc:
        logger.warning("extract_last_frame error for %s: %s", video_path, exc)
    try:
        if os.path.isfile(output_png) and os.path.getsize(output_png) == 0:
            os.unlink(output_png)
    except OSError:
        pass
    return None
