"""Deterministic $0 Python Prompt Compiler for ComfyUI positive/negative prompts & FFmpeg grade hints."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from services.universe.schema import CharacterSheet, LocationSheet, VisualLookBible

_DEFAULT_NEGATIVE = "blurry, watermark, text overlay, deformed hands, extra limbs, inconsistent face, cartoon"


@dataclass
class CompiledPrompt:
    positive: str
    negative: str
    ffmpeg_grade_hint: str = ""
    audio_cue: dict[str, Any] | None = None


def compile_shot_prompt(
    *,
    shot: dict[str, Any],
    scene: dict[str, Any],
    look_bible: VisualLookBible | None = None,
    location: LocationSheet | None = None,
    character: CharacterSheet | None = None,
    outfit_desc: str = "",
    scene_state: dict[str, Any] | None = None,
    style_prefix: str = "",
) -> CompiledPrompt:
    """Assemble a locked, drift-resistant ComfyUI prompt from canon + Look Bible + DoP shot spec."""
    parts: list[str] = []
    if style_prefix:
        parts.append(style_prefix.strip())

    action = str(scene.get("visual_prompt") or scene.get("narration") or "").strip()
    if action:
        parts.append(action)

    if character is not None:
        char_bits = [character.display_name]
        if character.physical_profile:
            char_bits.append(character.physical_profile)
        if character.immutable_traits:
            char_bits.append(character.immutable_traits)
        if outfit_desc:
            char_bits.append(f"wearing {outfit_desc}")
        if scene_state:
            cond = (scene_state.get("wardrobe_condition") or {}).get(character.id)
            if cond:
                char_bits.append(f"condition: {cond}")
            inj = (scene_state.get("injuries") or {}).get(character.id)
            if inj:
                char_bits.append(f"injury: {inj}")
            held = (scene_state.get("props_held") or {}).get(character.id) or []
            if held:
                char_bits.append(f"holding {', '.join(held)}")
        parts.append(", ".join(char_bits))

    if location is not None:
        tod = str((scene_state or {}).get("time_of_day") or shot.get("time_of_day") or "").strip().lower()
        loc_bits = [location.display_name]
        if location.environment_traits:
            loc_bits.append(location.environment_traits)
        if tod and tod in location.time_of_day_variants:
            loc_bits.append(location.time_of_day_variants[tod])
        elif location.lighting_default:
            loc_bits.append(location.lighting_default)
        parts.append(", ".join(loc_bits))

    if scene_state and scene_state.get("weather") and scene_state["weather"] != "clear":
        parts.append(f"weather: {scene_state['weather']}")

    # DoP cinematography parameters
    dop_bits: list[str] = []
    if shot.get("shot_size"):
        dop_bits.append(f"{shot['shot_size']} shot")
    if shot.get("camera_angle"):
        dop_bits.append(f"{shot['camera_angle']} angle")
    if shot.get("lens_mm"):
        dop_bits.append(f"{shot['lens_mm']}mm lens")
    if shot.get("depth_of_field"):
        dop_bits.append(f"{shot['depth_of_field']} depth of field")
    if shot.get("eyeline"):
        dop_bits.append(f"eyeline {shot['eyeline']}")
    if shot.get("camera_movement") and shot["camera_movement"] != "static":
        dop_bits.append(f"camera {shot['camera_movement']}")
    if shot.get("lighting"):
        dop_bits.append(f"lighting: {shot['lighting']}")
    if shot.get("key_light_side"):
        dop_bits.append(f"key light {shot['key_light_side']}")
    if shot.get("color_temp_k"):
        dop_bits.append(f"{shot['color_temp_k']}K")
    if dop_bits:
        parts.append(", ".join(dop_bits))

    grade_hint = ""
    negative = _DEFAULT_NEGATIVE
    if look_bible is not None:
        if look_bible.color_palette:
            pal = ", ".join(f"{k}: {v}" for k, v in look_bible.color_palette.items())
            parts.append(f"color palette ({pal})")
        if look_bible.lighting_philosophy:
            parts.append(look_bible.lighting_philosophy)
        if look_bible.film_texture:
            parts.append(look_bible.film_texture)
        if look_bible.theme_tone:
            parts.append(f"mood: {look_bible.theme_tone}")
        grade_hint = look_bible.grade_lut or ""
        if look_bible.negative_prompt:
            negative = look_bible.negative_prompt

    return CompiledPrompt(
        positive=". ".join(p.rstrip(".") for p in parts if p) + ".",
        negative=negative,
        ffmpeg_grade_hint=grade_hint,
        audio_cue=shot.get("audio_cue") if isinstance(shot.get("audio_cue"), dict) else None,
    )
