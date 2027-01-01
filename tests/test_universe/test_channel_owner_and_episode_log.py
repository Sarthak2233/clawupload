"""TDD tests for Universe owner_channel, story_mode, planned_episodes, and episode_log.yaml."""

from __future__ import annotations

import pytest

from services.universe.registry import UniverseRegistry
from services.universe.schema import EpisodeLogEntry


def test_owner_channel_filtering_excludes_other_and_unowned(tmp_path):
    reg = UniverseRegistry(root=tmp_path / "universes")
    reg.init_universe("alpha_show", display_name="Alpha Show", owner_channel="alpha")
    reg.init_universe("beta_show", display_name="Beta Show", owner_channel="BETA")
    reg.init_universe("legacy_show", display_name="Legacy Unowned")
    reg.init_universe("_example", display_name="Template")

    assert reg.load_bible("alpha_show").owner_channel == "ALPHA"
    assert reg.load_bible("beta_show").owner_channel == "BETA"
    assert reg.load_bible("legacy_show").owner_channel is None

    assert reg.list_universes(channel="alpha") == ["alpha_show"]
    assert reg.list_universes(channel="BETA") == ["beta_show"]
    assert reg.list_universes(channel="GAMMA") == []

    # Legacy claim helper
    reg.assign_universe_channel("legacy_show", "gamma")
    assert reg.load_bible("legacy_show").owner_channel == "GAMMA"
    assert reg.list_universes(channel="GAMMA") == ["legacy_show"]


def test_story_mode_validation_and_standalone_completion(tmp_path):
    reg = UniverseRegistry(root=tmp_path / "universes")
    reg.init_universe(
        "one_shot",
        display_name="One Shot Film",
        owner_channel="ALPHA",
        story_mode="standalone",
        planned_episodes=5,  # standalone MUST lock to 1
    )
    bible = reg.load_bible("one_shot")
    assert bible.story_mode == "standalone"
    assert bible.planned_episodes == 1
    assert bible.universe_status == "active"

    ctx_before = reg.get_recent_sequel_context("one_shot", limit=3)
    assert "COMPLETE STANDALONE FILM" in ctx_before
    assert "No cliffhanger" in ctx_before

    entry = reg.append_episode_log(
        "one_shot",
        EpisodeLogEntry(
            episode_number=0,
            run_id="run-001",
            title="The Last Light",
            premise="A solo astronaut returns home.",
            summary="She lands safely on Earth.",
            ending_state="Back on Earth with family.",
            cliffhanger="",
            characters_seen=["maya"],
        ),
    )
    assert entry.episode_number == 1
    assert reg.load_bible("one_shot").universe_status == "completed"

    # Idempotent by run_id
    dup = reg.append_episode_log(
        "one_shot",
        EpisodeLogEntry(episode_number=0, run_id="run-001", title="Duplicate"),
    )
    assert dup.episode_number == 1
    assert len(reg.read_episode_log("one_shot")) == 1

    # Extend reopens a completed standalone/limited universe
    updated = reg.extend_planned_episodes("one_shot", additional=1)
    assert updated.planned_episodes == 2
    assert updated.universe_status == "active"


def test_limited_series_pacing_and_episodic_last_three_context(tmp_path):
    reg = UniverseRegistry(root=tmp_path / "universes")
    reg.init_universe(
        "trilogy",
        display_name="Star Trilogy",
        owner_channel="ALPHA",
        story_mode="limited_series",
        planned_episodes=3,
    )
    assert "Part 1 of 3" in reg.get_recent_sequel_context("trilogy", limit=3)

    reg.append_episode_log(
        "trilogy",
        EpisodeLogEntry(
            episode_number=0,
            run_id="ep1",
            title="Awakening",
            summary="Maya finds the beacon.",
            ending_state="Ship enters warp.",
            cliffhanger="Signal replies.",
            characters_seen=["maya"],
        ),
    )
    ctx_2 = reg.get_recent_sequel_context("trilogy", limit=3)
    assert "Episode 1: Awakening" in ctx_2
    assert "Part 2 of 3" in ctx_2
    assert reg.load_bible("trilogy").universe_status == "active"

    reg.append_episode_log(
        "trilogy",
        EpisodeLogEntry(episode_number=0, run_id="ep2", title="Crossroads", summary="Rival arrives."),
    )
    ctx_3 = reg.get_recent_sequel_context("trilogy", limit=3)
    assert "FINAL PART (3 of 3)" in ctx_3
    assert "No cliffhanger" in ctx_3

    reg.append_episode_log(
        "trilogy",
        EpisodeLogEntry(episode_number=0, run_id="ep3", title="Dawn", summary="Arc resolved."),
    )
    assert reg.load_bible("trilogy").universe_status == "completed"

    # Episodic keeps last 3 entries only
    reg.init_universe("ongoing", owner_channel="ALPHA", story_mode="episodic")
    for idx in range(1, 5):
        reg.append_episode_log(
            "ongoing",
            EpisodeLogEntry(episode_number=0, run_id=f"r-{idx}", title=f"Ep {idx}", summary=f"Summary {idx}"),
        )
    ctx_ep = reg.get_recent_sequel_context("ongoing", limit=3)
    assert "Ep 1" not in ctx_ep
    assert "Ep 2" in ctx_ep
    assert "Ep 3" in ctx_ep
    assert "Ep 4" in ctx_ep
    assert "Ongoing episodic series" in ctx_ep
    assert reg.load_bible("ongoing").universe_status == "active"


def test_invalid_story_mode_rejected(tmp_path):
    reg = UniverseRegistry(root=tmp_path / "universes")
    with pytest.raises(ValueError, match="story_mode"):
        reg.init_universe("bad", story_mode="infinite_reboot")
