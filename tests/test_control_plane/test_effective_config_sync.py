"""TDD tests for effective config sync, model/compute routing, playlists, and Long queue."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from core.config import get_pipelines_config, resolve_model_setting, update_playlist_profile
from core.state import StudioState


def _make_state(tmp_path: Path, data: dict | None = None) -> StudioState:
    path = tmp_path / "studio_state.json"
    st = StudioState(state_path=path)
    if data:
        for k, v in data.items():
            st.set(k, v)
    return st


def test_pipelines_yaml_does_not_shadow_video_model() -> None:
    cfg = get_pipelines_config()
    for profile in ("shorts_idea", "long_idea", "movie_pilot_90s", "movie_16x9", "movie_9x16"):
        assert not cfg.get(profile, {}).get("video_model"), (
            f"{profile} must not hardcode video_model (shadows cinema.video_model / OPENROUTER_VIDEO_MODEL)"
        )


def test_resolve_model_setting_precedence(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    st = _make_state(tmp_path, {"cinema.script_model": "state/llm-v1"})
    monkeypatch.delenv("OPENROUTER_SCRIPT_MODEL", raising=False)
    with patch("core.state.state", st):
        assert resolve_model_setting("OPENROUTER_SCRIPT_MODEL", "cinema.script_model", "script_model", "fb") == "state/llm-v1"
        monkeypatch.setenv("OPENROUTER_SCRIPT_MODEL", "env/llm-v2")
        assert resolve_model_setting("OPENROUTER_SCRIPT_MODEL", "cinema.script_model", "script_model", "fb") == "env/llm-v2"


def test_effective_voice_provider_agrees_with_gtts_setting(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from services.control_plane.effective_config import resolve_effective_voice_provider

    st = _make_state(
        tmp_path,
        {
            "voice.provider": "gtts",
            "compute_hub.enabled": True,
            "compute_hub.route.voice": True,
            "voice.openrouter_fallback_enabled": False,
        },
    )
    fake_hb = SimpleNamespace(
        online=True,
        profile="free_t4",
        accelerator="gpu",
        capabilities=["tts_batch"],
        gpu="Tesla T4",
    )
    monkeypatch.delenv("COLAB_HUB_ROUTE_VOICE", raising=False)
    monkeypatch.delenv("CLAWUPLOAD_VOICE_PROVIDER", raising=False)
    with (
        patch("core.state.state", st),
        patch("services.compute_hub.client.ComputeHubClient.read_heartbeat", return_value=fake_hb),
    ):
        # Whatever the user selects runs as the main engine (gtts skips Colab & OpenRouter)
        assert resolve_effective_voice_provider("TOPICSDIGEST") == "gtts"
        # Selecting a Colab Hub engine uses Colab when online & route.voice is ON
        st.set("voice.provider", "colab_hub:qwen3_tts")
        assert resolve_effective_voice_provider("TOPICSDIGEST") == "colab_hub:qwen3_tts"
        # Turning off Colab Hub voice route falls back cleanly to gtts when OR fallback is off
        st.set("compute_hub.route.voice", False)
        assert resolve_effective_voice_provider("TOPICSDIGEST") == "gtts"


def test_effective_config_reports_env_channel_global_default_sources(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from services.control_plane.effective_config import build_effective_config

    st = _make_state(
        tmp_path,
        {
            "cinema.image_model": "custom/image-state",
            "channel_profiles.TOPICSDIGEST.voice.language": "es",
        },
    )
    monkeypatch.setenv("CLAWUPLOAD_INCLUDE_MUSIC", "0")
    monkeypatch.delenv("OPENROUTER_IMAGE_MODEL", raising=False)
    monkeypatch.delenv("OPENROUTER_VIDEO_MODEL", raising=False)
    monkeypatch.delenv("OPENROUTER_SCRIPT_MODEL", raising=False)
    with patch("core.state.state", st):
        payload = build_effective_config("TOPICSDIGEST")

    assert payload["sources"]["audio.include_music"]["source"] == "env"
    assert payload["sources"]["audio.include_music"]["env_key"] == "CLAWUPLOAD_INCLUDE_MUSIC"
    assert payload["values"]["audio.include_music"] is False
    assert payload["sources"]["voice.language"]["source"] == "channel"
    assert payload["values"]["voice.language"] == "es"
    assert payload["sources"]["cinema.image_model"]["source"] == "global"
    assert payload["model_map"]["image"]["model"] == "custom/image-state"
    assert payload["model_map"]["image"]["source"] == "global"


def test_apply_pipeline_state_overrides_respects_channel_and_request(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from services.control_plane.effective_config import apply_pipeline_state_overrides

    st = _make_state(
        tmp_path,
        {
            "channel_profiles.ALPHA.voice.provider": "qwen3_tts",
            "channel_profiles.ALPHA.voice.language": "fr",
            "channel_profiles.ALPHA.voice.base_speed": 1.15,
            "channel_profiles.ALPHA.active_configurations.shorts.default_num_scenes": 8,
            "channel_profiles.ALPHA.active_configurations.shorts.default_num_images": 5,
            "channel_profiles.ALPHA.audio.include_music": False,
        },
    )
    monkeypatch.delenv("CLAWUPLOAD_INCLUDE_MUSIC", raising=False)
    monkeypatch.delenv("CLAWUPLOAD_INCLUDE_MUSIC_PATH", raising=False)
    with patch("core.state.state", st):
        cfg = apply_pipeline_state_overrides(
            "shorts",
            {"fps": 30},
            channel="ALPHA",
            request_overrides={"num_scenes": 10},
        )
    assert cfg["voice"]["provider"] == "colab_hub:qwen3_tts"
    assert cfg["voice"]["language"] == "fr"
    assert cfg["voice"]["base_speed"] == 1.15
    assert cfg["num_scenes"] == 10  # explicit request beats state
    assert cfg["num_images"] == 5   # channel state beats default
    assert cfg["include_music"] is False


def test_capability_resolver_uses_studio_state_models(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from services.production_harness.capability_resolver import CapabilityResolver
    from services.production_harness.continuity_profile import ContinuityProfile

    st = _make_state(
        tmp_path,
        {
            "cinema.image_model": "custom/img-from-state",
            "cinema.video_model": "custom/vid-from-state",
        },
    )
    monkeypatch.delenv("OPENROUTER_IMAGE_MODEL", raising=False)
    monkeypatch.delenv("OPENROUTER_VIDEO_MODEL", raising=False)
    prof = ContinuityProfile(
        mode="lite",
        visual_backend="openrouter",
        comfyui_base_url="",
        require_script_approval=True,
        require_keyframe_approval=False,
        allow_downgrade=False,
    )
    with patch("core.state.state", st):
        payload = CapabilityResolver(prof).to_api_payload()
    assert payload["openrouter_models"]["image"] == "custom/img-from-state"
    assert payload["openrouter_models"]["video"] == "custom/vid-from-state"


def test_infra_health_openrouter_checks_channel_store(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from services.production_harness.infra_health import openrouter_configured

    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    with patch("services.storage.channel_credentials.resolve_openrouter_key", return_value="sk-or-test"):
        assert openrouter_configured("TOPICSDIGEST") is True


def test_update_playlist_profile_accepts_tags_mood_and_hashtags(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    cfg_dir = tmp_path / "configs"
    cfg_dir.mkdir()
    (cfg_dir / "playlists.yaml").write_text(
        "shorts_playlists:\n"
        "- name: Demo Shorts\n"
        "  type: shorts\n"
        "  channel: DEMO\n"
        "  youtube_playlist: Demo Shorts\n"
        "  tags:\n"
        "  - Shorts\n",
        encoding="utf-8",
    )
    with patch("core.config._configs_dir", return_value=str(cfg_dir)):
        updated = update_playlist_profile(
            "shorts",
            "DEMO",
            {
                "youtube_playlist": "Updated Demo",
                "tags": ["Shorts", "Science"],
                "music_mood": "mysterious",
                "hashtags": ["#shorts", "#science"],
            },
        )
    assert updated["youtube_playlist"] == "Updated Demo"
    assert updated["tags"] == ["Shorts", "Science"]
    assert updated["music_mood"] == "mysterious"
    assert updated["hashtags"] == ["#shorts", "#science"]


def test_long_video_pipeline_reads_queue_before_generating(monkeypatch: pytest.MonkeyPatch) -> None:
    from pipelines.long_video_pipeline import LongVideoPipeline

    monkeypatch.delenv("CLAWUPLOAD_TOPIC", raising=False)
    pipe = LongVideoPipeline(config={}, target_niche="philosophy")
    with (
        patch("services.content.topic_store.next_unprocessed_long_topic", return_value="Queued Stoic Essay"),
        patch("pipelines.long_video_pipeline.generate_topics") as gen_mock,
    ):
        chosen = pipe._determine_topic({"niche": "philosophy"})
    assert chosen == "Queued Stoic Essay"
    assert pipe._topic_from_queue is True
    gen_mock.assert_not_called()


def test_control_api_effective_config_and_resume_preserves_render_mode(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from control_api import main as api_main

    monkeypatch.setenv("CONTROL_API_BEARER_TOKEN", "secret-tok")
    monkeypatch.setenv("CLAWUPLOAD_INCLUDE_MUSIC", "1")
    client = TestClient(api_main.app)
    headers = {"Authorization": "Bearer secret-tok"}

    resp = client.get("/v1/config/effective?channel=TOPICSDIGEST", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert "values" in body and "sources" in body and "model_map" in body and "voice_effective" in body
    assert body["sources"]["audio.include_music"]["source"] == "env"

    # Resume should pick up render_mode from saved manifest.json
    run_dir = tmp_path / "output" / "movies" / "uni1" / "run1"
    run_dir.mkdir(parents=True)
    (run_dir / "manifest.json").write_text(json.dumps({"render_mode": "all_video"}), encoding="utf-8")
    captured: dict = {}

    def fake_movie(cfg, **kwargs):
        captured["render_mode"] = cfg.get("render_mode")
        return SimpleNamespace(run=lambda resume=False: None)

    with (
        patch.object(api_main, "_movie_run_dir", return_value=run_dir),
        patch("pipelines.movie_pipeline.MoviePipeline", side_effect=fake_movie),
        patch("control_api.main.threading.Thread") as th,
    ):
        th.return_value.start = lambda: None
        r = client.post(
            "/v1/movie/runs/uni1/run1/resume",
            headers=headers,
            json={"channel": "TOPICSDIGEST", "characters": ["maya"], "outfits": {"maya": "default"}, "profile": "movie_16x9"},
        )
    assert r.status_code == 200
    assert captured["render_mode"] == "all_video"


def test_studio_status_counts_processed_csv_uploads(tmp_path: Path) -> None:
    from services.control_plane.studio_status import _count_activity

    (tmp_path / "topics_processed_topicsdigest.csv").write_text(
        "topic_hash,channel,topic_text,processed_at,video_id\n"
        "h1,TOPICSDIGEST,Topic 1,2026-08-01T00:00:00Z,vid1\n"
        "h2,TOPICSDIGEST,Topic 2,2026-08-02T00:00:00Z,vid2\n",
        encoding="utf-8",
    )
    (tmp_path / "topics_processed_long_philosophy.csv").write_text(
        "topic_hash,channel,topic_text,processed_at,video_id\n"
        "l1,philosophy,Long 1,2026-08-03T00:00:00Z,vid3\n",
        encoding="utf-8",
    )
    shorts, long_cnt = _count_activity(tmp_path)
    assert shorts == 2
    assert long_cnt == 1
