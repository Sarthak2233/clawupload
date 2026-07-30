"""Persist generated scripts under temp/scripts for debugging and resume inspection."""

from __future__ import annotations

import os

from core.constants import TEMP_SCRIPTS_DIR
from core.logger import get_logger

logger = get_logger(__name__)


def save_script_to_temp(script: str, *, pipeline: str = "shorts") -> str:
    """Write script text to temp/scripts/{pipeline}_script.txt (overwrite)."""
    os.makedirs(TEMP_SCRIPTS_DIR, exist_ok=True)
    safe_name = "".join(c if c.isalnum() or c in "-_" else "_" for c in pipeline) or "script"
    path = os.path.join(TEMP_SCRIPTS_DIR, f"{safe_name}_script.txt")
    with open(path, "w", encoding="utf-8") as f:
        f.write(script or "")
    logger.info("Saved script to %s (%d chars)", path, len(script or ""))
    return path
