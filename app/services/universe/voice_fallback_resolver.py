from __future__ import annotations

import os
from dataclasses import dataclass

from services.audio.voice_generator import _check_xtts_service
from services.universe.schema import CharacterSheet


@dataclass
class VoicePlan:
    mode: str  # multi_tts_hub | multi_xtts | narrator_gtts
    fallback_reason: str | None = None


def _char_voice_ready(char: CharacterSheet) -> bool:
    if char.voice_preset:
        return True
    return bool(char.speaker_wav and os.path.isfile(char.speaker_wav))


def resolve_voice_plan(
    characters: list[CharacterSheet],
    xtts_service_url: str,
) -> VoicePlan:
    # 1. Prefer zero-tunnel Colab GPU Hub when online & tts_batch-capable (skips TPU v5e-1 automatically)
    try:
        from services.compute_hub.client import ComputeHubClient, heartbeat_supports_task, should_route_to_hub

        if should_route_to_hub("tts_batch"):
            hb = ComputeHubClient().read_heartbeat()
            if hb.online:
                ok, _ = heartbeat_supports_task(hb, "tts_batch")
                if ok:
                    missing = [c.id for c in characters if not _char_voice_ready(c)]
                    if not missing:
                        return VoicePlan(mode="multi_tts_hub")
                    return VoicePlan(
                        mode="narrator_gtts",
                        fallback_reason=f"missing_speaker_wav:{missing[0]}",
                    )
    except Exception:
        pass

    # 2. Local XTTS plane fallback (when skip_local_ai is not blocking)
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
