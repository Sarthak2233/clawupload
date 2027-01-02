from services.production_harness.model_router import ModelRouter
from services.studio_media.placeholder import PlaceholderVisualBackend
from services.studio_media.router import resolve_visual_backend


def test_resolve_defaults_placeholder(monkeypatch):
    monkeypatch.delenv("CLAWUPLOAD_CINEMA_VISUAL_BACKEND", raising=False)
    backend = resolve_visual_backend(None)
    assert isinstance(backend, PlaceholderVisualBackend)


def test_resolve_openrouter_without_key_falls_back(monkeypatch):
    monkeypatch.setenv("CLAWUPLOAD_CINEMA_VISUAL_BACKEND", "openrouter")
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    backend = resolve_visual_backend(None)
    assert isinstance(backend, PlaceholderVisualBackend)


def test_model_router_shim(monkeypatch):
    monkeypatch.delenv("CLAWUPLOAD_CINEMA_VISUAL_BACKEND", raising=False)
    backend = ModelRouter().resolve()
    assert isinstance(backend, PlaceholderVisualBackend)