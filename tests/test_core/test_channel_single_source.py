import json

from core import constants
from core.state import DEFAULT_STATE, StudioState
from services.control_plane import channel_discovery


def test_default_state_has_no_tech_and_scheduler_disabled():
    assert DEFAULT_STATE["active_configurations"]["active_channel_id"] is None
    assert DEFAULT_STATE["active_configurations"]["shorts"]["default_channel"] is None
    assert DEFAULT_STATE["scheduler"]["enabled"] is False
    assert DEFAULT_STATE["scheduler"]["channels"] == {}


def test_studio_state_atomic_save_and_channel_overrides(tmp_path):
    state_file = tmp_path / "studio_state.json"
    st = StudioState(state_path=state_file)
    st.set("voice.base_speed", 1.0)
    st.set_channel_setting("ALPHA", "voice.base_speed", 1.25)

    assert st.get_channel_setting("ALPHA", "voice.base_speed") == 1.25
    assert st.get_channel_setting("BETA", "voice.base_speed") == 1.0
    parsed = json.loads(state_file.read_text(encoding="utf-8"))
    assert parsed["channel_profiles"]["ALPHA"]["voice"]["base_speed"] == 1.25
    assert not list(tmp_path.glob(".studio_state_*.tmp"))


def test_resolve_active_channel_prefers_active_channel_id(monkeypatch):
    monkeypatch.delenv("CLAWUPLOAD_ACTIVE_CHANNEL", raising=False)
    monkeypatch.setattr(channel_discovery.state, "get", lambda k, d=None: "ALPHA" if k == "active_configurations.active_channel_id" else ("LEGACY" if k == "active_configurations.shorts.default_channel" else d))
    monkeypatch.setattr(channel_discovery, "discover_channels", lambda: ["ALPHA", "BETA"])
    assert channel_discovery.resolve_active_channel() == "ALPHA"


def test_constants_scoped_dirs(monkeypatch):
    monkeypatch.delenv("CLAWUPLOAD_CHANNEL_SCOPE", raising=False)
    assert constants.active_channel_scope() is None
    assert constants._scoped_temp("audio").endswith("temp/audio")

    monkeypatch.setenv("CLAWUPLOAD_CHANNEL_SCOPE", "kids")
    assert constants.active_channel_scope() == "KIDS"
    assert constants._scoped_temp("audio").endswith("temp/channels/KIDS/audio")
    assert constants._scoped_output("shorts").endswith("output/channels/KIDS/shorts")
