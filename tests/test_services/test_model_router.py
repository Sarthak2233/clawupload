import os

from services.production_harness.model_router import ModelRouter
from services.production_harness.adapters.placeholder_backend import PlaceholderVisualBackend


def test_router_defaults_placeholder(monkeypatch):
    monkeypatch.delenv("CLAWUPLOAD_CINEMA_VISUAL_BACKEND", raising=False)
    backend = ModelRouter().resolve()
    assert isinstance(backend, PlaceholderVisualBackend)


def test_router_openrouter_without_key_falls_back(monkeypatch, tmp_path):
    monkeypatch.setenv("CLAWUPLOAD_CINEMA_VISUAL_BACKEND", "openrouter")
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    backend = ModelRouter().resolve()
    assert isinstance(backend, PlaceholderVisualBackend)