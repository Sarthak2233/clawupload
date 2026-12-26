from __future__ import annotations

import hashlib
import os
import shutil
from pathlib import Path

from core.logger import get_logger

logger = get_logger(__name__)


def archive_root() -> str:
    base = os.path.join("output", "archive", "blobs")
    os.makedirs(base, exist_ok=True)
    return base


def file_sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def persist_to_archive(source_path: str, media_type: str) -> tuple[str, str, int]:
    """Copy file into content-addressed store. Returns (sha256, archive_path, byte_size)."""
    sha = file_sha256(source_path)
    ext = Path(source_path).suffix or (".png" if media_type == "image" else ".mp4")
    dest_dir = os.path.join(archive_root(), sha[:2])
    os.makedirs(dest_dir, exist_ok=True)
    dest = os.path.join(dest_dir, f"{sha}{ext}")
    if not os.path.isfile(dest):
        shutil.copy2(source_path, dest)
        logger.info("Archived blob %s -> %s", sha[:12], dest)
    size = os.path.getsize(dest)
    return sha, dest, size


def verify_blob(path: str, expected_sha: str) -> bool:
    if not os.path.isfile(path):
        return False
    return file_sha256(path) == expected_sha