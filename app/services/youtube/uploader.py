from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

from core.logger import get_logger
from services.youtube.auth import get_credentials
from utils.retry import retry

logger = get_logger(__name__)


@retry(max_attempts=3, delay=10.0)
def upload_to_youtube(
    video_path: str,
    title: str,
    description: str,
    *,
    tags: list[str] | None = None,
    category_id: str = "24",
    privacy_status: str = "public",
    made_for_kids: bool = False,
) -> str | None:
    """
    Upload a video file to YouTube with configurable metadata.

    Args:
        video_path: Path to the video file.
        title: Video title.
        description: Video description.
        tags: List of tags (default: generic shorts tags).
        category_id: YouTube category ID (default: 24 = Entertainment).
        privacy_status: 'public', 'private', or 'unlisted'.
        made_for_kids: Whether the video is made for kids.

    Returns the YouTube video ID on success, or None if the upload fails.
    """
    creds = get_credentials()
    youtube = build("youtube", "v3", credentials=creds)

    if tags is None:
        tags = ["Shorts", "Viral", "Trending", "Information"]

    body = {
        "snippet": {
            "title": title[:100],
            "description": description[:5000],
            "tags": tags[:30],
            "categoryId": category_id,
        },
        "status": {
            "privacyStatus": privacy_status,
            "selfDeclaredMadeForKids": made_for_kids,
        },
    }

    media = MediaFileUpload(video_path, chunksize=-1, resumable=True)
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)

    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            logger.info("Upload progress: %d%%", int(status.progress() * 100))

    video_id = response["id"]
    logger.info("Video uploaded successfully. ID: %s", video_id)
    return video_id


def build_upload_metadata(
    topic: str,
    script: str,
    playlist_profile: dict,
    *,
    title_override: str | None = None,
) -> dict:
    """
    Build upload metadata from a playlist profile.
    
    Returns dict with keys: title, description, tags, category_id.
    When title_override is set, it becomes the YouTube title (capped at 100).
    """
    title_template = playlist_profile.get("title_template", "{topic} #Shorts #Viral")
    description_template = playlist_profile.get(
        "description_template", 
        "{script}\n\n#Shorts #Viral #Trending #AI"
    )
    
    if title_override and str(title_override).strip():
        title = str(title_override).strip()[:100]
    else:
        title = title_template.format(
            topic=topic[:80],
            script=script[:100] if script else "",
            script_excerpt=script[:300] if script else "",
        )[:100]
    
    description = description_template.format(
        topic=topic,
        script=script,
        script_excerpt=script[:500] if script else "",
    )
    
    return {
        "title": title,
        "description": description,
        "tags": playlist_profile.get("tags", ["Shorts", "Viral", "Trending"]),
        "category_id": playlist_profile.get("category_id", "24"),
    }
