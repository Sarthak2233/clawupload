"""TDD tests for unified Compute & Routing presets and 4-tab Settings schema."""

from __future__ import annotations

from services.control_plane.routing_presets import (
    PRESET_NAMES,
    TASK_ORDER,
    compile_effective_routing,
    preset_routes,
)
from services.control_plane.setup_status import CONFIG_FIELDS


def test_presets_define_all_eight_tasks():
    assert set(PRESET_NAMES) == {"budget_batch_runpod", "api_only_openrouter", "free_colab", "custom"}
    for name in ("budget_batch_runpod", "api_only_openrouter", "free_colab"):
        routes = preset_routes(name)
        assert list(routes.keys()) == TASK_ORDER
        assert routes["llm"]["primary"] == "openrouter"


def test_compile_effective_routing_maps_legacy_fields(monkeypatch):
    monkeypatch.delenv("CLAWUPLOAD_COMPUTE_PROVIDER", raising=False)
    monkeypatch.delenv("CLAWUPLOAD_CINEMA_VISUAL_BACKEND", raising=False)

    rp = compile_effective_routing({"compute": {"preset": "budget_batch_runpod"}})
    assert rp["compute_provider"] == "runpod"
    assert rp["routes"]["video"]["primary"] == "runpod"
    assert rp["routes"]["image"]["fallback"] == "openrouter"
    assert rp["legacy"]["compute_hub.enabled"] is False
    assert rp["legacy"]["cinema.visual_backend"] == "openrouter"

    api_only = compile_effective_routing({"compute": {"preset": "api_only_openrouter"}})
    assert api_only["compute_provider"] == "openrouter"
    assert api_only["routes"]["video"]["primary"] == "openrouter"
    assert api_only["legacy"]["compute_hub.enabled"] is False

    colab = compile_effective_routing({"compute": {"preset": "free_colab"}})
    assert colab["compute_provider"] == "colab_hub"
    assert colab["routes"]["video"]["primary"] == "colab_hub"
    assert colab["legacy"]["compute_hub.enabled"] is True
    assert colab["legacy"]["cinema.visual_backend"] == "colab_hub"


def test_compile_effective_routing_custom_and_env_override(monkeypatch):
    monkeypatch.setenv("CLAWUPLOAD_COMPUTE_PROVIDER", "openrouter")
    out = compile_effective_routing(
        {
            "compute": {
                "preset": "custom",
                "routes": {
                    "image": {"primary": "openrouter", "fallback": "none"},
                    "video": {"primary": "runpod", "fallback": "openrouter"},
                },
            }
        }
    )
    assert out["compute_provider"] == "openrouter"
    assert out["env_overridden"] is True
    assert out["routes"]["image"]["primary"] == "openrouter"
    assert out["routes"]["video"]["primary"] == "runpod"


def test_setup_status_collapsed_to_four_clear_tabs():
    groups = []
    for field in CONFIG_FIELDS:
        g = field["group"]
        if g not in groups:
            groups.append(g)
    assert groups == ["Compute & Routing", "Voice & Audio", "Content Defaults", "Uploads & Safety"]
    keys = [f["key"] for f in CONFIG_FIELDS]
    assert len(keys) == len(set(keys))
