"""TDD tests for two-way Casting Director, Plot Mandates, character model approval & Casting API."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from control_api.main import app as api_app
from services.universe.registry import UniverseRegistry


def _seed_universe(tmp_path: Path) -> UniverseRegistry:
    reg = UniverseRegistry(root=tmp_path / "universes")
    reg.init_universe("neo_city", display_name="Neo City", default_aspect_ratio="16:9", style_prefix="noir")
    reg.add_character(
        "neo_city",
        "maya",
        display_name="Maya",
        immutable_traits="sharp dark eyes, silver bob haircut",
        outfits={"coat": "charcoal trenchcoat"},
        voice_profile="calm alto detective",
    )
    return reg


def test_chat_turn_is_strictly_read_only_and_lock_writes_yaml_and_ledger(tmp_path):
    from services.cinema.casting_director import lock_proposal, send_casting_message

    reg = _seed_universe(tmp_path)
    fake_llm_reply = json.dumps(
        {
            "reply": "I drafted Marcus, a weary dock informant, plus a plot twist for Episode 2.",
            "proposals": [
                {
                    "action": "add_character",
                    "target_id": "marcus",
                    "display_name": "Marcus",
                    "role": "recurring",
                    "cast_status": "active",
                    "immutable_traits": "scarred brow, wool beanie",
                    "outfits": {"dock": "navy peacoat"},
                    "voice_profile": "raspy older baritone",
                    "relationships": {"maya": "reluctant informant"},
                    "episode_ref": "ep02",
                    "arc_note": "Exposes the syndicate ledger",
                },
                {
                    "action": "add_plot_mandate",
                    "target_id": "twist_ledger",
                    "summary": "Marcus hands Maya a forged shipping manifest in Act 2.",
                    "scope": "next_episode",
                },
            ],
        }
    )

    with patch("services.cinema.casting_director._call_casting_llm", return_value=fake_llm_reply):
        res = send_casting_message(
            "neo_city",
            session_id="sess1",
            user_message="Add a shady dock informant and a twist in ep 2.",
            registry=reg,
        )

    assert len(res["proposals"]) == 2
    # Hard safety rule: chat NEVER mutates universe YAML or ledger!
    assert "marcus" not in reg.list_characters("neo_city")
    assert reg.read_casting_ledger("neo_city") == []
    assert reg.list_plot_mandates("neo_city") == []

    # Explicit lock injects atomically
    lock_char = lock_proposal(
        "neo_city",
        res["proposals"][0],
        locked_by="creator",
        generate_assets=False,
        registry=reg,
    )
    assert lock_char["status"] == "locked"
    marcus = reg.load_character("neo_city", "marcus")
    assert marcus.display_name == "Marcus"
    assert marcus.authority == "creator"
    assert marcus.role == "recurring"
    assert marcus.canon_approval_status == "pending"

    ledger = reg.read_casting_ledger("neo_city")
    assert len(ledger) == 1
    assert ledger[0]["locked_by"] == "creator"
    assert ledger[0]["target_id"] == "marcus"

    lock_plot = lock_proposal("neo_city", res["proposals"][1], locked_by="creator", registry=reg)
    assert lock_plot["status"] == "locked"
    mandates = reg.list_plot_mandates("neo_city")
    assert len(mandates) == 1
    assert "forged shipping manifest" in mandates[0].summary


def test_reconcile_script_cast_respects_policies_and_protects_creator_cast(tmp_path):
    from services.cinema.casting_director import reconcile_script_cast

    reg = _seed_universe(tmp_path)
    reg.set_character_lifecycle("neo_city", "maya", authority="creator", pinned=True, cast_status="active")
    reg.add_character(
        "neo_city",
        "waiter",
        display_name="Old Waiter",
        role="cameo",
        cast_status="active",
        authority="ai_auto",
    )

    beat_sheet = {
        "scenes": [
            {"index": 0, "focus_character": "maya", "dialogue": [{"speaker": "maya", "text": "Where is it?"}]},
            {"index": 1, "focus_character": "barista", "dialogue": [{"speaker": "barista", "text": "Here."}]},
        ],
        "new_characters": [
            {"id": "barista", "display_name": "Barista", "role": "cameo", "immutable_traits": "green apron"},
            {"id": "villain_x", "display_name": "Villain X", "role": "lead", "immutable_traits": "crimson mask"},
        ],
    }

    # 1. confirm_all -> zero auto writes
    reg.set_auto_cast_policy("neo_city", "confirm_all")
    r_confirm = reconcile_script_cast("neo_city", beat_sheet, episode_ref="ep02", registry=reg)
    assert "barista" not in reg.list_characters("neo_city")
    assert len(r_confirm["pending_proposals"]) == 2
    assert r_confirm["paused_for_casting"] is True

    # 2. auto_minor_only -> injects barista, benches unused ai_auto waiter, holds lead villain_x, protects maya
    reg.set_auto_cast_policy("neo_city", "auto_minor_only")
    r_minor = reconcile_script_cast("neo_city", beat_sheet, episode_ref="ep02", registry=reg)
    assert "barista" in reg.list_characters("neo_city")
    assert reg.load_character("neo_city", "barista").authority == "ai_auto"
    assert "villain_x" not in reg.list_characters("neo_city")
    assert r_minor["paused_for_casting"] is True
    # Soft-retirement: waiter YAML still EXISTS, status flipped to dormant
    waiter_sheet = reg.load_character("neo_city", "waiter")
    assert waiter_sheet.cast_status == "dormant"
    # Creator lead maya untouched
    assert reg.load_character("neo_city", "maya").cast_status == "active"

    # 3. auto_all -> injects villain_x too, still never deletes waiter or overrides maya
    reg.set_auto_cast_policy("neo_city", "auto_all")
    r_all = reconcile_script_cast("neo_city", beat_sheet, episode_ref="ep02", registry=reg)
    assert "villain_x" in reg.list_characters("neo_city")
    assert r_all["paused_for_casting"] is False
    assert (tmp_path / "universes" / "neo_city" / "characters" / "waiter.yaml").is_file()


def test_character_model_approval_and_casting_api_routes(tmp_path, monkeypatch):
    monkeypatch.setenv("CONTROL_API_BEARER_TOKEN", "tok-123")
    uni_root = tmp_path / "universes"
    reg = UniverseRegistry(root=uni_root)
    reg.init_universe("neo_city", display_name="Neo City")
    reg.add_character("neo_city", "maya", display_name="Maya", immutable_traits="silver hair")

    # Stage a fake generated portrait png inside refs/
    refs_dir = uni_root / "neo_city" / "characters" / "refs"
    refs_dir.mkdir(parents=True, exist_ok=True)
    png_file = refs_dir / "maya_front.png"
    png_file.write_bytes(b"\x89PNG\r\n\x1a\nfake")
    reg.add_character_reference("neo_city", "maya", "characters/refs/maya_front.png")

    client = TestClient(api_app)
    headers = {"Authorization": "Bearer tok-123"}

    with patch("services.universe.registry.DEFAULT_ROOT", uni_root):
        assert client.get("/v1/cinema/universes/neo_city/casting/ledger").status_code == 401

        # Preview portrait image cleanly with bearer auth
        img_resp = client.get(
            "/v1/cinema/universes/neo_city/characters/maya/assets/maya_front.png",
            headers=headers,
        )
        assert img_resp.status_code == 200
        assert img_resp.content.startswith(b"\x89PNG")

        # Reject path traversal
        bad_resp = client.get(
            "/v1/cinema/universes/neo_city/characters/maya/assets/..%2Fmaya.yaml",
            headers=headers,
        )
        assert bad_resp.status_code in (400, 404)

        # Approve character model
        app_resp = client.post(
            "/v1/cinema/universes/neo_city/characters/maya/model/approve",
            headers=headers,
            json={"approved": True, "note": "Looks exact"},
        )
        assert app_resp.status_code == 200
        assert app_resp.json()["canon_approval_status"] == "approved"

        # Inject a creator plot mandate directly
        pm_resp = client.post(
            "/v1/cinema/universes/neo_city/plot-mandates",
            headers=headers,
            json={"summary": "Blackout hits Neo City at the end of Act 1", "scope": "next_episode"},
        )
        assert pm_resp.status_code == 200
        assert len(pm_resp.json()["mandates"]) == 1

        # Verify read-only chat route works
        fake_reply = json.dumps({"reply": "Suggesting Dr. K.", "proposals": []})
        with patch("services.cinema.casting_director._call_casting_llm", return_value=fake_reply):
            chat_resp = client.post(
                "/v1/cinema/universes/neo_city/casting/sessions/s1/message",
                headers=headers,
                json={"message": "Who should run the clinic?"},
            )
        assert chat_resp.status_code == 200
        assert chat_resp.json()["reply"] == "Suggesting Dr. K."
