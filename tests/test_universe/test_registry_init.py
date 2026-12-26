from services.universe.registry import UniverseRegistry


def test_init_universe_and_character(tmp_path):
    reg = UniverseRegistry(root=tmp_path / "u")
    reg.init_universe("alpha", display_name="Alpha")
    reg.add_character("alpha", "hero", outfits={"casual": "jacket"})
    bible = reg.load_bible("alpha")
    assert bible.display_name == "Alpha"
    sheet = reg.load_character("alpha", "hero")
    assert sheet.id == "hero"