import os
import shutil
import pytest
import yaml

from core.config import get_playlist_for_niche, get_playlists_config, _configs_dir

@pytest.fixture
def mock_playlists_yaml():
    # Backup
    yaml_path = os.path.join(_configs_dir(), "playlists.yaml")
    backup_path = yaml_path + ".bak"
    
    if os.path.isfile(yaml_path):
        shutil.copy2(yaml_path, backup_path)
    
    yield yaml_path
    
    # Restore
    if os.path.isfile(backup_path):
        shutil.move(backup_path, yaml_path)
    elif os.path.isfile(yaml_path):
        os.remove(yaml_path)


def test_auto_niche_registration(mock_playlists_yaml):
    # Ensure cache is cleared before we start
    from core.config import _cached_config
    _cached_config.cache_clear()
    
    niche_name = "test_unique_auto_niche"
    
    # 1. Ensure it does not exist initially in cached config
    playlists = get_playlists_config().get("long_playlists", [])
    assert not any(p.get("niche") == niche_name for p in playlists)
    
    # 2. Retrieve it (which triggers auto-registration)
    profile = get_playlist_for_niche(niche_name)
    
    # 3. Assert profile is generated correctly
    assert profile is not None
    assert profile["niche"] == niche_name
    assert profile["youtube_playlist"] == "Test Unique Auto Niche"
    
    # 4. Verify it's present in the playlists.yaml on disk
    with open(mock_playlists_yaml, "r") as f:
        disk_cfg = yaml.safe_load(f)
    
    assert any(p.get("niche") == niche_name for p in disk_cfg.get("long_playlists", []))
    
    # 5. Verify cached configuration now includes it
    playlists_after = get_playlists_config().get("long_playlists", [])
    assert any(p.get("niche") == niche_name for p in playlists_after)
