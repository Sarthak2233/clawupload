from services.universe.registry import UniverseRegistry


def test_init_universe_stores_style_prefix(tmp_path):
    reg = UniverseRegistry(root=tmp_path / "u")
    reg.init_universe(
        "alpha",
        display_name="Alpha",
        default_aspect_ratio="9:16",
        style_prefix="ink wash, quiet lighting",
    )
    bible = reg.load_bible("alpha")
    assert bible.default_aspect_ratio == "9:16"
    assert bible.style_prefix == "ink wash, quiet lighting"


def test_add_character_stores_traits_and_outfit(tmp_path):
    reg = UniverseRegistry(root=tmp_path / "u")
    reg.init_universe("alpha")
    reg.add_character(
        "alpha",
        "hero",
        display_name="Hero",
        immutable_traits="scar on left cheek",
        outfits={"travel": "dusty coat"},
    )
    sheet = reg.load_character("alpha", "hero")
    assert sheet.display_name == "Hero"
    assert sheet.immutable_traits == "scar on left cheek"
    assert sheet.outfits["travel"].description == "dusty coat"


def test_add_character_reference_appends_path(tmp_path):
    reg = UniverseRegistry(root=tmp_path / "u")
    reg.init_universe("alpha")
    reg.add_character("alpha", "hero")
    reg.add_character_reference("alpha", "hero", "characters/refs/hero.png")
    sheet = reg.load_character("alpha", "hero")
    assert "characters/refs/hero.png" in sheet.reference_images
    reg.add_character_reference("alpha", "hero", "characters/refs/hero.png")
    sheet = reg.load_character("alpha", "hero")
    assert sheet.reference_images.count("characters/refs/hero.png") == 1


def test_list_characters(tmp_path):
    reg = UniverseRegistry(root=tmp_path / "u")
    reg.init_universe("alpha")
    reg.add_character("alpha", "hero")
    reg.add_character("alpha", "ally")
    assert reg.list_characters("alpha") == ["ally", "hero"]
