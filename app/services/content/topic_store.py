"""Channel-keyed topic file store for Shorts idea pipeline.

Reads topics/shorts_<CHANNEL>.txt and tracks processed topics in
output/topics_processed_<channel>.csv.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

import pandas as pd

from core.logger import get_logger

logger = get_logger(__name__)

TOPIC_HISTORY_COLUMNS = [
    "topic_hash",
    "channel",
    "topic_text",
    "processed_at",
    "video_id",
]

_PROJECT_ROOT = Path(__file__).resolve().parents[3]
TOPICS_DIR = _PROJECT_ROOT / "topics"


def _default_output_dir() -> str:
    if os.path.isdir("/app"):
        return "/app/output"
    return str(_PROJECT_ROOT / "output")


def canonicalize_channel(channel: str) -> str:
    """Normalize channel name to uppercase (matches OAuth env suffix convention)."""
    return (channel or "").strip().upper()


def topic_hash(topic: str) -> str:
    """Stable SHA-256 of normalized topic text."""
    normalized = " ".join((topic or "").strip().lower().split())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def parse_topics_file(path: str | Path) -> list[str]:
    """Parse a topics file: one topic per line, strip # comments and blanks."""
    path = Path(path)
    if not path.is_file():
        return []
    topics: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        # Optional inline override: "Topic | images=N videos=N" — take topic only
        if " |" in stripped:
            stripped = stripped.split(" |", 1)[0].strip()
        if stripped:
            topics.append(stripped)
    return topics


def topics_file_path(channel: str, topics_dir: Path | None = None) -> Path:
    ch = canonicalize_channel(channel)
    base = topics_dir or TOPICS_DIR
    return Path(base) / f"shorts_{ch}.txt"


def load_topics(channel: str, topics_dir: Path | None = None) -> list[str]:
    """Load topics for a channel from topics/shorts_<CHANNEL>.txt."""
    path = topics_file_path(channel, topics_dir)
    topics = parse_topics_file(path)
    logger.info("Loaded %d topics for channel %s from %s", len(topics), canonicalize_channel(channel), path)
    return topics


def _history_path(channel: str, output_dir: str | None = None) -> str:
    ch = canonicalize_channel(channel).lower()
    base = output_dir or _default_output_dir()
    os.makedirs(base, exist_ok=True)
    return os.path.join(base, f"topics_processed_{ch}.csv")


def load_processed_hashes(channel: str, output_dir: str | None = None) -> set[str]:
    path = _history_path(channel, output_dir)
    if not os.path.isfile(path):
        return set()
    df = pd.read_csv(path)
    if "topic_hash" not in df.columns:
        return set()
    return set(df["topic_hash"].dropna().astype(str).tolist())


def next_unprocessed_topic(
    channel: str,
    output_dir: str | None = None,
    topics_dir: Path | None = None,
) -> str | None:
    """Return the first topic for channel that has not been processed yet."""
    topics = load_topics(channel, topics_dir)
    if not topics:
        logger.warning("No topics available for channel %s", canonicalize_channel(channel))
        return None
    processed = load_processed_hashes(channel, output_dir)
    for topic in topics:
        if topic_hash(topic) not in processed:
            return topic
    logger.info("All topics exhausted for channel %s", canonicalize_channel(channel))
    return None


def mark_topic_processed(
    channel: str,
    topic: str,
    video_id: str | None = None,
    output_dir: str | None = None,
) -> str:
    """Append a processed topic row; returns path to CSV."""
    from services.storage.metadata_store import now_iso

    ch = canonicalize_channel(channel)
    path = _history_path(channel, output_dir)
    row = {
        "topic_hash": topic_hash(topic),
        "channel": ch,
        "topic_text": topic,
        "processed_at": now_iso(),
        "video_id": video_id,
    }
    if os.path.isfile(path):
        df = pd.read_csv(path)
        for col in TOPIC_HISTORY_COLUMNS:
            if col not in df.columns:
                df[col] = None
        df = pd.concat([df, pd.DataFrame([row])], ignore_index=True)
        df = df.drop_duplicates(subset=["topic_hash"], keep="first")
    else:
        df = pd.DataFrame([row], columns=TOPIC_HISTORY_COLUMNS)
    df[TOPIC_HISTORY_COLUMNS].to_csv(path, index=False)
    logger.info("Marked topic processed for %s: %s -> %s", ch, topic[:60], path)
    return path
