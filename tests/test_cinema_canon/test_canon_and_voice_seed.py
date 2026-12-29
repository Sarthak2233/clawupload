from pathlib import Path
from unittest.mock import MagicMock, patch

from services.compute_hub.models import HubResult
from services.universe.registry import UniverseRegistry


def test_location_sheet_yaml_crud(tmp_path):
    reg = UniverseRegistry(root=tmp_path)
    reg.init_universe("noir", display_name="Noir City", style_prefix="teal neo-noir")
    loc_path = reg.add_location(
        "noir",
        "alley",
        display_name="Rainy Alley",
        environment_traits="wet cobblestones, neon signs",
        lighting_default="sodium vapor streetlamps",
    )
    assert loc_path.is_file()
    assert reg.list_locations("noir") == ["alley"]
    loc = reg.load_location("noir", "alley")
    assert loc.display_name == "Rainy Alley"
    assert "wet cobblestones" in loc.environment_traits

    reg.add_location_reference("noir", "alley", "locations/refs/alley.png")
    assert "locations/refs/alley.png" in reg.load_location("noir", "alley").reference_images


def test_character_canon_pack_and_location_plate(tmp_path):
    from services.universe.location_plate import generate_location_plate
    from services.universe.portrait import generate_character_canon_pack

    reg = UniverseRegistry(root=tmp_path)
    reg.init_universe("noir", display_name="Noir City", style_prefix="teal neo-noir")
    reg.add_character("noir", "detective", display_name="Cole", immutable_traits="40s, trenchcoat")
    reg.add_location("noir", "office", display_name="Office", environment_traits="blinds, desk")

    fake_backend = MagicMock()

    def _fake_still(prompt, *, aspect_ratio, refs, output_path, video_config=None):
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        Path(output_path).write_bytes(b"PNG")
        return output_path

    fake_backend.generate_still.side_effect = _fake_still

    with patch("services.universe.portrait.resolve_visual_backend", return_value=fake_backend):
        rels = generate_character_canon_pack("noir", "detective", registry=reg)
    assert len(rels) == 3
    sheet = reg.load_character("noir", "detective")
    assert len(sheet.reference_images) == 3

    with patch("services.universe.location_plate.resolve_visual_backend", return_value=fake_backend):
        loc_rel = generate_location_plate("noir", "office", registry=reg)
    assert loc_rel == "locations/refs/office.png"
    assert loc_rel in reg.load_location("noir", "office").reference_images


def test_character_voice_seed_generation_via_hub(tmp_path):
    from services.universe.voice_seed import generate_voice_seed

    reg = UniverseRegistry(root=tmp_path)
    reg.init_universe("noir", display_name="Noir City")
    reg.add_character(
        "noir",
        "detective",
        display_name="Cole",
        immutable_traits="40s, tired eyes",
        voice_profile="warm low baritone, calm detective cadence",
    )
    seed_wav = tmp_path / "seed_out.wav"
    seed_wav.write_bytes(b"RIFF_FAKE_WAV")

    fake_client = MagicMock()
    fake_client.request_and_wait.return_value = HubResult(status="hit", job_id="vd_1", paths=[seed_wav])

    with patch("services.universe.voice_seed.ComputeHubClient", return_value=fake_client):
        rel = generate_voice_seed("noir", "detective", registry=reg)

    assert rel == "characters/voices/detective.wav"
    sheet = reg.load_character("noir", "detective")
    assert sheet.speaker_wav is not None
    assert sheet.speaker_wav.endswith("characters/voices/detective.wav")
