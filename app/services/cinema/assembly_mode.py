from __future__ import annotations

from typing import Literal

AssemblyMode = Literal["dialogue_movie", "rolling_movie"]


def assembly_mode_for_voice_plan(voice_mode: str) -> AssemblyMode:
    return "dialogue_movie" if voice_mode in ("multi_tts_hub", "multi_openrouter_tts", "multi_xtts") else "rolling_movie"
