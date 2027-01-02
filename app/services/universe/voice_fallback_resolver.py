from __future__ import annotations

import os
from dataclasses import dataclass

from services.universe.schema import CharacterSheet
from utils.openrouter import get_openrouter_api_key


@dataclass
class VoicePlan:
    mode: str  # multi_tts_hub | multi_openrouter_tts | narrator_gtts
    fallback_reason: str | None = None


def _char_voice_ready(char: CharacterSheet) -> bool:
    if char.voice_preset:
        return True
    return bool(char.speaker_wav and os.path.isfile(char.speaker_wav))


def resolve_voice_plan(
    characters: list[CharacterSheet],
    channel: str | None = None,
) -> VoicePlan:
    """Resolve Movie dialogue voice plan from the unified voice engine (no local XTTS)."""
    try:
        from services.compute_hub.client import ComputeHubClient, heartbeat_supports_task, should_route_to_hub
        from services.control_plane.effective_config import resolve_effective_voice

        voice_info = resolve_effective_voice(channel)
        sel_backend = voice_info.get("selected_backend", "colab_hub")

        if sel_backend == "gtts":
            return VoicePlan(mode="narrator_gtts", fallback_reason="selected_gtts")

        if sel_backend == "openrouter":
            if get_openrouter_api_key() or voice_info.get("openrouter_configured"):
                return VoicePlan(mode="multi_openrouter_tts")
            return VoicePlan(mode="narrator_gtts", fallback_reason="openrouter_key_missing")

        # colab_hub:* selected as main engine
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

        # Colab offline/unsupported -> OpenRouter TTS fallback if enabled + key present
        if voice_info.get("effective_backend") == "openrouter":
            return VoicePlan(mode="multi_openrouter_tts", fallback_reason=voice_info.get("reason"))
        return VoicePlan(mode="narrator_gtts", fallback_reason=voice_info.get("reason") or "colab_hub_offline")
    except Exception:
        return VoicePlan(mode="narrator_gtts", fallback_reason="voice_plan_error")
