from __future__ import annotations

import os
from typing import Any

from core.logger import get_logger
from services.cinema.cost_estimator import MovieSpendLedger, estimate_clip_cost_usd
from services.cinema.dialogue_audio import _has_dialogue_turns, synthesize_dialogue_timeline
from services.cinema.edit_notes import build_timeline_map
from services.cinema.frame_chaining import extract_last_frame
from services.cinema.lipsync_router import apply_lipsync_for_shot, is_talking_closeup
from services.cinema.prompt_compiler import compile_shot_prompt
from services.content.scene_builder import Scene
from services.observability.run_trace import emit_frame_chain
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
from services.video.openrouter_video_generator import resolve_video_model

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


def _find_scene_dialogue_wav(voice_turns_dir: str, scene_pos: int) -> str | None:
    """Locate the first synthesized dialogue turn WAV for a scene (index convention: s_idx * 100 + 0)."""
    candidate = os.path.join(voice_turns_dir, f"scene_{scene_pos * 100:03d}_voice.wav")
    if os.path.isfile(candidate):
        return candidate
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
    render_mode: str = "hybrid",
    spend_ledger: MovieSpendLedger | None = None,
    report_out: dict[str, Any] | None = None,
    dirty_shots: set[int] | None = None,
    shot_overrides: dict[int, dict[str, Any]] | None = None,
    look_bible: Any | None = None,
    scene_state_ledger: list[dict[str, Any]] | None = None,
    location_sheets: dict[str, Any] | None = None,
    output_filename: str = "final.mp4",
) -> str:
    """Render final.mp4 with director-driven camera motion, I2V shot chaining, lip-sync, and spend guard."""
    os.makedirs(output_dir, exist_ok=True)
    aspect = video_config.get("aspect_ratio", "16:9")
    resolution = str(video_config.get("video_resolution") or "720p")
    eff_render_mode = "all_video" if str(render_mode or video_config.get("render_mode") or "hybrid").strip().lower() == "all_video" else "hybrid"
    video_model_id = str(video_config.get("video_model") or resolve_video_model())
    frame = resolve_frame_size(video_config)
    image_dir = os.path.join(temp_root, "images")
    clips_dir = os.path.join(temp_root, "clips")
    voice_turns_dir = os.path.join(temp_root, "voice_turns")
    os.makedirs(image_dir, exist_ok=True)
    os.makedirs(clips_dir, exist_ok=True)

    # Synthesize dialogue timeline first so talking close-ups can pass locked Qwen3-TTS WAVs to MuseTalk.
    prebuilt_audio: tuple | None = None
    if assembly_mode == "dialogue_movie" and character_sheets and _has_dialogue_turns(beat_sheet):
        prebuilt_audio = synthesize_dialogue_timeline(
            beat_sheet=beat_sheet,
            characters=character_sheets,
            output_dir=os.path.join(temp_root, "audio"),
            temp_dir=voice_turns_dir,
            language=str(video_config.get("tts_language") or "en"),
            default_music_path=default_music_path,
            include_music=include_music,
        )

    scenes = _scenes_from_beat_sheet(beat_sheet, aspect)
    beat_scenes = beat_sheet.get("scenes") or []
    reuse_svc: CinemaCanonReuseService | None = None
    if cinema_catalog_enabled() and universe_id and movie_run_id:
        reuse_svc = CinemaCanonReuseService(get_studio_catalog())

    profile = video_config.get("profile_id", "movie_16x9")
    outfits = outfits or {}
    camera_movements: dict[int, str] = {}
    lipsync_report: list[dict[str, Any]] = []
    dirty_set = {int(x) for x in dirty_shots} if dirty_shots is not None else None
    overrides = shot_overrides or {}
    state_by_scene = {int(r.get("scene_index", i)): r for i, r in enumerate(scene_state_ledger or [])}
    prev_location_id: str | None = None
    prev_clip_path: str | None = None

    for s_idx, scene in enumerate(scenes):
        out_path = os.path.join(image_dir, f"scene_{scene.index:03d}.png")
        shot = _shot_for_index(shot_list, scene.index)
        beat_item = beat_scenes[s_idx] if s_idx < len(beat_scenes) else {}
        ov = overrides.get(scene.index) or {}
        is_dirty = dirty_set is not None and scene.index in dirty_set
        cam_move = str(ov.get("camera_movement") or (shot or {}).get("camera_movement") or beat_item.get("camera_movement") or "static")
        camera_movements[scene.index] = cam_move
        focus = (shot or {}).get("focus_character")
        loc_id_raw = (shot or {}).get("location_id") or beat_item.get("location_id")
        loc_id = str(loc_id_raw).strip() if loc_id_raw else None
        outfit = outfits.get(focus) if focus else None

        if is_dirty or not os.path.isfile(out_path):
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
                if look_bible is not None or state_by_scene:
                    compiled = compile_shot_prompt(
                        shot={**(shot or {}), "camera_movement": cam_move},
                        scene=beat_item if isinstance(beat_item, dict) else {"visual_prompt": prompt},
                        look_bible=look_bible,
                        location=(location_sheets or {}).get(loc_id or ""),
                        character=(character_sheets or {}).get(focus or ""),
                        outfit_desc=str(outfit or ""),
                        scene_state=state_by_scene.get(scene.index),
                        style_prefix=str(style_prefix or ""),
                    )
                    prompt = compiled.positive
                elif shot:
                    light = shot.get("lighting")
                    if cam_move and cam_move != "static":
                        prompt = f"{prompt}. Camera: {cam_move}."
                    if light:
                        prompt = f"{prompt} Lighting: {light}."
                if ov.get("prompt_patch"):
                    prompt = f"{prompt}. {ov['prompt_patch']}"
                refs: list[str] = []
                if character_refs and focus:
                    refs.extend(list(character_refs.get(focus) or []))
                if location_refs and loc_id:
                    refs.extend(list(location_refs.get(loc_id) or []))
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

        want_clip = (eff_render_mode == "all_video") or bool(
            (shot or {}).get("media") == "video" or (shot or {}).get("generate_clip")
        )
        produced_clip: str | None = None
        clip_path = os.path.join(clips_dir, f"scene_{scene.index:03d}.mp4")
        clip_cached = os.path.isfile(clip_path) and not is_dirty
        if want_clip and clip_cached:
            produced_clip = clip_path
            scene.media_type = "video"
        elif want_clip and visual_backend is not None and hasattr(visual_backend, "generate_clip"):
            # Shot chaining: same location_id reuses previous clip's last frame as first_frame anchor.
            clip_first_frame = out_path if os.path.isfile(out_path) else None
            anchor_source = "keyframe"
            if loc_id and prev_location_id and loc_id == prev_location_id and prev_clip_path:
                chain_png = os.path.join(image_dir, f"chain_{scene.index:03d}.png")
                extracted = extract_last_frame(prev_clip_path, chain_png)
                if extracted:
                    clip_first_frame = extracted
                    anchor_source = "prev_last_frame"
            emit_frame_chain(
                shot_index=scene.index,
                location_id=loc_id,
                anchor_source=anchor_source,
                first_frame_path=clip_first_frame,
            )

            clip_dur = float(scene.duration or 6)
            est_cost = estimate_clip_cost_usd(video_model_id, clip_dur, resolution=resolution)
            if spend_ledger is not None and not spend_ledger.can_spend(
                est_cost, shot_index=scene.index, kind="video_clip"
            ):
                logger.warning(
                    "Budget cap reached before shot %d (est=$%.3f, remaining=$%.3f); keeping still.",
                    scene.index,
                    est_cost,
                    spend_ledger.remaining_usd,
                )
                lipsync_report.append(
                    {
                        "shot_index": scene.index,
                        "status": "blocked_budget_cap",
                        "provider": "none",
                        "voice_timbre_warning": False,
                    }
                )
            else:
                clip_prompt = scene.visual_prompt or scene.text
                if ov.get("prompt_patch"):
                    clip_prompt = f"{clip_prompt}. {ov['prompt_patch']}"
                clip_cfg = {**video_config, "render_mode": eff_render_mode, "video_resolution": resolution}
                result = visual_backend.generate_clip(
                    clip_prompt,
                    aspect_ratio=aspect,
                    duration_sec=clip_dur,
                    output_path=clip_path,
                    still_path=clip_first_frame,
                    video_config=clip_cfg,
                )
                if result and str(result).endswith(".mp4") and os.path.isfile(str(result)):
                    produced_clip = str(result)
                    scene.media_type = "video"
                    if spend_ledger is not None:
                        spend_ledger.record(
                            shot_index=scene.index,
                            kind="video_clip",
                            model=video_model_id,
                            seconds=clip_dur,
                            estimated_usd=est_cost,
                        )

                    if is_talking_closeup(shot, beat_item):
                        wav_path = _find_scene_dialogue_wav(voice_turns_dir, s_idx)
                        if wav_path:
                            ls_out = os.path.join(clips_dir, f"scene_{scene.index:03d}_synced.mp4")
                            ls_res = apply_lipsync_for_shot(
                                shot_index=scene.index,
                                prompt=clip_prompt,
                                clip_path=produced_clip,
                                audio_wav_path=wav_path,
                                first_frame_path=clip_first_frame,
                                output_path=ls_out,
                                duration_sec=clip_dur,
                                resolution=resolution,
                                aspect_ratio=aspect,
                                spend_ledger=spend_ledger,
                                failover_model_override=str(video_config.get("lipsync_failover_model") or "") or None,
                            )
                            lipsync_report.append({"shot_index": scene.index, **ls_res.to_dict()})
                            if ls_res.video_path and os.path.isfile(ls_res.video_path) and ls_res.video_path != produced_clip:
                                os.replace(ls_res.video_path, produced_clip)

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
                            source_path=produced_clip,
                            run_id=movie_run_id,
                            universe_id=universe_id,
                            canonical_hash=canon,
                            kind="video_clip",
                            character_id=focus,
                            outfit_preset=outfit,
                            scene_index=scene.index,
                            shot_index=scene.index,
                        )

        prev_location_id = loc_id
        prev_clip_path = produced_clip

    if report_out is not None:
        report_out["lipsync_report"] = lipsync_report
        report_out["render_mode"] = eff_render_mode
        if spend_ledger is not None:
            report_out["spend_summary"] = spend_ledger.summary()

    script = _narrator_script(beat_sheet)
    # Persist frame-accurate timeline_map.json for Director Critic & Edit Notes.
    try:
        import json as _json

        tmap = build_timeline_map(shot_list)
        with open(os.path.join(output_dir, "timeline_map.json"), "w", encoding="utf-8") as _f:
            _json.dump(tmap, _f, indent=2)
    except Exception as _exc:
        logger.warning("Could not write timeline_map.json: %s", _exc)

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
        output_filename=output_filename,
        include_music=include_music,
        camera_movements=camera_movements,
        prebuilt_audio=prebuilt_audio,
    )
    logger.info(
        "Movie assembled at %s (assembly_mode=%s, render_mode=%s, director_camera=on)",
        final_path,
        assembly_mode,
        eff_render_mode,
    )
    return final_path
