"""TDD tests for educational Long-form topic queue and upstream topic-curator agent (P10)."""

from __future__ import annotations

from unittest.mock import patch


def test_long_topic_queue_crud_is_isolated_from_shorts(tmp_path):
    from services.content.topic_store import (
        add_long_topic,
        add_topic,
        delete_long_topic,
        list_long_topics_audit,
        mark_long_topic_processed,
        next_unprocessed_long_topic,
        next_unprocessed_topic,
        topic_hash,
        unmark_long_processed,
        update_long_topic,
    )

    tdir = tmp_path / "topics"
    odir = str(tmp_path / "out")

    add_topic("TECH", "Shorts topic 1", topics_dir=tdir)
    add_long_topic("philosophy", "Why silence feels loud in modern cities", topics_dir=tdir)
    add_long_topic("philosophy", "The paradox of infinite choice", topics_dir=tdir)

    assert next_unprocessed_topic("TECH", output_dir=odir, topics_dir=tdir) == "Shorts topic 1"
    assert next_unprocessed_long_topic("philosophy", output_dir=odir, topics_dir=tdir) == (
        "Why silence feels loud in modern cities"
    )

    audit = list_long_topics_audit("philosophy", output_dir=odir, topics_dir=tdir)
    assert audit["pending_count"] == 2
    assert audit["processed_count"] == 0

    mark_long_topic_processed("philosophy", "Why silence feels loud in modern cities", output_dir=odir)
    assert next_unprocessed_long_topic("philosophy", output_dir=odir, topics_dir=tdir) == (
        "The paradox of infinite choice"
    )

    h1 = topic_hash("Why silence feels loud in modern cities")
    unmark_long_processed("philosophy", h1, output_dir=odir)
    assert list_long_topics_audit("philosophy", output_dir=odir, topics_dir=tdir)["pending_count"] == 2

    h2 = topic_hash("The paradox of infinite choice")
    update_long_topic("philosophy", h2, "Why too many options freeze us", topics_dir=tdir)
    delete_long_topic("philosophy", h1, topics_dir=tdir)
    final = list_long_topics_audit("philosophy", output_dir=odir, topics_dir=tdir)
    assert [r["topic_text"] for r in final["pending"]] == ["Why too many options freeze us"]


def test_upstream_topic_curator_appends_drafts_without_rendering(tmp_path):
    from services.content.topic_curator import curate_long_topics
    from services.content.topic_store import list_long_topics_audit

    tdir = tmp_path / "topics"
    odir = str(tmp_path / "out")
    mocked = [
        "Why ancient stoics treated anger as temporary madness",
        "The invisible cost of optimizing every waking hour",
    ]
    with patch("services.content.topic_curator.generate_topics", return_value=mocked):
        added = curate_long_topics(
            "philosophy",
            count=2,
            topics_dir=tdir,
            output_dir=odir,
        )
    assert len(added) == 2
    audit = list_long_topics_audit("philosophy", output_dir=odir, topics_dir=tdir)
    assert audit["pending_count"] == 2
