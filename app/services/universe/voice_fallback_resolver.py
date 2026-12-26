from __future__ import annotations

import os
from dataclasses import dataclass

from services.audio.voice_generator import _check_xtts_service
from services.universe.schema import CharacterSheet


@dataclass
class VoicePlan:
    mode: str  # multi_xtts | narrator_gtts
    fallback_reason: str | None = None


def resolve_voice_plan(
    characters: list[CharacterSheet],
    xtts_service_url: str,
) -> VoicePlan:
    if not _check_xtts_service(xtts_service_url):
        return VoicePlan(
            mode="narrator_gtts",
            fallback_reason="xtts_unreachable",
        )
    for char in characters:
        if not char.speaker_wav or not os.path.isfile(char.speaker_wav):
            return VoicePlan(
                mode="narrator_gtts",
                fallback_reason=f"missing_speaker_wav:{char.id}",
            )
    return VoicePlan(mode="multi_xtts")