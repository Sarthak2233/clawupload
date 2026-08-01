"""Tests for temp script persistence."""

from __future__ import annotations


def test_save_script_to_temp_writes_file(tmp_path, monkeypatch):
    from services.content import script_store

    monkeypatch.setattr(script_store, "TEMP_SCRIPTS_DIR", str(tmp_path))
    path = script_store.save_script_to_temp("Hello narration.", pipeline="shorts")
    assert path.endswith("shorts_script.txt")
    assert (tmp_path / "shorts_script.txt").read_text(encoding="utf-8") == "Hello narration."
