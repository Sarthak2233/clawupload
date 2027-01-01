"""TDD tests for strict channel-scoped isolation and IDOR 403 guards across Control API."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from control_api.main import app
from services.control_plane.run_registry import create_run
from services.observability.run_trace import bind_run_trace, emit_route_decision
from services.runpod.watchdog import RunPodWatchdog
from services.studio_catalog.api import get_studio_catalog
from services.studio_catalog.domain.models import CinemaRun, CinemaUniverse, PublishRun
from services.universe.registry import UniverseRegistry

AUTH = {"Authorization": "Bearer test-token"}


def _client(monkeypatch):
    monkeypatch.setenv("CONTROL_API_BEARER_TOKEN", "test-token")
    return TestClient(app)


def test_strict_channel_isolation_across_all_features(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CLAWUPLOAD_TRACE_DIR", str(tmp_path / "traces"))
    monkeypatch.setenv("CLAWUPLOAD_CONTROL_RUNS_PATH", str(tmp_path / "control_runs.json"))
    monkeypatch.setenv("CLAWUPLOAD_CINEMA_GRAPH_DB", str(tmp_path / "cinema_graph.db"))

    # 1. Universes
    reg = UniverseRegistry()
    reg.init_universe("uni_a", display_name="Alpha Universe", owner_channel="ALPHA")
    reg.init_universe("uni_b", display_name="Beta Universe", owner_channel="BETA")
    reg.init_universe("uni_legacy", display_name="Unowned Legacy")
    reg.init_universe("_example", display_name="Template")
    reg.add_character("uni_a", "maya", display_name="Maya")
    reg.add_character("uni_b", "zara", display_name="Zara")

    # 2. Movie runs on disk
    for uni, rid, ch in (("uni_a", "m-a", "ALPHA"), ("uni_b", "m-b", "BETA")):
        rdir = tmp_path / "output" / "movies" / uni / rid
        rdir.mkdir(parents=True)
        (rdir / "manifest.json").write_text(json.dumps({"channel": ch, "universe_id": uni, "run_id": rid}))

    # 3. Registry & traces
    rec_a = create_run("shorts", channel="ALPHA")
    rec_b = create_run("long", channel="BETA")
    with bind_run_trace(rec_a.run_id, pipeline="shorts", channel="ALPHA"):
        emit_route_decision(task_type="llm", scene_index=0, chosen_backend="openrouter", reason="ok")
    with bind_run_trace(rec_b.run_id, pipeline="long", channel="BETA"):
        emit_route_decision(task_type="llm", scene_index=0, chosen_backend="openrouter", reason="ok")
    with bind_run_trace("unscoped-1", pipeline="movie", universe_id="uni_legacy"):
        emit_route_decision(task_type="llm", scene_index=0, chosen_backend="openrouter", reason="ok")

    # 4. Studio catalog stats
    cat = get_studio_catalog()
    cat.publish_runs.create_run(
        PublishRun(id="p-a", pipeline="shorts", profile="shorts_idea", topic="t1", aspect_ratio="9:16", channel="ALPHA")
    )
    cat.publish_runs.create_run(
        PublishRun(id="p-b1", pipeline="shorts", profile="shorts_idea", topic="t2", aspect_ratio="9:16", channel="BETA")
    )
    cat.publish_runs.create_run(
        PublishRun(id="p-b2", pipeline="long", profile="long_idea", topic="t3", aspect_ratio="16:9", channel="BETA")
    )
    cat.cinema_universes.upsert(
        CinemaUniverse(id="uni_a", display_name="Alpha", root_path="universes/uni_a", default_aspect_ratio="16:9")
    )
    cat.cinema_universes.upsert(
        CinemaUniverse(id="uni_b", display_name="Beta", root_path="universes/uni_b", default_aspect_ratio="16:9")
    )
    cat.cinema_runs.create_run(
        CinemaRun(id="c-a", universe_id="uni_a", profile="movie_16x9", premise="p", aspect_ratio="16:9", duration_budget_sec=60, channel="ALPHA")
    )

    # 5. RunPod sessions
    sessions_path = tmp_path / "output" / "runpod_sessions.json"
    from services.runpod.r2_mailbox import LocalMailbox

    wd = RunPodWatchdog(api_client=None, mailbox=LocalMailbox(tmp_path / "hub"), sessions_path=sessions_path)
    wd.record_session(pod_id="pod-a", channel="ALPHA", gpu_key="l40s", hourly_usd=0.69, max_session_usd=5.0, max_session_minutes=60)
    wd.record_session(pod_id="pod-b", channel="BETA", gpu_key="rtx_4090", hourly_usd=0.34, max_session_usd=5.0, max_session_minutes=60)

    c = _client(monkeypatch)

    # Universes
    assert c.get("/v1/cinema/universes?channel=ALPHA", headers=AUTH).json()["universes"] == ["uni_a"]
    assert c.get("/v1/cinema/universes?channel=BETA", headers=AUTH).json()["universes"] == ["uni_b"]

    # Movie runs
    assert [r["run_id"] for r in c.get("/v1/movie/runs?channel=ALPHA", headers=AUTH).json()["runs"]] == ["m-a"]
    assert [r["run_id"] for r in c.get("/v1/movie/runs?channel=BETA", headers=AUTH).json()["runs"]] == ["m-b"]

    # Long topics queue per channel
    assert c.post("/v1/topics/long", json={"channel": "ALPHA", "niche": "philosophy", "topic_text": "Alpha thought"}, headers=AUTH).status_code == 200
    assert c.post("/v1/topics/long", json={"channel": "BETA", "niche": "philosophy", "topic_text": "Beta thought"}, headers=AUTH).status_code == 200
    long_a = c.get("/v1/topics/long?channel=ALPHA&niche=philosophy", headers=AUTH).json()
    long_b = c.get("/v1/topics/long?channel=BETA&niche=philosophy", headers=AUTH).json()
    assert [p["topic_text"] for p in long_a["pending"]] == ["Alpha thought"]
    assert [p["topic_text"] for p in long_b["pending"]] == ["Beta thought"]

    # Playlists override isolated per channel
    r_pl = c.put(
        "/v1/catalog/playlists/long/philosophy?channel=ALPHA",
        json={"updates": {"youtube_playlist": "Alpha Philosophy"}},
        headers=AUTH,
    )
    assert r_pl.status_code == 200
    pl_a = c.get("/v1/catalog/playlists?channel=ALPHA", headers=AUTH).json()["long"]
    pl_b = c.get("/v1/catalog/playlists?channel=BETA", headers=AUTH).json()["long"]
    assert any(p.get("niche") == "philosophy" and p.get("youtube_playlist") == "Alpha Philosophy" for p in pl_a)
    assert not any(p.get("niche") == "philosophy" and p.get("youtube_playlist") == "Alpha Philosophy" for p in pl_b)

    # Publish & Cinema catalog stats
    ps_a = c.get("/v1/publish/catalog/stats?channel=ALPHA", headers=AUTH).json()
    ps_b = c.get("/v1/publish/catalog/stats?channel=BETA", headers=AUTH).json()
    assert ps_a["publish_runs"] == 1
    assert ps_b["publish_runs"] == 2

    cs_a = c.get("/v1/cinema/catalog/stats?channel=ALPHA", headers=AUTH).json()
    cs_b = c.get("/v1/cinema/catalog/stats?channel=BETA", headers=AUTH).json()
    assert cs_a["cinema_universes"] == 1 and cs_a["cinema_runs"] == 1
    assert cs_b["cinema_universes"] == 1 and cs_b["cinema_runs"] == 0

    # RunPod status & history
    rp_a = c.get("/v1/runpod/status?channel=ALPHA", headers=AUTH).json()
    rp_b = c.get("/v1/runpod/status?channel=BETA", headers=AUTH).json()
    assert [s["pod_id"] for s in rp_a["active_sessions"]] == ["pod-a"]
    assert [s["pod_id"] for s in rp_b["active_sessions"]] == ["pod-b"]
    hist_a = c.get("/v1/runpod/history?channel=ALPHA", headers=AUTH).json()["sessions"]
    assert [s["pod_id"] for s in hist_a] == ["pod-a"]

    # Runs & Workflows strict default
    assert [r["run_id"] for r in c.get("/v1/runs?channel=ALPHA", headers=AUTH).json()["runs"]] == [rec_a.run_id]
    wf_a = c.get("/v1/workflows/runs?channel=ALPHA", headers=AUTH).json()["runs"]
    assert {r["run_id"] for r in wf_a} == {rec_a.run_id, "m-a"}

    # IDOR 403 guards
    assert c.get("/v1/cinema/universes/uni_a?channel=BETA", headers=AUTH).status_code == 403
    assert c.get("/v1/movie/runs/uni_a/m-a?channel=BETA", headers=AUTH).status_code == 403
    assert c.get(f"/v1/runs/{rec_a.run_id}?channel=BETA", headers=AUTH).status_code == 403
    assert c.get(f"/v1/workflows/{rec_a.run_id}/graph?channel=BETA", headers=AUTH).status_code == 403
    assert (
        c.post(
            "/v1/runpod/enqueue",
            json={"universe": "uni_a", "run_id": "m-a", "channel": "BETA"},
            headers=AUTH,
        ).status_code
        == 403
    )


def test_long_topic_store_channel_scoping_and_legacy_default(tmp_path):
    from services.content.topic_store import (
        add_long_topic,
        long_topics_file_path,
        mark_long_topic_processed,
        next_unprocessed_long_topic,
    )

    tdir = tmp_path / "topics"
    odir = str(tmp_path / "out")

    assert long_topics_file_path("philosophy", tdir, channel="ALPHA") == tdir / "long_ALPHA_philosophy.txt"
    assert long_topics_file_path("philosophy", tdir) == tdir / "long_philosophy.txt"

    add_long_topic("philosophy", "A topic", topics_dir=tdir, channel="ALPHA")
    add_long_topic("philosophy", "B topic", topics_dir=tdir, channel="BETA")
    assert next_unprocessed_long_topic("philosophy", odir, tdir, channel="ALPHA") == "A topic"
    assert next_unprocessed_long_topic("philosophy", odir, tdir, channel="BETA") == "B topic"

    mark_long_topic_processed("philosophy", "A topic", video_id="v1", output_dir=odir, channel="ALPHA")
    assert next_unprocessed_long_topic("philosophy", odir, tdir, channel="ALPHA") is None
    assert next_unprocessed_long_topic("philosophy", odir, tdir, channel="BETA") == "B topic"


def test_channel_playlist_override_merged_at_runtime(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    from core.config import get_playlist_for_channel, get_playlist_for_niche
    from services.control_plane.channel_playlists import (
        channel_playlists_path,
        load_channel_playlists,
        update_channel_playlist,
    )

    update_channel_playlist("ALPHA", "long", "philosophy", {"youtube_playlist": "Alpha Mind"})
    update_channel_playlist("ALPHA", "shorts", "ALPHA", {"youtube_playlist": "Alpha Clips"})
    assert channel_playlists_path("ALPHA").is_file()

    merged_a = load_channel_playlists("ALPHA")
    assert any(p.get("youtube_playlist") == "Alpha Mind" for p in merged_a["long"])
    merged_b = load_channel_playlists("BETA")
    assert not any(p.get("youtube_playlist") == "Alpha Mind" for p in merged_b["long"])

    monkeypatch.setenv("CLAWUPLOAD_CHANNEL_SCOPE", "ALPHA")
    assert get_playlist_for_niche("philosophy")["youtube_playlist"] == "Alpha Mind"
    assert get_playlist_for_channel("ALPHA")["youtube_playlist"] == "Alpha Clips"
