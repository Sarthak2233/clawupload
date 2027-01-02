"""TDD tests for pre-run movie cost estimator and hard spend ledger."""

from __future__ import annotations

import json

import pytest


def test_estimate_movie_cost_seedance_11min_matches_verified_math():
    from services.cinema.cost_estimator import estimate_movie_cost

    est = estimate_movie_cost(
        duration_sec=660,
        scene_count=40,
        render_mode="all_video",
        resolution="720p",
        talking_shot_ratio=0.35,
        hub_online_lipsync=True,
        video_model="bytedance/seedance-2.5-flash",
        retake_multiplier=1.0,
        max_movie_cost_usd=120.0,
    )
    # 660 * 0.143 = 94.38 video + 40 * 0.0336 = 1.344 stills; * 1.055 fee = ~100.99
    assert est.video_usd == pytest.approx(660 * 0.143, rel=0.02)
    assert est.lipsync_failover_usd == 0.0
    assert 95.0 <= est.estimated_usd_1x <= 110.0
    assert est.within_cap is True
    assert est.recommended_model == "bytedance/seedance-2.5-flash"


def test_estimate_movie_cost_flags_offline_lipsync_failover_by_resolution():
    from services.cinema.cost_estimator import estimate_movie_cost

    est_480 = estimate_movie_cost(
        duration_sec=90,
        scene_count=12,
        render_mode="all_video",
        resolution="480p",
        talking_shot_ratio=0.5,
        hub_online_lipsync=False,
        video_model="bytedance/seedance-2.5-flash",
        retake_multiplier=1.5,
        max_movie_cost_usd=20.0,
    )
    est_720 = estimate_movie_cost(
        duration_sec=90,
        scene_count=12,
        render_mode="all_video",
        resolution="720p",
        talking_shot_ratio=0.5,
        hub_online_lipsync=False,
        video_model="bytedance/seedance-2.5-flash",
        retake_multiplier=1.5,
        max_movie_cost_usd=20.0,
    )
    assert est_480.lipsync_failover_model == "alibaba/happywan"
    assert est_720.lipsync_failover_model == "google/gemini-omni-1.2-flash"
    assert est_720.lipsync_failover_usd > est_480.lipsync_failover_usd > 0.0


def test_estimate_movie_cost_blocks_when_over_cap():
    from services.cinema.cost_estimator import estimate_movie_cost

    est = estimate_movie_cost(
        duration_sec=660,
        scene_count=40,
        render_mode="all_video",
        resolution="720p",
        talking_shot_ratio=0.5,
        hub_online_lipsync=False,
        video_model="bytedance/seedance-2.5-flash",
        retake_multiplier=1.5,
        max_movie_cost_usd=5.0,
    )
    assert est.within_cap is False
    assert est.estimated_usd_with_retakes > 5.0


def test_spend_ledger_persists_atomically_and_enforces_hard_cap(tmp_path):
    from services.cinema.cost_estimator import MovieSpendLedger

    ledger_path = tmp_path / "spend_ledger.json"
    ledger = MovieSpendLedger(ledger_path, max_movie_cost_usd=1.00)

    assert ledger.can_spend(0.60) is True
    ledger.record(shot_index=0, kind="video_clip", model="bytedance/seedance-2.5-flash", seconds=5.0, estimated_usd=0.60)

    assert ledger.spent_usd == pytest.approx(0.60)
    assert ledger.can_spend(0.50) is False
    assert ledger.can_spend(0.40) is True

    # Reload from disk to verify atomic persistence
    reloaded = MovieSpendLedger(ledger_path, max_movie_cost_usd=1.00)
    assert reloaded.spent_usd == pytest.approx(0.60)
    data = json.loads(ledger_path.read_text(encoding="utf-8"))
    assert len(data["entries"]) == 1
    assert data["cap_usd"] == 1.00
