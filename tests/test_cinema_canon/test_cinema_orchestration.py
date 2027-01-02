"""TDD tests for Cinema Look Bible, Scene State Ledger, DoP, Prompt Compiler, and Continuity."""

from __future__ import annotations

from pathlib import Path

from services.cinema.continuity_supervisor import audit_continuity
from services.cinema.duration_budgeter import DurationBudget
from services.cinema.prompt_compiler import compile_shot_prompt
from services.cinema.scene_state import build_scene_state_ledger
from services.cinema.shot_planner import expand_shots_with_dop
from services.universe.registry import UniverseRegistry
from services.universe.schema import CharacterSheet, LocationSheet, OutfitPreset, SoundBible, UniverseBible, VisualLookBible


def test_universe_loads_legacy_and_extended_look_bible(tmp_path: Path):
    uni_dir = tmp_path / "noir"
    (uni_dir / "characters").mkdir(parents=True)
    (uni_dir / "locations").mkdir(parents=True)
    (uni_dir / "universe.yaml").write_text(
        """
display_name: Neon Noir
default_aspect_ratio: "16:9"
style_prefix: "cinematic neo-noir"
visual_look:
  color_palette:
    dominant: "deep slate blue"
    accent: "sodium amber"
  grade_lut: "teal_amber_noir"
  lens_kit: ["24mm", "50mm", "85mm"]
  lighting_philosophy: "chiaroscuro"
  contrast_key: "high"
  film_texture: "35mm subtle grain"
  negative_prompt: "cartoon, watermark, blurry face"
  theme_tone: "melancholic mystery"
sound_bible:
  music_arc:
    setup: "low synth drone"
    confrontation: "pulsing bass"
  default_ambient_db: -22.0
""",
        encoding="utf-8",
    )
    (uni_dir / "characters" / "maya.yaml").write_text(
        """
display_name: Maya
immutable_traits: "short dark bob, silver earring"
physical_profile: "late 20s, athletic"
signature_props: ["brass key"]
outfits:
  detective: "charcoal trench coat"
""",
        encoding="utf-8",
    )
    (uni_dir / "locations" / "alley.yaml").write_text(
        """
display_name: Harbor Alley
environment_traits: "wet cobblestones, flickering neon sign"
lighting_default: "cool overhead streetlamp"
time_of_day_variants:
  night: "heavy rain reflections, dark alleys"
ambient_sfx: "rain on asphalt, distant foghorn"
geography_notes: "door on screen left, stairs on screen right"
""",
        encoding="utf-8",
    )
    reg = UniverseRegistry(root=tmp_path)
    bible = reg.load_bible("noir")
    assert bible.visual_look.grade_lut == "teal_amber_noir"
    assert bible.visual_look.color_palette["accent"] == "sodium amber"
    assert bible.sound_bible.music_arc["setup"] == "low synth drone"
    char = reg.load_character("noir", "maya")
    assert char.signature_props == ["brass key"]
    assert "late 20s" in char.physical_profile
    loc = reg.load_location("noir", "alley")
    assert "foghorn" in loc.ambient_sfx


def test_scene_state_ledger_persists_weather_wardrobe_props_and_screen_side():
    beat_sheet = {
        "scenes": [
            {
                "index": 0,
                "location_id": "alley",
                "time_of_day": "night",
                "weather": "rain",
                "focus_character": "maya",
                "state_changes": {
                    "wardrobe_condition": {"maya": "rain-soaked coat"},
                    "props_add": {"maya": ["brass key"]},
                },
            },
            {
                "index": 1,
                "location_id": "alley",
                "focus_character": "zara",
                "dialogue": [{"speaker": "maya", "text": "Stay back."}, {"speaker": "zara", "text": "Never."}],
            },
        ]
    }
    ledger = build_scene_state_ledger(beat_sheet)
    assert len(ledger) == 2
    assert ledger[1]["time_of_day"] == "night"
    assert ledger[1]["weather"] == "rain"
    assert ledger[1]["wardrobe_condition"]["maya"] == "rain-soaked coat"
    assert "brass key" in ledger[1]["props_held"]["maya"]
    assert ledger[1]["screen_sides"]["maya"] == "left"
    assert ledger[1]["screen_sides"]["zara"] == "right"


def test_dop_expansion_and_deterministic_prompt_compiler():
    bible = UniverseBible(
        id="noir",
        display_name="Noir",
        style_prefix="neo-noir",
        visual_look=VisualLookBible(
            color_palette={"dominant": "slate blue", "accent": "amber"},
            grade_lut="teal_amber_noir",
            lens_kit=["24mm", "50mm", "85mm"],
            lighting_philosophy="chiaroscuro",
            film_texture="35mm grain",
            negative_prompt="watermark, deformed hands",
            theme_tone="tense",
        ),
        sound_bible=SoundBible(music_arc={"setup": "drone"}),
    )
    char = CharacterSheet(
        id="maya",
        display_name="Maya",
        immutable_traits="short dark bob",
        physical_profile="late 20s",
        outfits={"detective": OutfitPreset(id="detective", description="charcoal trench coat")},
    )
    loc = LocationSheet(
        id="alley",
        display_name="Harbor Alley",
        environment_traits="wet cobblestones",
        lighting_default="streetlamp",
        time_of_day_variants={"night": "dark rain reflections"},
    )
    beat_sheet = {
        "characters": ["maya"],
        "scenes": [
            {
                "index": 0,
                "narration": "Maya checks the locked door.",
                "visual_prompt": "Maya examines a rusted harbor door",
                "focus_character": "maya",
                "location_id": "alley",
                "time_of_day": "night",
                "weather": "rain",
            }
        ],
    }
    ledger = build_scene_state_ledger(beat_sheet)
    budget = DurationBudget(max_duration_seconds=30, scene_count=1, words_per_scene_ceiling=20, transition_buffer_sec=1.0)
    shots = expand_shots_with_dop(budget, beat_sheet, visual_look=bible.visual_look, state_ledger=ledger)
    assert len(shots["scenes"]) >= 2
    first = shots["scenes"][0]
    assert first["shot_size"] in ("ELS", "WS", "MS", "MCU", "CU", "ECU", "OTS", "INSERT")
    assert first["lens_mm"] in (24, 35, 50, 85)

    compiled = compile_shot_prompt(
        shot=first,
        scene=beat_sheet["scenes"][0],
        look_bible=bible.visual_look,
        location=loc,
        character=char,
        outfit_desc="charcoal trench coat",
        scene_state=ledger[0],
        style_prefix=bible.style_prefix,
    )
    assert "short dark bob" in compiled.positive
    assert "charcoal trench coat" in compiled.positive
    assert "dark rain reflections" in compiled.positive
    assert "watermark" in compiled.negative
    assert compiled.ffmpeg_grade_hint == "teal_amber_noir"


def test_continuity_supervisor_catches_time_jump_eyeline_flip_and_monotony():
    beat_sheet = {
        "scene_count": 4,
        "outfits": {"maya": "detective"},
        "scenes": [
            {"index": 0, "location_id": "alley", "time_of_day": "night", "narration": "Night falls."},
            {"index": 1, "location_id": "alley", "time_of_day": "day", "narration": "Suddenly noon."},
            {"index": 2, "location_id": "alley", "time_of_day": "day", "narration": "Still talking."},
            {"index": 3, "location_id": "rooftop", "time_of_day": "day", "narration": "On the roof."},
        ],
    }
    shot_list = {
        "scenes": [
            {"index": 0, "location_id": "alley", "time_of_day": "night", "shot_size": "MS", "focus_character": "maya", "eyeline": "screen_right"},
            {"index": 1, "location_id": "alley", "time_of_day": "day", "shot_size": "MS", "focus_character": "maya", "eyeline": "screen_left"},
            {"index": 2, "location_id": "alley", "time_of_day": "day", "shot_size": "MS", "focus_character": "maya", "eyeline": "screen_left"},
            {"index": 3, "location_id": "rooftop", "time_of_day": "day", "shot_size": "MS", "focus_character": "maya", "eyeline": "screen_left"},
        ]
    }
    res = audit_continuity(beat_sheet=beat_sheet, shot_list=shot_list, outfits={"maya": "detective"})
    joined = " | ".join(res["warnings"]).lower()
    assert "time_of_day" in joined
    assert "180" in joined or "eyeline" in joined
    assert "monoton" in joined or "identical" in joined
    assert "location" in joined or "teleport" in joined
