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
    monkeypatch.delenv("CLAWUPLOAD_CINEMA_VISUAL_BACKEND", raising=False)
    plan = CapabilityResolver().resolve()
    assert plan.can_start_render is False
    assert plan.blocked_reason == "full_mode_requires_comfyui"


def test_colab_hub_backend_fails_over_to_openrouter_when_offline(tmp_path, monkeypatch):
    monkeypatch.setenv("COLAB_HUB_DIR", str(tmp_path))
    monkeypatch.setenv("CLAWUPLOAD_CINEMA_VISUAL_BACKEND", "colab_hub")
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")
    plan = CapabilityResolver().resolve()
    assert plan.effective_backend == "openrouter"
    assert plan.can_start_render is True
    assert any("Colab Compute Hub offline" in w for w in plan.warnings)


def test_colab_hub_backend_uses_placeholder_when_offline_and_no_openrouter(tmp_path, monkeypatch):
    monkeypatch.setenv("COLAB_HUB_DIR", str(tmp_path))
    monkeypatch.setenv("CLAWUPLOAD_CINEMA_VISUAL_BACKEND", "colab_hub")
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    plan = CapabilityResolver().resolve()
    assert plan.effective_backend == "placeholder"
    assert plan.can_start_render is True