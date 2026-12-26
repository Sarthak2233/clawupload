"""
YouTube playlist manager for automatic video organization.

Handles:
- Playlist creation (if not exists)
- Video insertion into playlists
- Playlist ID caching for faster repeated runs
"""

from __future__ import annotations

import json
import os
from typing import Any

from googleapiclient.discovery import build

from core.logger import get_logger
from services.youtube.auth import get_credentials

logger = get_logger(__name__)

PLAYLIST_CACHE_FILE = os.path.join(
    os.path.dirname(__file__), "..", "..", "..", "output", "playlist_cache.json"
)


def _load_playlist_cache() -> dict[str, str]:
    """Load cached playlist title -> ID mappings."""
    if os.path.exists(PLAYLIST_CACHE_FILE):
        try:
            with open(PLAYLIST_CACHE_FILE, "r") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def _save_playlist_cache(cache: dict[str, str]):
    """Save playlist cache to disk."""
    os.makedirs(os.path.dirname(PLAYLIST_CACHE_FILE), exist_ok=True)
    with open(PLAYLIST_CACHE_FILE, "w") as f:
        json.dump(cache, f, indent=2)


def _get_youtube_service():
    """Get authenticated YouTube service."""
    creds = get_credentials()
    return build("youtube", "v3", credentials=creds)


def find_playlist_by_title(title: str) -> str | None:
    """
    Find a playlist by title in the user's channel.
    Returns playlist ID if found, None otherwise.
    """
    cache = _load_playlist_cache()
    if title in cache:
        logger.debug("Playlist '%s' found in cache: %s", title, cache[title])
        return cache[title]
    
    try:
        youtube = _get_youtube_service()
        
        request = youtube.playlists().list(
            part="snippet",
            mine=True,
            maxResults=50
        )
        
        while request:
            response = request.execute()
            
            for item in response.get("items", []):
                playlist_title = item["snippet"]["title"]
                playlist_id = item["id"]
                
                cache[playlist_title] = playlist_id
                
                if playlist_title == title:
                    _save_playlist_cache(cache)
                    logger.info("Found playlist '%s': %s", title, playlist_id)
                    return playlist_id
            
            request = youtube.playlists().list_next(request, response)
        
        _save_playlist_cache(cache)
        logger.info("Playlist '%s' not found", title)
        return None
        
    except Exception as exc:
        logger.error("Error finding playlist '%s': %s", title, exc)
        return None


def create_playlist(
    title: str,
    description: str = "",
    privacy_status: str = "public",
) -> str | None:
    """
    Create a new YouTube playlist.
    Returns the new playlist ID, or None on failure.
    """
    try:
        youtube = _get_youtube_service()
        
        request = youtube.playlists().insert(
            part="snippet,status",
            body={
                "snippet": {
                    "title": title,
                    "description": description,
                },
                "status": {
                    "privacyStatus": privacy_status,
                },
            },
        )
        
        response = request.execute()
        playlist_id = response["id"]
        
        cache = _load_playlist_cache()
        cache[title] = playlist_id
        _save_playlist_cache(cache)
        
        logger.info("Created playlist '%s': %s", title, playlist_id)
        return playlist_id
        
    except Exception as exc:
        logger.error("Error creating playlist '%s': %s", title, exc)
        return None


def resolve_or_create_playlist(
    title: str,
    description: str = "",
    privacy_status: str = "public",
) -> str | None:
    """
    Get existing playlist ID or create new playlist if it doesn't exist.
    """
    playlist_id = find_playlist_by_title(title)
    
    if playlist_id:
        return playlist_id
    
    logger.info("Playlist '%s' not found, creating...", title)
    return create_playlist(title, description, privacy_status)


def add_video_to_playlist(
    video_id: str,
    playlist_id: str,
    position: int | None = None,
) -> bool:
    """
    Add a video to a playlist.
    
    Args:
        video_id: YouTube video ID.
        playlist_id: YouTube playlist ID.
        position: Optional position in playlist (0-indexed). None = end.
    
    Returns:
        True on success, False on failure.
    """
    try:
        youtube = _get_youtube_service()
        
        body: dict[str, Any] = {
            "snippet": {
                "playlistId": playlist_id,
                "resourceId": {
                    "kind": "youtube#video",
                    "videoId": video_id,
                },
            },
        }
        
        if position is not None:
            body["snippet"]["position"] = position
        
        youtube.playlistItems().insert(
            part="snippet",
            body=body,
        ).execute()
        
        logger.info(
            "Added video %s to playlist %s",
            video_id,
            playlist_id,
        )
        return True
        
    except Exception as exc:
        logger.error(
            "Error adding video %s to playlist %s: %s",
            video_id,
            playlist_id,
            exc,
        )
        return False


def organize_video(
    video_id: str,
    playlist_profile: dict,
) -> bool:
    """
    Organize a video according to its playlist profile.
    
    This is the main entry point - it resolves/creates the target playlist
    and adds the video to it.
    
    Args:
        video_id: YouTube video ID.
        playlist_profile: Playlist profile dict with 'youtube_playlist' key.
    
    Returns:
        True on success, False on failure.
    """
    playlist_title = playlist_profile.get("youtube_playlist")
    
    if not playlist_title:
        logger.warning("No playlist configured in profile, skipping organization")
        return False
    
    playlist_description = f"Auto-generated playlist for {playlist_title}"
    
    playlist_id = resolve_or_create_playlist(
        playlist_title,
        description=playlist_description,
    )
    
    if not playlist_id:
        logger.error("Could not resolve/create playlist '%s'", playlist_title)
        return False
    
    return add_video_to_playlist(video_id, playlist_id)


def clear_playlist_cache():
    """Clear the playlist ID cache."""
    if os.path.exists(PLAYLIST_CACHE_FILE):
        os.remove(PLAYLIST_CACHE_FILE)
        logger.info("Playlist cache cleared")
