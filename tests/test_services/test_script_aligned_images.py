"""Tests for script-aligned Shorts image prompts."""

from __future__ import annotations

from unittest.mock import patch


def test_chunk_script_for_images_splits_evenly():
    from services.media.image_prompts import chunk_script_for_images

    script = "First sentence. Second sentence. Third sentence. Fourth sentence."
    chunks = chunk_script_for_images(script, 2)
    assert len(chunks) == 2
    assert "First" in chunks[0]
    assert "Fourth" in chunks[1]


def test_build_scene_image_prompt_uses_script_chunk_not_topic_alone():
    from services.media.image_prompts import build_scene_image_prompt

    chunk = "AI tokens are becoming signing bonuses at startups."
    topic = "Techy Rapid-Fire News Digest — 2026-07-23"
    prompt = build_scene_image_prompt(chunk, topic=topic, index=0, total=3)
    assert "AI tokens" in prompt
    assert "signing bonuses" in prompt
    assert "vertical 9:16" in prompt.lower() or "9:16" in prompt
    # Topic may appear as secondary context but must not be the only subject
    assert "AI tokens" in prompt


def test_generate_images_passes_chunk_text_to_request(tmp_path, monkeypatch):
    from services.media import image_generator as ig

    monkeypatch.setattr(ig, "TEMP_IMAGES_DIR", str(tmp_path))
    captured = []

    def fake_request(prompt, index, image_dir):
        captured.append(prompt)
        out = tmp_path / f"scene_{index}.png"
        out.write_bytes(b"PNG")
        return True

    script = "Alpha news about robots. Beta news about satellites. Gamma news about chips."
    with patch.object(ig, "_request_image", side_effect=fake_request):
        ig.generate_images(script, "Generic Digest Topic", num_images=3, image_dir=str(tmp_path))

    assert len(captured) == 3
    assert any("robots" in p.lower() for p in captured)
    assert any("satellites" in p.lower() for p in captured)
    assert any("chips" in p.lower() for p in captured)
    assert not all(p.startswith("Generic Digest Topic, scene") for p in captured)
