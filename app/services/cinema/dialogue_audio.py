"""Multi-speaker dialogue timeline stitcher for Cinema (Phase M8)."""

from __future__ import annotations

import os
from typing import Any

from pydub import AudioSegment

from core.logger import get_logger
from services.audio.voice_generator import VoiceConfig, generate_scene_voice
from services.universe.schema import CharacterSheet

logger = get_logger(__name__)


def _has_dialogue_turns(beat_sheet: dict[str, Any]) -> bool:
    for scene in beat_sheet.get("scenes") or []:
        turns = scene.get("dialogue")
        if isinstance(turns, list) and any(isinstance(t, dict) and str(t.get("text") or "").strip() for t in turns):
            return True
    return False


def synthesize_dialogue_timeline(
    *,
    beat_sheet: dict[str, Any],
    characters: dict[str, CharacterSheet],
    output_dir: str,
    temp_dir: str,
    turn_pause_ms: int = 300,
    scene_pause_ms: int = 500,
    language: str = "en",
    narrator_speaker_wav: str | None = None,
    default_music_path: str | None = None,
    include_music: bool = False,
    music_volume_db: int = -14,
    voice_config: VoiceConfig | None = None,
) -> tuple[str, float, list[float], list[float]]:
    """Synthesize per-character lines via one studio-selected voice engine and stitch timeline."""
    os.makedirs(output_dir, exist_ok=True)
    os.makedirs(temp_dir, exist_ok=True)

    if voice_config is None:
        from services.audio.voice_generator import get_voice_config_from_pipeline
        from services.control_plane.effective_config import apply_pipeline_state_overrides

        merged = apply_pipeline_state_overrides("movie", {"voice": {"language": language}})
        base_cfg = get_voice_config_from_pipeline(merged)
    else:
        base_cfg = voice_config

    combined = AudioSegment.empty()
    turn_silence = AudioSegment.silent(duration=max(0, int(turn_pause_ms)))
    scene_silence = AudioSegment.silent(duration=max(0, int(scene_pause_ms)))
    scene_offsets: list[float] = []
    scene_durations: list[float] = []

    scenes = beat_sheet.get("scenes") or []
    for s_idx, scene in enumerate(scenes):
        scene_start_ms = len(combined)
        turns = scene.get("dialogue") or []
        if not isinstance(turns, list) or not turns:
            narration = str(scene.get("narration") or "").strip()
            turns = [{"speaker": "narrator", "text": narration, "emotion": "neutral", "pace": "medium"}] if narration else []

        scene_audio = AudioSegment.empty()
        for t_idx, turn in enumerate(turns):
            text = str(turn.get("text") or "").strip()
            if not text:
                continue
            speaker_id = str(turn.get("speaker") or "narrator")
            emotion = str(turn.get("emotion") or "neutral")
            pace = str(turn.get("pace") or "medium")
            sheet = characters.get(speaker_id)

            speaker_wav = sheet.speaker_wav if sheet else narrator_speaker_wav
            voice_preset = sheet.voice_preset if sheet else None
            cfg = VoiceConfig(
                provider=base_cfg.provider,
                speaker_wav=speaker_wav,
                voice_preset=voice_preset,
                language=base_cfg.language or language,
                base_speed=base_cfg.base_speed,
                openrouter_fallback_enabled=base_cfg.openrouter_fallback_enabled,
                openrouter_tts_model=base_cfg.openrouter_tts_model,
                openrouter_voice=base_cfg.openrouter_voice,
                emotion_speed_modifiers=base_cfg.emotion_speed_modifiers,
                pace_speed_modifiers=base_cfg.pace_speed_modifiers,
            )
            wav_path = generate_scene_voice(
                text=text,
                scene_index=s_idx * 100 + t_idx,
                output_dir=temp_dir,
                config=cfg,
                emotion=emotion,
                pace=pace,
                use_cache=True,
            )
            if not wav_path or not os.path.isfile(wav_path):
                logger.warning("Dialogue turn %d.%d (%s) missing audio; inserting brief silence.", s_idx, t_idx, speaker_id)
                seg = AudioSegment.silent(duration=500)
            else:
                seg = AudioSegment.from_file(wav_path)
            if len(scene_audio) > 0:
                scene_audio += turn_silence
            scene_audio += seg

        if s_idx > 0 and len(combined) > 0 and len(scene_audio) > 0:
            combined += scene_silence
            scene_start_ms = len(combined)
        combined += scene_audio
        scene_offsets.append(scene_start_ms / 1000.0)
        scene_durations.append(max(len(scene_audio), 1) / 1000.0)

    if len(combined) == 0:
        combined = AudioSegment.silent(duration=1000)

    final_audio = combined
    if include_music and default_music_path and os.path.isfile(default_music_path):
        try:
            music = AudioSegment.from_file(default_music_path)
            loops = int(len(combined) / max(len(music), 1)) + 1
            bed = (music * loops)[: len(combined)].fade_in(1500).fade_out(1500)
            final_audio = combined.overlay(bed + music_volume_db)
        except Exception as exc:
            logger.warning("Dialogue BGM overlay skipped: %s", exc)

    out_path = os.path.join(output_dir, "dialogue_master.mp3")
    final_audio.export(out_path, format="mp3")
    total_s = len(final_audio) / 1000.0
    logger.info("Dialogue timeline exported to %s (%.2fs, %d scenes)", out_path, total_s, len(scenes))
    return out_path, total_s, scene_offsets, scene_durations
