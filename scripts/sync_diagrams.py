#!/usr/bin/env python3
"""
scripts/sync_diagrams.py — Automated SVG Diagram Generator & Synchronizer for ClawUpload

Inspects live repository state (assets/music/, app/configs/*.yaml, universes/, topics/)
and regenerates all 10 self-contained dark-mode SVG diagrams in assets/svg_files/.
"""

from __future__ import annotations

import html
import os
from pathlib import Path
from typing import Any

import yaml

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ASSETS_SVG_DIR = PROJECT_ROOT / "assets" / "svg_files"
MUSIC_DIR = PROJECT_ROOT / "assets" / "music"
CONFIGS_DIR = PROJECT_ROOT / "app" / "configs"
UNIVERSES_DIR = PROJECT_ROOT / "universes"
TOPICS_DIR = PROJECT_ROOT / "topics"

FONT_STYLE = (
    "background-color: #0f172a; "
    "font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Roboto, sans-serif;"
)


def _esc(value: Any) -> str:
    return html.escape(str(value), quote=True)


def _write_svg(filename: str, content: str) -> None:
    output_path = ASSETS_SVG_DIR / filename
    output_path.write_text(content, encoding="utf-8")
    print(f"[✓] Generated {output_path.name}")


def _load_yaml(name: str) -> dict[str, Any]:
    path = CONFIGS_DIR / name
    if not path.is_file():
        return {}
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def get_music_categories() -> list[str]:
    if not MUSIC_DIR.is_dir():
        return []
    return sorted(d.name for d in MUSIC_DIR.iterdir() if d.is_dir())


def get_topic_channels() -> list[str]:
    if not TOPICS_DIR.is_dir():
        return []
    out = []
    for p in sorted(TOPICS_DIR.glob("shorts_*.txt")):
        out.append(p.stem.removeprefix("shorts_"))
    return out


def get_universes() -> list[str]:
    if not UNIVERSES_DIR.is_dir():
        return []
    return sorted(d.name for d in UNIVERSES_DIR.iterdir() if d.is_dir())


def get_config_summary() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    return (
        _load_yaml("playlists.yaml"),
        _load_yaml("pipelines.yaml"),
        _load_yaml("model_capabilities.yaml"),
    )


def _shorts_channels(playlists: dict[str, Any]) -> list[str]:
    items = playlists.get("shorts_playlists") or []
    return [str(x.get("channel")) for x in items if isinstance(x, dict) and x.get("channel")]


def _long_niches(playlists: dict[str, Any]) -> list[str]:
    items = playlists.get("long_playlists") or []
    return [str(x.get("niche")) for x in items if isinstance(x, dict) and x.get("niche")]


def _svg_shell(
    *,
    width: int = 1000,
    height: int = 620,
    border: str = "#334155",
    bg_end: str = "#1e293b",
    title: str,
    subtitle: str,
    defs_extra: str = "",
    body: str,
) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="100%" height="100%" style="{FONT_STYLE}">
  <defs>
    <linearGradient id="bgGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#0f172a"/>
      <stop offset="100%" stop-color="{bg_end}"/>
    </linearGradient>
    <linearGradient id="cardGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#1e293b"/>
      <stop offset="100%" stop-color="#0f172a"/>
    </linearGradient>
    <filter id="glow" x="-15%" y="-15%" width="130%" height="130%">
      <feGaussianBlur stdDeviation="3" result="blur"/>
      <feComposite in="SourceGraphic" in2="blur" operator="over"/>
    </filter>
    <marker id="arrow" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#94a3b8"/>
    </marker>
    <marker id="arrow-cyan" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#38bdf8"/>
    </marker>
    <marker id="arrow-pink" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#f43f5e"/>
    </marker>
    <marker id="arrow-green" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#10b981"/>
    </marker>
    <marker id="arrow-purple" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#c084fc"/>
    </marker>
    {defs_extra}
  </defs>
  <rect width="{width}" height="{height}" fill="url(#bgGrad)" rx="16"/>
  <rect x="20" y="20" width="{width - 40}" height="{height - 40}" fill="none" stroke="{border}" stroke-width="1.5" stroke-dasharray="6,6" rx="12"/>
  <g transform="translate(40, 50)">
    <text x="0" y="0" fill="#f8fafc" font-size="22" font-weight="700">{_esc(title)}</text>
    <text x="0" y="22" fill="#94a3b8" font-size="12.5">{_esc(subtitle)}</text>
  </g>
{body}
</svg>
"""


def generate_system_overview_svg(playlists: dict[str, Any], pipelines: dict[str, Any]) -> None:
    shorts_cap = (pipelines.get("shorts_idea") or {}).get("max_duration_seconds", 180)
    m16_cap = (pipelines.get("movie_16x9") or {}).get("max_duration_seconds", 900)
    channels = ", ".join(_shorts_channels(playlists)[:4]) or "TOPICSDIGEST, TECH"
    body = f"""
  <!-- TOP: CONTROL PLANE -->
  <g transform="translate(40, 92)">
    <rect width="920" height="82" fill="#1e293b" stroke="#3b82f6" stroke-width="1.8" rx="10" filter="url(#glow)"/>
    <text x="18" y="26" fill="#f8fafc" font-size="14" font-weight="700">Control Plane — CLI + FastAPI Control API + Tailscale PWA (client/)</text>
    <text x="18" y="46" fill="#94a3b8" font-size="11">./run.sh (status, topics, channels, run, produce, movie, universe, catalog)  |  control_api (:8080, bearer auth)</text>
    <text x="18" y="64" fill="#38bdf8" font-size="10.5">PWA routes (/app): Home · Topics · Produce · Cinema · More (Setup / Health / Config / Secrets / Connection)</text>
    <rect x="615" y="14" width="142" height="54" fill="#0f172a" stroke="#475569" rx="6"/>
    <text x="686" y="36" fill="#38bdf8" font-size="11" font-weight="600" text-anchor="middle">StudioState</text>
    <text x="686" y="53" fill="#64748b" font-size="9.5" text-anchor="middle">studio_state.json</text>
    <rect x="767" y="14" width="138" height="54" fill="#0f172a" stroke="#475569" rx="6"/>
    <text x="836" y="36" fill="#c084fc" font-size="11" font-weight="600" text-anchor="middle">Channel Folders</text>
    <text x="836" y="53" fill="#64748b" font-size="9.5" text-anchor="middle">output/channels/&lt;CH&gt;/</text>
  </g>

  <path d="M 190 174 L 190 206" stroke="#f43f5e" stroke-width="2" marker-end="url(#arrow-pink)"/>
  <path d="M 500 174 L 500 206" stroke="#38bdf8" stroke-width="2" marker-end="url(#arrow-cyan)"/>
  <path d="M 810 174 L 810 206" stroke="#c084fc" stroke-width="2" marker-end="url(#arrow-purple)"/>

  <!-- MIDDLE: 3 PIPELINES -->
  <g transform="translate(40, 208)">
    <rect width="292" height="148" fill="url(#cardGrad)" stroke="#f43f5e" stroke-width="1.5" rx="10"/>
    <rect width="292" height="28" fill="#e11d48" rx="10"/>
    <rect y="18" width="292" height="10" fill="#e11d48"/>
    <text x="12" y="19" fill="#fff" font-size="12.5" font-weight="700">ShortsPipeline (shorts_idea)</text>
    <text x="12" y="48" fill="#e2e8f0" font-size="10.5">• topics/shorts_&lt;CH&gt;.txt | --topic</text>
    <text x="12" y="66" fill="#cbd5e1" font-size="10.5">• Channels: {_esc(channels)}</text>
    <text x="12" y="84" fill="#cbd5e1" font-size="10.5">• Hybrid 9:16 stills + silent clips</text>
    <text x="12" y="102" fill="#cbd5e1" font-size="10.5">• Burn subtitles · cap ≤{_esc(shorts_cap)}s (3m)</text>
    <text x="12" y="120" fill="#94a3b8" font-size="10">• Farmer: Redis + Celery (opt-in)</text>
    <rect x="12" y="128" width="268" height="13" fill="#881337" rx="3"/>
    <text x="146" y="138" fill="#fecdd3" font-size="8.5" font-weight="600" text-anchor="middle">Publish Vertical · Uploads to YouTube</text>
  </g>

  <g transform="translate(354, 208)">
    <rect width="292" height="148" fill="url(#cardGrad)" stroke="#06b6d4" stroke-width="1.5" rx="10"/>
    <rect width="292" height="28" fill="#0891b2" rx="10"/>
    <rect y="18" width="292" height="10" fill="#0891b2"/>
    <text x="12" y="19" fill="#fff" font-size="12.5" font-weight="700">LongVideoPipeline (long_idea)</text>
    <text x="12" y="48" fill="#e2e8f0" font-size="10.5">• Niche topic_generator | --topic</text>
    <text x="12" y="66" fill="#cbd5e1" font-size="10.5">• Any active channel target</text>
    <text x="12" y="84" fill="#cbd5e1" font-size="10.5">• 16:9 (1920×1080) · no burned subs</text>
    <text x="12" y="102" fill="#cbd5e1" font-size="10.5">• Default 22 scenes / 15 images (min 8/4)</text>
    <text x="12" y="120" fill="#94a3b8" font-size="10">• Auto YouTube title from script</text>
    <rect x="12" y="128" width="268" height="13" fill="#164e63" rx="3"/>
    <text x="146" y="138" fill="#cffafe" font-size="8.5" font-weight="600" text-anchor="middle">Publish Vertical · Uploads to YouTube</text>
  </g>

  <g transform="translate(668, 208)">
    <rect width="292" height="148" fill="url(#cardGrad)" stroke="#a855f7" stroke-width="1.5" rx="10"/>
    <rect width="292" height="28" fill="#7c3aed" rx="10"/>
    <rect y="18" width="292" height="10" fill="#7c3aed"/>
    <text x="12" y="19" fill="#fff" font-size="12.5" font-weight="700">MoviePipeline + Harness (M0–M7)</text>
    <text x="12" y="48" fill="#e2e8f0" font-size="10.5">• universes/&lt;id&gt;/ YAML + --brief</text>
    <text x="12" y="66" fill="#cbd5e1" font-size="10.5">• ProductionDirector + VCE pairing</text>
    <text x="12" y="84" fill="#cbd5e1" font-size="10.5">• Gates: Story / CanonRefs / Board / Pic</text>
    <text x="12" y="102" fill="#cbd5e1" font-size="10.5">• 16:9 (max {_esc(m16_cap)}s) &amp; 9:16 · no burn</text>
    <text x="12" y="120" fill="#fbbf24" font-size="10">• Local final.mp4 (upload planned)</text>
    <rect x="12" y="128" width="268" height="13" fill="#4c1d95" rx="3"/>
    <text x="146" y="138" fill="#ede9fe" font-size="8.5" font-weight="600" text-anchor="middle">Cinema Vertical · Partial (M3–M7)</text>
  </g>

  <path d="M 332 356 L 332 384" stroke="#10b981" stroke-width="2" marker-end="url(#arrow-green)"/>
  <path d="M 500 356 L 500 384" stroke="#10b981" stroke-width="2" marker-end="url(#arrow-green)"/>
  <path d="M 810 356 L 810 384" stroke="#c084fc" stroke-width="2" marker-end="url(#arrow-purple)"/>

  <!-- CATALOG + MEDIA SPINE -->
  <g transform="translate(40, 386)">
    <rect width="452" height="90" fill="#1e293b" stroke="#fbbf24" stroke-width="1.5" rx="10"/>
    <text x="15" y="24" fill="#fbbf24" font-size="12.5" font-weight="700">Studio Catalog (output/clawupload_studio.db)</text>
    <text x="15" y="44" fill="#e2e8f0" font-size="10.5">• Import boundary: services.studio_catalog.api ONLY</text>
    <text x="15" y="61" fill="#cbd5e1" font-size="10">• publish_generations (exact + similar)  |  cinema_generations (cinema_only)</text>
    <text x="15" y="77" fill="#94a3b8" font-size="9.5">• Never cross-lookup; shared media_blobs is archive dedup only</text>
  </g>

  <g transform="translate(508, 386)">
    <rect width="452" height="90" fill="#1e293b" stroke="#38bdf8" stroke-width="1.5" rx="10"/>
    <text x="15" y="24" fill="#38bdf8" font-size="12.5" font-weight="700">Shared Media Spine (services/studio_media)</text>
    <text x="15" y="44" fill="#e2e8f0" font-size="10.5">• One visual backend protocol across Publish &amp; Cinema</text>
    <text x="15" y="61" fill="#cbd5e1" font-size="10">• openrouter (lite)  |  placeholder (offline)  |  comfyui (full, Tailscale)</text>
    <text x="15" y="77" fill="#94a3b8" font-size="9.5">• Dynamic OPENROUTER_API_KEY read per request (channel switching safe)</text>
  </g>

  <!-- BOTTOM: SHARED ASSEMBLY, VOICE & YOUTUBE -->
  <g transform="translate(40, 496)">
    <rect width="300" height="86" fill="#0f172a" stroke="#10b981" stroke-width="1.4" rx="8"/>
    <text x="14" y="24" fill="#34d399" font-size="12" font-weight="700">Voice Plane (Tailscale)</text>
    <text x="14" y="44" fill="#cbd5e1" font-size="10.5">• Personal laptop XTTS v2 (:8020)</text>
    <text x="14" y="61" fill="#cbd5e1" font-size="10.5">• Automatic gTTS fallback if offline</text>
    <text x="14" y="76" fill="#94a3b8" font-size="9.5">• Cache: output/voice_cache/</text>
  </g>

  <g transform="translate(356, 496)">
    <rect width="290" height="86" fill="#0f172a" stroke="#38bdf8" stroke-width="1.4" rx="8"/>
    <text x="14" y="24" fill="#38bdf8" font-size="12" font-weight="700">Shared Video Composer</text>
    <text x="14" y="44" fill="#cbd5e1" font-size="10.5">• composer.create_video (MoviePy/FFmpeg)</text>
    <text x="14" y="61" fill="#cbd5e1" font-size="10.5">• Audio Shaper + Music Bed mix</text>
    <text x="14" y="76" fill="#94a3b8" font-size="9.5">• Subs: Shorts ON · Long/Movie OFF</text>
  </g>

  <g transform="translate(662, 496)">
    <rect width="298" height="86" fill="#0f172a" stroke="#ef4444" stroke-width="1.4" rx="8"/>
    <text x="14" y="24" fill="#f87171" font-size="12" font-weight="700">Multi-Channel YouTube Upload</text>
    <text x="14" y="44" fill="#cbd5e1" font-size="10.5">• Strict _&lt;CH&gt; OAuth (zero fallback)</text>
    <text x="14" y="61" fill="#cbd5e1" font-size="10.5">• Playlist Manager (playlists.yaml)</text>
    <text x="14" y="76" fill="#94a3b8" font-size="9.5">• Shorts &amp; Long only (Movie pending)</text>
  </g>
"""
    _write_svg(
        "system_overview.svg",
        _svg_shell(
            height=620,
            bg_end="#1e293b",
            border="#334155",
            title="ClawUpload Studio — High-Level Architecture",
            subtitle="CLI + FastAPI Control API + Tailscale PWA · Shorts / Long / Movie · Studio Catalog & studio_media",
            body=body,
        ),
    )


def generate_control_plane_and_state_svg() -> None:
    body = """
  <!-- LEFT: DUAL CONTROL PLANE -->
  <g transform="translate(40, 96)">
    <rect width="440" height="480" fill="url(#cardGrad)" stroke="#3b82f6" stroke-width="1.5" rx="10" filter="url(#glow)"/>
    <rect width="440" height="30" fill="#2563eb" rx="10"/>
    <rect y="18" width="440" height="12" fill="#2563eb"/>
    <text x="14" y="20" fill="#fff" font-size="13" font-weight="700">Dual Control Plane — Studio CLI &amp; Tailscale PWA</text>

    <g transform="translate(14, 42)">
      <rect width="412" height="225" fill="#0f172a" stroke="#334155" rx="6"/>
      <text x="12" y="22" fill="#38bdf8" font-size="12" font-weight="700">Studio CLI (./run.sh → studio …)</text>
      <text x="12" y="42" fill="#e2e8f0" font-size="9.5" font-family="monospace">status / setup / cleanup</text>
      <text x="242" y="42" fill="#94a3b8" font-size="9.5">Health, readiness &amp; purge</text>
      <text x="12" y="61" fill="#e2e8f0" font-size="9.5" font-family="monospace">run --pipeline s|l|movie</text>
      <text x="242" y="61" fill="#94a3b8" font-size="9.5">Directed pipeline runs</text>
      <text x="12" y="80" fill="#e2e8f0" font-size="9.5" font-family="monospace">topics list|audit|add|edit</text>
      <text x="242" y="80" fill="#94a3b8" font-size="9.5">Queue CRUD &amp; unmark</text>
      <text x="12" y="99" fill="#e2e8f0" font-size="9.5" font-family="monospace">channels list | activate</text>
      <text x="242" y="99" fill="#94a3b8" font-size="9.5">Folders + .env fallback</text>
      <text x="12" y="118" fill="#e2e8f0" font-size="9.5" font-family="monospace">universe list|init|char|ser</text>
      <text x="242" y="118" fill="#94a3b8" font-size="9.5">Canon YAML registry</text>
      <text x="12" y="137" fill="#e2e8f0" font-size="9.5" font-family="monospace">produce --brief "…"</text>
      <text x="242" y="137" fill="#94a3b8" font-size="9.5">One-instruction movie</text>
      <text x="12" y="156" fill="#e2e8f0" font-size="9.5" font-family="monospace">movie approve | resume</text>
      <text x="242" y="156" fill="#94a3b8" font-size="9.5">Stage gates &amp; render</text>
      <text x="12" y="175" fill="#e2e8f0" font-size="9.5" font-family="monospace">catalog publish|cinema-stats</text>
      <text x="242" y="175" fill="#94a3b8" font-size="9.5">Studio DB row counts</text>
      <text x="12" y="194" fill="#e2e8f0" font-size="9.5" font-family="monospace">config | scheduler | worker</text>
      <text x="242" y="194" fill="#94a3b8" font-size="9.5">State &amp; Shorts farmer</text>
      <text x="12" y="213" fill="#e2e8f0" font-size="9.5" font-family="monospace">diagrams sync | status</text>
      <text x="242" y="213" fill="#94a3b8" font-size="9.5">10 synced SVG assets</text>
    </g>

    <g transform="translate(14, 280)">
      <rect width="412" height="184" fill="#0f172a" stroke="#06b6d4" rx="6"/>
      <text x="12" y="22" fill="#22d3ee" font-size="12" font-weight="700">Control API (app/control_api) + PWA (client/dist → /app/)</text>
      <text x="12" y="42" fill="#cbd5e1" font-size="10.5">Phone Bottom Nav: Home · Topics · Produce · Cinema · More</text>
      <text x="12" y="61" fill="#cbd5e1" font-size="10.5">More: Setup · Health · Config · Secrets · Connection</text>
      <text x="12" y="80" fill="#94a3b8" font-size="10">• Auth: CONTROL_API_BEARER_TOKEN (required on all non-health routes)</text>
      <text x="12" y="97" fill="#94a3b8" font-size="10">• /v1/channels (list/create/active), /oauth-client, /youtube/connect|complete</text>
      <text x="12" y="114" fill="#94a3b8" font-size="10">• /v1/topics (list/audit/CRUD/unmark) · /v1/runs (async Shorts/Long)</text>
      <text x="12" y="131" fill="#94a3b8" font-size="10">• /v1/cinema/universes (create/char/portrait) · /v1/movie/runs (approve/resume)</text>
      <text x="12" y="148" fill="#94a3b8" font-size="10">• /v1/studio/capabilities · /v1/setup · /v1/voice · /v1/config · /v1/scheduler</text>
      <text x="12" y="165" fill="#94a3b8" font-size="10">• /v1/channels/{ch}/env · /v1/maintenance/cleanup · /v1/diagrams/sync</text>
    </g>
  </g>

  <path d="M 480 200 L 520 200" stroke="#38bdf8" stroke-width="2" marker-end="url(#arrow-cyan)"/>
  <path d="M 480 420 L 520 420" stroke="#c084fc" stroke-width="2" marker-end="url(#arrow-purple)"/>

  <!-- RIGHT TOP: REAL STUDIO STATE KEYS -->
  <g transform="translate(520, 96)">
    <rect width="440" height="190" fill="url(#cardGrad)" stroke="#38bdf8" stroke-width="1.5" rx="10"/>
    <rect width="440" height="28" fill="#0284c7" rx="10"/>
    <rect y="18" width="440" height="10" fill="#0284c7"/>
    <text x="14" y="19" fill="#fff" font-size="12.5" font-weight="700">StudioState (output/studio_state.json)</text>
    <g transform="translate(14, 38)" font-family="monospace" font-size="9.0">
      <rect width="412" height="138" fill="#0f172a" stroke="#1e293b" rx="6"/>
      <text x="12" y="19" fill="#38bdf8">{</text>
      <text x="22" y="34" fill="#e2e8f0">"active_configurations": { "active_channel_id": <tspan fill="#34d399">"TOPICSDIGEST"</tspan>,</text>
      <text x="32" y="49" fill="#e2e8f0">"shorts": { "max_duration_seconds": <tspan fill="#fbbf24">180</tspan> },</text>
      <text x="32" y="64" fill="#e2e8f0">"long": { "default_niche": <tspan fill="#34d399">"philosophy"</tspan>, "num_scenes": <tspan fill="#fbbf24">22</tspan> } },</text>
      <text x="22" y="79" fill="#e2e8f0">"voice": { "provider": <tspan fill="#34d399">"xtts"</tspan>,</text>
      <text x="32" y="94" fill="#e2e8f0">"xtts_service_url": <tspan fill="#34d399">"http://laptop:8020"</tspan> },</text>
      <text x="22" y="109" fill="#e2e8f0">"runtime_overrides": { "pause_all_uploads": <tspan fill="#ef4444">false</tspan>, "dry_run": <tspan fill="#ef4444">false</tspan> },</text>
      <text x="22" y="123" fill="#e2e8f0">"scheduler": { "enabled": <tspan fill="#ef4444">false</tspan>, "channels": {} }</text>
      <text x="12" y="135" fill="#38bdf8">}</text>
    </g>
  </g>

  <!-- RIGHT BOTTOM: 7-TIER CONFIG & CREDENTIAL HIERARCHY -->
  <g transform="translate(520, 298)">
    <rect width="440" height="278" fill="url(#cardGrad)" stroke="#c084fc" stroke-width="1.5" rx="10"/>
    <rect width="440" height="28" fill="#7c3aed" rx="10"/>
    <rect y="18" width="440" height="10" fill="#7c3aed"/>
    <text x="14" y="19" fill="#fff" font-size="12.5" font-weight="700">6-Tier Configuration &amp; Credential Hierarchy</text>
    <g transform="translate(14, 38)" font-size="10">
      <rect width="412" height="34" fill="#0f172a" stroke="#334155" rx="4"/>
      <text x="10" y="21" fill="#f43f5e" font-weight="700">1. Per-Channel Folders</text>
      <text x="155" y="21" fill="#cbd5e1">output/channels/&lt;CH&gt;/ (incl. env.json)</text>
      <rect y="38" width="412" height="34" fill="#0f172a" stroke="#334155" rx="4"/>
      <text x="10" y="59" fill="#fbbf24" font-weight="700">2. Environment (.env)</text>
      <text x="155" y="59" fill="#cbd5e1">Fallbacks, CONTROL_API_*, XTTS_SERVICE_URL</text>
      <rect y="76" width="412" height="34" fill="#0f172a" stroke="#334155" rx="4"/>
      <text x="10" y="97" fill="#38bdf8" font-weight="700">3. StudioState</text>
      <text x="155" y="97" fill="#cbd5e1">Global + channel_profiles + scheduler.channels</text>
      <rect y="114" width="412" height="34" fill="#0f172a" stroke="#334155" rx="4"/>
      <text x="10" y="135" fill="#10b981" font-weight="700">4. playlists.yaml</text>
      <text x="155" y="135" fill="#cbd5e1">Channels, niches, topics_file (UI-editable)</text>
      <rect y="152" width="412" height="34" fill="#0f172a" stroke="#334155" rx="4"/>
      <text x="10" y="173" fill="#a78bfa" font-weight="700">5. model_capabilities.yaml</text>
      <text x="178" y="173" fill="#cbd5e1">VCE pairing rules (off/lite/full)</text>
      <rect y="190" width="412" height="34" fill="#0f172a" stroke="#334155" rx="4"/>
      <text x="10" y="211" fill="#94a3b8" font-weight="700">6. pipelines.yaml</text>
      <text x="155" y="211" fill="#cbd5e1">180s Shorts cap, codecs, catalog reuse policy</text>
    </g>
  </g>
"""
    _write_svg(
        "control_plane_and_state.svg",
        _svg_shell(
            height=620,
            bg_end="#1e1b4b",
            border="#3730a3",
            title="Dynamic Control Plane & Configuration Hierarchy",
            subtitle="Studio CLI, FastAPI Control API, unified Tailscale PWA, real StudioState keys & 7-tier credentials",
            body=body,
        ),
    )


def generate_shorts_pipeline_flow_svg(playlists: dict[str, Any], pipelines: dict[str, Any]) -> None:
    shorts_cfg = pipelines.get("shorts_idea") or {}
    max_s = shorts_cfg.get("max_duration_seconds", 180)
    def_scenes = shorts_cfg.get("default_num_scenes", 6)
    def_imgs = shorts_cfg.get("default_num_images", 4)
    ch_list = _shorts_channels(playlists) or ["TOPICSDIGEST", "TECH"]
    ch_line1 = ", ".join(ch_list[:2])
    ch_line2 = ", ".join(ch_list[2:4]) if len(ch_list) > 2 else ""
    body = f"""
  <g transform="translate(40, 105)">
    <rect width="170" height="156" fill="url(#cardGrad)" stroke="#f43f5e" stroke-width="1.5" rx="8" filter="url(#glow)"/>
    <rect width="170" height="26" fill="#e11d48" rx="8"/><rect y="16" width="170" height="10" fill="#e11d48"/>
    <text x="10" y="18" fill="#fff" font-size="11.5" font-weight="700">1. Channel &amp; Topic</text>
    <text x="10" y="43" fill="#e2e8f0" font-size="9.6">• {_esc(ch_line1)}</text>
    <text x="16" y="56" fill="#e2e8f0" font-size="9.6">{_esc(ch_line2)}</text>
    <text x="10" y="73" fill="#cbd5e1" font-size="10">• --from-file | --topic</text>
    <text x="10" y="90" fill="#cbd5e1" font-size="10">• topics/shorts_&lt;CH&gt;.txt</text>
    <text x="10" y="106" fill="#94a3b8" font-size="9.3">• CRUD via studio topics</text>
    <rect x="10" y="122" width="150" height="22" fill="#881337" rx="4"/>
    <text x="85" y="137" fill="#fecdd3" font-size="9.5" font-weight="600" text-anchor="middle">topic_store queue</text>
  </g>
  <path d="M 210 183 L 228 183" stroke="#f43f5e" stroke-width="2" marker-end="url(#arrow-pink)"/>

  <g transform="translate(228, 105)">
    <rect width="170" height="156" fill="url(#cardGrad)" stroke="#f43f5e" stroke-width="1.5" rx="8"/>
    <rect width="170" height="26" fill="#e11d48" rx="8"/><rect y="16" width="170" height="10" fill="#e11d48"/>
    <text x="10" y="18" fill="#fff" font-size="11.5" font-weight="700">2. Script &amp; Scenes</text>
    <text x="10" y="45" fill="#e2e8f0" font-size="10.2">• script_short_idea prompt</text>
    <text x="10" y="63" fill="#cbd5e1" font-size="10.2">• --prompt-override</text>
    <text x="10" y="81" fill="#cbd5e1" font-size="10.2">• scene_builder (9:16)</text>
    <text x="10" y="99" fill="#94a3b8" font-size="9.5">• Default {def_scenes} scenes ({def_imgs} imgs)</text>
    <rect x="10" y="122" width="150" height="22" fill="#0f172a" stroke="#334155" rx="4"/>
    <text x="85" y="137" fill="#38bdf8" font-size="9.5" font-weight="600" text-anchor="middle">Hook + Visual Prompts</text>
  </g>
  <path d="M 398 183 L 416 183" stroke="#f43f5e" stroke-width="2" marker-end="url(#arrow-pink)"/>

  <g transform="translate(416, 105)">
    <rect width="182" height="156" fill="url(#cardGrad)" stroke="#f43f5e" stroke-width="1.5" rx="8"/>
    <rect width="182" height="26" fill="#e11d48" rx="8"/><rect y="16" width="182" height="10" fill="#e11d48"/>
    <text x="10" y="18" fill="#fff" font-size="11.5" font-weight="700">3. Reuse + Visuals + TTS</text>
    <text x="10" y="45" fill="#e2e8f0" font-size="10.2">• PublishReuseService first</text>
    <text x="10" y="63" fill="#cbd5e1" font-size="10.2">• Stills + silent AI clips</text>
    <text x="10" y="81" fill="#cbd5e1" font-size="10.2">• XTTS (:8020) else gTTS</text>
    <text x="10" y="99" fill="#94a3b8" font-size="9.5">• --num-images / --num-videos</text>
    <rect x="10" y="122" width="162" height="22" fill="#0f172a" stroke="#334155" rx="4"/>
    <text x="91" y="137" fill="#34d399" font-size="9.5" font-weight="600" text-anchor="middle">Media + Audio Chunks</text>
  </g>
  <path d="M 598 183 L 616 183" stroke="#f43f5e" stroke-width="2" marker-end="url(#arrow-pink)"/>

  <g transform="translate(616, 105)">
    <rect width="174" height="156" fill="url(#cardGrad)" stroke="#f43f5e" stroke-width="1.5" rx="8"/>
    <rect width="174" height="26" fill="#e11d48" rx="8"/><rect y="16" width="174" height="10" fill="#e11d48"/>
    <text x="10" y="18" fill="#fff" font-size="11.5" font-weight="700">4. Shared Composer</text>
    <text x="10" y="45" fill="#e2e8f0" font-size="10.2">• composer.create_video</text>
    <text x="10" y="63" fill="#cbd5e1" font-size="10.2">• 1080×1920 (9:16)</text>
    <text x="10" y="81" fill="#cbd5e1" font-size="10.2">• burn_subtitles: true</text>
    <text x="10" y="99" fill="#fbbf24" font-size="9.8" font-weight="600">• Cap ≤ {_esc(max_s)}s (3 min)</text>
    <rect x="10" y="122" width="154" height="22" fill="#0f172a" stroke="#334155" rx="4"/>
    <text x="87" y="137" fill="#fbbf24" font-size="9.5" font-weight="600" text-anchor="middle">output/shorts/short.mp4</text>
  </g>
  <path d="M 790 183 L 808 183" stroke="#f43f5e" stroke-width="2" marker-end="url(#arrow-pink)"/>

  <g transform="translate(808, 105)">
    <rect width="152" height="156" fill="url(#cardGrad)" stroke="#ef4444" stroke-width="1.5" rx="8"/>
    <rect width="152" height="26" fill="#b91c1c" rx="8"/><rect y="16" width="152" height="10" fill="#b91c1c"/>
    <text x="10" y="18" fill="#fff" font-size="11.5" font-weight="700">5. Upload &amp; Clean</text>
    <text x="10" y="45" fill="#e2e8f0" font-size="10.2">• Strict _&lt;CH&gt; OAuth</text>
    <text x="10" y="63" fill="#cbd5e1" font-size="10.2">• Channel playlist</text>
    <text x="10" y="81" fill="#cbd5e1" font-size="10.2">• mark_topic_processed</text>
    <text x="10" y="99" fill="#94a3b8" font-size="9.5">• Clear cache &amp; temps</text>
    <rect x="10" y="122" width="132" height="22" fill="#7f1d1d" rx="4"/>
    <text x="76" y="137" fill="#fff" font-size="9.5" font-weight="600" text-anchor="middle">Published #Shorts</text>
  </g>

  <g transform="translate(40, 290)">
    <rect width="920" height="268" fill="#1e293b" stroke="#334155" rx="10"/>
    <text x="20" y="30" fill="#f8fafc" font-size="14.5" font-weight="700">Shorts Subsystems &amp; Catalog Reuse</text>

    <g transform="translate(20, 48)">
      <rect width="280" height="196" fill="#0f172a" stroke="#fbbf24" rx="6"/>
      <text x="14" y="24" fill="#fbbf24" font-size="12.5" font-weight="600">Publish Catalog Reuse</text>
      <text x="14" y="46" fill="#cbd5e1" font-size="10.5">Via services.studio_catalog.api:</text>
      <text x="14" y="66" fill="#94a3b8" font-size="10">1. Exact canonical_hash (any channel)</text>
      <text x="14" y="84" fill="#94a3b8" font-size="10">2. Similar-prompt overlap fallback</text>
      <text x="14" y="102" fill="#94a3b8" font-size="10">3. Never reads cinema_generations</text>
      <text x="14" y="120" fill="#94a3b8" font-size="10">4. Opt-out: CLAWUPLOAD_FORCE_REGEN=1</text>
      <rect x="14" y="156" width="252" height="24" fill="#92400e" rx="4"/>
      <text x="140" y="172" fill="#fef3c7" font-size="9.5" font-weight="600" text-anchor="middle">publish_generations index</text>
    </g>

    <g transform="translate(320, 48)">
      <rect width="280" height="196" fill="#0f172a" stroke="#38bdf8" rx="6"/>
      <text x="14" y="24" fill="#38bdf8" font-size="12.5" font-weight="600">Voice Cache &amp; Music Toggle</text>
      <text x="14" y="46" fill="#cbd5e1" font-size="10.5">Per-run temp caching + cleanup:</text>
      <text x="14" y="66" fill="#94a3b8" font-size="10">• Cache dir: output/voice_cache/</text>
      <text x="14" y="84" fill="#94a3b8" font-size="10">• Music env: CLAWUPLOAD_INCLUDE_MUSIC*</text>
      <text x="14" y="102" fill="#94a3b8" font-size="10">• Explicit path must be under assets/music</text>
      <text x="14" y="120" fill="#94a3b8" font-size="10">• Cleared by finalize_successful_run()</text>
      <rect x="14" y="156" width="252" height="24" fill="#0369a1" rx="4"/>
      <text x="140" y="172" fill="#e0f2fe" font-size="9.5" font-weight="600" text-anchor="middle">No stale scene reuse across runs</text>
    </g>

    <g transform="translate(620, 48)">
      <rect width="280" height="196" fill="#0f172a" stroke="#10b981" rx="6"/>
      <text x="14" y="24" fill="#34d399" font-size="12.5" font-weight="600">Channel Auth &amp; Topic Audit</text>
      <text x="14" y="46" fill="#cbd5e1" font-size="10.5">Strict per-channel separation:</text>
      <text x="14" y="66" fill="#94a3b8" font-size="10">1. output/channels/&lt;CH&gt;/ folder first</text>
      <text x="14" y="84" fill="#94a3b8" font-size="10">2. Fallback: .env _&lt;CH&gt; / root token</text>
      <text x="14" y="102" fill="#94a3b8" font-size="10">3. Progress: topics_processed_&lt;ch&gt;.csv</text>
      <text x="14" y="120" fill="#94a3b8" font-size="10">4. Audit/CRUD: CLI + /v1/topics + PWA</text>
      <rect x="14" y="156" width="252" height="24" fill="#047857" rx="4"/>
      <text x="140" y="172" fill="#d1fae5" font-size="9.5" font-weight="600" text-anchor="middle">Zero cross-channel OAuth fallback</text>
    </g>
  </g>
"""
    _write_svg(
        "shorts_pipeline_flow.svg",
        _svg_shell(
            height=600,
            bg_end="#1e1b4b",
            border="#312e81",
            title="Shorts Idea Pipeline Flow (shorts_idea)",
            subtitle=f"Topic-file / --topic input, hybrid 9:16 assets, ≤{max_s}s cap, publish reuse & strict channel routing",
            body=body,
        ),
    )


def generate_longform_pipeline_flow_svg(playlists: dict[str, Any]) -> None:
    n_list = _long_niches(playlists) or ["philosophy", "simulation"]
    n_line1 = ", ".join(n_list[:2])
    n_line2 = ", ".join(n_list[2:4]) if len(n_list) > 2 else ""
    body = f"""
  <g transform="translate(40, 105)">
    <rect width="170" height="156" fill="url(#cardGrad)" stroke="#06b6d4" stroke-width="1.5" rx="8" filter="url(#glow)"/>
    <rect width="170" height="26" fill="#0891b2" rx="8"/><rect y="16" width="170" height="10" fill="#0891b2"/>
    <text x="10" y="18" fill="#fff" font-size="11.5" font-weight="700">1. Niche &amp; Topic</text>
    <text x="10" y="43" fill="#e2e8f0" font-size="9.4">• {_esc(n_line1)}</text>
    <text x="16" y="56" fill="#e2e8f0" font-size="9.0">{_esc(n_line2)}</text>
    <text x="10" y="73" fill="#cbd5e1" font-size="10">• --topic | topic_generator</text>
    <text x="10" y="90" fill="#cbd5e1" font-size="10">• --prompt-override</text>
    <text x="10" y="106" fill="#94a3b8" font-size="9.3">• Any active channel</text>
    <rect x="10" y="122" width="150" height="22" fill="#164e63" rx="4"/>
    <text x="85" y="137" fill="#cffafe" font-size="9.5" font-weight="600" text-anchor="middle">Directed Concept Hook</text>
  </g>
  <path d="M 210 183 L 228 183" stroke="#06b6d4" stroke-width="2" marker-end="url(#arrow-cyan)"/>

  <g transform="translate(228, 105)">
    <rect width="170" height="156" fill="url(#cardGrad)" stroke="#06b6d4" stroke-width="1.5" rx="8"/>
    <rect width="170" height="26" fill="#0891b2" rx="8"/><rect y="16" width="170" height="10" fill="#0891b2"/>
    <text x="10" y="18" fill="#fff" font-size="11.5" font-weight="700">2. Script &amp; Scenes</text>
    <text x="10" y="45" fill="#e2e8f0" font-size="10.2">• script_long prompt</text>
    <text x="10" y="63" fill="#cbd5e1" font-size="10.2">• Default 22 scenes / 15 imgs</text>
    <text x="10" y="81" fill="#cbd5e1" font-size="10.2">• Mins: 8 scenes / 4 imgs</text>
    <text x="10" y="99" fill="#94a3b8" font-size="9.5">• Emotion + pace metadata</text>
    <rect x="10" y="122" width="150" height="22" fill="#0f172a" stroke="#334155" rx="4"/>
    <text x="85" y="137" fill="#38bdf8" font-size="9.5" font-weight="600" text-anchor="middle">Scene Breakdown</text>
  </g>
  <path d="M 398 183 L 416 183" stroke="#06b6d4" stroke-width="2" marker-end="url(#arrow-cyan)"/>

  <g transform="translate(416, 105)">
    <rect width="182" height="156" fill="url(#cardGrad)" stroke="#06b6d4" stroke-width="1.5" rx="8"/>
    <rect width="182" height="26" fill="#0891b2" rx="8"/><rect y="16" width="182" height="10" fill="#0891b2"/>
    <text x="10" y="18" fill="#fff" font-size="11.5" font-weight="700">3. Hybrid Assets + TTS</text>
    <text x="10" y="45" fill="#e2e8f0" font-size="10.2">• PublishReuseService first</text>
    <text x="10" y="63" fill="#cbd5e1" font-size="10.2">• 16:9 stills + silent clips</text>
    <text x="10" y="81" fill="#cbd5e1" font-size="10.2">• XTTS (:8020) else gTTS</text>
    <text x="10" y="99" fill="#94a3b8" font-size="9.5">• --num-scenes / --num-images</text>
    <rect x="10" y="122" width="162" height="22" fill="#0f172a" stroke="#334155" rx="4"/>
    <text x="91" y="137" fill="#34d399" font-size="9.5" font-weight="600" text-anchor="middle">Clips + Stills + WAVs</text>
  </g>
  <path d="M 598 183 L 616 183" stroke="#06b6d4" stroke-width="2" marker-end="url(#arrow-cyan)"/>

  <g transform="translate(616, 105)">
    <rect width="174" height="156" fill="url(#cardGrad)" stroke="#06b6d4" stroke-width="1.5" rx="8"/>
    <rect width="174" height="26" fill="#0891b2" rx="8"/><rect y="16" width="174" height="10" fill="#0891b2"/>
    <text x="10" y="18" fill="#fff" font-size="11.5" font-weight="700">4. Shared Composer</text>
    <text x="10" y="45" fill="#e2e8f0" font-size="10.2">• composer.create_video</text>
    <text x="10" y="63" fill="#cbd5e1" font-size="10.2">• 1920×1080 (16:9)</text>
    <text x="10" y="81" fill="#34d399" font-size="10.2" font-weight="600">• burn_subtitles: false</text>
    <text x="10" y="99" fill="#94a3b8" font-size="9.5">• Ken Burns + music mix</text>
    <rect x="10" y="122" width="154" height="22" fill="#0f172a" stroke="#334155" rx="4"/>
    <text x="87" y="137" fill="#fbbf24" font-size="9.5" font-weight="600" text-anchor="middle">output/long/*.mp4</text>
  </g>
  <path d="M 790 183 L 808 183" stroke="#06b6d4" stroke-width="2" marker-end="url(#arrow-cyan)"/>

  <g transform="translate(808, 105)">
    <rect width="152" height="156" fill="url(#cardGrad)" stroke="#ef4444" stroke-width="1.5" rx="8"/>
    <rect width="152" height="26" fill="#b91c1c" rx="8"/><rect y="16" width="152" height="10" fill="#b91c1c"/>
    <text x="10" y="18" fill="#fff" font-size="11.5" font-weight="700">5. Title &amp; Upload</text>
    <text x="10" y="45" fill="#e2e8f0" font-size="10.2">• Auto YouTube title</text>
    <text x="10" y="63" fill="#cbd5e1" font-size="10.2">• Template fallback</text>
    <text x="10" y="81" fill="#cbd5e1" font-size="10.2">• Niche playlist route</text>
    <text x="10" y="99" fill="#94a3b8" font-size="9.5">• Clear cache &amp; temps</text>
    <rect x="10" y="122" width="132" height="22" fill="#7f1d1d" rx="4"/>
    <text x="76" y="137" fill="#fff" font-size="9.5" font-weight="600" text-anchor="middle">Published 16:9</text>
  </g>

  <g transform="translate(40, 290)">
    <rect width="920" height="268" fill="#1e293b" stroke="#334155" rx="10"/>
    <text x="20" y="30" fill="#f8fafc" font-size="14.5" font-weight="700">Long-Form Design Invariants (long_idea)</text>
    <g transform="translate(20, 48)">
      <rect width="280" height="196" fill="#0f172a" stroke="#06b6d4" rx="6"/>
      <text x="14" y="24" fill="#22d3ee" font-size="12.5" font-weight="600">Product Invariants</text>
      <text x="14" y="48" fill="#cbd5e1" font-size="10.5">• Aspect ratio: 16:9 (1920×1080)</text>
      <text x="14" y="68" fill="#cbd5e1" font-size="10.5">• Burned subtitles: OFF</text>
      <text x="14" y="88" fill="#cbd5e1" font-size="10.5">• Title: youtube_title.py (auto)</text>
      <text x="14" y="108" fill="#cbd5e1" font-size="10.5">• Manual / directed only (no farmer)</text>
      <rect x="14" y="156" width="252" height="24" fill="#0e7490" rx="4"/>
      <text x="140" y="172" fill="#cffafe" font-size="9.5" font-weight="600" text-anchor="middle">YouTube CC handles captions</text>
    </g>
    <g transform="translate(320, 48)">
      <rect width="280" height="196" fill="#0f172a" stroke="#a855f7" rx="6"/>
      <text x="14" y="24" fill="#c084fc" font-size="12.5" font-weight="600">StudioState &amp; CLI Overrides</text>
      <text x="14" y="48" fill="#cbd5e1" font-size="10.5">• active_configurations.long.num_scenes</text>
      <text x="14" y="68" fill="#cbd5e1" font-size="10.5">• active_configurations.long.num_images</text>
      <text x="14" y="88" fill="#cbd5e1" font-size="10.5">• Clips = num_scenes − num_images</text>
      <text x="14" y="108" fill="#cbd5e1" font-size="10.5">• Also startable from PWA /produce</text>
      <rect x="14" y="156" width="252" height="24" fill="#6b21a8" rx="4"/>
      <text x="140" y="172" fill="#f3e8ff" font-size="9.5" font-weight="600" text-anchor="middle">Universal across all channels</text>
    </g>
    <g transform="translate(620, 48)">
      <rect width="280" height="196" fill="#0f172a" stroke="#fbbf24" rx="6"/>
      <text x="14" y="24" fill="#fbbf24" font-size="12.5" font-weight="600">Publish Reuse &amp; Voice</text>
      <text x="14" y="48" fill="#cbd5e1" font-size="10.5">• Exact + similar prompt lookup</text>
      <text x="14" y="68" fill="#cbd5e1" font-size="10.5">• Shares media spine w/ OpenRouter</text>
      <text x="14" y="88" fill="#cbd5e1" font-size="10.5">• Audio shaper pauses &amp; gain mix</text>
      <text x="14" y="108" fill="#cbd5e1" font-size="10.5">• Dynamic per-channel API key</text>
      <rect x="14" y="156" width="252" height="24" fill="#92400e" rx="4"/>
      <text x="140" y="172" fill="#fef3c7" font-size="9.5" font-weight="600" text-anchor="middle">publish_generations only</text>
    </g>
  </g>
"""
    _write_svg(
        "longform_pipeline_flow.svg",
        _svg_shell(
            height=600,
            bg_end="#042f2e",
            border="#115e59",
            title="Long Video Pipeline Flow (long_idea)",
            subtitle="Niche documentary pipeline, 16:9 / 1920×1080, burn_subtitles: false, auto title & hybrid scenes",
            body=body,
        ),
    )


def generate_movie_pipeline_flow_svg(pipelines: dict[str, Any]) -> None:
    m16 = pipelines.get("movie_16x9") or {}
    m9 = pipelines.get("movie_9x16") or {}
    body = f"""
  <g transform="translate(40, 102)">
    <rect width="174" height="162" fill="url(#cardGrad)" stroke="#a855f7" stroke-width="1.5" rx="8" filter="url(#glow)"/>
    <rect width="174" height="26" fill="#7c3aed" rx="8"/><rect y="16" width="174" height="10" fill="#7c3aed"/>
    <text x="10" y="18" fill="#fff" font-size="11.2" font-weight="700">1. Canon &amp; $ Cap</text>
    <text x="10" y="45" fill="#e2e8f0" font-size="9.7">• universes/&lt;id&gt;/ YAML</text>
    <text x="10" y="62" fill="#cbd5e1" font-size="9.7">• movie_pilot_90s (90s)</text>
    <text x="10" y="79" fill="#cbd5e1" font-size="9.7">• movie_16x9 (max {m16.get('max_duration_seconds', 900)}s)</text>
    <text x="10" y="96" fill="#cbd5e1" font-size="9.7">• movie_9x16 (max {m9.get('max_duration_seconds', 300)}s)</text>
    <text x="10" y="113" fill="#fbbf24" font-size="9.5">• Pre-run est vs $20 cap</text>
    <rect x="10" y="130" width="154" height="22" fill="#4c1d95" rx="4"/>
    <text x="87" y="145" fill="#ede9fe" font-size="9.5" font-weight="600" text-anchor="middle">cost_estimator.py</text>
  </g>
  <path d="M 214 183 L 232 183" stroke="#c084fc" stroke-width="2" marker-end="url(#arrow-purple)"/>

  <g transform="translate(232, 102)">
    <rect width="178" height="162" fill="url(#cardGrad)" stroke="#a855f7" stroke-width="1.5" rx="8"/>
    <rect width="178" height="26" fill="#7c3aed" rx="8"/><rect y="16" width="178" height="10" fill="#7c3aed"/>
    <text x="10" y="18" fill="#fff" font-size="11.2" font-weight="700">2. Planning &amp; QC</text>
    <text x="10" y="45" fill="#e2e8f0" font-size="10">• LLM beat sheet (+ stub)</text>
    <text x="10" y="63" fill="#cbd5e1" font-size="10">• shot_list + location_id</text>
    <text x="10" y="81" fill="#cbd5e1" font-size="10">• audit_continuity()</text>
    <text x="10" y="99" fill="#cbd5e1" font-size="10">• run_planning_qc()</text>
    <text x="10" y="114" fill="#94a3b8" font-size="9.5">• screenplay.md exported</text>
    <rect x="10" y="130" width="158" height="22" fill="#0f172a" stroke="#334155" rx="4"/>
    <text x="89" y="145" fill="#c084fc" font-size="9.5" font-weight="600" text-anchor="middle">--review-only stops here</text>
  </g>
  <path d="M 410 183 L 428 183" stroke="#c084fc" stroke-width="2" marker-end="url(#arrow-purple)"/>

  <g transform="translate(428, 102)">
    <rect width="176" height="162" fill="url(#cardGrad)" stroke="#f59e0b" stroke-width="1.5" rx="8"/>
    <rect width="176" height="26" fill="#b45309" rx="8"/><rect y="16" width="176" height="10" fill="#b45309"/>
    <text x="10" y="18" fill="#fff" font-size="11.2" font-weight="700">3. Approval Gates</text>
    <text x="10" y="45" fill="#e2e8f0" font-size="10">• Story (default required)</text>
    <text x="10" y="63" fill="#cbd5e1" font-size="10">• CanonRefs (skip rules)</text>
    <text x="10" y="81" fill="#cbd5e1" font-size="10">• Board (armed in full)</text>
    <text x="10" y="99" fill="#cbd5e1" font-size="10">• Picture (keyframe full)</text>
    <text x="10" y="114" fill="#94a3b8" font-size="9.5">• approvals.json + resume</text>
    <rect x="10" y="130" width="156" height="22" fill="#78350f" rx="4"/>
    <text x="88" y="145" fill="#fef3c7" font-size="9.5" font-weight="600" text-anchor="middle">CLI / API / Cinema PWA</text>
  </g>
  <path d="M 604 183 L 622 183" stroke="#f59e0b" stroke-width="2" marker-end="url(#arrow)"/>

  <g transform="translate(622, 102)">
    <rect width="172" height="162" fill="url(#cardGrad)" stroke="#38bdf8" stroke-width="1.5" rx="8"/>
    <rect width="172" height="26" fill="#0284c7" rx="8"/><rect y="16" width="172" height="10" fill="#0284c7"/>
    <text x="10" y="18" fill="#fff" font-size="11.2" font-weight="700">4. I2V Chain &amp; Lip-Sync</text>
    <text x="10" y="45" fill="#e2e8f0" font-size="9.4">• seedance-1-5-pro silent</text>
    <text x="10" y="62" fill="#cbd5e1" font-size="9.4">• frame_images + last frame</text>
    <text x="10" y="79" fill="#34d399" font-size="9.4">• T4 MuseTalk ($0 locked)</text>
    <text x="10" y="96" fill="#fbbf24" font-size="9.4">• Offline: happywan/omni</text>
    <text x="10" y="113" fill="#94a3b8" font-size="9.4">• HTTP 400 pauses loudly</text>
    <rect x="10" y="130" width="152" height="22" fill="#0c4a6e" rx="4"/>
    <text x="86" y="145" fill="#e0f2fe" font-size="9.5" font-weight="600" text-anchor="middle">hybrid | all_video</text>
  </g>
  <path d="M 794 183 L 812 183" stroke="#38bdf8" stroke-width="2" marker-end="url(#arrow-cyan)"/>

  <g transform="translate(812, 102)">
    <rect width="148" height="162" fill="url(#cardGrad)" stroke="#10b981" stroke-width="1.5" rx="8"/>
    <rect width="148" height="26" fill="#059669" rx="8"/><rect y="16" width="148" height="10" fill="#059669"/>
    <text x="10" y="18" fill="#fff" font-size="11.2" font-weight="700">5. Output &amp; Trace</text>
    <text x="10" y="45" fill="#e2e8f0" font-size="9.5">• output/movies/.../final</text>
    <text x="10" y="62" fill="#cbd5e1" font-size="9.5">• spend_ledger.json</text>
    <text x="10" y="79" fill="#cbd5e1" font-size="9.5">• manifest (lipsync_rpt)</text>
    <text x="10" y="96" fill="#38bdf8" font-size="9.5">• events.jsonl trace</text>
    <text x="10" y="113" fill="#fbbf24" font-size="9.5">• Upload: planned (M3)</text>
    <rect x="10" y="130" width="128" height="22" fill="#064e3b" rx="4"/>
    <text x="74" y="145" fill="#d1fae5" font-size="9.5" font-weight="600" text-anchor="middle">Master QC + Audit</text>
  </g>

  <g transform="translate(40, 290)">
    <rect width="920" height="270" fill="#1e293b" stroke="#334155" rx="10"/>
    <text x="20" y="30" fill="#f8fafc" font-size="14.5" font-weight="700">Plan 3: All-Video I2V Continuity, Lip-Sync Failover &amp; Spend Guard</text>

    <g transform="translate(20, 48)">
      <rect width="280" height="198" fill="#0f172a" stroke="#c084fc" rx="6"/>
      <text x="14" y="24" fill="#c084fc" font-size="12.5" font-weight="600">I2V Chaining &amp; Camera</text>
      <text x="14" y="48" fill="#cbd5e1" font-size="10.2">• /api/v1/videos/models probe</text>
      <text x="14" y="68" fill="#cbd5e1" font-size="10.2">• Same location_id → last frame</text>
      <text x="14" y="88" fill="#34d399" font-size="10.2">• zoom_ratio = 0.0 (NO forced zoom)</text>
      <text x="14" y="108" fill="#94a3b8" font-size="9.8">• Never mixes frame + refs blindly</text>
      <text x="14" y="126" fill="#94a3b8" font-size="9.8">• Dynamic env &gt; state model resolve</text>
      <rect x="14" y="158" width="252" height="24" fill="#581c87" rx="4"/>
      <text x="140" y="174" fill="#f3e8ff" font-size="9.5" font-weight="600" text-anchor="middle">frame_chaining.py + probe</text>
    </g>

    <g transform="translate(320, 48)">
      <rect width="280" height="198" fill="#0f172a" stroke="#fbbf24" rx="6"/>
      <text x="14" y="24" fill="#fbbf24" font-size="12.5" font-weight="600">M8 Voice &amp; Talking Lip-Sync</text>
      <text x="14" y="48" fill="#cbd5e1" font-size="10.2">• Qwen3-TTS VoiceDesign (Apache 2.0)</text>
      <text x="14" y="68" fill="#cbd5e1" font-size="10.2">• Talking close-up/medium ONLY</text>
      <text x="14" y="88" fill="#34d399" font-size="10.2">• Free T4 MuseTalk ($0 exact voice)</text>
      <text x="14" y="108" fill="#fbbf24" font-size="9.8">• 480p: happywan | 720p: gemini-omni</text>
      <text x="14" y="126" fill="#94a3b8" font-size="9.8">• Over cap → lipsync_pending</text>
      <rect x="14" y="158" width="252" height="24" fill="#92400e" rx="4"/>
      <text x="140" y="174" fill="#fef3c7" font-size="9.5" font-weight="600" text-anchor="middle">lipsync_router.py + timbre warn</text>
    </g>

    <g transform="translate(620, 48)">
      <rect width="280" height="198" fill="#0f172a" stroke="#38bdf8" rx="6"/>
      <text x="14" y="24" fill="#38bdf8" font-size="12.5" font-weight="600">Observability &amp; Spend Cap</text>
      <text x="14" y="48" fill="#cbd5e1" font-size="10.2">• Hard $20 cap (spend_ledger.json)</text>
      <text x="14" y="68" fill="#cbd5e1" font-size="10.2">• 5.5% OpenRouter fee included</text>
      <text x="14" y="88" fill="#34d399" font-size="10.2">• events.jsonl (Shorts/Long/Movie)</text>
      <text x="14" y="108" fill="#94a3b8" font-size="9.8">• Secrets &amp; base64 scrubbed</text>
      <text x="14" y="126" fill="#94a3b8" font-size="9.8">• CLI runs trace + PWA drawer</text>
      <rect x="14" y="158" width="252" height="24" fill="#0369a1" rx="4"/>
      <text x="140" y="174" fill="#e0f2fe" font-size="9.5" font-weight="600" text-anchor="middle">run_trace.py (30d retention)</text>
    </g>
  </g>
"""
    _write_svg(
        "movie_pipeline_flow.svg",
        _svg_shell(
            height=600,
            bg_end="#1e1b4b",
            border="#6d28d9",
            title="Movie Pipeline: I2V Chaining, MuseTalk Lip-Sync & $20 Spend Cap",
            subtitle="seedance-1-5-pro silent ($0.01153/s), FFmpeg last-frame chain, MuseTalk/native failover, director camera & events.jsonl tracing",
            body=body,
        ),
    )


def generate_studio_catalog_and_media_svg() -> None:
    body = """
  <!-- LEFT: TWO ISOLATED REUSE INDEXES -->
  <g transform="translate(40, 98)">
    <rect width="450" height="310" fill="url(#cardGrad)" stroke="#fbbf24" stroke-width="1.5" rx="10" filter="url(#glow)"/>
    <rect width="450" height="30" fill="#b45309" rx="10"/><rect y="18" width="450" height="12" fill="#b45309"/>
    <text x="14" y="20" fill="#fff" font-size="13" font-weight="700">Studio Catalog (output/clawupload_studio.db)</text>

    <g transform="translate(14, 42)">
      <rect width="204" height="142" fill="#0f172a" stroke="#f43f5e" rx="6"/>
      <text x="10" y="22" fill="#fb7185" font-size="11.5" font-weight="700">Publish Vertical</text>
      <text x="10" y="42" fill="#e2e8f0" font-size="9.8">PublishReuseService</text>
      <text x="10" y="60" fill="#cbd5e1" font-size="9.5">• publish_runs</text>
      <text x="10" y="76" fill="#cbd5e1" font-size="9.5">• publish_generations</text>
      <text x="10" y="92" fill="#cbd5e1" font-size="9.5">• publish_reuse_events</text>
      <text x="10" y="112" fill="#94a3b8" font-size="9">Exact hash + similar prompt</text>
      <text x="10" y="126" fill="#94a3b8" font-size="9">(cross-channel allowed)</text>
    </g>

    <g transform="translate(232, 42)">
      <rect width="204" height="142" fill="#0f172a" stroke="#a855f7" rx="6"/>
      <text x="10" y="22" fill="#c084fc" font-size="11.5" font-weight="700">Cinema Vertical</text>
      <text x="10" y="42" fill="#e2e8f0" font-size="9.8">CinemaCanonReuseService</text>
      <text x="10" y="60" fill="#cbd5e1" font-size="9.5">• cinema_universes / series</text>
      <text x="10" y="76" fill="#cbd5e1" font-size="9.5">• cinema_runs / episodes</text>
      <text x="10" y="92" fill="#cbd5e1" font-size="9.5">• cinema_generations</text>
      <text x="10" y="112" fill="#94a3b8" font-size="9">mode: cinema_only</text>
      <text x="10" y="126" fill="#94a3b8" font-size="9">(universe_id scoped)</text>
    </g>

    <line x1="225" y1="54" x2="225" y2="178" stroke="#ef4444" stroke-width="2" stroke-dasharray="4,4"/>
    <text x="225" y="198" fill="#f87171" font-size="9.5" font-weight="700" text-anchor="middle">NEVER CROSS-LOOKUP</text>

    <g transform="translate(14, 210)">
      <rect width="422" height="84" fill="#0f172a" stroke="#10b981" rx="6"/>
      <text x="12" y="22" fill="#34d399" font-size="11.5" font-weight="700">Shared Archive Layer (bytes dedup only)</text>
      <text x="12" y="42" fill="#cbd5e1" font-size="10">• media_blobs + blob_origin → output/archive/blobs/{sha[:2]}/{sha}.ext</text>
      <text x="12" y="60" fill="#94a3b8" font-size="9.5">• Public import boundary: from services.studio_catalog.api import …</text>
      <text x="12" y="74" fill="#94a3b8" font-size="9.5">• Backends: sqlite:/// (default) | memory:// (tests) via StudioCatalogPort</text>
    </g>
  </g>

  <!-- RIGHT: ONE MEDIA SPINE -->
  <g transform="translate(510, 98)">
    <rect width="450" height="310" fill="url(#cardGrad)" stroke="#38bdf8" stroke-width="1.5" rx="10" filter="url(#glow)"/>
    <rect width="450" height="30" fill="#0284c7" rx="10"/><rect y="18" width="450" height="12" fill="#0284c7"/>
    <text x="14" y="20" fill="#fff" font-size="13" font-weight="700">One Media Spine (app/services/studio_media)</text>

    <g transform="translate(14, 42)">
      <rect width="422" height="62" fill="#0f172a" stroke="#334155" rx="6"/>
      <text x="12" y="22" fill="#e2e8f0" font-size="11" font-weight="700">Callers (no duplicate harness adapters)</text>
      <text x="12" y="40" fill="#cbd5e1" font-size="10">• Shorts / Long → scene_builder → image_generator / openrouter_video_generator</text>
      <text x="12" y="54" fill="#c084fc" font-size="10">• Movie → ProductionDirector → resolve_visual_backend()</text>
    </g>

    <g transform="translate(14, 118)">
      <rect width="134" height="106" fill="#0f172a" stroke="#38bdf8" rx="6"/>
      <text x="10" y="22" fill="#38bdf8" font-size="11" font-weight="700">openrouter</text>
      <text x="10" y="40" fill="#cbd5e1" font-size="9.5">lite mode (default)</text>
      <text x="10" y="57" fill="#94a3b8" font-size="9">Stills w/ ref bytes</text>
      <text x="10" y="72" fill="#94a3b8" font-size="9">+ silent video clips</text>
      <text x="10" y="88" fill="#34d399" font-size="9">Dynamic env key</text>

      <rect x="144" width="134" height="106" fill="#0f172a" stroke="#94a3b8" rx="6"/>
      <text x="154" y="22" fill="#e2e8f0" font-size="11" font-weight="700">placeholder</text>
      <text x="154" y="40" fill="#cbd5e1" font-size="9.5">offline / default</text>
      <text x="154" y="57" fill="#94a3b8" font-size="9">PIL frame stubs</text>
      <text x="154" y="72" fill="#94a3b8" font-size="9">Zero API spend</text>
      <text x="154" y="88" fill="#fbbf24" font-size="9">Planning &amp; tests</text>

      <rect x="288" width="134" height="106" fill="#0f172a" stroke="#a855f7" rx="6"/>
      <text x="298" y="22" fill="#c084fc" font-size="11" font-weight="700">comfyui</text>
      <text x="298" y="40" fill="#cbd5e1" font-size="9.5">full mode (Tailscale)</text>
      <text x="298" y="57" fill="#94a3b8" font-size="9">HTTP queue stills</text>
      <text x="298" y="72" fill="#94a3b8" font-size="9">COMFYUI_BASE_URL</text>
      <text x="298" y="88" fill="#fbbf24" font-size="9">Clip workflow TODO</text>
    </g>

    <g transform="translate(14, 238)">
      <rect width="422" height="56" fill="#0f172a" stroke="#ef4444" stroke-dasharray="4,3" rx="6"/>
      <text x="12" y="22" fill="#f87171" font-size="10.5" font-weight="700">Explicitly Removed / Out of Scope</text>
      <text x="12" y="40" fill="#94a3b8" font-size="9.8">Runway and Veo stubs removed (commit 734972e) · No third-party skill packs in app/</text>
    </g>
  </g>

  <!-- BOTTOM: LAYERING & FITNESS SENSORS -->
  <g transform="translate(40, 428)">
    <rect width="920" height="148" fill="#1e293b" stroke="#10b981" rx="10"/>
    <text x="18" y="28" fill="#34d399" font-size="13.5" font-weight="700">Automated Boundary Enforcement (bash harness/verify.sh — 7 Fitness Sensors)</text>
    <g transform="translate(18, 44)" font-size="10.2">
      <rect width="212" height="84" fill="#0f172a" stroke="#334155" rx="6"/>
      <text x="12" y="22" fill="#38bdf8" font-weight="700">architecture_fitness.py</text>
      <text x="12" y="42" fill="#cbd5e1">cli/api/sched → pipelines</text>
      <text x="12" y="58" fill="#cbd5e1">→ services → core/utils</text>
      <text x="12" y="74" fill="#94a3b8">No upward imports</text>

      <rect x="224" width="212" height="84" fill="#0f172a" stroke="#334155" rx="6"/>
      <text x="236" y="22" fill="#fbbf24" font-weight="700">catalog_fitness.py</text>
      <text x="236" y="42" fill="#cbd5e1">External packages import</text>
      <text x="236" y="58" fill="#cbd5e1">services.studio_catalog.api</text>
      <text x="236" y="74" fill="#94a3b8">Never internal repos</text>

      <rect x="448" width="212" height="84" fill="#0f172a" stroke="#334155" rx="6"/>
      <text x="460" y="22" fill="#c084fc" font-weight="700">canon &amp; pairing sensors</text>
      <text x="460" y="42" fill="#cbd5e1">canon_yaml_fitness.py</text>
      <text x="460" y="58" fill="#cbd5e1">episode_standards_fitness</text>
      <text x="460" y="74" fill="#cbd5e1">pairing_fitness.py</text>

      <rect x="672" width="212" height="84" fill="#0f172a" stroke="#334155" rx="6"/>
      <text x="684" y="22" fill="#34d399" font-weight="700">UI &amp; Static Gate</text>
      <text x="684" y="42" fill="#cbd5e1">token_fitness · client_fitness</text>
      <text x="684" y="58" fill="#cbd5e1">Ruff · MyPy · tsc --noEmit</text>
      <text x="684" y="74" fill="#94a3b8">PyTest + CLI smoke (strict)</text>
    </g>
  </g>
"""
    _write_svg(
        "studio_catalog_and_media.svg",
        _svg_shell(
            height=600,
            bg_end="#1e293b",
            border="#b45309",
            title="Studio Catalog Reuse & Shared studio_media Spine",
            subtitle="Vertical-local reuse indexes, single api.py import boundary, unified visual backends & harness sensors",
            body=body,
        ),
    )


def generate_ai_storytelling_matrix_svg(models_cfg: dict[str, Any]) -> None:
    img_default = (models_cfg.get("defaults") or {}).get("image_model") or "sourceful/riverflow-v2-fast"
    vid_default = (models_cfg.get("defaults") or {}).get("video_model") or "bytedance/seedance-1-5-pro"
    body = f"""
  <g transform="translate(40, 98)">
    <rect width="440" height="466" fill="url(#cardGrad)" stroke="#8b5cf6" stroke-width="1.5" rx="10" filter="url(#glow)"/>
    <rect width="440" height="30" fill="#7c3aed" rx="10"/><rect y="18" width="440" height="12" fill="#7c3aed"/>
    <text x="14" y="20" fill="#fff" font-size="13.5" font-weight="700">Runtime Prompts (app/configs/prompts.yaml)</text>
    <g transform="translate(14, 42)" font-size="10.5">
      <rect width="412" height="92" fill="#0f172a" stroke="#334155" rx="6"/>
      <text x="12" y="21" fill="#c084fc" font-weight="600">1. Publish Prompts (Shorts &amp; Long)</text>
      <text x="12" y="40" fill="#94a3b8">• script_short_idea — tight hook, spoken narration only</text>
      <text x="12" y="57" fill="#94a3b8">• script_long + topic_generator — documentary arcs</text>
      <text x="12" y="74" fill="#94a3b8">• youtube_title.py — grounded title w/ template fallback</text>

      <rect y="102" width="412" height="92" fill="#0f172a" stroke="#334155" rx="6"/>
      <text x="12" y="123" fill="#c084fc" font-weight="600">2. Cinema Prompts (Movie / Universe)</text>
      <text x="12" y="142" fill="#94a3b8">• cinema_beat_sheet — JSON acts + scene schema validation</text>
      <text x="12" y="159" fill="#94a3b8">• cinema_cinematography — lens, movement, lighting cues</text>
      <text x="12" y="176" fill="#94a3b8">• CLAWUPLOAD_CINEMA_BEAT_STUB=1 forces offline stub</text>

      <rect y="204" width="412" height="90" fill="#0f172a" stroke="#334155" rx="6"/>
      <text x="12" y="225" fill="#c084fc" font-weight="600">3. Human Steering &amp; Briefs</text>
      <text x="12" y="244" fill="#94a3b8">• --prompt-override injects custom direction (Shorts/Long)</text>
      <text x="12" y="261" fill="#94a3b8">• --brief / --brief-file → brief_compiler → ProductionSpec</text>
      <text x="12" y="278" fill="#94a3b8">• Exports screenplay.md for Story approval review</text>

      <rect y="304" width="412" height="106" fill="#0f172a" stroke="#ec4899" rx="6"/>
      <text x="12" y="325" fill="#f472b6" font-weight="600">4. OpenRouter Model Routing (env-overridable)</text>
      <text x="12" y="344" fill="#cbd5e1">• Script: OPENROUTER_SCRIPT_MODEL (nemotron-3-nano free)</text>
      <text x="12" y="361" fill="#cbd5e1">• Image:  {_esc(img_default)}</text>
      <text x="12" y="378" fill="#cbd5e1">• Video:  {_esc(vid_default)}</text>
      <text x="12" y="395" fill="#34d399" font-size="9.8">• Key read dynamically per call (safe channel switching)</text>
    </g>
  </g>

  <path d="M 480 330 L 520 330" stroke="#ec4899" stroke-width="2" marker-end="url(#arrow-pink)"/>

  <g transform="translate(520, 98)">
    <rect width="440" height="466" fill="url(#cardGrad)" stroke="#ec4899" stroke-width="1.5" rx="10" filter="url(#glow)"/>
    <rect width="440" height="30" fill="#db2777" rx="10"/><rect y="18" width="440" height="12" fill="#db2777"/>
    <text x="14" y="20" fill="#fff" font-size="13.5" font-weight="700">Emotional Pacing &amp; Audio Shaper</text>

    <g transform="translate(14, 42)">
      <rect width="412" height="150" fill="#090d16" stroke="#1e293b" rx="6"/>
      <text x="14" y="22" fill="#38bdf8" font-size="11" font-weight="600">Scene-Level Emotional Pacing Curve</text>
      <line x1="40" y1="120" x2="380" y2="120" stroke="#334155" stroke-width="1"/>
      <line x1="40" y1="35" x2="40" y2="120" stroke="#334155" stroke-width="1"/>
      <text x="8" y="42" fill="#64748b" font-size="9">High</text>
      <text x="8" y="115" fill="#64748b" font-size="9">Calm</text>
      <text x="40" y="136" fill="#64748b" font-size="9">Hook</text>
      <text x="180" y="136" fill="#64748b" font-size="9">Act II Build</text>
      <text x="325" y="136" fill="#64748b" font-size="9">Resolution</text>
      <path d="M 40 45 Q 110 115 180 80 T 320 40 L 380 90" fill="none" stroke="#ec4899" stroke-width="3"/>
      <circle cx="40" cy="45" r="4" fill="#f43f5e"/>
      <circle cx="180" cy="80" r="4" fill="#c084fc"/>
      <circle cx="320" cy="40" r="4" fill="#ec4899"/>
    </g>

    <g transform="translate(14, 206)" font-size="10.5">
      <rect width="412" height="244" fill="#0f172a" stroke="#334155" rx="6"/>
      <text x="14" y="24" fill="#f8fafc" font-size="12.5" font-weight="600">Audio Shaper &amp; Voice Rules</text>
      <text x="14" y="50" fill="#38bdf8" font-weight="600">• Remote XTTS v2 (Tailscale) / gTTS fallback</text>
      <text x="26" y="68" fill="#cbd5e1">Never blocks pipeline when laptop XTTS is offline.</text>
      <text x="14" y="96" fill="#38bdf8" font-weight="600">• Emotion &amp; Pace Modifiers</text>
      <text x="26" y="114" fill="#cbd5e1">calm / intense / mysterious / reflective / neutral shaping.</text>
      <text x="14" y="142" fill="#38bdf8" font-weight="600">• Background Music Bed Enforcement</text>
      <text x="26" y="160" fill="#cbd5e1">CLI/env/state toggle; explicit path must live under assets/music/.</text>
      <text x="14" y="188" fill="#38bdf8" font-weight="600">• Per-Run Voice Cache (output/voice_cache/)</text>
      <text x="26" y="206" fill="#cbd5e1">Reuses segments on resume; purged after successful upload.</text>
    </g>
  </g>
"""
    _write_svg(
        "ai_storytelling_matrix.svg",
        _svg_shell(
            height=600,
            bg_end="#311b92",
            border="#4c1d95",
            title="AI Storytelling, Prompt Routing & Audio Shaping Matrix",
            subtitle="prompts.yaml templates, OpenRouter model routing, cinema beat sheet stub & XTTS/gTTS shaping",
            body=body,
        ),
    )


def generate_pipeline_execution_lifecycle_svg() -> None:
    body = """
  <!-- TOP: PUBLISH LIFECYCLE -->
  <g transform="translate(40, 100)">
    <text x="0" y="0" fill="#34d399" font-size="12" font-weight="700">Publish Lifecycle (Shorts &amp; Long) — Resumable via temp/run_state.json</text>
    <g transform="translate(0, 12)">
      <rect width="166" height="92" fill="url(#cardGrad)" stroke="#10b981" stroke-width="1.4" rx="8"/>
      <text x="10" y="22" fill="#34d399" font-size="11" font-weight="700">1. INIT &amp; TOPIC</text>
      <text x="10" y="42" fill="#cbd5e1" font-size="9.5">• Resolve channel/niche</text>
      <text x="10" y="57" fill="#cbd5e1" font-size="9.5">• Check OAuth &amp; keys</text>
      <text x="10" y="72" fill="#94a3b8" font-size="9">• topic_selected stage</text>

      <path d="M 166 46 L 188 46" stroke="#10b981" stroke-width="2" marker-end="url(#arrow-green)"/>

      <rect x="188" width="166" height="92" fill="url(#cardGrad)" stroke="#10b981" stroke-width="1.4" rx="8"/>
      <text x="198" y="22" fill="#34d399" font-size="11" font-weight="700">2. SCRIPT &amp; SCENES</text>
      <text x="198" y="42" fill="#cbd5e1" font-size="9.5">• OpenRouter LLM write</text>
      <text x="198" y="57" fill="#cbd5e1" font-size="9.5">• build_scenes()</text>
      <text x="198" y="72" fill="#94a3b8" font-size="9">• script_generated stage</text>

      <path d="M 354 46 L 376 46" stroke="#10b981" stroke-width="2" marker-end="url(#arrow-green)"/>

      <rect x="376" width="172" height="92" fill="url(#cardGrad)" stroke="#10b981" stroke-width="1.4" rx="8"/>
      <text x="386" y="22" fill="#34d399" font-size="11" font-weight="700">3. REUSE / SYNTH</text>
      <text x="386" y="42" fill="#cbd5e1" font-size="9.5">• PublishReuseService</text>
      <text x="386" y="57" fill="#cbd5e1" font-size="9.5">• Stills/clips + TTS</text>
      <text x="386" y="72" fill="#94a3b8" font-size="9">• output/voice_cache/</text>

      <path d="M 548 46 L 570 46" stroke="#10b981" stroke-width="2" marker-end="url(#arrow-green)"/>

      <rect x="570" width="166" height="92" fill="url(#cardGrad)" stroke="#10b981" stroke-width="1.4" rx="8"/>
      <text x="580" y="22" fill="#34d399" font-size="11" font-weight="700">4. COMPOSE</text>
      <text x="580" y="42" fill="#cbd5e1" font-size="9.5">• composer.create_video</text>
      <text x="580" y="57" fill="#cbd5e1" font-size="9.5">• Subs: Shorts ON only</text>
      <text x="580" y="72" fill="#94a3b8" font-size="9">• video_created stage</text>

      <path d="M 736 46 L 758 46" stroke="#ef4444" stroke-width="2" marker-end="url(#arrow-pink)"/>

      <rect x="758" width="162" height="92" fill="url(#cardGrad)" stroke="#ef4444" stroke-width="1.4" rx="8"/>
      <text x="768" y="22" fill="#f87171" font-size="11" font-weight="700">5. UPLOAD &amp; PURGE</text>
      <text x="768" y="42" fill="#cbd5e1" font-size="9.5">• Strict _&lt;CH&gt; OAuth</text>
      <text x="768" y="57" fill="#cbd5e1" font-size="9.5">• mark_topic_processed</text>
      <text x="768" y="72" fill="#34d399" font-size="9">• Clear ckpt + voice_cache</text>
    </g>
  </g>

  <!-- MIDDLE: CINEMA APPROVAL LIFECYCLE -->
  <g transform="translate(40, 224)">
    <text x="0" y="0" fill="#c084fc" font-size="12" font-weight="700">Cinema Lifecycle (MoviePipeline + ProductionDirector) — approvals.json &amp; movie resume</text>
    <g transform="translate(0, 12)">
      <rect width="174" height="76" fill="url(#cardGrad)" stroke="#a855f7" rx="8"/>
      <text x="10" y="22" fill="#c084fc" font-size="10.5" font-weight="700">PLANNING + QC</text>
      <text x="10" y="40" fill="#cbd5e1" font-size="9.5">beat_sheet / shot_list</text>
      <text x="10" y="55" fill="#94a3b8" font-size="9">screenplay.md · qc_report</text>

      <path d="M 174 38 L 196 38" stroke="#c084fc" stroke-width="2" marker-end="url(#arrow-purple)"/>

      <rect x="196" width="332" height="76" fill="url(#cardGrad)" stroke="#f59e0b" rx="8"/>
      <text x="206" y="22" fill="#fbbf24" font-size="10.5" font-weight="700">BLOCKED AT APPROVAL GATES (approvals.json)</text>
      <text x="206" y="42" fill="#e2e8f0" font-size="9.8">Story  →  CanonRefs (skip rules)  →  Board (full)  →  Picture (full)</text>
      <text x="206" y="58" fill="#94a3b8" font-size="9">Approve via CLI movie approve / API / Cinema PWA, then resume</text>

      <path d="M 528 38 L 550 38" stroke="#38bdf8" stroke-width="2" marker-end="url(#arrow-cyan)"/>

      <rect x="550" width="180" height="76" fill="url(#cardGrad)" stroke="#38bdf8" rx="8"/>
      <text x="560" y="22" fill="#38bdf8" font-size="10.5" font-weight="700">RENDER + REPAIR</text>
      <text x="560" y="40" fill="#cbd5e1" font-size="9.5">studio_media + cinema_only</text>
      <text x="560" y="55" fill="#94a3b8" font-size="9">run_master_qc + repair</text>

      <path d="M 730 38 L 752 38" stroke="#10b981" stroke-width="2" marker-end="url(#arrow-green)"/>

      <rect x="752" width="168" height="76" fill="url(#cardGrad)" stroke="#10b981" rx="8"/>
      <text x="762" y="22" fill="#34d399" font-size="10.5" font-weight="700">LOCAL MASTER</text>
      <text x="762" y="40" fill="#cbd5e1" font-size="9.5">final.mp4 + manifest</text>
      <text x="762" y="55" fill="#fbbf24" font-size="9">Upload pending (M3)</text>
    </g>
  </g>

  <!-- BOTTOM: RECOVERY, PERSISTENCE & CLEANUP -->
  <g transform="translate(40, 336)">
    <rect width="920" height="226" fill="#1e293b" stroke="#334155" rx="10"/>
    <text x="20" y="28" fill="#f8fafc" font-size="14" font-weight="700">Recovery, Persistence &amp; Post-Success Cleanup (Actual Behavior)</text>
    <g transform="translate(20, 44)" font-size="10.2">
      <rect width="280" height="162" fill="#0f172a" stroke="#ef4444" rx="6"/>
      <text x="14" y="24" fill="#f87171" font-weight="700">Error Recovery &amp; Resume</text>
      <text x="14" y="46" fill="#cbd5e1">• OpenRouter retry (backoff)</text>
      <text x="14" y="64" fill="#cbd5e1">• XTTS offline → gTTS CPU fallback</text>
      <text x="14" y="82" fill="#cbd5e1">• Upload failure keeps checkpoint</text>
      <text x="14" y="100" fill="#94a3b8">  (temp/run_state.json) + mp4 in</text>
      <text x="14" y="116" fill="#94a3b8">  output/shorts/ or output/long/</text>
      <text x="14" y="138" fill="#34d399">• Re-run resumes from last stage</text>

      <rect x="300" width="280" height="162" fill="#0f172a" stroke="#38bdf8" rx="6"/>
      <text x="314" y="24" fill="#38bdf8" font-weight="700">Catalog &amp; Control Run State</text>
      <text x="314" y="46" fill="#cbd5e1">• output/clawupload_studio.db</text>
      <text x="314" y="64" fill="#cbd5e1">  (on_gen ingest + reuse events)</text>
      <text x="314" y="82" fill="#cbd5e1">• output/control_runs.json</text>
      <text x="314" y="100" fill="#94a3b8">  (persisted Control API run dock)</text>
      <text x="314" y="118" fill="#cbd5e1">• output/studio_state.json</text>
      <text x="314" y="138" fill="#34d399">• Refresh token saved only on refresh</text>

      <rect x="600" width="280" height="162" fill="#0f172a" stroke="#10b981" rx="6"/>
      <text x="614" y="24" fill="#34d399" font-weight="700">finalize_successful_run()</text>
      <text x="614" y="46" fill="#cbd5e1">• Clears temp/run_state.json</text>
      <text x="614" y="64" fill="#cbd5e1">• Clears output/voice_cache/</text>
      <text x="614" y="82" fill="#cbd5e1">• Clears pipeline temp media</text>
      <text x="614" y="100" fill="#94a3b8">  (prevents stale scene-index reuse)</text>
      <text x="614" y="122" fill="#fbbf24">• Archive blobs kept permanently in</text>
      <text x="614" y="138" fill="#fbbf24">  output/archive/blobs/</text>
    </g>
  </g>
"""
    _write_svg(
        "pipeline_execution_lifecycle.svg",
        _svg_shell(
            height=600,
            bg_end="#1e293b",
            border="#047857",
            title="Pipeline Execution Lifecycle & State Machine",
            subtitle="Publish checkpoint/cleanup, Cinema approval gates (Story/CanonRefs/Board/Picture) & catalog persistence",
            body=body,
        ),
    )


def generate_distributed_gpu_topology_svg() -> None:
    body = """
  <!-- NODE 1: PHONE / DESKTOP -->
  <g transform="translate(40, 112)">
    <rect width="235" height="408" fill="url(#cardGrad)" stroke="#06b6d4" stroke-width="1.5" rx="10" filter="url(#glow)"/>
    <rect width="235" height="30" fill="#0891b2" rx="10"/><rect y="18" width="235" height="12" fill="#0891b2"/>
    <text x="14" y="20" fill="#fff" font-size="12.5" font-weight="700">Node 1: Phone / Desktop</text>
    <g transform="translate(14, 46)" font-size="10.2">
      <rect width="207" height="114" fill="#0f172a" stroke="#334155" rx="6"/>
      <text x="12" y="22" fill="#22d3ee" font-weight="700">Unified PWA (client/dist)</text>
      <text x="12" y="42" fill="#cbd5e1">• Vite + React + TypeScript</text>
      <text x="12" y="59" fill="#cbd5e1">• Served at /app/ by VPS API</text>
      <text x="12" y="76" fill="#cbd5e1">• Add to Home Screen (no store)</text>
      <text x="12" y="93" fill="#94a3b8">• Bearer stored in localStorage</text>

      <rect y="128" width="207" height="104" fill="#0f172a" stroke="#334155" rx="6"/>
      <text x="12" y="150" fill="#38bdf8" font-weight="700">Operator Jobs (No CLI)</text>
      <text x="12" y="170" fill="#cbd5e1">• Home readiness + run dock</text>
      <text x="12" y="187" fill="#cbd5e1">• Topics CRUD · Produce</text>
      <text x="12" y="204" fill="#cbd5e1">• Setup · Secrets (channel OAuth)</text>
      <text x="12" y="221" fill="#cbd5e1">• Cinema brief &amp; approvals</text>

      <rect y="246" width="207" height="96" fill="#0f172a" stroke="#10b981" rx="6"/>
      <text x="12" y="268" fill="#34d399" font-weight="700">Private Access Only</text>
      <text x="12" y="288" fill="#cbd5e1">• Tailscale MagicDNS URL</text>
      <text x="12" y="305" fill="#94a3b8">• No public domain required</text>
      <text x="12" y="322" fill="#94a3b8">• No raw secrets on GET</text>
    </g>
  </g>

  <path d="M 275 300 L 325 300" stroke="#38bdf8" stroke-width="2.5" stroke-dasharray="5,4" marker-end="url(#arrow-cyan)"/>
  <text x="300" y="288" fill="#38bdf8" font-size="9" font-weight="600" text-anchor="middle">Tailscale</text>
  <text x="300" y="318" fill="#94a3b8" font-size="8.5" text-anchor="middle">Bearer</text>

  <!-- NODE 2: VPS STUDIO -->
  <g transform="translate(325, 112)">
    <rect width="340" height="408" fill="url(#cardGrad)" stroke="#3b82f6" stroke-width="1.8" rx="10" filter="url(#glow)"/>
    <rect width="340" height="30" fill="#2563eb" rx="10"/><rect y="18" width="340" height="12" fill="#2563eb"/>
    <text x="14" y="20" fill="#fff" font-size="12.5" font-weight="700">Node 2: VPS Studio (Docker Compose — CPU)</text>
    <g transform="translate(14, 46)" font-size="10.2">
      <rect width="312" height="106" fill="#0f172a" stroke="#3b82f6" rx="6"/>
      <text x="12" y="22" fill="#60a5fa" font-weight="700">control_api (:8080, Tailnet only)</text>
      <text x="12" y="42" fill="#cbd5e1">• FastAPI /v1/* + static client/dist (/app/)</text>
      <text x="12" y="59" fill="#cbd5e1">• Async Shorts/Long/Movie runs</text>
      <text x="12" y="76" fill="#94a3b8">• Mounts: output, topics, universes,</text>
      <text x="12" y="92" fill="#94a3b8">  assets/music, temp, logs, compute_hub</text>

      <rect y="118" width="312" height="82" fill="#0f172a" stroke="#334155" rx="6"/>
      <text x="12" y="140" fill="#c084fc" font-weight="700">redis + worker + scheduler + clawupload</text>
      <text x="12" y="160" fill="#cbd5e1">• APScheduler Shorts farmer (opt-in)</text>
      <text x="12" y="177" fill="#94a3b8">• MoviePy/FFmpeg render + YouTube upload</text>

      <rect y="212" width="312" height="130" fill="#0f172a" stroke="#fbbf24" rx="6"/>
      <text x="12" y="234" fill="#fbbf24" font-weight="700">Persisted Volumes (gitignored runtime data)</text>
      <text x="12" y="254" fill="#cbd5e1">• output/clawupload_studio.db + archive/blobs/</text>
      <text x="12" y="271" fill="#cbd5e1">• output/channels/&lt;CH&gt;/ (keys &amp; tokens)</text>
      <text x="12" y="288" fill="#cbd5e1">• output/studio_state.json + control_runs.json</text>
      <text x="12" y="305" fill="#94a3b8">• output/scheduler_heartbeat.json + playlist_cache</text>
      <text x="12" y="322" fill="#34d399">• Built-in gTTS CPU fallback (zero GPU needed)</text>
    </g>
  </g>

  <path d="M 665 250 L 715 250" stroke="#10b981" stroke-width="2.5" stroke-dasharray="5,4" marker-end="url(#arrow-green)"/>
  <path d="M 715 360 L 665 360" stroke="#a855f7" stroke-width="2.5" stroke-dasharray="5,4" marker-end="url(#arrow-purple)"/>
  <text x="690" y="238" fill="#34d399" font-size="9" font-weight="600" text-anchor="middle">rclone</text>
  <text x="690" y="382" fill="#c084fc" font-size="8.5" text-anchor="middle">Outputs</text>

  <!-- NODE 3: ON-DEMAND COLAB GPU HUB + OPENROUTER FALLBACK -->
  <g transform="translate(715, 112)">
    <rect width="245" height="408" fill="url(#cardGrad)" stroke="#a855f7" stroke-width="1.5" rx="10" filter="url(#glow)"/>
    <rect width="245" height="30" fill="#7c3aed" rx="10"/><rect y="18" width="245" height="12" fill="#7c3aed"/>
    <text x="14" y="20" fill="#fff" font-size="12" font-weight="700">Compute: Colab Hub → OpenRouter</text>
    <g transform="translate(14, 46)" font-size="10.0">
      <rect width="217" height="162" fill="#0f172a" stroke="#10b981" rx="6"/>
      <text x="12" y="21" fill="#34d399" font-weight="700">Tier 1: Colab Hub (Zero Tunnel)</text>
      <text x="12" y="39" fill="#cbd5e1">• route.{llm,image,video,voice}</text>
      <text x="12" y="55" fill="#cbd5e1">• free_t4 (15GB): stage-batched</text>
      <text x="12" y="70" fill="#94a3b8">  qwen3:8b | SDXL | Qwen3-TTS</text>
      <text x="12" y="86" fill="#cbd5e1">• free_tpu_v5e1: llm_batch only</text>
      <text x="12" y="101" fill="#94a3b8">  media → defer_to_t4 | openrouter</text>
      <text x="12" y="117" fill="#cbd5e1">• pro_l4/a100: FLUX | Wan 14B</text>
      <text x="12" y="133" fill="#94a3b8">• inputs/ refs · 30s hb · STOP</text>
      <text x="12" y="149" fill="#34d399">• No orphan jobs offline</text>

      <rect y="174" width="217" height="94" fill="#0f172a" stroke="#38bdf8" rx="6"/>
      <text x="12" y="195" fill="#38bdf8" font-weight="700">Tier 2: Budget OpenRouter</text>
      <text x="12" y="214" fill="#cbd5e1">• Offline / route=off / fail →</text>
      <text x="12" y="230" fill="#cbd5e1">  OpenRouter budget defaults</text>
      <text x="12" y="246" fill="#cbd5e1">• Voice: gTTS CPU fallback</text>
      <text x="12" y="261" fill="#94a3b8">• Tier 3: Placeholder stills</text>

      <rect y="280" width="217" height="62" fill="#0f172a" stroke="#334155" stroke-dasharray="4,3" rx="6"/>
      <text x="12" y="301" fill="#e2e8f0" font-weight="700">Precedence &amp; Safety</text>
      <text x="12" y="318" fill="#94a3b8">• env &gt; StudioState &gt; default</text>
      <text x="12" y="333" fill="#94a3b8">• Excludes models/** · No secrets</text>
    </g>
  </g>
  <text x="500" y="556" fill="#94a3b8" font-size="11" text-anchor="middle">Zero local AI models by default · No public tunnels · Secrets stay strictly on VPS</text>
"""
    _write_svg(
        "distributed_gpu_topology.svg",
        _svg_shell(
            height=600,
            bg_end="#111827",
            border="#334155",
            title="Deployment Topology — Dual-Budget Colab Hub + OpenRouter",
            subtitle="Phone/Desktop PWA ↔ CPU VPS (Docker + rclone) ↔ Free T4/TPU or Pro L4/A100 ↔ OpenRouter budget failover",
            body=body,
        ),
    )


def generate_assets_and_media_routing_svg(music_categories: list[str]) -> None:
    cats = music_categories or ["general", "philosophy", "techy"]
    cols = 5
    box_w = 170
    box_h = 38
    gap_x = 12
    gap_y = 10
    folder_cells = []
    for idx, name in enumerate(cats[:15]):
        r, c = divmod(idx, cols)
        x = 16 + c * (box_w + gap_x)
        y = 46 + r * (box_h + gap_y)
        folder_cells.append(
            f'<rect x="{x}" y="{y}" width="{box_w}" height="{box_h}" fill="#0f172a" stroke="#334155" rx="5"/>'
            f'<rect x="{x + 8}" y="{y + 11}" width="18" height="15" fill="#059669" rx="2"/>'
            f'<text x="{x + 34}" y="{y + 23}" fill="#34d399" font-size="11" font-weight="600">{_esc(name)}</text>'
        )
    rows_used = (min(len(cats), 15) + cols - 1) // cols
    panel_h = 56 + rows_used * (box_h + gap_y)

    svg_files = sorted(
        [
            "system_overview.svg",
            "control_plane_and_state.svg",
            "shorts_pipeline_flow.svg",
            "longform_pipeline_flow.svg",
            "movie_pipeline_flow.svg",
            "studio_catalog_and_media.svg",
            "ai_storytelling_matrix.svg",
            "pipeline_execution_lifecycle.svg",
            "distributed_gpu_topology.svg",
            "assets_and_media_routing.svg",
        ]
    )
    svg_list_lines = "\n".join(
        f'      <text x="12" y="{44 + i * 16}" fill="#cbd5e1" font-size="9.8">• {_esc(name)}</text>'
        for i, name in enumerate(svg_files)
    )
    universes = ", ".join(get_universes()) or "_example"
    topic_chs = ", ".join(get_topic_channels()) or "TOPICSDIGEST"
    bottom_y = 96 + panel_h + 18
    body = f"""
  <g transform="translate(40, 96)">
    <rect width="920" height="{panel_h}" fill="url(#cardGrad)" stroke="#10b981" stroke-width="1.5" rx="10" filter="url(#glow)"/>
    <rect width="920" height="30" fill="#059669" rx="10"/><rect y="18" width="920" height="12" fill="#059669"/>
    <text x="16" y="20" fill="#fff" font-size="13" font-weight="700">assets/music/ Live Taxonomy ({len(cats)} categories discovered by sync_diagrams.py)</text>
    {"".join(folder_cells)}
  </g>

  <g transform="translate(40, {bottom_y})">
    <rect width="286" height="260" fill="url(#cardGrad)" stroke="#38bdf8" rx="8"/>
    <text x="12" y="24" fill="#38bdf8" font-size="12.5" font-weight="700">Inputs &amp; Canon Storage</text>
    <text x="12" y="48" fill="#e2e8f0" font-size="10.2" font-weight="600">topics/</text>
    <text x="12" y="65" fill="#94a3b8" font-size="9.8">• shorts_&lt;CH&gt;.txt ({_esc(topic_chs)})</text>
    <text x="12" y="92" fill="#e2e8f0" font-size="10.2" font-weight="600">universes/</text>
    <text x="12" y="109" fill="#94a3b8" font-size="9.8">• {_esc(universes)} (YAML + refs/)</text>
    <text x="12" y="136" fill="#e2e8f0" font-size="10.2" font-weight="600">voices/</text>
    <text x="12" y="153" fill="#94a3b8" font-size="9.8">• Speaker WAVs (mounted :ro)</text>
    <text x="12" y="180" fill="#e2e8f0" font-size="10.2" font-weight="600">app/configs/</text>
    <text x="12" y="197" fill="#94a3b8" font-size="9.8">• playlists, pipelines, prompts,</text>
    <text x="12" y="212" fill="#94a3b8" font-size="9.8">  styles, model_capabilities YAML</text>

    <g transform="translate(306, 0)">
      <rect width="288" height="260" fill="url(#cardGrad)" stroke="#fbbf24" rx="8"/>
      <text x="12" y="24" fill="#fbbf24" font-size="12.5" font-weight="700">Synced SVGs (assets/svg_files/)</text>
{svg_list_lines}
      <text x="12" y="228" fill="#fbbf24" font-size="9.5">Viewer: docs/architecture_viewer.html</text>
      <text x="12" y="244" fill="#94a3b8" font-size="9.2">Sync: ./run.sh diagrams sync</text>
    </g>

    <g transform="translate(614, 0)">
      <rect width="306" height="260" fill="url(#cardGrad)" stroke="#f43f5e" rx="8"/>
      <text x="12" y="24" fill="#f43f5e" font-size="12.5" font-weight="700">Runtime Output (output/ — gitignored)</text>
      <text x="12" y="48" fill="#cbd5e1" font-size="9.8">• output/channels/&lt;CH&gt;/ (client, token, key)</text>
      <text x="12" y="66" fill="#cbd5e1" font-size="9.8">• output/clawupload_studio.db</text>
      <text x="12" y="84" fill="#cbd5e1" font-size="9.8">• output/archive/blobs/{{sha[:2]}}/{{sha}}.ext</text>
      <text x="12" y="102" fill="#cbd5e1" font-size="9.8">• output/studio_state.json</text>
      <text x="12" y="120" fill="#cbd5e1" font-size="9.8">• output/control_runs.json</text>
      <text x="12" y="138" fill="#cbd5e1" font-size="9.8">• output/playlist_cache.json (per channel)</text>
      <text x="12" y="156" fill="#cbd5e1" font-size="9.8">• output/topics_processed_&lt;ch&gt;.csv</text>
      <text x="12" y="174" fill="#cbd5e1" font-size="9.8">• output/voice_cache/ (cleared on success)</text>
      <text x="12" y="192" fill="#cbd5e1" font-size="9.8">• output/shorts/short.mp4</text>
      <text x="12" y="210" fill="#cbd5e1" font-size="9.8">• output/long/*.mp4</text>
      <text x="12" y="228" fill="#cbd5e1" font-size="9.8">• output/movies/&lt;u&gt;/&lt;run_id&gt;/final.mp4</text>
    </g>
  </g>
"""
    _write_svg(
        "assets_and_media_routing.svg",
        _svg_shell(
            height=bottom_y + 292,
            bg_end="#064e3b",
            border="#065f46",
            title="Assets, Canon & Runtime Output Routing",
            subtitle="Live music taxonomy, topic queues, universe YAML, 10 synced SVGs & gitignored output/ layout",
            body=body,
        ),
    )


def sync_all_diagrams() -> None:
    os.makedirs(ASSETS_SVG_DIR, exist_ok=True)
    music_categories = get_music_categories()
    playlists, pipelines, models_cfg = get_config_summary()

    print(f"[*] Discovered {len(music_categories)} music categories: {', '.join(music_categories)}")
    print(f"[*] Shorts channels: {', '.join(_shorts_channels(playlists))}")
    print(f"[*] Long niches: {', '.join(_long_niches(playlists))}")

    generate_system_overview_svg(playlists, pipelines)
    generate_control_plane_and_state_svg()
    generate_shorts_pipeline_flow_svg(playlists, pipelines)
    generate_longform_pipeline_flow_svg(playlists)
    generate_movie_pipeline_flow_svg(pipelines)
    generate_studio_catalog_and_media_svg()
    generate_ai_storytelling_matrix_svg(models_cfg)
    generate_pipeline_execution_lifecycle_svg()
    generate_distributed_gpu_topology_svg()
    generate_assets_and_media_routing_svg(music_categories)

    print(f"[✓] All 10 SVG visual diagrams in {ASSETS_SVG_DIR} are up-to-date!")


if __name__ == "__main__":
    sync_all_diagrams()
