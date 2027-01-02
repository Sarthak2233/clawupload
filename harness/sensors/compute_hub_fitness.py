#!/usr/bin/env python3
"""Governance fitness sensor for the zero-tunnel dual-budget Colab Compute Hub & M8 Movie Voice."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
PHASES = ROOT / "harness" / "state" / "phases.json"
NOTEBOOK = ROOT / "notebooks" / "gpu_hub_worker.ipynb"
PROFILES = ROOT / "config" / "colab_hub" / "profiles.yaml"
RCLONE_SYNC = ROOT / "scripts" / "rclone_hub_sync.sh"
HUB_CLIENT = ROOT / "app" / "services" / "compute_hub" / "client.py"


def main() -> int:
    failures: list[str] = []

    if not PHASES.is_file():
        failures.append("missing harness/state/phases.json")
    else:
        data = json.loads(PHASES.read_text(encoding="utf-8"))
        inv = data.get("product_invariants") or {}
        ch = inv.get("compute_hub") or {}
        if ch.get("tunnel_allowed") is not False:
            failures.append("compute_hub.tunnel_allowed must be false")
        if ch.get("secret_policy") != "forbid_secrets_in_manifests":
            failures.append("compute_hub.secret_policy must be forbid_secrets_in_manifests")
        if ch.get("enqueue_if_offline_default") is not False:
            failures.append("compute_hub.enqueue_if_offline_default must be false")
        tiers = set(ch.get("supports_tiers") or [])
        for req in ("free_t4", "free_tpu_v5e1", "pro_l4", "pro_a100"):
            if req not in tiers:
                failures.append(f"compute_hub.supports_tiers missing {req}")
        if not inv.get("movie_voice"):
            failures.append("phases.json missing product_invariants.movie_voice")
        if not inv.get("movie_camera"):
            failures.append("phases.json missing product_invariants.movie_camera")
        elif inv["movie_camera"].get("default_zoom_ratio") != 0.0:
            failures.append("movie_camera.default_zoom_ratio must be 0.0")
        mrm = inv.get("movie_render_modes") or {}
        if set(mrm.get("modes") or []) != {"hybrid", "all_video"}:
            failures.append("phases.json missing product_invariants.movie_render_modes (hybrid|all_video)")
        if not inv.get("observability_tracing"):
            failures.append("phases.json missing product_invariants.observability_tracing")
        m8 = next((p for p in data.get("phases", []) if p.get("id") == "M8"), None)
        if not m8:
            failures.append("phases.json missing Phase M8 (Character Voice-Over & Dialogue)")

    if not NOTEBOOK.is_file():
        failures.append("missing notebooks/gpu_hub_worker.ipynb")
    else:
        nb = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
        if nb.get("nbformat") != 4:
            failures.append("gpu_hub_worker.ipynb must be nbformat 4")
        src = "\n".join("".join(c.get("source", [])) for c in nb.get("cells", []))
        if "NotImplementedError" in src:
            failures.append("gpu_hub_worker.ipynb still contains NotImplementedError stubs")
        low = src.lower()
        for banned in ("ngrok", "cloudflared"):
            if banned in low:
                failures.append(f"gpu_hub_worker.ipynb must not reference tunnel tool '{banned}'")
        for task in (
            "hello_gpu",
            "llm_batch",
            "comfy_still",
            "comfy_clip",
            "tts_batch",
            "xtts_batch",
            "tts_voice_design",
            "whisper_transcribe",
            "musetalk_lipsync",
            "blender_render",
            "python_script",
        ):
            if task not in src:
                failures.append(f"gpu_hub_worker.ipynb missing task handler '{task}'")

    if not PROFILES.is_file():
        failures.append("missing config/colab_hub/profiles.yaml")
    else:
        prof = yaml.safe_load(PROFILES.read_text(encoding="utf-8")) or {}
        gpu_tiers = prof.get("gpu_tiers") or {}
        for req in ("free_t4", "free_tpu_v5e1", "pro_l4", "pro_a100"):
            if req not in gpu_tiers:
                failures.append(f"profiles.yaml missing gpu_tiers.{req}")
        tts = prof.get("tts_engines") or {}
        if "qwen3_tts" not in tts or "kokoro" not in tts:
            failures.append("profiles.yaml must list Apache-2.0 tts_engines qwen3_tts and kokoro")
        xtts_lic = str((tts.get("xtts_v2") or {}).get("license") or "").lower()
        if "non-commercial" not in xtts_lic:
            failures.append("profiles.yaml must mark xtts_v2 license as non-commercial")

    if not RCLONE_SYNC.is_file():
        failures.append("missing scripts/rclone_hub_sync.sh")
    elif '--exclude "models/**"' not in RCLONE_SYNC.read_text(encoding="utf-8"):
        failures.append("scripts/rclone_hub_sync.sh must exclude models/**")

    if not HUB_CLIENT.is_file():
        failures.append("missing app/services/compute_hub/client.py")
    elif "enqueue_if_offline: bool = False" not in HUB_CLIENT.read_text(encoding="utf-8"):
        failures.append("ComputeHubClient.request_and_wait must default enqueue_if_offline: bool = False")

    if failures:
        for f in failures:
            print(f"[compute_hub_fitness] FAIL: {f}")
        return 1
    print("[compute_hub_fitness] OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
