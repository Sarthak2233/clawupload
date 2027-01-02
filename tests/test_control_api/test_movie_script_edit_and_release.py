"""TDD tests for Control API script editing, atomic regeneration, Release-to-Production gate, and universe extend."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient

from control_api.main import app
from services.universe.registry import UniverseRegistry
from services.universe.schema import EpisodeLogEntry

AUTH = {"Authorization": "Bearer test-token"}


def _client(monkeypatch):
    monkeypatch.setenv("CONTROL_API_BEARER_TOKEN", "test-token")
    return TestClient(app)


def test_create_universe_edit_script_release_and_conflict_guards(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CLAWUPLOAD_TRACE_DIR", str(tmp_path / "traces"))
    monkeypatch.setenv("CLAWUPLOAD_CONTROL_RUNS_PATH", str(tmp_path / "control_runs.json"))
    monkeypatch.setenv("CLAWUPLOAD_CINEMA_GRAPH_DB", str(tmp_path / "cinema_graph.db"))
    monkeypatch.setenv("CLAWUPLOAD_CINEMA_BEAT_STUB", "1")
    c = _client(monkeypatch)

    # Create standalone universe under ALPHA
    r_uni = c.post(
        "/v1/cinema/universes",
        json={
            "id": "noir_film",
            "display_name": "Noir Film",
            "owner_channel": "ALPHA",
            "story_mode": "standalone",
            "planned_episodes": 3,  # standalone clamps to 1
        },
        headers=AUTH,
    )
    assert r_uni.status_code == 200
    body_u = r_uni.json()
    assert body_u["owner_channel"] == "ALPHA"
    assert body_u["story_mode"] == "standalone"
    assert body_u["planned_episodes"] == 1
    assert body_u["universe_status"] == "active"

    # Add character
    r_ch = c.post(
        "/v1/cinema/universes/noir_film/characters",
        json={"id": "detective", "display_name": "Cole", "channel": "ALPHA"},
        headers=AUTH,
    )
    assert r_ch.status_code == 200

    # Prepare draft ($0 GPU) synchronously
    r_draft = c.post(
        "/v1/movie/runs",
        json={
            "universe": "noir_film",
            "premise": "A rainy case closes forever.",
            "channel": "ALPHA",
            "characters": ["detective"],
            "outfits": {"detective": "default"},
            "profile": "movie_pilot_90s",
            "duration": 60,
            "review_only": True,
            "async_run": False,
        },
        headers=AUTH,
    )
    assert r_draft.status_code == 200
    run_id = r_draft.json()["run_id"]

    # Wrong channel cannot read episodes or edit script
    assert c.get("/v1/cinema/universes/noir_film/episodes?channel=BETA", headers=AUTH).status_code == 403
    assert (
        c.put(
            f"/v1/movie/runs/noir_film/{run_id}/script",
            json={"channel": "BETA", "title": "Hijacked"},
            headers=AUTH,
        ).status_code
        == 403
    )

    # Edit script on CPU and confirm dependent artifacts regenerate atomically
    run_dir = tmp_path / "output" / "movies" / "noir_film" / run_id
    orig_beat = json.loads((run_dir / "beat_sheet.json").read_text(encoding="utf-8"))
    orig_scenes = list(orig_beat["scenes"])
    orig_scenes[0]["narration"] = "Rain hammers the neon diner window."
    orig_scenes[0]["visual_prompt"] = "Wide noir shot of neon diner in rain"

    r_edit = c.put(
        f"/v1/movie/runs/noir_film/{run_id}/script",
        json={
            "channel": "ALPHA",
            "title": "Last Call in Rain",
            "premise": "Cole solves the final clue.",
            "scenes": orig_scenes,
            "shot_notes": {"0": "Slow dolly in"},
        },
        headers=AUTH,
    )
    assert r_edit.status_code == 200
    edited = r_edit.json()
    assert edited["beat_sheet"]["title"] == "Last Call in Rain"
    assert "continuity_report" in edited
    assert "cost_gate" in edited
    assert "Last Call in Rain" in (run_dir / "screenplay.md").read_text(encoding="utf-8")
    saved_shots = json.loads((run_dir / "shot_list.json").read_text(encoding="utf-8"))
    assert saved_shots["scenes"][0].get("director_note") == "Slow dolly in"

    # Wrong channel rejected on release (403)
    assert (
        c.post(
            f"/v1/movie/runs/noir_film/{run_id}/release",
            json={"channel": "BETA", "note": "Nope"},
            headers=AUTH,
        ).status_code
        == 403
    )

    # Release Episode atomically locks release_state="releasing" and starts background worker
    launched: list[str] = []

    class _DummyThread:
        def __init__(self, target=None, daemon=None):
            self._target = target

        def start(self):
            launched.append("started")

    monkeypatch.setattr("control_api.main.threading.Thread", _DummyThread)
    r_rel = c.post(
        f"/v1/movie/runs/noir_film/{run_id}/release",
        json={"channel": "ALPHA", "note": "Ship it"},
        headers=AUTH,
    )
    assert r_rel.status_code == 200
    assert r_rel.json()["release_state"] == "releasing"
    assert launched == ["started"]

    # Double-release -> 409 Conflict
    assert (
        c.post(
            f"/v1/movie/runs/noir_film/{run_id}/release",
            json={"channel": "ALPHA", "note": "Again"},
            headers=AUTH,
        ).status_code
        == 409
    )

    # Post-release script edit -> 409 Conflict
    assert (
        c.put(
            f"/v1/movie/runs/noir_film/{run_id}/script",
            json={"channel": "ALPHA", "title": "Too Late"},
            headers=AUTH,
        ).status_code
        == 409
    )

    # Complete universe -> new run rejected 409 until extended
    reg = UniverseRegistry()
    reg.append_episode_log(
        "noir_film",
        EpisodeLogEntry(episode_number=0, run_id=run_id, title="Last Call in Rain", summary="Solved."),
    )
    assert reg.load_bible("noir_film").universe_status == "completed"
    r_blocked = c.post(
        "/v1/movie/runs",
        json={
            "universe": "noir_film",
            "premise": "Accidental sequel",
            "channel": "ALPHA",
            "characters": ["detective"],
            "outfits": {"detective": "default"},
            "profile": "movie_pilot_90s",
            "duration": 60,
            "review_only": True,
            "async_run": False,
        },
        headers=AUTH,
    )
    assert r_blocked.status_code == 409

    r_eps = c.get("/v1/cinema/universes/noir_film/episodes?channel=ALPHA", headers=AUTH)
    assert r_eps.status_code == 200
    assert len(r_eps.json()["episodes"]) == 1

    r_ext = c.post(
        "/v1/cinema/universes/noir_film/extend",
        json={"channel": "ALPHA", "additional": 1},
        headers=AUTH,
    )
    assert r_ext.status_code == 200
    assert r_ext.json()["planned_episodes"] == 2
    assert r_ext.json()["universe_status"] == "active"
