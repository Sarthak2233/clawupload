from pathlib import Path

import pytest

from services.universe.registry import UniverseRegistry


@pytest.fixture
def reg(tmp_path):
    root = tmp_path / "universes" / "test_u"
    (root / "characters").mkdir(parents=True)
    (root / "spinoffs").mkdir()
    (root / "universe.yaml").write_text(
        "display_name: Test\nschema_version: '1'\ndefault_aspect_ratio: '16:9'\n",
        encoding="utf-8",
    )
    (root / "characters" / "hero.yaml").write_text(
        "display_name: Hero\nspeaker_wav: voices/h.wav\noutfits:\n  casual: street clothes\n",
        encoding="utf-8",
    )
    return UniverseRegistry(root=tmp_path / "universes")


def test_load_bible(reg):
    bible = reg.load_bible("test_u")
    assert bible.display_name == "Test"


def test_load_character(reg):
    char = reg.load_character("test_u", "hero")
    assert char.id == "hero"
    assert "casual" in char.outfits