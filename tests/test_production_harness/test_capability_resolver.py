from services.production_harness.capability_resolver import CapabilityResolver


def test_lite_mode_defaults_to_openrouter_or_placeholder(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.setenv("CLAWUPLOAD_CONTINUITY_MODE", "lite")
    plan = CapabilityResolver().resolve()
    assert plan.requested_mode == "lite"
    assert plan.effective_backend in ("openrouter", "placeholder")


def test_full_mode_blocks_without_comfy(monkeypatch):
    monkeypatch.setenv("CLAWUPLOAD_CONTINUITY_MODE", "full")
    monkeypatch.setenv("COMFYUI_BASE_URL", "http://127.0.0.1:59999")
    plan = CapabilityResolver().resolve()
    assert plan.can_start_render is False
    assert plan.blocked_reason == "full_mode_requires_comfyui"