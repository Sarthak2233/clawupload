# ClawUpload — Full System Design & Migration Roadmap

> **From**: Single-file shorts bot  
> **To**: Autonomous multi-format YouTube content studio  

---

## Table of Contents

1. [Current State Analysis](#1-current-state-analysis)
2. [Target Architecture](#2-target-architecture)
3. [New Project Structure](#3-new-project-structure)
4. [Core Modules — Design Spec](#4-core-modules--design-spec)
5. [Configuration Layer (YAML)](#5-configuration-layer-yaml)
6. [Queue & Worker System](#6-queue--worker-system)
7. [Long-Form Video Engine](#7-long-form-video-engine)
8. [Playlist & Upload Strategy](#8-playlist--upload-strategy)
9. [Scheduler Design](#9-scheduler-design)
10. [Infrastructure (Docker)](#10-infrastructure-docker)
11. [Phase-by-Phase Implementation Plan](#11-phase-by-phase-implementation-plan)
12. [Migration Guide (Current → v2)](#12-migration-guide-current--v2)
13. [API Integration Map](#13-api-integration-map)
14. [Safety, Retry & Cleanup Systems](#14-safety-retry--cleanup-systems)
15. [Environment & Secrets](#15-environment--secrets)

---

## 1. Current State Analysis

### What exists (and works)

| Module | File | Status |
|--------|------|--------|
| RSS scraping | `rss_feeds.py` | ✅ Working |
| Article deduplication | `article_store.py` | ✅ Working |
| Script generation | `app.py::generate_script()` | ✅ Working |
| Mood classification | `script_mood_classifier.py` | ✅ Working |
| TTS audio + music mix | `app.py::generate_audio()` | ✅ Working |
| Image generation | `app.py::generate_images()` | ✅ Working |
| Ken Burns video assembly | `app.py::create_video()` | ✅ Working |
| YouTube upload | `app.py::upload_to_youtube()` | ✅ Working |

### What is missing (gap analysis)

| Capability | Gap |
|------------|-----|
| Long-form video (3–5 min) | No engine exists |
| AI video clip generation (6–8s per scene) | Not implemented |
| Scene-by-scene scriptwriting | Not modularised |
| Playlist categorisation on YouTube | Not implemented |
| Multi-pipeline orchestration | All in one `main()` |
| Celery/Redis queue system | Not implemented |
| YAML-driven config | Hardcoded values |
| Scheduler with cron support | Not implemented |
| Parallel clip generation | Sequential only |
| CLI for manual runs | Not implemented |
| Modular service layer | Monolithic `app.py` |
| Auto cleanup & retry | Partial |

---

## 2. Target Architecture

```
Scheduler / CLI
      │
      ▼
main.py  ──────────────────────────────────────────────────┐
      │                                                     │
      ▼                                                     │
playlists.yaml (what to create)                            │
      │                                                     │
      ▼                                                     │
Pipeline Selector                                          │
   ├── ShortsRSSPipeline                                    │
   └── LongVideoPipeline                                    │
         │                                                  │
         ▼                                                  │
   Redis Queue (Celery tasks)                               │
         │                                                  │
         ▼                                                  │
   Worker Process                                           │
         │                                                  │
         ├── ContentServices (RSS, Script, SceneBuilder)    │
         ├── MediaServices (Image, Video, Audio, Music)     │
         ├── VideoServices (Assembler, Effects, Timing)     │
         └── YouTubeServices (Upload, Playlist, Metadata)   │
                                                            │
                                              output/ + cleanup
```

### Core design principles

- **Config-driven**: Every behavioural parameter lives in YAML, not code.
- **Pipeline isolation**: Shorts and long-form video never share execution paths.
- **Worker separation**: Media generation (heavy) runs in isolated workers.
- **Playlist-aware uploads**: Every video lands in its category playlist automatically.
- **Fault-tolerant**: Every external call is wrapped in retry/backoff logic.
- **Parallel-first**: AI clip generation is the bottleneck — always parallelised.

---

## 3. New Project Structure

```
clawupload/
│
├── app/
│   ├── main.py                         # Entry point
│   │
│   ├── core/
│   │   ├── config.py                   # Loads all YAML configs
│   │   ├── logger.py                   # Structured logging
│   │   ├── env.py                      # .env validation
│   │   └── constants.py                # Resolution, FPS, limits
│   │
│   ├── pipelines/
│   │   ├── base_pipeline.py            # Abstract base with retry, cleanup hooks
│   │   ├── shorts_pipeline.py          # RSS → Script → Images → Short video
│   │   └── long_video_pipeline.py      # Topic → Scenes → Clips → Long video
│   │
│   ├── services/
│   │   │
│   │   ├── content/
│   │   │   ├── rss_service.py          # Migrated from rss_feeds.py
│   │   │   ├── article_store.py        # Migrated from article_store.py
│   │   │   ├── idea_generator.py       # AI topic generation (no RSS needed)
│   │   │   ├── script_writer.py        # Migrated from app.py::generate_script()
│   │   │   ├── scene_builder.py        # NEW — splits long scripts into scenes
│   │   │   └── topic_filter.py         # Migrated from article_store dedup logic
│   │   │
│   │   ├── media/
│   │   │   ├── image_generator.py      # Migrated from app.py::generate_images()
│   │   │   ├── video_generator.py      # NEW — AI video clips (6–8s per scene)
│   │   │   ├── audio_generator.py      # Migrated from app.py::generate_audio()
│   │   │   ├── music_selector.py       # Migrated from script_mood_classifier.py
│   │   │   └── subtitle_generator.py   # NEW — SRT/ASS subtitle files
│   │   │
│   │   ├── video/
│   │   │   ├── assembler.py            # FFmpeg concat + MoviePy stitch
│   │   │   ├── effects.py              # Ken Burns, zoom, pan
│   │   │   ├── transitions.py          # Fade, cut, dissolve between clips
│   │   │   └── timing.py               # Sync audio duration to scene durations
│   │   │
│   │   ├── youtube/
│   │   │   ├── uploader.py             # Migrated from app.py::upload_to_youtube()
│   │   │   ├── playlist_manager.py     # NEW — create/fetch/assign playlists
│   │   │   ├── metadata_builder.py     # NEW — SEO title, desc, tags from config
│   │   │   └── auth.py                 # OAuth credential management
│   │   │
│   │   ├── storage/
│   │   │   ├── file_manager.py         # Paths, dir creation
│   │   │   ├── cleanup.py              # Temp file deletion
│   │   │   └── metadata_store.py       # Migrated from article_store CSV logic
│   │   │
│   │   └── queue/
│   │       ├── tasks.py                # @celery.task definitions
│   │       └── worker.py               # Worker startup
│   │
│   ├── configs/
│   │   ├── playlists.yaml              # Define all playlists and their rules
│   │   ├── pipelines.yaml              # Per-pipeline generation settings
│   │   ├── styles.yaml                 # Visual style per playlist
│   │   └── prompts.yaml                # All AI prompt templates
│   │
│   ├── scheduler/
│   │   ├── scheduler.py                # APScheduler setup
│   │   └── cron_jobs.py                # Job definitions per playlist
│   │
│   ├── utils/
│   │   ├── ffmpeg_utils.py             # FFmpeg wrapper helpers
│   │   ├── retry.py                    # Exponential backoff decorator
│   │   ├── parallel.py                 # multiprocessing Pool helpers
│   │   └── validators.py               # Config schema validators
│   │
│   └── cli/
│       └── commands.py                 # `python -m app.cli run --playlist "Tech Shorts"`
│
├── docker/
│   ├── Dockerfile
│   
│
├── infra/
│   ├── docker-compose.yml
│   └── redis.conf
│
├── assets/
│   ├── music/
│   │   ├── upbeat/
│   │   ├── cinematic/
│   │   ├── somber/
│   │   ├── techy/
│   │   ├── space/
│   │   └── general/
│   ├── fonts/
│   └── overlays/
│
├── output/
│   ├── shorts/
│   ├── long/
│   └── thumbnails/
│
├── temp/                               # Auto-cleaned after every run
│   ├── clips/
│   ├── audio/
│   ├── frames/
│   └── subtitles/
│
├── logs/
│   ├── app.log
│   └── worker.log
│
├── .env
├── run.sh
└── requirements.txt
```

---

## 4. Core Modules — Design Spec

### 4.1 `scene_builder.py` — The Most Critical New Module

This is the brain of the long-form engine. It receives a full 3–5 minute script and
converts it into a structured list of scenes, each with a visual prompt and timing.

```python
# services/content/scene_builder.py

from dataclasses import dataclass
from typing import List
import re

@dataclass
class Scene:
    index: int
    text: str               # spoken text for this scene
    visual_prompt: str      # AI image/video generation prompt
    duration: float         # seconds (default 6.0 for AI video)
    audio_start: float      # offset in final audio track

def build_scenes(script: str, num_scenes: int, style: str = "cinematic") -> List[Scene]:
    """
    Split a long-form script into scenes. Each scene maps to one AI video clip.

    Strategy:
    1. Split on sentence boundaries
    2. Group sentences into num_scenes equal buckets
    3. Generate a visual prompt for each bucket using AI
    4. Assign timing based on TTS duration estimate
    """
    sentences = _split_sentences(script)
    buckets = _bucket_sentences(sentences, num_scenes)
    
    scenes = []
    cumulative_time = 0.0
    
    for i, bucket in enumerate(buckets):
        text = " ".join(bucket)
        visual_prompt = _generate_visual_prompt(text, style)
        duration = _estimate_duration(text)
        
        scenes.append(Scene(
            index=i,
            text=text,
            visual_prompt=visual_prompt,
            duration=duration,
            audio_start=cumulative_time
        ))
        cumulative_time += duration
    
    return scenes

def _generate_visual_prompt(text: str, style: str) -> str:
    """Convert scene text into an AI video generation prompt."""
    base = f"{style} scene, ultra realistic, 4K: "
    # Strip filler words, extract key nouns/verbs
    keywords = _extract_keywords(text)
    return base + keywords

def _estimate_duration(text: str) -> float:
    """Estimate TTS duration: ~2.5 words per second for natural English."""
    words = len(text.split())
    return max(6.0, words / 2.5)

def _split_sentences(script: str) -> list:
    return [s.strip() for s in re.split(r'(?<=[.!?])\s+', script) if s.strip()]

def _bucket_sentences(sentences: list, n: int) -> list:
    size = max(1, len(sentences) // n)
    return [sentences[i:i+size] for i in range(0, len(sentences), size)][:n]
```

### 4.2 `video_generator.py` — AI Video Clips

```python
# services/media/video_generator.py

import requests
import os
from utils.retry import retry

@retry(max_attempts=3, delay=5)
def generate_video_clip(visual_prompt: str, output_path: str, duration: int = 6) -> str:
    """
    Generate a 6–8 second AI video clip from a text prompt.

    Supported APIs (try in order):
  
    """
         Use Open router 

        await download_video(video_url, file_name)
        
       
        if result:
            return result


    ...

def _static_fallback(prompt: str, path: str, duration: int) -> str:
    """Always succeeds: generates image + converts to video with FFmpeg."""
    from services.media.image_generator import generate_single_image
    from utils.ffmpeg_utils import image_to_video
    
    img_path = generate_single_image(prompt, f"{path}.png")
    return image_to_video(img_path, path, duration)
```

### 4.3 `assembler.py` — Stitch Engine

```python
# services/video/assembler.py

import subprocess
from pathlib import Path
from typing import List
from services.video.transitions import get_transition_filter

def stitch_clips(
    clip_paths: List[str],
    audio_path: str,
    output_path: str,
    transition: str = "fade",
    resolution: tuple = (1080, 1920)
) -> str:
    """
    Stitch multiple video clips into one continuous video.
    Uses FFmpeg concat with optional transition filters.
    """
    concat_list = _write_concat_file(clip_paths)
    transition_filter = get_transition_filter(transition, len(clip_paths))
    
    w, h = resolution
    cmd = [
        "ffmpeg", "-y",
        "-f", "concat", "-safe", "0", "-i", concat_list,
        "-i", audio_path,
        "-vf", f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},{transition_filter}",
        "-c:v", "libx264", "-preset", "fast",
        "-c:a", "aac", "-shortest",
        "-movflags", "+faststart",
        output_path
    ]
    subprocess.run(cmd, check=True, capture_output=True)
    return output_path

def _write_concat_file(paths: List[str]) -> str:
    concat_path = "/app/temp/concat.txt"
    with open(concat_path, "w") as f:
        for p in paths:
            f.write(f"file '{p}'\n")
    return concat_path
```

### 4.4 `playlist_manager.py` — YouTube Playlist Handler

```python
# services/youtube/playlist_manager.py

import json, os
from googleapiclient.discovery import build
from google.oauth2.credentials import Credentials
from services.storage.metadata_store import get_playlist_id, save_playlist_id

def get_or_create_playlist(title: str, description: str = "") -> str:
    """
    Returns the YouTube playlist ID for the given title.
    Creates the playlist if it doesn't exist yet.
    """
    # Check local cache first
    cached_id = get_playlist_id(title)
    if cached_id:
        return cached_id
    
    youtube = _build_youtube_client()
    
    # Check if playlist already exists on YouTube
    response = youtube.playlists().list(
        part="snippet",
        mine=True,
        maxResults=50
    ).execute()
    
    for item in response.get("items", []):
        if item["snippet"]["title"] == title:
            playlist_id = item["id"]
            save_playlist_id(title, playlist_id)
            return playlist_id
    
    # Create new playlist
    body = {
        "snippet": {
            "title": title,
            "description": description,
        },
        "status": {"privacyStatus": "public"}
    }
    result = youtube.playlists().insert(part="snippet,status", body=body).execute()
    playlist_id = result["id"]
    save_playlist_id(title, playlist_id)
    print(f"Created YouTube playlist: '{title}' → {playlist_id}")
    return playlist_id

def add_video_to_playlist(video_id: str, playlist_id: str):
    youtube = _build_youtube_client()
    youtube.playlistItems().insert(
        part="snippet",
        body={
            "snippet": {
                "playlistId": playlist_id,
                "resourceId": {"kind": "youtube#video", "videoId": video_id}
            }
        }
    ).execute()

def _build_youtube_client():
    creds = Credentials.from_authorized_user_info(
        json.loads(os.getenv("YOUTUBE_ACCESS_TOKEN")),
        ['https://www.googleapis.com/auth/youtube']
    )
    return build('youtube', 'v3', credentials=creds)
```

### 4.5 `parallel.py` — Parallel Clip Generation

```python
# utils/parallel.py

from multiprocessing import Pool
from typing import Callable, List, TypeVar
import os

T = TypeVar("T")

def parallel_map(fn: Callable, items: List, workers: int = None) -> List:
    """
    Map a function over items using a process pool.
    Defaults to CPU count or 4, whichever is smaller.
    """
    if workers is None:
        workers = min(4, os.cpu_count() or 4)
    
    if len(items) <= 1:
        return [fn(item) for item in items]  # No overhead for single items
    
    with Pool(workers) as pool:
        results = pool.map(fn, items)
    return results

def generate_all_clips(scenes) -> List[str]:
    """Generate video clips for all scenes in parallel."""
    from services.media.video_generator import generate_video_clip
    
    def _generate_one(scene):
        output = f"/app/temp/clips/scene_{scene.index:03d}.mp4"
        return generate_video_clip(scene.visual_prompt, output, int(scene.duration))
    
    return parallel_map(_generate_one, scenes)
```

### 4.6 `retry.py` — Retry Decorator

```python
# utils/retry.py

import time
import functools
from app.core.logger import get_logger

logger = get_logger(__name__)

def retry(max_attempts: int = 3, delay: float = 5.0, backoff: float = 2.0, exceptions=(Exception,)):
    """
    Decorator for exponential backoff retry.

    Usage:
        @retry(max_attempts=3, delay=5)
        def call_api(): ...
    """
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            wait = delay
            for attempt in range(1, max_attempts + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    if attempt == max_attempts:
                        logger.error(f"{func.__name__} failed after {max_attempts} attempts: {e}")
                        raise
                    logger.warning(f"{func.__name__} attempt {attempt} failed: {e}. Retrying in {wait}s...")
                    time.sleep(wait)
                    wait *= backoff
        return wrapper
    return decorator
```

---

## 5. Configuration Layer (YAML)

### `configs/playlists.yaml`

```yaml
playlists:

  - name: "Tech Shorts"
    type: shorts
    pipeline: shorts_rss
    schedule: "0 */2 * * *"
    youtube_playlist: "Tech Shorts"
    rss_domains:
      - techcrunch.com
      - theverge.com
      - wired.com
    style: viral_fast
    uploads_per_run: 1
    rss_feeds:
      max_articles_per_feed: 8
      max_total_articles: 8
      sources:
        - name: "TechCrunch"
          url: "https://techcrunch.com/feed/"
          domain: "techy"
        - name: "The Verge"
          url: "https://www.theverge.com/rss/index.xml"
          domain: "techy"
        - name: "Wired"
          url: "https://www.wired.com/feed/rss"
          domain: "techy"

  - name: "Space & Science"
    type: shorts
    pipeline: shorts_rss
    schedule: "0 8,20 * * *"
    youtube_playlist: "Space & Science"
    style: cinematic
    uploads_per_run: 1
    rss_feeds:
      max_articles_per_feed: 8
      max_total_articles: 8
      sources:
        - name: "NASA"
          url: "https://www.nasa.gov/rss/dyn/breaking_news.rss"
          domain: "space"
        - name: "Science News"
          url: "https://www.sciencenews.org/feed"
          domain: "space"

  - name: "Mind Bending Ideas"
    type: long
    pipeline: long_idea
    schedule: "0 10 * * *"
    youtube_playlist: "Mind Bending Ideas"
    duration: 300
    scenes: 25
    clip_length: 6
    tone: philosophical
    uploads_per_run: 1
    # long-form playlists may not need RSS feeds

  - name: "Educational Explainers"
    type: long
    pipeline: long_idea
    schedule: "0 14 * * 1,3,5"
    youtube_playlist: "Educational Explainers"
    duration: 240
    scenes: 20
    clip_length: 8
    tone: educational
    uploads_per_run: 1

  - name: "Finance & Crypto"
    type: shorts
    pipeline: shorts_rss
    schedule: "0 */3 * * *"
    youtube_playlist: "Finance & Crypto"
    style: techy
    uploads_per_run: 2
    rss_feeds:
      max_articles_per_feed: 8
      max_total_articles: 40
      sources:
        - name: "CoinDesk"
          url: "https://www.coindesk.com/arc/outboundfeeds/rss/"
          domain: "finance"
        - name: "Reuters Business"
          url: "https://www.reuters.com/business/finance/rss.xml"
          domain: "finance"

### `configs/pipelines.yaml`

```yaml
shorts_rss:
  source: rss
  duration: 30                        # Target video duration in seconds
  images_per_video: 3
  image_model: "black-forest-labs/flux.2-klein-4b"
  script_model: "nvidia/nemotron-3-super-120b-a12b:free"
  style: viral_fast
  subtitle_style: bold_centered

long_idea:
  source: idea                        # AI-generated topics, not RSS
  clip_length: 6                      # Seconds per generated clip
  clip_model: runway_gen3             # Primary video model
  clip_model_fallback: kling_ai       # Fallback if primary fails
  transitions: fade
  style: cinematic
  subtitle_style: documentary
  parallel_workers: 4
```

### `configs/prompts.yaml`

```yaml
script_short:
  system: |
    You are a viral YouTube Shorts script writer. 
    Create engaging, punchy content. Hook in first 3 seconds.
  user: |
    Based on this article: {context}
    Write a viral 30-45 second script about: {topic}
    Requirements:
    - Hook in first 3 seconds
    - 3-5 short punchy sentences
    - Call to action at end
    - Just the spoken words, no directions

script_long:
  system: |
    You are an engaging YouTube documentary narrator.
    Write scripts that keep viewers watching for 3-5 minutes.
  user: |
    Write a compelling {duration}-second YouTube video script about: {topic}
    Tone: {tone}
    Structure: Hook → 3-4 content sections → Memorable conclusion
    No stage directions. Just the spoken narrative.

scene_visual_prompt:
  template: |
    {style} cinematography, 4K ultra realistic:
    {scene_description}
    --no text, no watermarks, no UI elements

topic_generator:
  system: |
    Generate unique, engaging YouTube video topic ideas.
  user: |
    Generate 5 unique YouTube video topics for the "{playlist_name}" playlist.
    Tone: {tone}
    Avoid these already-covered topics: {processed_topics}
    Return as JSON array of strings.
```

### `configs/styles.yaml`

```yaml
viral_fast:
  font: "DejaVu-Sans-Bold"
  font_size: 72
  font_color: white
  stroke_color: black
  stroke_width: 3
  subtitle_position: center
  transition: cut
  music_volume_db: -12

cinematic:
  font: "DejaVu-Sans"
  font_size: 56
  font_color: "#F5F5F5"
  stroke_color: "#1A1A1A"
  stroke_width: 2
  subtitle_position: bottom
  transition: fade
  music_volume_db: -8

documentary:
  font: "DejaVu-Sans"
  font_size: 48
  font_color: white
  stroke_color: black
  stroke_width: 1
  subtitle_position: bottom
  transition: dissolve
  music_volume_db: -10
```

---

## 6. Queue & Worker System

### Celery Setup (`services/queue/tasks.py`)

```python
# services/queue/tasks.py

from celery import Celery
import os

app = Celery(
    "clawupload",
    broker=os.getenv("REDIS_URL", "redis://redis:6379/0"),
    backend=os.getenv("REDIS_URL", "redis://redis:6379/0")
)

app.conf.update(
    task_serializer="json",
    result_expires=3600,
    worker_prefetch_multiplier=1,      # Don't grab more than one task at a time
    task_acks_late=True,               # Acknowledge after completion, not before
)

@app.task(bind=True, max_retries=3)
def run_shorts_pipeline_task(self, playlist_config: dict):
    from pipelines.shorts_pipeline import ShortsPipeline
    try:
        pipeline = ShortsPipeline(playlist_config)
        pipeline.run()
    except Exception as exc:
        raise self.retry(exc=exc, countdown=60)

@app.task(bind=True, max_retries=2)
def run_long_pipeline_task(self, playlist_config: dict):
    from pipelines.long_video_pipeline import LongVideoPipeline
    try:
        pipeline = LongVideoPipeline(playlist_config)
        pipeline.run()
    except Exception as exc:
        raise self.retry(exc=exc, countdown=120)
```

---

## 7. Long-Form Video Engine

### Pipeline Flow

```
1. Select topic (from idea_generator or RSS)
         │
         ▼
2. Write long-form script (3–5 min)
         │
         ▼
3. Build scene list (20–25 scenes × 6–8s each)
         │
         ▼
4. Generate all audio (full TTS narration)
         │
         ▼
5. Generate all video clips IN PARALLEL
   ┌─────┴──────┐
   │ Worker pool │  (4 processes)
   └─────┬──────┘
         │
         ▼
6. Stitch clips with transitions
         │
         ▼
7. Overlay subtitles + sync audio
         │
         ▼
8. Upload to YouTube → add to playlist
```

### `long_video_pipeline.py`

```python
# pipelines/long_video_pipeline.py

from pipelines.base_pipeline import BasePipeline
from services.content.idea_generator import generate_topic
from services.content.script_writer import write_long_script
from services.content.scene_builder import build_scenes
from services.media.audio_generator import generate_full_audio
from services.media.music_selector import select_music
from services.video.assembler import stitch_clips
from services.video.timing import sync_scenes_to_audio
from services.youtube.uploader import upload_video
from services.youtube.playlist_manager import get_or_create_playlist, add_video_to_playlist
from services.youtube.metadata_builder import build_metadata
from utils.parallel import generate_all_clips

class LongVideoPipeline(BasePipeline):
    
    def run(self):
        config = self.config
        
        # 1. Topic
        topic = generate_topic(config["youtube_playlist"], config.get("tone", "general"))
        self.log(f"Topic: {topic}")
        
        # 2. Script
        script = write_long_script(topic, config["duration"], config.get("tone"))
        self.log(f"Script: {len(script.split())} words")
        
        # 3. Scenes
        scenes = build_scenes(script, config["scenes"])
        self.log(f"Built {len(scenes)} scenes")
        
        # 4. Audio
        audio_path, audio_duration = generate_full_audio(script, topic)
        scenes = sync_scenes_to_audio(scenes, audio_duration)
        
        # 5. Video clips — PARALLEL
        clip_paths = generate_all_clips(scenes)
        self.log(f"Generated {len(clip_paths)} clips")
        
        # 6. Stitch
        output_path = f"/app/output/long/{self.run_id}.mp4"
        stitch_clips(clip_paths, audio_path, output_path,
                     transition=config.get("transitions", "fade"))
        
        # 7. Upload
        meta = build_metadata(topic, script, config)
        video_id = upload_video(output_path, meta["title"], meta["description"], meta["tags"])
        
        # 8. Playlist
        playlist_id = get_or_create_playlist(config["youtube_playlist"])
        add_video_to_playlist(video_id, playlist_id)
        
        self.cleanup()
        return video_id
```

---

## 8. Playlist & Upload Strategy

### How playlists work

1. On first run, `playlist_manager.py` calls the YouTube API to list all existing playlists.
2. If a playlist matching `youtube_playlist` in `playlists.yaml` exists, its ID is cached locally in `output/playlists.json`.
3. If it doesn't exist, it is created automatically.
4. After every successful upload, `add_video_to_playlist()` is called with the video ID and cached playlist ID.

### `output/playlists.json` (local cache)

```json
{
  "Tech Shorts": "PLxxxxxxxxxxxxxxxx",
  "Space & Science": "PLyyyyyyyyyyyyyyyy",
  "Mind Bending Ideas": "PLzzzzzzzzzzzzzzzz"
}
```

### Metadata Strategy (`metadata_builder.py`)

```python
def build_metadata(topic: str, script: str, config: dict) -> dict:
    playlist_name = config["youtube_playlist"]
    video_type = config["type"]
    
    # Title: SEO-optimised, includes playlist category
    if video_type == "shorts":
        title = f"{topic[:80]} #Shorts"
    else:
        title = f"{topic[:90]} | {playlist_name}"
    
    # Description: script excerpt + standard tags
    description = (
        f"{script[:300]}...\n\n"
        f"Part of the '{playlist_name}' series.\n\n"
        f"{' '.join(['#' + t for t in config.get('tags', [])])}"
    )
    
    tags = ["AI", "AutoGenerated", playlist_name.replace(" ", "")] + config.get("tags", [])
    
    return {"title": title, "description": description, "tags": tags}
```

---

## 9. Scheduler Design

### APScheduler (`scheduler/scheduler.py`)

```python
# scheduler/scheduler.py

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
from app.core.config import load_playlists_config
from services.queue.tasks import run_shorts_pipeline_task, run_long_pipeline_task
import logging

def start_scheduler():
    scheduler = BlockingScheduler()
    playlists = load_playlists_config()
    
    for playlist in playlists:
        task_fn = (
            run_shorts_pipeline_task if playlist["type"] == "shorts"
            else run_long_pipeline_task
        )
        
        scheduler.add_job(
            func=task_fn.delay,             # .delay() sends to Celery queue
            trigger=CronTrigger.from_crontab(playlist["schedule"]),
            args=[playlist],
            id=playlist["name"],
            name=f"Upload: {playlist['name']}",
            misfire_grace_time=300          # 5 min tolerance for missed runs
        )
        logging.info(f"Scheduled: {playlist['name']} → {playlist['schedule']}")
    
    logging.info("Scheduler started.")
    scheduler.start()
```

---

## 10. Infrastructure (Docker)

### `docker-compose.yml`

```yaml
version: "3.9"

services:

  redis:
    image: redis:7-alpine
    volumes:
      - ./infra/redis.conf:/etc/redis/redis.conf
    command: redis-server /etc/redis/redis.conf
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 10s
      timeout: 5s
      retries: 5

  scheduler:
    build:
      context: .
      dockerfile: docker/api.Dockerfile
    command: python -m app.scheduler.scheduler
    volumes:
      - ./output:/app/output
      - ./configs:/app/configs
      - ./.env:/app/.env
    depends_on:
      redis:
        condition: service_healthy
    environment:
      - REDIS_URL=redis://redis:6379/0
    env_file: .env
    restart: unless-stopped

  worker:
    build:
      context: .
      dockerfile: docker/worker.Dockerfile
    command: celery -A app.services.queue.tasks worker --loglevel=info --concurrency=2
    volumes:
      - ./output:/app/output
      - ./assets:/app/assets
      - ./temp:/app/temp
      - ./configs:/app/configs
    depends_on:
      redis:
        condition: service_healthy
    environment:
      - REDIS_URL=redis://redis:6379/0
    env_file: .env
    deploy:
      replicas: 2                         # Scale workers horizontally
    restart: unless-stopped

  flower:                                  # Celery monitoring UI (optional)
    image: mher/flower:2.0
    command: celery flower --broker=redis://redis:6379/0
    ports:
      - "5555:5555"
    depends_on:
      - redis
    restart: unless-stopped
```

### `docker/worker.Dockerfile`

```dockerfile
FROM python:3.11-slim

RUN apt-get update && apt-get install -y \
    ffmpeg \
    imagemagick \
    fonts-dejavu \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

RUN sed -i 's/<policy domain="coder" rights="none" pattern="PDF"/<policy domain="coder" rights="read|write" pattern="PDF"/g' \
    /etc/ImageMagick-6/policy.xml || true

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app/ ./app/

RUN mkdir -p /app/output /app/temp /app/assets/music /app/configs /app/logs

ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app

CMD ["celery", "-A", "app.services.queue.tasks", "worker", "--loglevel=info"]
```

---

## 11. Phase-by-Phase Implementation Plan

### Phase 1 — Refactor (Week 1)
**Goal**: Move existing working code into the new structure without breaking anything.

| Task | Files to create | Source |
|------|----------------|--------|
| Create `app/` package structure | All `__init__.py` files | New |
| Migrate RSS logic | `services/content/rss_service.py` | `src/rss_feeds.py` |
| Migrate article store | `services/storage/metadata_store.py` | `src/article_store.py` |
| Migrate script writer | `services/content/script_writer.py` | `app.py::generate_script()` |
| Migrate image generator | `services/media/image_generator.py` | `app.py::generate_images()` |
| Migrate audio generator | `services/media/audio_generator.py` | `app.py::generate_audio()` |
| Migrate mood classifier | `services/media/music_selector.py` | `src/script_mood_classifier.py` |
| Migrate video assembler | `services/video/assembler.py` | `app.py::create_video()` |
| Migrate YouTube uploader | `services/youtube/uploader.py` | `app.py::upload_to_youtube()` |
| Create base pipeline | `pipelines/base_pipeline.py` | New |
| Create shorts pipeline | `pipelines/shorts_pipeline.py` | `app.py::main()` |
| Write YAML configs | `configs/*.yaml` | New |
| Add retry decorator | `utils/retry.py` | New |
| Add config loader | `core/config.py` | New |

**Deliverable**: `./run.sh` still works. Shorts pipeline runs identically to current.

### Phase 2 — Playlist + Metadata (Week 2)
**Goal**: Every uploaded video lands in the correct YouTube playlist.

| Task | Files |
|------|-------|
| Build playlist manager | `services/youtube/playlist_manager.py` |
| Build metadata builder | `services/youtube/metadata_builder.py` |
| Update shorts pipeline to call playlist | `pipelines/shorts_pipeline.py` |
| Store playlist ID cache | `output/playlists.json` |
| Test: create playlist, upload, verify categorisation | Manual QA |

**Deliverable**: `playlists.yaml` drives YouTube playlist creation automatically.

### Phase 3 — Queue System (Week 2–3)
**Goal**: Decouple scheduling from execution via Redis + Celery.

| Task | Files |
|------|-------|
| Add Redis to docker-compose | `infra/docker-compose.yml` |
| Write Celery tasks | `services/queue/tasks.py` |
| Add APScheduler | `scheduler/scheduler.py` |
| Create worker Dockerfile | `docker/worker.Dockerfile` |
| Test: submit task, verify worker picks it up | Manual QA |

**Deliverable**: `docker compose up` runs scheduler + workers. Shorts upload on schedule.

### Phase 4 — Scene Builder + Long Video (Week 3–4)
**Goal**: First working long-form video generation.

| Task | Files |
|------|-------|
| Build scene builder | `services/content/scene_builder.py` |
| Build idea generator | `services/content/idea_generator.py` |
| Build timing sync | `services/video/timing.py` |
| Build transitions | `services/video/transitions.py` |
| Build long pipeline (image-based first) | `pipelines/long_video_pipeline.py` |
| Test: generate 5-min video using static images | QA |

**Deliverable**: Long-form video using static images + voiceover. No AI video clips yet.

### Phase 5 — AI Video Clips (Week 4–5)
**Goal**: Replace static images with AI-generated video clips.

| Task | Files |
|------|-------|
| Integrate Runway Gen-3 API | `services/media/video_generator.py` |
| Integrate Kling AI fallback | `services/media/video_generator.py` |
| Add static image fallback | `services/media/video_generator.py` |
| Implement parallel clip generation | `utils/parallel.py` |
| Update long pipeline to use clips | `pipelines/long_video_pipeline.py` |
| Test: full long video with AI clips | QA |

**Deliverable**: Full AI video clips stitched into long-form videos.

### Phase 6 — CLI + Polish (Week 5)
**Goal**: Operational hardening and manual override tools.

| Task | Files |
|------|-------|
| Build CLI commands | `cli/commands.py` |
| Add subtitle generator | `services/media/subtitle_generator.py` |
| Add logging throughout | All modules |
| Add config validators | `utils/validators.py` |
| Add cleanup service | `services/storage/cleanup.py` |
| Write final `run.sh` | Root |

**Deliverable**: Full autonomous studio. Single `./run.sh` starts everything.

---

## 12. Migration Guide (Current → v1)

### Step 1: Create new directory structure

```bash
mkdir -p app/{core,pipelines,services/{content,media,video,youtube,storage,queue},utils,cli,scheduler}
mkdir -p configs docker infra assets/{music/{upbeat,cinematic,somber,techy,space,general},fonts,overlays}
mkdir -p output/{shorts,long,thumbnails} temp/{clips,audio,frames,subtitles} logs
touch app/__init__.py
find app -type d -exec touch {}/__init__.py \;
```

### Step 2: Copy and rename existing files

```bash
cp src/rss_feeds.py               app/services/content/rss_service.py
cp src/article_store.py           app/services/storage/metadata_store.py
cp src/script_mood_classifier.py  app/services/media/music_selector.py
# Then extract functions from app.py into their respective service files
```

### Step 3: Move music assets

```bash
# Existing config/ music dirs → assets/music/
mv config/general  assets/music/general
mv config/upbeat   assets/music/upbeat
mv config/somber   assets/music/somber
mv config/techy    assets/music/techy
mv config/health   assets/music/health
mv config/space    assets/music/space
```

### Step 4: Update `.env`

```env
# Existing
OPENROUTER_API_KEY=
YOUTUBE_ACCESS_TOKEN=
RUNAWAY_API=


# New
REDIS_URL=redis://redis:6379/0

```

### Step 5: Update `requirements.txt`

```
# Existing (keep all)
moviepy
gtts
pydub
feedparser
beautifulsoup4
requests
google-api-python-client
google-auth
Pillow

# New additions
celery[redis]==5.3.6
apscheduler==3.10.4
redis==5.0.1
click==8.1.7
pyyaml==6.0.1
```

---

## 13. API Integration Map

| Capability | Primary API | Fallback | Cost |
|------------|-------------|---------|------|
| Script writing | OpenRouter (Nemotron free) | Claude 3.5 Sonnet | Free / Low |
| Image generation | OpenRouter FLUX | Stability AI | Low |
| AI video clips | Runway Gen-3 | Kling AI → Luma → Static | Medium |
| TTS voiceover | Google TTS (gTTS) | ElevenLabs | Free / Low |
| Mood classification | Keyword matching | OpenRouter AI | Free |
| YouTube upload | Google Data API v3 | — | Free (quota) |

### YouTube API Quota Notes

The YouTube Data API v3 has a daily quota of **10,000 units**:

| Operation | Cost |
|-----------|------|
| Video upload | 1,600 units |
| Playlist create | 50 units |
| Add to playlist | 50 units |
| List playlists | 1 unit |

**Max uploads per day at default quota**: ~5 videos  
**To increase**: Request quota increase in Google Cloud Console.

---

## 14. Safety, Retry & Cleanup Systems

### Retry Policy

```python
# Applied to all external API calls
@retry(max_attempts=3, delay=5, backoff=2.0)
```

| Attempt | Wait before retry |
|---------|-------------------|
| 1st failure | 5 seconds |
| 2nd failure | 10 seconds |
| 3rd failure | Give up, log error |

### Cleanup (`services/storage/cleanup.py`)

```python
def cleanup_run(run_id: str):
    """Delete all temp files for a given run."""
    import shutil
    dirs = [
        f"/app/temp/clips/{run_id}",
        f"/app/temp/audio/{run_id}",
        f"/app/temp/frames/{run_id}",
    ]
    for d in dirs:
        shutil.rmtree(d, ignore_errors=True)

def cleanup_all_temp():
    """Purge entire temp directory. Call on startup."""
    shutil.rmtree("/app/temp", ignore_errors=True)
    os.makedirs("/app/temp/clips")
    os.makedirs("/app/temp/audio")
    os.makedirs("/app/temp/frames")
    os.makedirs("/app/temp/subtitles")
```

### Memory Management

Always call `.close()` on MoviePy clips:

```python
finally:
    for clip in [final_video, video, audio_clip] + clips + txt_clips:
        try:
            clip.close()
        except Exception:
            pass
```

---

## 15. Environment & Secrets

### `.env` (complete reference)

```env
# ── REQUIRED ─────────────────────────────
OPENROUTER_API_KEY=sk-or-...
YOUTUBE_ACCESS_TOKEN={"token": "...", "refresh_token": "...", ...}


# ── INFRASTRUCTURE ────────────────────────
REDIS_URL=redis://redis:6379/0
LOG_LEVEL=INFO
MAX_WORKERS=4
```


---

*Document version: 1.0 — ClawUpload *
