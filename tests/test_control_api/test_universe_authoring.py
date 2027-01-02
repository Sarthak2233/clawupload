from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from control_api.main import app

AUTH = {"Authorization": "Bearer test-token"}


def _client(monkeypatch):
    monkeypatch.setenv("CONTROL_API_BEARER_TOKEN", "test-token")
    return TestClient(app)


def test_create_universe_and_show(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "universes").mkdir()
    c = _client(monkeypatch)
    r = c.post(
        "/v1/cinema/universes",
        headers=AUTH,
        json={
            "id": "night_city",
            "display_name": "Night City",
            "default_aspect_ratio": "16:9",
            "style_prefix": "neon rain, cinematic",
        },
    )
    assert r.status_code == 200
    assert r.json()["id"] == "night_city"
    assert (tmp_path / "universes" / "night_city" / "universe.yaml").is_file()

    listed = c.get("/v1/cinema/universes", headers=AUTH)
    assert "night_city" in listed.json()["universes"]

    detail = c.get("/v1/cinema/universes/night_city", headers=AUTH)
    assert detail.status_code == 200
    body = detail.json()
    assert body["display_name"] == "Night City"
    assert body["style_prefix"] == "neon rain, cinematic"
    assert body["characters"] == []


def test_create_universe_rejects_hidden_id(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "universes").mkdir()
    c = _client(monkeypatch)
    r = c.post(
        "/v1/cinema/universes",
        headers=AUTH,
        json={"id": "_secret", "display_name": "Nope"},
    )
    assert r.status_code == 400


def test_add_character_and_portrait(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "universes").mkdir()
    c = _client(monkeypatch)
    c.post(
        "/v1/cinema/universes",
        headers=AUTH,
        json={"id": "night_city", "display_name": "Night City", "style_prefix": "neon"},
    )
    added = c.post(
        "/v1/cinema/universes/night_city/characters",
        headers=AUTH,
        json={
            "id": "mira",
            "display_name": "Mira",
            "traits": "silver hair, calm eyes",
            "outfit_id": "coat",
            "outfit_description": "long rain coat",
        },
    )
    assert added.status_code == 200
    detail = c.get("/v1/cinema/universes/night_city", headers=AUTH).json()
    assert detail["characters"][0]["id"] == "mira"
    assert detail["characters"][0]["immutable_traits"] == "silver hair, calm eyes"

    class FakeBackend:
        def generate_still(self, prompt, *, aspect_ratio, refs, output_path, video_config=None):
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            Path(output_path).write_bytes(b"png-bytes")
            return output_path

    with patch(
        "services.universe.portrait.resolve_visual_backend",
        return_value=FakeBackend(),
    ):
        portrait = c.post(
            "/v1/cinema/universes/night_city/characters/mira/portrait",
            headers=AUTH,
        )
    assert portrait.status_code == 200
    ref = portrait.json()["reference_image"]
    assert ref.endswith("characters/refs/mira.png")
    assert (tmp_path / "universes" / "night_city" / "characters" / "refs" / "mira.png").is_file()
    sheet = c.get("/v1/cinema/universes/night_city", headers=AUTH).json()["characters"][0]
    assert ref in sheet["reference_images"]
