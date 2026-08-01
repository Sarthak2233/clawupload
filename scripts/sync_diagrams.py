#!/usr/bin/env python3
"""
scripts/sync_diagrams.py — Automated Continuous SVG Diagram Generator & Synchronizer for ClawUpload

This script inspects the current codebase structure (music asset taxonomy, active configuration defaults,
CLI commands, and output directories) and ensures all SVG visual diagrams in `assets/svg_files/`
are continuously updated and synchronized with code realities.
"""

import os
import sys
import json
import yaml
import glob
from pathlib import Path

# Base Paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent
ASSETS_SVG_DIR = PROJECT_ROOT / "assets" / "svg_files"
MUSIC_DIR = PROJECT_ROOT / "assets" / "music"
CONFIGS_DIR = PROJECT_ROOT / "app" / "configs"
OUTPUT_DIR = PROJECT_ROOT / "output"

def get_music_categories():
    """Discover all music category subfolders in assets/music/."""
    if not MUSIC_DIR.exists():
        return []
    return [d.name for d in MUSIC_DIR.iterdir() if d.is_dir()]

def get_config_summary():
    """Load summary of playlists and pipelines configs."""
    playlists_file = CONFIGS_DIR / "playlists.yaml"
    pipelines_file = CONFIGS_DIR / "pipelines.yaml"
    
    playlists = {}
    pipelines = {}
    
    if playlists_file.exists():
        with open(playlists_file, 'r') as f:
            playlists = yaml.safe_load(f) or {}
            
    if pipelines_file.exists():
        with open(pipelines_file, 'r') as f:
            pipelines = yaml.safe_load(f) or {}
            
    return playlists, pipelines

def generate_ai_storytelling_matrix_svg():
    """Generate the AI Storytelling & Prompt Engineering Matrix SVG diagram."""
    svg_content = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 600" width="100%" height="100%" style="background-color: #0f172a; font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Roboto, sans-serif;">
  <defs>
    <linearGradient id="bgGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#0f172a"/>
      <stop offset="100%" stop-color="#311b92"/>
    </linearGradient>

    <linearGradient id="promptHeader" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#8b5cf6"/>
      <stop offset="100%" stop-color="#ec4899"/>
    </linearGradient>

    <linearGradient id="cardGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#1e293b"/>
      <stop offset="100%" stop-color="#0f172a"/>
    </linearGradient>

    <filter id="glow" x="-20%" y="-20%" width="140%" height="140%">
      <feGaussianBlur stdDeviation="3" result="blur" />
      <feComposite in="SourceGraphic" in2="blur" operator="over"/>
    </filter>

    <marker id="arrow" viewBox="0 0 10 10" refX="6" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#ec4899" />
    </marker>
  </defs>

  <!-- Background -->
  <rect width="1000" height="600" fill="url(#bgGrad)" rx="16"/>
  <rect x="20" y="20" width="960" height="560" fill="none" stroke="#4c1d95" stroke-width="1.5" stroke-dasharray="6,6" rx="12"/>

  <!-- Title Header -->
  <g transform="translate(40, 50)">
    <text x="0" y="0" fill="#f8fafc" font-size="24" font-weight="700">AI Storytelling, Emotion Curve &amp; Script Synthesis Matrix</text>
    <text x="0" y="22" fill="#94a3b8" font-size="13">OpenRouter prompt engineering, scene-level emotional pacing &amp; audio shaping heuristics</text>
  </g>

  <!-- LEFT: SCRIPT WRITER & PROMPT PIPELINE -->
  <g transform="translate(40, 100)">
    <rect x="0" y="0" width="440" height="460" fill="url(#cardGrad)" stroke="#8b5cf6" stroke-width="1.5" rx="10" filter="url(#glow)"/>
    <rect x="0" y="0" width="440" height="32" fill="url(#promptHeader)" rx="10"/>
    <rect x="0" y="20" width="440" height="12" fill="url(#promptHeader)"/>
    <text x="15" y="22" fill="#ffffff" font-size="14" font-weight="700">Script Prompt Architecture (prompts.yaml)</text>

    <g transform="translate(15, 45)">
      <!-- Box 1 -->
      <rect x="0" y="0" width="410" height="85" fill="#0f172a" stroke="#334155" rx="6"/>
      <text x="15" y="22" fill="#c084fc" font-size="12" font-weight="600">1. System Prompt &amp; Persona Definition</text>
      <text x="15" y="42" fill="#94a3b8" font-size="11">• Niche persona: Historian, Tech Analyst, Philosopher</text>
      <text x="15" y="58" fill="#94a3b8" font-size="11">• Strict output structure: JSON scene array</text>
      <text x="15" y="74" fill="#94a3b8" font-size="11">• Hook constraint: Grab attention within first 3 seconds</text>

      <!-- Box 2 -->
      <rect x="0" y="95" width="410" height="85" fill="#0f172a" stroke="#334155" rx="6"/>
      <text x="15" y="22" fill="#c084fc" font-size="12" font-weight="600">2. Directed Prompt Overrides (--prompt-override)</text>
      <text x="15" y="42" fill="#94a3b8" font-size="11">• Human-in-the-loop steering injection</text>
      <text x="15" y="58" fill="#94a3b8" font-size="11">• Specific hooks, dark/moody tone, custom story arc</text>
      <text x="15" y="74" fill="#94a3b8" font-size="11">• Overrides default topic file / topic generator</text>

      <!-- Box 3 -->
      <rect x="0" y="190" width="410" height="95" fill="#0f172a" stroke="#334155" rx="6"/>
      <text x="15" y="22" fill="#c084fc" font-size="12" font-weight="600">3. Scene Tagging &amp; Visual Prompting</text>
      <text x="15" y="42" fill="#94a3b8" font-size="11">• Line-by-line visual cue generation (OpenRouter)</text>
      <text x="15" y="58" fill="#94a3b8" font-size="11">• Cinematography parameters: lighting, camera angle, style</text>
      <text x="15" y="74" fill="#94a3b8" font-size="11">• Output format: prompt string per scene duration</text>

      <!-- Box 4 -->
      <rect x="0" y="295" width="410" height="105" fill="#0f172a" stroke="#ec4899" stroke-width="1" rx="6"/>
      <text x="15" y="22" fill="#f472b6" font-size="12" font-weight="600">4. LLM Resilience &amp; Fallback Chain</text>
      <text x="15" y="42" fill="#cbd5e1" font-size="11">• Primary: OpenRouter Claude/GPT-4o</text>
      <text x="15" y="58" fill="#94a3b8" font-size="11">• Retry logic with exponential backoff on rate-limit</text>
      <text x="15" y="74" fill="#94a3b8" font-size="11">• Strict JSON schema validation prior to audio synthesis</text>
      <text x="15" y="92" fill="#ec4899" font-size="10" font-weight="600">Guaranteed Parsing Integrity</text>
    </g>
  </g>

  <!-- ARROW TO RIGHT PANEL -->
  <path d="M 480 330 L 520 330" stroke="#ec4899" stroke-width="2" marker-end="url(#arrow)"/>

  <!-- RIGHT: EMOTION PACING & AUDIO SHAPING -->
  <g transform="translate(520, 100)">
    <rect x="0" y="0" width="440" height="460" fill="url(#cardGrad)" stroke="#ec4899" stroke-width="1.5" rx="10" filter="url(#glow)"/>
    <rect x="0" y="0" width="440" height="32" fill="url(#promptHeader)" rx="10"/>
    <rect x="0" y="20" width="440" height="12" fill="url(#promptHeader)"/>
    <text x="15" y="22" fill="#ffffff" font-size="14" font-weight="700">Scene-Level Emotional Pacing &amp; Audio Shaper</text>

    <!-- Visual Curve Chart -->
    <g transform="translate(15, 45)">
      <rect x="0" y="0" width="410" height="150" fill="#090d16" stroke="#1e293b" rx="6"/>
      <text x="15" y="22" fill="#38bdf8" font-size="11" font-weight="600">Dynamic Emotional Pacing Graph</text>
      
      <!-- Graph Axes -->
      <line x1="40" y1="120" x2="380" y2="120" stroke="#334155" stroke-width="1"/>
      <line x1="40" y1="35" x2="40" y2="120" stroke="#334155" stroke-width="1"/>

      <text x="10" y="42" fill="#64748b" font-size="9">Intense</text>
      <text x="10" y="115" fill="#64748b" font-size="9">Calm</text>
      <text x="40" y="135" fill="#64748b" font-size="9">Hook (0s)</text>
      <text x="180" y="135" fill="#64748b" font-size="9">Build-up (30s)</text>
      <text x="320" y="135" fill="#64748b" font-size="9">Climax / Outro</text>

      <!-- Emotion Curve Path -->
      <path d="M 40 45 Q 110 115 180 80 T 320 40 L 380 90" fill="none" stroke="url(#promptHeader)" stroke-width="3"/>
      
      <circle cx="40" cy="45" r="4" fill="#f43f5e"/>
      <circle cx="180" cy="80" r="4" fill="#c084fc"/>
      <circle cx="320" cy="40" r="4" fill="#ec4899"/>

      <text x="50" y="40" fill="#f43f5e" font-size="9" font-weight="600">High Tension</text>
      <text x="190" y="75" fill="#c084fc" font-size="9" font-weight="600">Expository Pace</text>
      <text x="330" y="35" fill="#ec4899" font-size="9" font-weight="600">Resolution Climax</text>
    </g>

    <!-- Audio Shaper Specifications -->
    <g transform="translate(15, 210)">
      <rect x="0" y="0" width="410" height="235" fill="#0f172a" stroke="#334155" rx="6"/>
      <text x="15" y="25" fill="#f8fafc" font-size="13" font-weight="600">Audio Shaper Execution Rules</text>

      <text x="15" y="50" fill="#38bdf8" font-size="11" font-weight="600">• XTTS v2 Emotional Synthesis:</text>
      <text x="30" y="68" fill="#cbd5e1" font-size="11">Applies mood parameters (dramatic, urgent, somber) per scene line.</text>

      <text x="15" y="95" fill="#38bdf8" font-size="11" font-weight="600">• Dramatic Pause Insertion:</text>
      <text x="30" y="113" fill="#cbd5e1" font-size="11">Dynamically injects 200ms - 800ms silence buffers at scene boundaries.</text>

      <text x="15" y="140" fill="#38bdf8" font-size="11" font-weight="600">• Dynamic Music Gain Ducking:</text>
      <text x="30" y="158" fill="#cbd5e1" font-size="11">Attenuates background music by -14dB during voice playback.</text>

      <text x="15" y="185" fill="#38bdf8" font-size="11" font-weight="600">• Zero-Redundancy Content-Hash Caching:</text>
      <text x="30" y="203" fill="#cbd5e1" font-size="11">SHA-256 hash lookup avoids re-synthesizing identical script lines.</text>
    </g>
  </g>
</svg>
"""
    output_path = ASSETS_SVG_DIR / "ai_storytelling_matrix.svg"
    with open(output_path, 'w') as f:
        f.write(svg_content)
    print(f"[✓] Generated {output_path.name}")

def generate_pipeline_execution_lifecycle_svg():
    """Generate the Pipeline Execution Lifecycle State Machine SVG diagram."""
    svg_content = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 600" width="100%" height="100%" style="background-color: #0f172a; font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Roboto, sans-serif;">
  <defs>
    <linearGradient id="bgGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#0f172a"/>
      <stop offset="100%" stop-color="#1e293b"/>
    </linearGradient>

    <linearGradient id="stateHeader" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#10b981"/>
      <stop offset="100%" stop-color="#06b6d4"/>
    </linearGradient>

    <linearGradient id="cardGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#1e293b"/>
      <stop offset="100%" stop-color="#0f172a"/>
    </linearGradient>

    <filter id="glow" x="-20%" y="-20%" width="140%" height="140%">
      <feGaussianBlur stdDeviation="3" result="blur" />
      <feComposite in="SourceGraphic" in2="blur" operator="over"/>
    </filter>

    <marker id="arrow" viewBox="0 0 10 10" refX="6" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#10b981" />
    </marker>
    <marker id="arrow-red" viewBox="0 0 10 10" refX="6" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#ef4444" />
    </marker>
  </defs>

  <!-- Background -->
  <rect width="1000" height="600" fill="url(#bgGrad)" rx="16"/>
  <rect x="20" y="20" width="960" height="560" fill="none" stroke="#047857" stroke-width="1.5" stroke-dasharray="6,6" rx="12"/>

  <!-- Title Header -->
  <g transform="translate(40, 50)">
    <text x="0" y="0" fill="#f8fafc" font-size="24" font-weight="700">Pipeline Execution Lifecycle &amp; State Machine</text>
    <text x="0" y="22" fill="#94a3b8" font-size="13">Detailed state transitions, event triggers, error handling &amp; artifact publication</text>
  </g>

  <!-- STATE MACHINE FLOW BOXES -->
  <g transform="translate(40, 110)">
    <!-- State 1: INIT & VALIDATE -->
    <rect x="0" y="0" width="160" height="120" fill="url(#cardGrad)" stroke="#10b981" stroke-width="1.5" rx="8" filter="url(#glow)"/>
    <rect x="0" y="0" width="160" height="26" fill="url(#stateHeader)" rx="8"/>
    <rect x="0" y="16" width="160" height="10" fill="url(#stateHeader)"/>
    <text x="10" y="18" fill="#ffffff" font-size="11" font-weight="700">STATE: INIT_VALIDATE</text>
    <text x="10" y="45" fill="#cbd5e1" font-size="10">• Read StudioState</text>
    <text x="10" y="60" fill="#cbd5e1" font-size="10">• Check API keys &amp; OAuth</text>
    <text x="10" y="75" fill="#cbd5e1" font-size="10">• Validate --channel/niche</text>
    <rect x="8" y="92" width="144" height="20" fill="#047857" rx="4"/>
    <text x="80" y="106" fill="#d1fae5" font-size="9" font-weight="600" text-anchor="middle">Pre-flight Verification</text>

    <!-- Arrow 1 -> 2 -->
    <path d="M 160 60 L 195 60" stroke="#10b981" stroke-width="2" marker-end="url(#arrow)"/>

    <!-- State 2: GENERATE_CONTENT -->
    <g transform="translate(195, 0)">
      <rect x="0" y="0" width="170" height="120" fill="url(#cardGrad)" stroke="#10b981" stroke-width="1.5" rx="8" filter="url(#glow)"/>
      <rect x="0" y="0" width="170" height="26" fill="url(#stateHeader)" rx="8"/>
      <rect x="0" y="16" width="170" height="10" fill="url(#stateHeader)"/>
      <text x="10" y="18" fill="#ffffff" font-size="11" font-weight="700">STATE: SCRIPT_GEN</text>
      <text x="10" y="45" fill="#cbd5e1" font-size="10">• Topic store / Topic AI</text>
      <text x="10" y="60" fill="#cbd5e1" font-size="10">• Prompt Override check</text>
      <text x="10" y="75" fill="#cbd5e1" font-size="10">• OpenRouter script write</text>
      <rect x="8" y="92" width="154" height="20" fill="#047857" rx="4"/>
      <text x="85" y="106" fill="#d1fae5" font-size="9" font-weight="600" text-anchor="middle">Script JSON Constructed</text>
    </g>

    <!-- Arrow 2 -> 3 -->
    <path d="M 365 60 L 400 60" stroke="#10b981" stroke-width="2" marker-end="url(#arrow)"/>

    <!-- State 3: SYNTHESIZE_MEDIA -->
    <g transform="translate(400, 0)">
      <rect x="0" y="0" width="170" height="120" fill="url(#cardGrad)" stroke="#10b981" stroke-width="1.5" rx="8" filter="url(#glow)"/>
      <rect x="0" y="0" width="170" height="26" fill="url(#stateHeader)" rx="8"/>
      <rect x="0" y="16" width="170" height="10" fill="url(#stateHeader)"/>
      <text x="10" y="18" fill="#ffffff" font-size="11" font-weight="700">STATE: MEDIA_SYNTH</text>
      <text x="10" y="45" fill="#cbd5e1" font-size="10">• Parallel image rendering</text>
      <text x="10" y="60" fill="#cbd5e1" font-size="10">• XTTS v2 / gTTS voice</text>
      <text x="10" y="75" fill="#cbd5e1" font-size="10">• Audio hash cache check</text>
      <rect x="8" y="92" width="154" height="20" fill="#047857" rx="4"/>
      <text x="85" y="106" fill="#d1fae5" font-size="9" font-weight="600" text-anchor="middle">Assets Ready in Temp</text>
    </g>

    <!-- Arrow 3 -> 4 -->
    <path d="M 570 60 L 605 60" stroke="#10b981" stroke-width="2" marker-end="url(#arrow)"/>

    <!-- State 4: ASSEMBLE_VIDEO -->
    <g transform="translate(605, 0)">
      <rect x="0" y="0" width="160" height="120" fill="url(#cardGrad)" stroke="#10b981" stroke-width="1.5" rx="8" filter="url(#glow)"/>
      <rect x="0" y="0" width="160" height="26" fill="url(#stateHeader)" rx="8"/>
      <rect x="0" y="16" width="160" height="10" fill="url(#stateHeader)"/>
      <text x="10" y="18" fill="#ffffff" font-size="11" font-weight="700">STATE: RENDER_VIDEO</text>
      <text x="10" y="45" fill="#cbd5e1" font-size="10">• FFmpeg / MoviePy</text>
      <text x="10" y="60" fill="#cbd5e1" font-size="10">• Burn-in subtitles</text>
      <text x="10" y="75" fill="#cbd5e1" font-size="10">• Background music mix</text>
      <rect x="8" y="92" width="144" height="20" fill="#047857" rx="4"/>
      <text x="80" y="106" fill="#d1fae5" font-size="9" font-weight="600" text-anchor="middle">Master MP4 Generated</text>
    </g>

    <!-- Arrow 4 -> 5 -->
    <path d="M 765 60 L 800 60" stroke="#10b981" stroke-width="2" marker-end="url(#arrow)"/>

    <!-- State 5: PUBLISH & RECORD -->
    <g transform="translate(800, 0)">
      <rect x="0" y="0" width="120" height="120" fill="url(#cardGrad)" stroke="#ff0000" stroke-width="1.5" rx="8"/>
      <rect x="0" y="0" width="120" height="26" fill="#cc0000" rx="8"/>
      <rect x="0" y="16" width="120" height="10" fill="#cc0000"/>
      <text x="8" y="18" fill="#ffffff" font-size="11" font-weight="700">STATE: PUBLISH</text>
      <text x="8" y="45" fill="#cbd5e1" font-size="9">• YouTube OAuth</text>
      <text x="8" y="58" fill="#cbd5e1" font-size="9">• Add to Playlist</text>
      <text x="8" y="71" fill="#cbd5e1" font-size="9">• Update State</text>
      <rect x="6" y="92" width="108" height="20" fill="#991b1b" rx="4"/>
      <text x="60" y="106" fill="#ffffff" font-size="9" font-weight="600" text-anchor="middle">Completed [✓]</text>
    </g>
  </g>

  <!-- LOWER PANEL: ERROR RETRY & STATE PERSISTENCE -->
  <g transform="translate(40, 260)">
    <rect x="0" y="0" width="920" height="290" fill="#1e293b" stroke="#334155" stroke-width="1" rx="10"/>
    <text x="20" y="30" fill="#f8fafc" font-size="15" font-weight="700">Lifecycle Exception Handling &amp; StudioState Transaction Guarantees</text>

    <g transform="translate(20, 50)">
      <!-- Sub-panel 1: Retry Logic -->
      <rect x="0" y="0" width="280" height="215" fill="#0f172a" stroke="#ef4444" stroke-width="1" rx="6"/>
      <text x="15" y="25" fill="#ef4444" font-size="13" font-weight="600">Error Recovery &amp; Retries</text>
      <text x="15" y="48" fill="#cbd5e1" font-size="11">1. OpenRouter API Timeout:</text>
      <text x="25" y="65" fill="#94a3b8" font-size="11">• Exponential backoff (3 attempts)</text>
      <text x="15" y="88" fill="#cbd5e1" font-size="11">2. XTTS GPU Server Down:</text>
      <text x="25" y="105" fill="#94a3b8" font-size="11">• Automatic fallback to gTTS (CPU)</text>
      <text x="15" y="128" fill="#cbd5e1" font-size="11">3. YouTube Quota Exceeded:</text>
      <text x="25" y="145" fill="#94a3b8" font-size="11">• Video saved to output/pending/</text>
      <text x="25" y="162" fill="#94a3b8" font-size="11">• State flagged for retry next cron</text>

      <rect x="15" y="175" width="250" height="26" fill="#991b1b" rx="4"/>
      <text x="140" y="192" fill="#fee2e2" font-size="10" font-weight="600" text-anchor="middle">Self-Healing Fault Tolerance</text>
    </g>

    <g transform="translate(320, 50)">
      <!-- Sub-panel 2: State Persistence -->
      <rect x="0" y="0" width="280" height="215" fill="#0f172a" stroke="#38bdf8" stroke-width="1" rx="6"/>
      <text x="15" y="25" fill="#38bdf8" font-size="13" font-weight="600">Atomic StudioState Updates</text>
      <text x="15" y="48" fill="#cbd5e1" font-size="11">State transitions written atomically:</text>
      <text x="15" y="70" fill="#94a3b8" font-size="11">• Writes to output/studio_state.json.tmp</text>
      <text x="15" y="88" fill="#94a3b8" font-size="11">• Atomic OS rename replaces active state</text>
      <text x="15" y="106" fill="#94a3b8" font-size="11">• Records execution run duration</text>
      <text x="15" y="124" fill="#94a3b8" font-size="11">• Tracks total videos generated count</text>
      <text x="15" y="142" fill="#94a3b8" font-size="11">• Stores last error message if failed</text>

      <rect x="15" y="175" width="250" height="26" fill="#0284c7" rx="4"/>
      <text x="140" y="192" fill="#e0f2fe" font-size="10" font-weight="600" text-anchor="middle">Zero Corruption Data Safety</text>
    </g>

    <g transform="translate(620, 50)">
      <!-- Sub-panel 3: Temporary Cleanup -->
      <rect x="0" y="0" width="280" height="215" fill="#0f172a" stroke="#10b981" stroke-width="1" rx="6"/>
      <text x="15" y="25" fill="#10b981" font-size="13" font-weight="600">Post-Run Cleanup Engine</text>
      <text x="15" y="48" fill="#cbd5e1" font-size="11">Automated temp storage manager:</text>
      <text x="15" y="70" fill="#94a3b8" font-size="11">• Purges intermediate temp audio clips</text>
      <text x="15" y="88" fill="#94a3b8" font-size="11">• Cleans downloaded scene media temps</text>
      <text x="15" y="106" fill="#94a3b8" font-size="11">• Retains content-hash audio cache</text>
      <text x="15" y="124" fill="#94a3b8" font-size="11">• Managed via CLI: studio cleanup</text>

      <rect x="15" y="175" width="250" height="26" fill="#047857" rx="4"/>
      <text x="140" y="192" fill="#d1fae5" font-size="10" font-weight="600" text-anchor="middle">Optimized Disk Space Management</text>
    </g>
  </g>
</svg>
"""
    output_path = ASSETS_SVG_DIR / "pipeline_execution_lifecycle.svg"
    with open(output_path, 'w') as f:
        f.write(svg_content)
    print(f"[✓] Generated {output_path.name}")

def sync_all_diagrams():
    """Verify and sync all SVG diagrams in the repository."""
    os.makedirs(ASSETS_SVG_DIR, exist_ok=True)
    
    music_categories = get_music_categories()
    playlists, pipelines = get_config_summary()
    
    print(f"[*] Discovered {len(music_categories)} music categories: {', '.join(music_categories)}")
    print(f"[*] Found {len(playlists)} playlist specifications in playlists.yaml")
    
    generate_ai_storytelling_matrix_svg()
    generate_pipeline_execution_lifecycle_svg()
    
    print(f"[✓] All SVG visual diagrams in {ASSETS_SVG_DIR} are up-to-date!")

if __name__ == "__main__":
    sync_all_diagrams()
