"""Tests for digest article context dates and temp script persistence."""

from __future__ import annotations


def test_build_digest_article_context_includes_dates():
    from services.content.script_writer import build_digest_article_context

    articles = [
        {
            "title": "AI tokens rise",
            "summary": "Companies pay in tokens.",
            "published_at": "Wed, 23 Jul 2026 10:00:00 GMT",
            "fetched_at": "2026-07-23T17:00:00Z",
        },
        {
            "title": "No dates here",
            "summary": "Missing stamps.",
            "published_at": "",
            "fetched_at": None,
        },
    ]
    text = build_digest_article_context("techy", articles)
    assert "domain" in text.lower() or "techy" in text
    assert "AI tokens rise" in text
    assert "Published: Wed, 23 Jul 2026" in text
    assert "Scraped: 2026-07-23T17:00:00Z" in text
    assert "No dates here" in text
    # blank dates omitted
    assert text.count("Published:") == 1
    assert text.count("Scraped:") == 1


def test_save_script_to_temp_writes_file(tmp_path, monkeypatch):
    from services.content import script_store

    monkeypatch.setattr(script_store, "TEMP_SCRIPTS_DIR", str(tmp_path))
    path = script_store.save_script_to_temp("Hello narration.", pipeline="shorts")
    assert path.endswith("shorts_script.txt")
    assert (tmp_path / "shorts_script.txt").read_text(encoding="utf-8") == "Hello narration."
