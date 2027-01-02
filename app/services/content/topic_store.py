"""Channel-keyed topic file store for Shorts idea pipeline.

Reads topics/shorts_<CHANNEL>.txt and tracks processed topics in
output/topics_processed_<channel>.csv.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any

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
_DEFAULT_TOPICS_DIR = _PROJECT_ROOT / "topics"
TOPICS_DIR = _DEFAULT_TOPICS_DIR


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


def _default_topics_dir() -> Path:
    if TOPICS_DIR != _DEFAULT_TOPICS_DIR:
        return TOPICS_DIR
    override = os.getenv("CLAWUPLOAD_TOPICS_DIR", "").strip()
    if override:
        return Path(override)
    return TOPICS_DIR


def topics_file_path(channel: str, topics_dir: Path | None = None) -> Path:
    ch = canonicalize_channel(channel)
    base = topics_dir or _default_topics_dir()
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


def load_processed_rows(channel: str, output_dir: str | None = None) -> list[dict[str, Any]]:
    path = _history_path(channel, output_dir)
    if not os.path.isfile(path):
        return []
    df = pd.read_csv(path)
    if df.empty:
        return []
    rows: list[dict[str, Any]] = []
    for _, rec in df.iterrows():
        rows.append({k: (None if pd.isna(rec.get(k)) else rec.get(k)) for k in TOPIC_HISTORY_COLUMNS if k in rec})
    return rows


def list_topics_audit(
    channel: str,
    *,
    output_dir: str | None = None,
    topics_dir: Path | None = None,
) -> dict[str, Any]:
    """Pending vs processed topics for a channel."""
    ch = canonicalize_channel(channel)
    file_topics = load_topics(channel, topics_dir)
    processed_hashes = load_processed_hashes(channel, output_dir)
    pending: list[dict[str, str]] = []
    for text in file_topics:
        th = topic_hash(text)
        if th not in processed_hashes:
            pending.append({"topic_text": text, "topic_hash": th})
    processed_rows = load_processed_rows(channel, output_dir)
    exhausted = bool(file_topics) and len(pending) == 0
    return {
        "channel": ch,
        "pending": pending,
        "processed": processed_rows,
        "pending_count": len(pending),
        "processed_count": len(processed_rows),
        "exhausted": exhausted,
    }


def add_topic(channel: str, text: str, *, topics_dir: Path | None = None) -> Path:
    line = " ".join((text or "").strip().split())
    if not line:
        raise ValueError("topic text required")
    path = topics_file_path(channel, topics_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(line + "\n")
    return path


def _rewrite_topics_file(
    channel: str,
    topics: list[str],
    *,
    topics_dir: Path | None = None,
) -> Path:
    path = topics_file_path(channel, topics_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(topics) + ("\n" if topics else ""), encoding="utf-8")
    return path


def update_topic(
    channel: str,
    topic_hash_value: str,
    new_text: str,
    *,
    topics_dir: Path | None = None,
) -> None:
    new_line = " ".join((new_text or "").strip().split())
    if not new_line:
        raise ValueError("topic text required")
    topics = load_topics(channel, topics_dir)
    found = False
    updated: list[str] = []
    for t in topics:
        if topic_hash(t) == topic_hash_value:
            updated.append(new_line)
            found = True
        else:
            updated.append(t)
    if not found:
        raise KeyError(f"no topic with hash {topic_hash_value}")
    _rewrite_topics_file(channel, updated, topics_dir=topics_dir)


def delete_topic(
    channel: str,
    topic_hash_value: str,
    *,
    topics_dir: Path | None = None,
) -> None:
    topics = load_topics(channel, topics_dir)
    kept = [t for t in topics if topic_hash(t) != topic_hash_value]
    if len(kept) == len(topics):
        raise KeyError(f"no topic with hash {topic_hash_value}")
    _rewrite_topics_file(channel, kept, topics_dir=topics_dir)


def unmark_processed(
    channel: str,
    topic_hash_value: str,
    *,
    output_dir: str | None = None,
) -> str:
    path = _history_path(channel, output_dir)
    if not os.path.isfile(path):
        raise KeyError(f"no history for channel {channel}")
    df = pd.read_csv(path)
    if "topic_hash" not in df.columns:
        raise KeyError("invalid history file")
    before = len(df)
    df = df[df["topic_hash"].astype(str) != topic_hash_value]
    if len(df) == before:
        raise KeyError(f"hash not in processed history: {topic_hash_value}")
    df[TOPIC_HISTORY_COLUMNS].to_csv(path, index=False)
    return path


def write_audit_snapshot(
    channel: str,
    *,
    output_dir: str | None = None,
    topics_dir: Path | None = None,
) -> str:
    data = list_topics_audit(channel, output_dir=output_dir, topics_dir=topics_dir)
    base = output_dir or _default_output_dir()
    os.makedirs(base, exist_ok=True)
    out_path = os.path.join(base, "topics_audit.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    return out_path


# ─────────────────────────────────────────────────────────────────────────────
# Educational Long-Form Topic Queue (Phase P10 — isolated from Shorts queues)
# ─────────────────────────────────────────────────────────────────────────────


def canonicalize_niche(niche: str) -> str:
    return (niche or "").strip().lower()


def _long_queue_stem(niche: str, channel: str | None = None) -> str:
    clean_niche = canonicalize_niche(niche)
    ch = canonicalize_channel(channel or "")
    return f"{ch}_{clean_niche}" if ch else clean_niche


def long_topics_file_path(
    niche: str,
    topics_dir: Path | None = None,
    *,
    channel: str | None = None,
) -> Path:
    base = topics_dir or _default_topics_dir()
    return Path(base) / f"long_{_long_queue_stem(niche, channel)}.txt"


def _long_history_path(
    niche: str,
    output_dir: str | None = None,
    *,
    channel: str | None = None,
) -> str:
    base = output_dir or _default_output_dir()
    os.makedirs(base, exist_ok=True)
    return os.path.join(base, f"topics_processed_long_{_long_queue_stem(niche, channel)}.csv")


def load_long_topics(
    niche: str,
    topics_dir: Path | None = None,
    *,
    channel: str | None = None,
) -> list[str]:
    return parse_topics_file(long_topics_file_path(niche, topics_dir, channel=channel))


def _load_long_processed_hashes(
    niche: str,
    output_dir: str | None = None,
    *,
    channel: str | None = None,
) -> set[str]:
    path = _long_history_path(niche, output_dir, channel=channel)
    if not os.path.isfile(path):
        return set()
    df = pd.read_csv(path)
    if "topic_hash" not in df.columns:
        return set()
    return set(df["topic_hash"].dropna().astype(str).tolist())


def next_unprocessed_long_topic(
    niche: str,
    output_dir: str | None = None,
    topics_dir: Path | None = None,
    *,
    channel: str | None = None,
) -> str | None:
    topics = load_long_topics(niche, topics_dir, channel=channel)
    processed = _load_long_processed_hashes(niche, output_dir, channel=channel)
    for topic in topics:
        if topic_hash(topic) not in processed:
            return topic
    return None


def mark_long_topic_processed(
    niche: str,
    topic: str,
    video_id: str | None = None,
    output_dir: str | None = None,
    *,
    channel: str | None = None,
) -> str:
    from services.storage.metadata_store import now_iso

    clean_niche = canonicalize_niche(niche)
    ch = canonicalize_channel(channel or "")
    path = _long_history_path(clean_niche, output_dir, channel=ch or None)
    row = {
        "topic_hash": topic_hash(topic),
        "channel": ch or clean_niche,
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
    return path


def list_long_topics_audit(
    niche: str,
    *,
    output_dir: str | None = None,
    topics_dir: Path | None = None,
    channel: str | None = None,
) -> dict[str, Any]:
    clean_niche = canonicalize_niche(niche)
    ch = canonicalize_channel(channel or "")
    file_topics = load_long_topics(clean_niche, topics_dir, channel=ch or None)
    processed_hashes = _load_long_processed_hashes(clean_niche, output_dir, channel=ch or None)
    pending = [
        {"topic_text": t, "topic_hash": topic_hash(t)}
        for t in file_topics
        if topic_hash(t) not in processed_hashes
    ]
    path = _long_history_path(clean_niche, output_dir, channel=ch or None)
    processed_rows: list[dict[str, Any]] = []
    if os.path.isfile(path):
        df = pd.read_csv(path)
        for _, rec in df.iterrows():
            processed_rows.append(
                {k: (None if pd.isna(rec.get(k)) else rec.get(k)) for k in TOPIC_HISTORY_COLUMNS if k in rec}
            )
    return {
        "channel": ch or None,
        "niche": clean_niche,
        "pending": pending,
        "processed": processed_rows,
        "pending_count": len(pending),
        "processed_count": len(processed_rows),
        "exhausted": bool(file_topics) and len(pending) == 0,
    }


def add_long_topic(
    niche: str,
    text: str,
    *,
    topics_dir: Path | None = None,
    channel: str | None = None,
) -> Path:
    line = " ".join((text or "").strip().split())
    if not line:
        raise ValueError("topic text required")
    path = long_topics_file_path(niche, topics_dir, channel=channel)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(line + "\n")
    return path


def _rewrite_long_topics_file(
    niche: str,
    topics: list[str],
    *,
    topics_dir: Path | None = None,
    channel: str | None = None,
) -> Path:
    path = long_topics_file_path(niche, topics_dir, channel=channel)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(topics) + ("\n" if topics else ""), encoding="utf-8")
    return path


def update_long_topic(
    niche: str,
    topic_hash_value: str,
    new_text: str,
    *,
    topics_dir: Path | None = None,
    channel: str | None = None,
) -> None:
    new_line = " ".join((new_text or "").strip().split())
    if not new_line:
        raise ValueError("topic text required")
    topics = load_long_topics(niche, topics_dir, channel=channel)
    found = False
    updated: list[str] = []
    for t in topics:
        if topic_hash(t) == topic_hash_value:
            updated.append(new_line)
            found = True
        else:
            updated.append(t)
    if not found:
        raise KeyError(f"no long topic with hash {topic_hash_value}")
    _rewrite_long_topics_file(niche, updated, topics_dir=topics_dir, channel=channel)


def delete_long_topic(
    niche: str,
    topic_hash_value: str,
    *,
    topics_dir: Path | None = None,
    channel: str | None = None,
) -> None:
    topics = load_long_topics(niche, topics_dir, channel=channel)
    kept = [t for t in topics if topic_hash(t) != topic_hash_value]
    if len(kept) == len(topics):
        raise KeyError(f"no long topic with hash {topic_hash_value}")
    _rewrite_long_topics_file(niche, kept, topics_dir=topics_dir, channel=channel)


def unmark_long_processed(
    niche: str,
    topic_hash_value: str,
    *,
    output_dir: str | None = None,
    channel: str | None = None,
) -> str:
    path = _long_history_path(niche, output_dir, channel=channel)
    if not os.path.isfile(path):
        raise KeyError(f"no long history for niche {niche}")
    df = pd.read_csv(path)
    if "topic_hash" not in df.columns:
        raise KeyError("invalid history file")
    before = len(df)
    df = df[df["topic_hash"].astype(str) != topic_hash_value]
    if len(df) == before:
        raise KeyError(f"hash not in processed long history: {topic_hash_value}")
    df[TOPIC_HISTORY_COLUMNS].to_csv(path, index=False)
    return path
