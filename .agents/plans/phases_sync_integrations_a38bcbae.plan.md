---
name: Phases Sync Integrations
overview: Amend `harness/state/phases.json` only—to record shipped long-form integrations (16:9, no burned subs, auto title, music env), BYOK append-only secrets, and long `num_scenes`/`num_images` control-plane settings with minimums—so the roadmap matches what we integrated or planned.
todos:
  - id: amend-phases-sync
    content: "Amend harness/state/phases.json: product_invariants, BYOK secrets, long num_images/limits, config_allowlist, P4/P5/P6, shipped_studio_features"
    status: completed
  - id: ops-validate-phases-sync
    content: Update ops manual roadmap blurb; validate JSON + microcontroller refs; run verify.sh
    status: completed
isProject: false
---

# Sync phases.json with integrated + planned studio settings

## Goal

Update [`harness/state/phases.json`](harness/state/phases.json) so the control-plane roadmap reflects **everything already integrated** and **settings we agreed to expose** (including long scene/image counts). This pass is **roadmap JSON only**—no CLI/pipeline code unless a later phase is started.

Bump `version` → `1.3.0`, refresh `updated`.

## Gaps today

| Area | Reality | phases.json today |
|------|---------|-------------------|
| Long 16:9 / no burned subs / auto title | Shipped in app | Not recorded |
| Music env in Compose | Shipped | Not recorded |
| BYOK append-only `operator_secrets` | Planned | Still says “secrets stay in .env only” |
| Long `num_scenes` + `num_images` (mins 8 / 4) | Planned | Allowlist has `num_scenes` + `video_clip_ratio` only; no `num_images`, no mins |

## Concrete JSON edits

### 1. Intent / product invariants

Add top-level `product_invariants` (or extend `intent`) documenting shipped long-form behavior:

- Long output: **16:9 / 1920×1080**, `burn_subtitles: false`
- Long upload: **auto YouTube title** from script (template fallback)
- Shorts: remain **9:16** with burned-in captions
- Music: `CLAWUPLOAD_INCLUDE_MUSIC*` forwarded via Compose; paths relative under music root
- Voice: laptop XTTS over Tailscale; gTTS if offline (already in `access.voice_plane`)

### 2. Secrets (BYOK) — replace .env-only stance

- Add `access.secrets` (append-only multi-profile store):
  - `store`: `output/operator_secrets.json`
  - `model`: `append_only_profiles`
  - `overwrite_policy`: `forbid_in_place_secret_mutation`
  - `mandatory_keys`: `OPENROUTER_API_KEY`, `YOUTUBE_ACCESS_TOKEN_JSON`
  - `local_fallback`: `.env` (local dev only)
  - `get_policy`: `redacted_presence_only`
- Add microcontroller `secrets`
- Add `secrets_allowlist`
- Remove “Secrets stay in .env only” from `config` responsibility and P4 out_of_scope
- Amend **P4/P5/P6** deliverables for profile POST / active select / Omni Settings / gitignore backup (as in BYOK plan)

### 3. Config allowlist — long scene/image counts

Replace reliance on `video_clip_ratio` as the primary phone knob with:

- `active_configurations.long.num_scenes` (min **8**, default 22)
- `active_configurations.long.num_images` (min **4**, default 15; ≤ `num_scenes`)
- Keep `video_clip_ratio` as derived/compat optional key, or note “derived from counts”

Add `long_scene_limits` block:

```json
{
  "min_scenes": 8,
  "min_images": 4,
  "default_scenes": 22,
  "default_images": 15
}
```

Expand `produce` / `config` microcontroller text: long runs accept scene/image counts; control plane enforces mins.

### 4. Phase notes for shipped studio work

Add a short **`shipped_studio_features`** array (status `done`, not a full phase gate) listing:

- Long 16:9 + no burned-in subs + auto title
- Compose music env pass-through + relative music paths
- (Pointer) Long scene/image CLI+state wiring remains **pending** until Long Scene Image Settings plan is executed

Optionally amend **P4** acceptance: phone can set `num_scenes` / `num_images` within mins.

### 5. Invariants after edit

- Valid JSON; every microcontroller (including new `secrets`) referenced by ≥1 phase
- File stays only at `harness/state/phases.json`
- Ops manual roadmap blurb: one line that phases now include BYOK + long scene/image knobs + shipped long 16:9 notes

## Out of scope this pass

- Implementing long `--num-scenes` / `--num-images` CLI (separate plan)
- Implementing BYOK secrets loader
- Re-running long video generation

## Execution after approval

1. Edit `harness/state/phases.json` as above  
2. Tiny ops-manual pointer tweak if needed  
3. Validate microcontroller coverage with a Python one-liner  
4. `bash harness/verify.sh` (docs/harness-state only; expect pass)
