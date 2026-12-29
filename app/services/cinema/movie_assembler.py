from __future__ import annotations

import os
from typing import Any

from core.logger import get_logger
from services.cinema.dialogue_audio import _has_dialogue_turns, synthesize_dialogue_timeline
from services.content.scene_builder import Scene
from services.studio_catalog.api import (
    CinemaCanonReuseService,
    cinema_catalog_enabled,
    cinema_shot_canonical_hash,
    get_studio_catalog,
)
from services.studio_catalog.domain.models import CinemaReuseQuery
from services.studio_media.placeholder import write_placeholder_still
from services.video.composer import create_video
from services.video.frame_geometry import resolve_frame_size

logger = get_logger(__name__)


def _narrator_script(beat_sheet: dict) -> str:
    parts = [s.get("narration", "") for s in beat_sheet.get("scenes") or []]
    return " ".join(p for p in parts if p).strip() or beat_sheet.get("premise", "Movie.")


def _scenes_from_beat_sheet(beat_sheet: dict, aspect_ratio: str) -> list[Scene]:
    scenes: list[Scene] = []
    for item in beat_sheet.get("scenes") or []:
        idx = int(item.get("index", len(scenes)))
        scenes.append(
            Scene(
                index=idx,
                text=item.get("narration", ""),
                visual_prompt=item.get("visual_prompt", item.get("narration", "")),
                duration=8.0,
                media_type="image",
                aspect_ratio=aspect_ratio,
            )
        )
    return scenes


def _shot_for_index(shot_list: dict | None, index: int) -> dict | None:
    if not shot_list:
        return None
    for shot in shot_list.get("scenes") or []:
        if shot.get("index") == index:
            return shot
    return None


def compose_movie_mp4(
    *,
    beat_sheet: dict,
    video_config: dict,
    output_dir: str,
    temp_root: str,
    include_music: bool = False,
    universe_id: str | None = None,
    series_id: str | None = None,
    movie_run_id: str | None = None,
    shot_list: dict | None = None,
    outfits: dict[str, str] | None = None,
    style_prefix: str | None = None,
    visual_backend: object | None = None,
    character_refs: dict[str, list[str]] | None = None,
    location_refs: dict[str, list[str]] | None = None,
    character_sheets: dict[str, Any] | None = None,
    assembly_mode: str = "rolling_movie",
    default_music_path: str | None = None,
) -> str:
    """Render final.mp4 via shared composer with director-driven camera motion (no forced zoom)."""
    os.makedirs(output_dir, exist_ok=True)
    aspect = video_config.get("aspect_ratio", "16:9")
    frame = resolve_frame_size(video_config)
    image_dir = os.path.join(temp_root, "images")
    clips_dir = os.path.join(temp_root, "clips")
    os.makedirs(image_dir, exist_ok=True)
    os.makedirs(clips_dir, exist_ok=True)

    scenes = _scenes_from_beat_sheet(beat_sheet, aspect)
    beat_scenes = beat_sheet.get("scenes") or []
    reuse_svc: CinemaCanonReuseService | None = None
    if cinema_catalog_enabled() and universe_id and movie_run_id:
        reuse_svc = CinemaCanonReuseService(get_studio_catalog())

    profile = video_config.get("profile_id", "movie_16x9")
    outfits = outfits or {}
    camera_movements: dict[int, str] = {}

    for s_idx, scene in enumerate(scenes):
        out_path = os.path.join(image_dir, f"scene_{scene.index:03d}.png")
        shot = _shot_for_index(shot_list, scene.index)
        beat_item = beat_scenes[s_idx] if s_idx < len(beat_scenes) else {}
        cam_move = str((shot or {}).get("camera_movement") or beat_item.get("camera_movement") or "static")
        camera_movements[scene.index] = cam_move

        if os.path.isfile(out_path):
            continue

        focus = (shot or {}).get("focus_character")
        loc_id = (shot or {}).get("location_id") or beat_item.get("location_id")
        outfit = outfits.get(focus) if focus else None
        reused = False

        if reuse_svc and universe_id and movie_run_id:
            fb = (shot or {}).get("flashback") if shot else None
            if isinstance(fb, dict) and fb.get("generation_id"):
                query = CinemaReuseQuery(
                    universe_id=universe_id,
                    aspect_ratio=aspect,
                    profile=profile,
                    series_id=series_id,
                    character_id=focus,
                    outfit_preset=outfit,
                    source_generation_id=str(fb["generation_id"]),
                    usage_role="flashback",
                    shot_index=scene.index,
                )
                reused = reuse_svc.try_reuse_shot_file(
                    query=query,
                    consumer_run_id=movie_run_id,
                    dest_path=out_path,
                    scene_index=scene.index,
                    shot_index=scene.index,
                )
            if not reused:
                canon = cinema_shot_canonical_hash(
                    visual_prompt=scene.visual_prompt,
                    universe_id=universe_id,
                    aspect_ratio=aspect,
                    profile=profile,
                    character_id=focus,
                    outfit_preset=outfit,
                    style_prefix=style_prefix,
                )
                query = CinemaReuseQuery(
                    universe_id=universe_id,
                    aspect_ratio=aspect,
                    profile=profile,
                    series_id=series_id,
                    character_id=focus,
                    outfit_preset=outfit,
                    canonical_hash=canon,
                    kind="image",
                    usage_role="establishing",
                    shot_index=scene.index,
                )
                reused = reuse_svc.try_reuse_shot_file(
                    query=query,
                    consumer_run_id=movie_run_id,
                    dest_path=out_path,
                    scene_index=scene.index,
                    shot_index=scene.index,
                )

        if not reused:
            prompt = scene.visual_prompt or scene.text
            if shot:
                light = shot.get("lighting")
                if cam_move and cam_move != "static":
                    prompt = f"{prompt}. Camera: {cam_move}."
                if light:
                    prompt = f"{prompt} Lighting: {light}."
            refs: list[str] = []
            if character_refs and focus:
                refs.extend(list(character_refs.get(focus) or []))
            if location_refs and loc_id:
                refs.extend(list(location_refs.get(str(loc_id)) or []))
            if visual_backend is not None and hasattr(visual_backend, "generate_still"):
                visual_backend.generate_still(
                    prompt,
                    aspect_ratio=aspect,
                    refs=refs,
                    output_path=out_path,
                    video_config=video_config,
                )
            else:
                write_placeholder_still(
                    out_path,
                    width=frame[0],
                    height=frame[1],
                    label=scene.text[:60],
                )
            if reuse_svc and universe_id and movie_run_id:
                canon = cinema_shot_canonical_hash(
                    visual_prompt=scene.visual_prompt,
                    universe_id=universe_id,
                    aspect_ratio=aspect,
                    profile=profile,
                    character_id=focus,
                    outfit_preset=outfit,
                    style_prefix=style_prefix,
                )
                reuse_svc.ingest_new_shot(
                    source_path=out_path,
                    run_id=movie_run_id,
                    universe_id=universe_id,
                    canonical_hash=canon,
                    character_id=focus,
                    outfit_preset=outfit,
                    scene_index=scene.index,
                    shot_index=scene.index,
                )

        want_clip = (shot or {}).get("media") == "video" or (shot or {}).get("generate_clip")
        if want_clip and visual_backend is not None and hasattr(visual_backend, "generate_clip"):
            clip_path = os.path.join(clips_dir, f"scene_{scene.index:03d}.mp4")
            clip_prompt = scene.visual_prompt or scene.text
            result = visual_backend.generate_clip(
                clip_prompt,
                aspect_ratio=aspect,
                duration_sec=float(scene.duration or 6),
                output_path=clip_path,
                still_path=out_path,
                video_config=video_config,
            )
            if result and str(result).endswith(".mp4") and os.path.isfile(str(result)):
                scene.media_type = "video"
                if reuse_svc and universe_id and movie_run_id:
                    canon = cinema_shot_canonical_hash(
                        visual_prompt=scene.visual_prompt,
                        universe_id=universe_id,
                        aspect_ratio=aspect,
                        profile=profile,
                        character_id=focus,
                        outfit_preset=outfit,
                        style_prefix=style_prefix,
                    )
                    reuse_svc.ingest_new_shot(
                        source_path=str(result),
                        run_id=movie_run_id,
                        universe_id=universe_id,
                        canonical_hash=canon,
                        kind="video_clip",
                        character_id=focus,
                        outfit_preset=outfit,
                        scene_index=scene.index,
                        shot_index=scene.index,
                    )

    prebuilt_audio: tuple | None = None
    if assembly_mode == "dialogue_movie" and character_sheets and _has_dialogue_turns(beat_sheet):
        prebuilt_audio = synthesize_dialogue_timeline(
            beat_sheet=beat_sheet,
            characters=character_sheets,
            output_dir=os.path.join(temp_root, "audio"),
            temp_dir=os.path.join(temp_root, "voice_turns"),
            language=str(video_config.get("tts_language") or "en"),
            default_music_path=default_music_path,
            include_music=include_music,
        )

    script = _narrator_script(beat_sheet)
    # Cinema invariant: zero forced Ken Burns zoom unless shot_list explicitly requests camera motion.
    cinema_style = {"zoom_ratio": 0.0, "director_camera_mode": True}
    final_path = create_video(
        script,
        topic=beat_sheet.get("premise", "movie"),
        scenes=scenes,
        style_cfg=cinema_style,
        video_config=video_config,
        image_dir=image_dir,
        clips_dir=clips_dir,
        output_dir=output_dir,
        output_filename="final.mp4",
        include_music=include_music,
        camera_movements=camera_movements,
        prebuilt_audio=prebuilt_audio,
    )
    logger.info("Movie assembled at %s (assembly_mode=%s, director_camera=on)", final_path, assembly_mode)
    return final_path
