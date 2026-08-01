"""Tests for digest article context dates, CSV tabular format, and temp script persistence."""

from __future__ import annotations


def test_build_digest_article_context_includes_dates_and_csv_headers():
    from services.content.script_writer import build_digest_article_context

    articles = [
        {
            "article_id": "art_1",
            "source": "TechCrunch",
            "title": "AI tokens rise",
            "summary": "Companies pay in tokens.",
            "published_at": "Wed, 23 Jul 2026 10:00:00 GMT",
            "fetched_at": "2026-07-23T17:00:00Z",
        },
        {
            "article_id": "art_2",
            "source": "Reuters",
            "title": "No dates here",
            "summary": "Missing stamps.",
            "published_at": "",
            "fetched_at": None,
        },
    ]
    text = build_digest_article_context("techy", articles)
    assert "techy" in text
    assert "article_id" in text and "source" in text and "published_at" in text
    assert "art_1" in text and "TechCrunch" in text and "AI tokens rise" in text
    assert "art_2" in text and "Reuters" in text and "No dates here" in text
    assert "Wed, 23 Jul 2026 10:00:00 GMT" in text
    assert "2026-07-23T17:00:00Z" in text


def test_build_digest_article_context_csv_escaping():
    from services.content.script_writer import build_digest_article_context

    articles = [
        {
            "article_id": "art_100",
            "source": "Ars Technica",
            "title": 'Title with "Quotes", and Comma',
            "summary": "Summary line 1.\nSummary line 2.",
            "published_at": "2026-07-31",
            "fetched_at": "2026-07-31T12:00:00Z",
        }
    ]
    text = build_digest_article_context("techy", articles)
    assert 'art_100' in text
    assert '"Title with ""Quotes"", and Comma"' in text or 'Title with "Quotes", and Comma' in text
    assert "Ars Technica" in text


def test_save_script_to_temp_writes_file(tmp_path, monkeypatch):
    from services.content import script_store

    monkeypatch.setattr(script_store, "TEMP_SCRIPTS_DIR", str(tmp_path))
    path = script_store.save_script_to_temp("Hello narration.", pipeline="shorts")
    assert path.endswith("shorts_script.txt")
    assert (tmp_path / "shorts_script.txt").read_text(encoding="utf-8") == "Hello narration."
