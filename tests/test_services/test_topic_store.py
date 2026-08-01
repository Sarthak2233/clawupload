"""Tests for channel-keyed topic file store (TDD before topic_store.py)."""

from __future__ import annotations

import pytest


def test_canonicalize_channel_uppercases():
    from services.content.topic_store import canonicalize_channel

    assert canonicalize_channel("tech") == "TECH"
    assert canonicalize_channel("  Kids ") == "KIDS"
    assert canonicalize_channel("TECH") == "TECH"


def test_topic_hash_stable():
    from services.content.topic_store import topic_hash

    a = topic_hash("Three Vim Shortcuts")
    b = topic_hash("Three Vim Shortcuts")
    c = topic_hash("Different Topic")
    assert a == b
    assert a != c
    assert len(a) == 64


def test_parse_topics_file_strips_comments_and_blanks(tmp_path):
    from services.content.topic_store import parse_topics_file

    path = tmp_path / "shorts_TECH.txt"
    path.write_text(
        "# comment\n\nFirst Topic\n  Second Topic  \n# another\nThird Topic\n",
        encoding="utf-8",
    )
    topics = parse_topics_file(path)
    assert topics == ["First Topic", "Second Topic", "Third Topic"]


def test_load_topics_from_channel_file(tmp_path, monkeypatch):
    from services.content import topic_store as ts

    monkeypatch.setattr(ts, "TOPICS_DIR", tmp_path)
    (tmp_path / "shorts_TECH.txt").write_text(
        "Topic Alpha\nTopic Beta\n", encoding="utf-8"
    )
    assert ts.load_topics("tech") == ["Topic Alpha", "Topic Beta"]
    assert ts.load_topics("MISSING") == []


def test_next_unprocessed_and_mark(tmp_path):
    from services.content import topic_store as ts

    out = str(tmp_path / "out")
    (tmp_path / "shorts_TECH.txt").write_text(
        "First\nSecond\nThird\n", encoding="utf-8"
    )

    assert ts.next_unprocessed_topic("TECH", output_dir=out, topics_dir=tmp_path) == "First"
    ts.mark_topic_processed("TECH", "First", video_id="vid1", output_dir=out)
    assert ts.next_unprocessed_topic("TECH", output_dir=out, topics_dir=tmp_path) == "Second"
    ts.mark_topic_processed("TECH", "Second", video_id="vid2", output_dir=out)
    assert ts.next_unprocessed_topic("TECH", output_dir=out, topics_dir=tmp_path) == "Third"
    ts.mark_topic_processed("TECH", "Third", video_id="vid3", output_dir=out)
    assert ts.next_unprocessed_topic("TECH", output_dir=out, topics_dir=tmp_path) is None


def test_next_unprocessed_exhausted_empty_file(tmp_path):
    from services.content import topic_store as ts

    out = str(tmp_path / "out")
    (tmp_path / "shorts_TECH.txt").write_text("# only comments\n", encoding="utf-8")
    assert ts.next_unprocessed_topic("TECH", output_dir=out, topics_dir=tmp_path) is None
