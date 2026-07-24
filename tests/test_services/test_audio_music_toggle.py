"""Tests for optional background music in generate_audio."""

from __future__ import annotations

import sys
from types import ModuleType
from unittest.mock import MagicMock, patch


def _ensure_pydub_stub():
    if "pydub" not in sys.modules:
        pydub = ModuleType("pydub")

        class FakeSeg:
            def __init__(self, ms=500):
                self._ms = ms

            def __len__(self):
                return self._ms

            def __add__(self, other):
                if isinstance(other, (int, float)):
                    return self
                return FakeSeg(self._ms + len(other))

            def __mul__(self, n):
                return FakeSeg(self._ms * max(int(n), 1))

            def __getitem__(self, key):
                if isinstance(key, slice):
                    stop = key.stop if key.stop is not None else self._ms
                    return FakeSeg(max(int(stop), 0))
                return self

            def fade_in(self, _ms):
                return self

            def fade_out(self, _ms):
                return self

            def overlay(self, _other):
                return self

            def export(self, path, format="mp3"):
                with open(path, "wb") as f:
                    f.write(b"ID3")

            @classmethod
            def silent(cls, duration=500):
                return cls(duration)

            @classmethod
            def from_file(cls, _path):
                return cls(500)

            @classmethod
            def empty(cls):
                return cls(0)

        pydub.AudioSegment = FakeSeg
        sys.modules["pydub"] = pydub

    # Soft deps pulled by voice_generator (not exercised in these tests)
    for name in ("gtts", "requests"):
        if name not in sys.modules:
            sys.modules[name] = MagicMock()


def test_generate_audio_skips_music_when_disabled(tmp_path, monkeypatch):
    _ensure_pydub_stub()
    from services.media import audio_generator as ag
    import importlib

    importlib.reload(ag)
    monkeypatch.setattr(ag, "TEMP_AUDIO_DIR", str(tmp_path))
    voice = tmp_path / "v.wav"
    voice.write_bytes(b"RIFF")

    with (
        patch.object(ag, "generate_scene_voice", return_value=str(voice)),
        patch.object(ag, "classify_script_mood") as mood,
        patch.object(ag, "get_music_path") as music_path,
    ):
        path, dur = ag.generate_audio("Hello world.", "topic", include_music=False)

    mood.assert_not_called()
    music_path.assert_not_called()
    assert path.endswith("final_audio.mp3")
    assert dur > 0


def test_generate_audio_looks_up_music_when_enabled(tmp_path, monkeypatch):
    _ensure_pydub_stub()
    from services.media import audio_generator as ag
    import importlib

    importlib.reload(ag)
    monkeypatch.setattr(ag, "TEMP_AUDIO_DIR", str(tmp_path))
    voice = tmp_path / "v.wav"
    voice.write_bytes(b"RIFF")

    with (
        patch.object(ag, "generate_scene_voice", return_value=str(voice)),
        patch.object(ag, "classify_script_mood", return_value="techy") as mood,
        patch.object(ag, "get_music_path", return_value=None) as music_path,
    ):
        path, dur = ag.generate_audio("Hello world.", "topic", include_music=True)

    mood.assert_called_once()
    music_path.assert_called_once_with("techy")
    assert path.endswith("final_audio.mp3")
    assert dur > 0


def test_generate_audio_uses_explicit_music_path(tmp_path, monkeypatch):
    _ensure_pydub_stub()
    from services.media import audio_generator as ag
    import importlib
    import utils.audio_options as ao

    importlib.reload(ag)
    monkeypatch.setattr(ag, "TEMP_AUDIO_DIR", str(tmp_path))
    monkeypatch.setattr(ao, "MUSIC_BASE_DIR", str(tmp_path))
    voice = tmp_path / "v.wav"
    voice.write_bytes(b"RIFF")
    bed = tmp_path / "bed.mp3"
    bed.write_bytes(b"ID3")

    with (
        patch.object(ag, "generate_scene_voice", return_value=str(voice)),
        patch.object(ag, "classify_script_mood") as mood,
        patch.object(ag, "get_music_path") as music_path,
    ):
        path, dur = ag.generate_audio(
            "Hello world.",
            "topic",
            include_music=True,
            music_path=str(bed),
        )

    mood.assert_not_called()
    music_path.assert_not_called()
    assert path.endswith("final_audio.mp3")
    assert dur > 0


def test_generate_audio_rejects_music_outside_allowed_root(tmp_path, monkeypatch):
    _ensure_pydub_stub()
    from services.media import audio_generator as ag
    import importlib
    import utils.audio_options as ao
    import pytest

    importlib.reload(ag)
    music_root = tmp_path / "music"
    music_root.mkdir()
    outside = tmp_path / "outside.mp3"
    outside.write_bytes(b"ID3")
    monkeypatch.setattr(ag, "TEMP_AUDIO_DIR", str(tmp_path))
    monkeypatch.setattr(ao, "MUSIC_BASE_DIR", str(music_root))
    voice = tmp_path / "v.wav"
    voice.write_bytes(b"RIFF")

    with (
        patch.object(ag, "generate_scene_voice", return_value=str(voice)),
        pytest.raises(ao.MusicPathError, match="must be under"),
    ):
        ag.generate_audio(
            "Hello world.",
            "topic",
            include_music=True,
            music_path=str(outside),
        )


def test_resolve_include_music_cli_overrides_state():
    from utils.audio_options import resolve_include_music, resolve_music_path

    assert resolve_include_music(cli_music=False, env_value=None, state_value=True) is False
    assert resolve_include_music(cli_music=True, env_value="0", state_value=False) is True
    assert resolve_include_music(cli_music=None, env_value="false", state_value=True) is False
    assert resolve_include_music(cli_music=None, env_value=None, state_value=None) is True

    assert (
        resolve_music_path(cli_path="/a.mp3", env_path="/b.mp3", state_path="/c.mp3", enforce=False)
        == "/a.mp3"
    )
    assert (
        resolve_music_path(cli_path=None, env_path="/b.mp3", state_path="/c.mp3", enforce=False)
        == "/b.mp3"
    )
    assert (
        resolve_music_path(cli_path=None, env_path=None, state_path="/c.mp3", enforce=False)
        == "/c.mp3"
    )
    assert resolve_music_path(cli_path=None, env_path=None, state_path=None) is None


def test_enforce_music_path_accepts_file_under_root(tmp_path, monkeypatch):
    import utils.audio_options as ao

    monkeypatch.setattr(ao, "MUSIC_BASE_DIR", str(tmp_path))
    track = tmp_path / "techy" / "bed.mp3"
    track.parent.mkdir()
    track.write_bytes(b"ID3")

    resolved = ao.enforce_music_path(str(track))
    assert resolved == str(track.resolve())
    assert ao.resolve_music_path(cli_path="techy/bed.mp3") == str(track.resolve())


def test_enforce_music_path_rejects_missing_and_outside(tmp_path, monkeypatch):
    import pytest
    import utils.audio_options as ao

    music_root = tmp_path / "music"
    music_root.mkdir()
    monkeypatch.setattr(ao, "MUSIC_BASE_DIR", str(music_root))

    with pytest.raises(ao.MusicPathError, match="not found"):
        ao.enforce_music_path("missing.mp3")

    outside = tmp_path / "escape.mp3"
    outside.write_bytes(b"ID3")
    with pytest.raises(ao.MusicPathError, match="must be under"):
        ao.enforce_music_path(str(outside))
