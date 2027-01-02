from services.production_harness.approvals import (
    approve_stage,
    configure_approvals_for_continuity,
    render_allowed,
)


def test_full_mode_arms_board_and_picture(tmp_path):
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    data = configure_approvals_for_continuity(
        str(run_dir),
        continuity_mode="full",
        require_story=False,
        require_keyframe=True,
        has_yaml_refs=True,
    )
    assert data["Board"]["status"] == "pending"
    assert data["Picture"]["status"] == "pending"
    approve_stage(str(run_dir), "CanonRefs")
    allowed, reason = render_allowed(str(run_dir), require_story=False)
    assert not allowed
    assert reason and "board" in reason
    approve_stage(str(run_dir), "Board")
    allowed2, reason2 = render_allowed(str(run_dir), require_story=False)
    assert not allowed2
    assert reason2 and "picture" in reason2
    approve_stage(str(run_dir), "Picture")
    allowed3, _ = render_allowed(str(run_dir), require_story=False)
    assert allowed3
