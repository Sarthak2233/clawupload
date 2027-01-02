import json

from services.youtube import playlist_manager as pm


def test_playlist_cache_isolated_per_channel(tmp_path, monkeypatch):
    cache_file = tmp_path / "playlist_cache.json"
    monkeypatch.setattr(pm, "PLAYLIST_CACHE_FILE", str(cache_file))

    monkeypatch.setenv("CLAWUPLOAD_ACTIVE_CHANNEL", "ALPHA")
    pm._save_playlist_cache({"Mind Bending Ideas": "PL-ALPHA-1"})

    monkeypatch.setenv("CLAWUPLOAD_ACTIVE_CHANNEL", "BETA")
    pm._save_playlist_cache({"Mind Bending Ideas": "PL-BETA-2"})

    monkeypatch.setenv("CLAWUPLOAD_ACTIVE_CHANNEL", "ALPHA")
    assert pm._load_playlist_cache() == {"Mind Bending Ideas": "PL-ALPHA-1"}

    monkeypatch.setenv("CLAWUPLOAD_ACTIVE_CHANNEL", "BETA")
    assert pm._load_playlist_cache() == {"Mind Bending Ideas": "PL-BETA-2"}

    monkeypatch.setenv("CLAWUPLOAD_ACTIVE_CHANNEL", "GAMMA")
    assert pm._load_playlist_cache() == {}


def test_legacy_flat_playlist_cache_ignored_for_named_channel(tmp_path, monkeypatch):
    cache_file = tmp_path / "playlist_cache.json"
    cache_file.write_text(json.dumps({"Old Playlist": "PL-LEGACY"}), encoding="utf-8")
    monkeypatch.setattr(pm, "PLAYLIST_CACHE_FILE", str(cache_file))

    monkeypatch.setenv("CLAWUPLOAD_ACTIVE_CHANNEL", "ALPHA")
    assert pm._load_playlist_cache() == {}
    assert pm._load_playlist_cache("DEFAULT") == {"Old Playlist": "PL-LEGACY"}

    pm._save_playlist_cache({"Fresh": "PL-ALPHA-NEW"}, channel="ALPHA")
    saved = json.loads(cache_file.read_text(encoding="utf-8"))
    assert saved == {"ALPHA": {"Fresh": "PL-ALPHA-NEW"}}
