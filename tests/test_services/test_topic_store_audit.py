from __future__ import annotations

import json


def _setup_channel(tmp_path, monkeypatch, topics_lines: str):
    from services.content import topic_store as ts

    monkeypatch.setattr(ts, "TOPICS_DIR", tmp_path)
    out = str(tmp_path / "out")
    (tmp_path / "shorts_TECH.txt").write_text(topics_lines, encoding="utf-8")
    return ts, out


def test_audit_pending_and_exhausted(tmp_path, monkeypatch):
    ts, out = _setup_channel(tmp_path, monkeypatch, "Alpha\nBeta\n")
    audit = ts.list_topics_audit("tech", output_dir=out, topics_dir=tmp_path)
    assert audit["pending_count"] == 2
    assert audit["exhausted"] is False
    assert len(audit["pending"]) == 2

    ts.mark_topic_processed("TECH", "Alpha", video_id="v1", output_dir=out)
    ts.mark_topic_processed("TECH", "Beta", video_id="v2", output_dir=out)
    audit2 = ts.list_topics_audit("TECH", output_dir=out, topics_dir=tmp_path)
    assert audit2["pending_count"] == 0
    assert audit2["processed_count"] == 2
    assert audit2["exhausted"] is True


def test_add_edit_delete_topic(tmp_path, monkeypatch):
    ts, out = _setup_channel(tmp_path, monkeypatch, "Keep me\n")
    ts.add_topic("TECH", "  New topic  ", topics_dir=tmp_path)
    topics = ts.load_topics("TECH", topics_dir=tmp_path)
    assert topics[-1] == "New topic"

    h_keep = ts.topic_hash("Keep me")
    ts.update_topic("TECH", h_keep, "Kept renamed", topics_dir=tmp_path)
    assert "Kept renamed" in ts.load_topics("TECH", topics_dir=tmp_path)
    assert "Keep me" not in ts.load_topics("TECH", topics_dir=tmp_path)

    h_new = ts.topic_hash("New topic")
    ts.delete_topic("TECH", h_new, topics_dir=tmp_path)
    assert "New topic" not in ts.load_topics("TECH", topics_dir=tmp_path)


def test_unmark_restores_next_unprocessed(tmp_path, monkeypatch):
    ts, out = _setup_channel(tmp_path, monkeypatch, "First\nSecond\n")
    ts.mark_topic_processed("TECH", "First", output_dir=out)
    assert ts.next_unprocessed_topic("TECH", output_dir=out, topics_dir=tmp_path) == "Second"
    h = ts.topic_hash("First")
    ts.unmark_processed("TECH", h, output_dir=out)
    assert ts.next_unprocessed_topic("TECH", output_dir=out, topics_dir=tmp_path) == "First"


def test_write_audit_snapshot(tmp_path, monkeypatch):
    ts, out = _setup_channel(tmp_path, monkeypatch, "One\n")
    path = ts.write_audit_snapshot("TECH", output_dir=out, topics_dir=tmp_path)
    assert path.endswith("topics_audit.json")
    data = json.loads(open(path, encoding="utf-8").read())
    assert data["channel"] == "TECH"
    assert "pending_count" in data