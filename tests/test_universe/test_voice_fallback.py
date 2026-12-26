from unittest.mock import patch

from services.universe.schema import CharacterSheet
from services.universe.voice_fallback_resolver import resolve_voice_plan


def test_xtts_down_narrator():
    with patch("services.universe.voice_fallback_resolver._check_xtts_service", return_value=False):
        plan = resolve_voice_plan([], "http://localhost:8020")
    assert plan.mode == "narrator_gtts"
    assert plan.fallback_reason == "xtts_unreachable"


def test_missing_voice_narrator():
    chars = [CharacterSheet(id="a", display_name="A", speaker_wav=None)]
    with patch("services.universe.voice_fallback_resolver._check_xtts_service", return_value=True):
        with patch("os.path.isfile", return_value=False):
            plan = resolve_voice_plan(chars, "http://x")
    assert plan.mode == "narrator_gtts"