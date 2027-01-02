from services.production_harness.approvals import (
    approve_stage,
    configure_approvals_for_continuity,
    default_approvals,
    render_allowed,
    save_approvals,
)


def test_render_blocked_until_story_approved(tmp_path):
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    save_approvals(str(run_dir), default_approvals(require_story=True))
    allowed, reason = render_allowed(str(run_dir), require_story=True)
    assert not allowed
    assert reason.startswith("story_approval")
    approve_stage(str(run_dir), "Story", note="lgtm")
    allowed2, _ = render_allowed(str(run_dir), require_story=True)
    assert allowed2