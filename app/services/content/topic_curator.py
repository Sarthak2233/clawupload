"""Optional upstream editorial Topic-Curator Agent for Long-form videos (Phase P10).

Strictly writes draft ideas into ``topics/long_<NICHE>.txt`` for human review.
Never triggers video rendering or publishing automatically.
"""

from __future__ import annotations

from pathlib import Path

from core.logger import get_logger
from services.content.script_writer import generate_topics
from services.content.topic_store import add_long_topic, load_long_topics, topic_hash

logger = get_logger(__name__)


def curate_long_topics(
    niche: str,
    *,
    count: int = 5,
    duration_minutes: int = 5,
    topics_dir: Path | None = None,
    output_dir: str | None = None,
    channel: str | None = None,
) -> list[str]:
    """Generate unique thought-provoking Long-form topics and append drafts to queue file."""
    existing_hashes = {topic_hash(t) for t in load_long_topics(niche, topics_dir, channel=channel)}
    candidates = generate_topics(domain=niche, count=count, duration_minutes=duration_minutes)
    added: list[str] = []
    for raw in candidates:
        clean = " ".join((raw or "").strip().split())
        if not clean:
            continue
        th = topic_hash(clean)
        if th in existing_hashes:
            continue
        add_long_topic(niche, clean, topics_dir=topics_dir, channel=channel)
        existing_hashes.add(th)
        added.append(clean)
    logger.info("Curated %d new draft Long-form topic(s) for niche=%s channel=%s", len(added), niche, channel or "-")
    return added
