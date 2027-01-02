---
name: Movie Universe Engine
overview: M0 Studio Catalog (dual vertical DB + shared blobs + repository port for provider swap); publish shorts/long reuse; then M1–M5 cinema vertical. Decoupled publish_* / cinema_* tables; coupled media_blobs + cross_vertical_blob_use.
todos:
  - id: M0-studio-catalog
    content: "M0: clawupload_studio.db via StudioCatalogPort/sqlite; publish_* + shared blobs; shorts/long hooks; portability tests; phases.json + .cursor rule"
    status: completed
  - id: M1-harness-governance
    content: "M1: phases.json M1-M5 bump; AGENTS §1.1; cinema .cursor/rules + skills; universes docker mount; harness sensors"
    status: completed
  - id: M2-universe-memory-voice
    content: "M2: services/universe (CRUD, schemas, series inheritance, memory read); voice_fallback_resolver; prompts/schemas (M1b folded in)"
    status: completed
  - id: M3-cinema-pipeline-cli
    content: "M3: services/cinema + movie_pipeline + strict CLI selection + publish wiring + E2E tests (hard cuts OK)"
    status: completed
  - id: M4-control-api-ui
    content: "M4: Control API universe/movie selectors + Universe config UI (tokens/8-state) lockstep with CLI contracts"
    status: completed
  - id: M5-adapter-backlog
    content: "M5: ComfyUI/IP-Adapter VisualBackend impl; composer transitions/J-L polish; SRT/thumbnails/docs; resume P1+ phone backlog"
    status: completed
isProject: false
---

# Movie / Universe Engine — Updated Master Plan (v4)

This plan merges the **cross-pipeline Media & Content Archive (M0)**, movie/universe **M1–M5**, **locked fallback rules**, **strict user selection**, gap review, and an **execution-ready master agent prompt**.

**Execution order:** **`M0` → `M1` → `M2` → `M3` → `M4` → `M5` → resume `P1+` phone backlog.**

---

## Locked decisions

| Topic | Decision |
|-------|----------|
| Visual backend | **OpenRouter primary** (reference-conditioned / `input_references` where supported) behind **`VisualBackend` protocol**; ComfyUI/IP-Adapter/LoRA in **M5** without pipeline contract changes |
| Control surface | **M1 harness → M2–M3 CLI + engine → M4 Control API + UI in lockstep** with CLI (not deferred post-MVP) |
| Aspect / duration | **Both** `movie_16x9` (3–15 min cap) and `movie_9x16` (1–5 min cap); user must pick profile + `max_duration_seconds` every run |
| Zero-touch | **New modules only** + **limited** backward-compatible hooks in `composer.create_video` and voice/cache; **no** shorts/long pipeline logic changes |
| User input | **Never silent auto-pick** universe, series, cast, outfit preset, aspect, or duration—TTY prompts or explicit flags/API fields only |
| CLI naming | **Locked:** Typer subapp **`./run.sh studio universe ...`** + existing **`run --pipeline movie`**. Series flag **`--series`** (not spinoff). Cast **`--characters`**; outfits **`--outfits char:preset`**. On-disk folder stays `universes/<id>/spinoffs/` for backward-compatible YAML layout; CLI/API user strings use **series** |
| Studio catalog | **M0:** **`output/clawupload_studio.db`** — **two decoupled verticals** (`publish_*` shorts/long, `cinema_*` movie) + **coupled** `media_blobs` + `cross_vertical_blob_use`; blobs under **`output/archive/blobs/`** |
| DB portability | **`StudioCatalogPort`** (repository protocol) + domain dataclasses; **no SQL in pipelines**; DSN **`CLAWUPLOAD_CATALOG_DSN`** (default SQLite); migrations versioned SQL files — swap provider without rewriting business logic |
| Archive vs voice cache | **`output/voice_cache/`** unchanged in M0; optional audio in `media_blobs` later |
| **Ingest timing** | **Locked: on_gen** — ingest each successful OpenRouter still/clip (and script snapshot) **immediately** after generation, even if upload later fails |

---

## M0 — Studio Catalog (dual vertical + coupled blobs)

Today the repo only persists **TTS** by content hash ([`output/voice_cache/`](output/voice_cache/)) and **wipes** scene working files on success ([`clear_pipeline_temps`](app/utils/run_cleanup.py)). M0 adds a **studio catalog**: two **decoupled** table families (Publish vs Cinema) sharing **content-addressed blobs** only.

### Verticals (decoupled semantics, coupled storage)

| Vertical | Pipelines | DB tables | On-disk canon |
|----------|-----------|-----------|----------------|
| **Publish** | Shorts + Long only | `publish_runs`, `publish_generations`, `publish_generation_blobs`, `publish_reuse_events` | `topics/`, existing YAML playlists — unchanged |
| **Cinema** | Movie only (M3 runtime) | `cinema_universes`, `cinema_series`, `cinema_runs`, `cinema_generations`, `cinema_generation_blobs`, `cinema_episodes` (M3) | `universes/*.yaml` source of truth; DB = index + ledger |
| **Shared (coupled)** | Both | `media_blobs`, `blob_origin` | `output/archive/blobs/{sha256[0:2]}/{sha256}.{ext}` — one hash, one file |
| **Bridge** | Cinema reads Publish blobs | `cross_vertical_blob_use` | explicit audit when movie uses shorts/long B-roll |

```mermaid
flowchart TB
  subgraph publishVert [Publish vertical]
    PR[publish_runs]
    PG[publish_generations]
    PR --> PG
  end
  subgraph cinemaVert [Cinema vertical]
    CU[cinema_universes]
    CR[cinema_runs]
    CG[cinema_generations]
    CU --> CR --> CG
  end
  subgraph sharedLayer [Shared coupled]
    MB[media_blobs]
  end
  subgraph bridgeLayer [Bridge]
    XV[cross_vertical_blob_use]
  end
  PG --> MB
  CG --> MB
  XV --> MB
```

**Publish lookup (M0):** never queries `cinema_*`. **Cinema lookup (M3):** `cinema_*` + optional bridge to `publish_generations` via `cross_vertical_blob_use` when `--allow-cross-pipeline-broll`.

### Lookup flow — Publish vertical (before OpenRouter)

```mermaid
flowchart LR
  Topic[topic or visual_prompt]
  Canon[canonical_hash]
  Exact[exact hit in publish_generations]
  Tags[tag pool channel or niche]
  Budget[reuse_ratio]
  OR[OpenRouter delta]
  Topic --> Canon --> Exact
  Exact -->|miss| Tags --> Budget --> OR
  Exact -->|hit| Reuse[copy blob into run temp]
```

| Tier | Inputs |
|------|--------|
| **Exact** | `canonical_hash` + `aspect_ratio` + `channel` or `niche` + `profile` |
| **Tag pool** | `mood`, `tags_json`, `scope` (`channel_scoped`, `niche_scoped`, `generic_broll`) |
| **Flashback (M3)** | `cross_vertical_blob_use` + aspect/scope policy — not shared `runs` table |

### Schema file: `output/clawupload_studio.db`

**Shared**

| Table | Columns (summary) |
|-------|-------------------|
| `schema_migrations` | `version`, `applied_at` |
| `media_blobs` | `id`, `sha256` UNIQUE, `file_path`, `media_type`, `byte_size`, `duration_sec`, `width`, `height`, `integrity_status`, `created_at` |
| `blob_origin` | `blob_id`, `origin_vertical` (`publish`\|`cinema`), `origin_run_id`, `origin_generation_id`, `created_at` |

**Publish vertical**

| Table | Columns (summary) |
|-------|-------------------|
| `publish_runs` | `id`, `pipeline` (`shorts`\|`long`), `profile`, `channel`, `niche`, `topic`, `aspect_ratio`, `status`, `youtube_video_id`, timestamps |
| `publish_generations` | `id`, `run_id`, `kind` (`script`\|`image`\|`video_clip`), `scene_index`, `canonical_hash`, `source`, `reused_from_generation_id`, `scope`, `channel`, `niche`, `mood`, `tags_json`, `prompt_normalized`, `payload_json`, `model_id`, `created_at` |
| `publish_generation_blobs` | `generation_id`, `blob_id`, `role` |
| `publish_reuse_events` | `consumer_run_id`, `consumer_generation_id`, `source_generation_id`, `scene_index`, `usage_role` (`primary`\|`reuse`), `created_at` |

**Cinema vertical** (DDL in M0; **rows** from M2/M3)

| Table | Columns (summary) |
|-------|-------------------|
| `cinema_universes` | `id`, `display_name`, `root_path`, `default_aspect_ratio`, `yaml_revision`, timestamps |
| `cinema_series` | `id`, `universe_id`, `display_name`, `config_path`, `created_at` |
| `cinema_runs` | `id`, `universe_id` NOT NULL, `series_id`, `profile`, `premise`, `aspect_ratio`, `duration_budget_sec`, `channel`, `status`, `youtube_video_id`, timestamps |
| `cinema_generations` | `id`, `run_id`, `universe_id` NOT NULL, `kind`, `scene_index`, `shot_index`, `canonical_hash`, `source`, `reused_from_generation_id`, `reused_blob_id`, `character_id`, `outfit_preset`, `payload_json`, `created_at` |
| `cinema_generation_blobs` | `generation_id`, `blob_id`, `role` |
| `cinema_episodes` | `series_id`, `run_id`, `episode_number`, `title` (M3) |

**Bridge**

| Table | Columns (summary) |
|-------|-------------------|
| `cross_vertical_blob_use` | `blob_id`, `source_vertical`, `source_generation_id`, `consumer_vertical`, `consumer_run_id`, `consumer_generation_id`, `usage_role` (`flashback`\|`broll`\|`montage`), `policy_flag`, `created_at` |

**Ingest (on_gen):** after each successful OpenRouter still/clip → copy to `output/archive/blobs/...`, upsert `media_blobs`, vertical generation row + link table, `blob_origin`. Temp wipe on upload success does not delete archived blobs.

**Integrity:** verify path + `sha256` before reuse; set `integrity_status=stale` if mismatch.

### Guardrails

| Rule | Behavior |
|------|----------|
| **Aspect lock** | No 16:9 → 9:16 Short without `--archive-allow-reframe` |
| **Scope** | Publish: channel/niche/generic; Cinema: universe-scoped; cross-vertical only via bridge + `--allow-cross-pipeline-broll` |
| **Freshness** | `reuse_ratio`, `max_reuses_per_asset_per_channel` in [`pipelines.yaml`](app/configs/pipelines.yaml) + StudioState `catalog.publish.*` |
| **Opt-out** | `--force-regen` / `--no-catalog` |

### Provider portability (swap SQLite without hassle)

| Layer | Location | Rule |
|-------|----------|------|
| **Domain** | `app/services/studio_catalog/domain/` | Dataclasses: `PublishRun`, `PublishGeneration`, `MediaBlob`, `CinemaRun`, … — **no SQL** |
| **Port** | `app/services/studio_catalog/ports.py` | `StudioCatalogPort` ABC: `publish_runs`, `publish_generations`, `blobs`, `cross_vertical` repos as protocols |
| **Facade** | `app/services/studio_catalog/catalog.py` | `get_studio_catalog()` — pipelines call **only** this + `PublishReuseService` / `CinemaReuseService` (M3) |
| **SQLite impl** | `app/services/studio_catalog/sqlite/` | `connection.py`, `repositories/*.py`, `migrate.py` |
| **Migrations** | `app/services/studio_catalog/migrations/*.sql` | Sequential, portable SQL (avoid SQLite-only tricks where possible); harness sensor checks applied version |
| **Config** | `CLAWUPLOAD_CATALOG_DSN` | Default `sqlite:///output/clawupload_studio.db`; future `postgresql://...` = new repo package implementing same ports |
| **Tests** | In-memory SQLite + **fake in-memory port** | Business tests use fake port; integration tests use SQLite file |

**Forbidden:** `import sqlite3` in `pipelines/`, `cli/`, or `cinema/` orchestrators — only `studio_catalog` backend imports the driver.

**Future provider (M5+ backlog):** add `studio_catalog/postgres/` implementing `StudioCatalogPort`; flip DSN; blob paths may move to S3 with `file_path` as URI — **domain unchanged**.

### Code placement (layering + zero-touch)

| New | Role |
|-----|------|
| **`app/services/studio_catalog/`** | domain, ports, facade, sqlite backend, migrations |
| **`app/services/publish_reuse/`** (or under catalog) | `canonical.py`, `lookup.py`, `ingest.py`, `policies.py` for Publish vertical |
| **Thin hooks** | [`image_generator`](app/services/media/image_generator.py), [`openrouter_video_generator`](app/services/video/openrouter_video_generator.py), script save — receive `publish_run_id` context |
| **Pipelines** | Create `publish_run` at start; pass `run_id` into media layer — minimal diff in shorts/long |
| **M4 API** | `/v1/publish/catalog/...`, `/v1/cinema/catalog/...`, `/v1/blobs/{sha256}` stats |

### M0 deliverables and acceptance

- `StudioCatalogPort` + SQLite backend + migrations applying all tables (cinema tables empty OK)
- Publish vertical wired: second shorts run reuses blob; mock proves fewer OpenRouter calls
- Portability: one test suite runs policy logic against **in-memory fake repository** (no SQL)
- Optional CLI: `studio catalog publish stats`
- [`harness/state/phases.json`](harness/state/phases.json): M0, `product_invariants.studio_catalog`
- **`.cursor/rules/studio-catalog.mdc`** + skill `studio-catalog-tdd`
- **`bash harness/verify.sh`** green

### Cinema coupling timeline

| Phase | Catalog work |
|-------|----------------|
| **M0** | Shared blobs + full `publish_*` + empty `cinema_*` DDL + bridge DDL |
| **M2** | `register_universe` / `register_series` sync from YAML → `cinema_universes`, `cinema_series` |
| **M3** | `cinema_runs`, `cinema_generations`, ingest, `lookup_flashback` via `cross_vertical_blob_use` |
| **M4** | Split HTTP surfaces per vertical |

---

## Architecture (parallel third pipeline)

```mermaid
flowchart TB
  subgraph control [ControlPlane]
    CLI["CLI universe + movie run"]
    API["Control API M4"]
    UI["Universe UI M4"]
  end
  subgraph pipelines [PipelinesLayer]
    Shorts[ShortsPipeline untouched]
    Long[LongVideoPipeline untouched]
    Movie[MoviePipeline new]
  end
  subgraph universe_svc [services/universe]
    Registry[UniverseRegistry CRUD]
    Memory[StoryMemory SeriesLedger]
    VoiceResolve[VoiceFallbackResolver]
  end
  subgraph cinema_svc [services/cinema]
    Budgeter[DurationBudgeter]
    Orchestrator[LLMOrchestrator cached prefix]
    Showrunner[BeatSheet role prompts]
    Continuity[ContinuitySupervisor]
    Director[DirectorEditor ShotPlanner]
    PromptCompiler[PromptCompiler]
    Visual[OpenRouterVisualBackend]
    Dialogue[DialogueTimeline]
    Meta[YouTubeMetadata episodic]
  end
  subgraph shared [Shared extensions only]
    Composer[composer.create_video optional cinema]
    Voice[voice_generator + voice_cache per char]
    Audio[audio_generator + shaper]
    Catalog[studio_catalog M0 publish plus blobs]
  end
  control --> Movie
  Movie --> universe_svc
  Movie --> cinema_svc
  cinema_svc --> shared
  Shorts --> Composer
  Long --> Composer
  Shorts --> Catalog
  Long --> Catalog
  Movie --> Catalog
```

**Layering:** `cli` / `scheduler` → `pipelines` → `services` → `core` / `utils` ([`.cursor/rules/02-architecture-layering.mdc`](.cursor/rules/02-architecture-layering.mdc)).

---

## Strict voice fallback matrix (product invariant)

| Condition | Audio mode | Assembly mode |
|---------|------------|----------------|
| XTTS reachable **and** every **selected** character has valid `speaker_wav` | Multi-character XTTS per dialogue line; cache key `hash(character_id + text + emotion)` | Full shot movie (hybrid stills + clips, character dialogue) |
| XTTS unreachable **or** any selected character **missing** voice | Single **narrator** via configured fallback (gTTS default); log structured `fallback_reason` | **Rolling movie**: continuous narration pacing, transitions, captions synced to narrator (see [`app/services/cinema/assembly_mode.py`](app/services/cinema/assembly_mode.py)) |

Resolver lives in **`services/universe/voice_fallback_resolver.py`** (M2); `MoviePipeline` branches before TTS spend.

---

## Canon data model

Root: **`universes/<universe_id>/`** (mounted in Docker like `topics/`).

| Entity | Path | Locks |
|--------|------|--------|
| Universe bible | `universe.yaml` | World rules, palette, style prefix, default aspect, narrator `speaker_wav`, optional `default_music_path`, `schema_version` |
| Production rules | `production_rules.yaml` | Cached LLM prefix: tone, rating, dialogue rules |
| Character sheet | `characters/<char_id>.yaml` | Immutable traits, `reference_images[]`, outfit presets, `speaker_wav` path |
| Character refs | `characters/<char_id>/refs/*` | Binary assets (gitignored) |
| Series arc (CLI: series) | `spinoffs/<series_id>.yaml` | Cast subset, timeline, tone, inherits parent canon (directory name unchanged) |
| Episode memory | `output/universes/<id>/memory.json` | Plot events, character state (location, outfit, injuries, relationships) |
| Series ledger | `output/universes/<id>/spinoffs/<series_id>/episodes.json` | Episode index, youtube_ids |
| Run artifact | `output/movies/<universe>/<run_id>/` | `manifest.json`, `beat_sheet.json`, `shot_list.json`, `continuity_report.json`, `final.mp4` |

**Memory write policy:** update ledger only after **successful upload** or explicit `--write-memory` with `--dry-run`.

---

## Production Team orchestration (services/cinema)

| Role | Module | Output |
|------|--------|--------|
| Duration budgeter | `duration_budgeter.py` | `scene_count`, word ceilings, pause/transition buffers **before** LLM |
| Showrunner | `llm_orchestrator.py` + `prompts.yaml` `cinema_beat_sheet` | JSON beat sheet |
| Screenwriter | per-scene calls + `cinema_scene_dialogue` | `DialogueTimeline` JSON |
| Continuity supervisor | `continuity_supervisor.py` | pass/fail + `continuity_report.json`; props, locations, outfits |
| Director / Editor | `shot_planner.py` + `cinema_shot_list` | `CinemaShot[]` with transitions, J/L hints |
| Prompt compiler | `prompt_compiler.py` | Deterministic visual prompt string |
| Visual backend | `visual_backend.py` + `openrouter_visual_backend.py` | Stills/clips; seeds in manifest |

**Token rules:** static prefix (bible + selected characters + outfit locks + schemas); sliding window (beat sheet + 3-line rolling summary + scene N−1 end state); JSON-only responses.

---

## Strict user selection (CLI / API)

Required for every `movie` run (no defaults that override missing user intent):

1. `--universe` / `--series` (optional series arc only if user chose one)
2. `--characters` (subset of universe cast)
3. `--outfits` (per-character preset; TTY picker maps char → preset)
4. `--profile movie_16x9|movie_9x16` **or** `--aspect` alias
5. `--duration` seconds (clamped to profile min/max in [`pipelines.yaml`](app/configs/pipelines.yaml))
6. `--premise` — what happens in **this** episode (feeds beat sheet)
7. `--channel` — YouTube OAuth channel for upload (must match a `movie_playlists[].channel` entry)

Interactive TTY: stepped menus mirroring Shorts channel selection pattern in [`app/cli/main.py`](app/cli/main.py); non-TTY **must fail fast** with clear missing-flag errors.

Optional: `--review-only` (stop after shot list + continuity report), `--dry-run`, respects [`runtime_overrides.pause_all_uploads`](app/core/state.py).

---

## Phased delivery (one pending phase at a time)

Bump **`M0`–`M5`** to **top** of [`harness/state/phases.json`](harness/state/phases.json); pause **`P1+`** phone-remote until **M5** completes (then resume backlog).

### M0 — Studio Catalog

See **§ M0 — Studio Catalog** above. Implement **Publish vertical + shared blobs + port/adapter**; cinema tables created, **no movie pipeline**.

---

### M1 — Harness and governance (after M0)

**Deliverables:**
- Insert phases `M1`–`M5` with acceptance blocks; mark intent version **1.5.0**; add **`movie_scene_limits`** + **`product_invariants.movie_video`** (aspect, burn_subtitles, duration caps)
- **AGENTS.md §1.1** cinema carve-out (new paths + limited composer/voice/checkpoint/docker edits)
- **`.cursor/rules/`**: `cinema-architecture.mdc`, `continuity-and-canon.mdc`, `prompt-caching-budget.mdc`, `editorial-and-transitions.mdc`, `voice-fallback-matrix.mdc`; `control-plane-ui.mdc` (globs for future UI)
- **`.cursor/skills/`**: `movie-universe-tdd`, `cinema-showrunner`, `cinema-continuity` (workflow docs)
- **Harness:** canon YAML sensor stub; architecture whitelist if needed for `get_movie_pipeline_config`
- **Docker:** `./universes:/app/universes:z` on clawupload/worker
- **Test skeletons** (empty/failing) for M2 schemas and layering imports

**Verify:** `bash harness/verify.sh`

---

### M2 — Universe, character, memory core + voice fallback

**Deliverables:**
- **`app/services/universe/`**: `schema.py`, `registry.py` (load/validate/save), `memory.py` (read + compact spec), `series.py` (series arc inheritance from `spinoffs/*.yaml`), `voice_fallback_resolver.py`
- **Catalog sync:** register universes/series into **`cinema_universes` / `cinema_series`** via `StudioCatalogPort` (YAML remains source of truth)
- **`universes/_example/`** seed bible + 2 characters + 1 series arc
- **`prompts.yaml`** cinema templates + JSON schema fixtures (**folded from old M1b**)
- **Tests:** registry, series inheritance, resolver matrix (all XTTS vs missing one char vs XTTS down)

**Out of scope:** full render, MoviePipeline

---

### M3 — Cinema orchestrator + MoviePipeline + CLI

**Deliverables:**
- **`app/services/cinema/`**: budgeter, orchestrator, continuity, shot_planner, prompt_compiler, dialogue_timeline, openrouter visual backend (protocol only stub OK for ComfyUI), `assembly_mode.py`, `youtube_metadata.py`
- **`app/pipelines/movie_pipeline.py`**: orchestration through upload; isolated `temp/movies/<run_id>/`, `output/movies/...`
- **`app/configs/pipelines.yaml`**: `movie_16x9`, `movie_9x16`; cost guards `max_scenes`, `max_llm_calls`
- **`playlists.yaml`** `movie_playlists` + **`config.py`** `get_movie_pipeline_config`, `get_playlist_for_universe`
- **CLI:** `studio universe` subapp (`list`, `show`, `init`, `character add`, `series add`); extend `run` with `--pipeline movie` + `--series` + strict validation
- **`checkpoint`**: movie fields (`universe_id`, `run_id`, paths to beat/shot JSON)
- **Composer:** optional `cinema_shots` + `assembly_mode` (hard cuts acceptable in M3)
- **`cinema_shot_adapter.py`**, **`generate_dialogue_audio`** (or equivalent), checkpoint stages + **`--resume`**, episode index on upload
- **Catalog integration:** `cinema_runs` / `cinema_generations` on every movie run; flashback via `cross_vertical_blob_use`; respect `--allow-cross-pipeline-broll`
- **Tests:** pipeline E2E with mocked OpenRouter/YouTube; **no mock** of continuity/budgeter logic; voice-fallback matrix; composer signature regression

**MVP at end of M3:** user-selected universe run produces mp4 + manifest; voice matrix honored; shorts/long regression green.

---

### M4 — Control API and UI (lockstep with CLI)

**Deliverables:**
- **Bootstrap Control API** if not already shipped (health, bearer auth, `POST /v1/runs`, `GET /v1/runs/{id}`) then movie-specific routes: universes CRUD, `POST /v1/movie/runs` with **same required fields** as CLI (including `--premise` / `--channel`)
- Microcontrollers in phases.json: `universe_registry`, `movie_produce`, `continuity_audit`
- Universe/Character/Series configuration UI (design tokens, 8-state machine per [AGENTS.md §4](AGENTS.md))
- No silent API defaults—400 on missing universe/cast/duration/aspect

**Depends on:** M3 CLI contracts frozen

---

### M5 — Pluggable consistency adapter + polish + backlog resume

**Deliverables:**
- **`ComfyUIVisualBackend`** (or Replicate) implementing `VisualBackend`
- Composer **transitions + J/L-cut audio** polish; shorts/long regression suite
- **Publish package:** SRT export + captions upload for `movie_16x9`; optional thumbnail; [`docs/OPERATIONS_MANUAL.md`](docs/OPERATIONS_MANUAL.md) movie section; `movie_pipeline_flow.svg`
- **Memory writeback** compaction + series episode ledger (if not fully done in M3)
- Mark **M5 done**; resume **`P1` topic audit** and remaining `P2–P9` per original roadmap

---

## Gap review items mapped to phases

| Gap | Phase |
|-----|--------|
| Role-separated prompts, production_rules.yaml | M2 |
| Props/locations/state in continuity + memory | M2 schema; M3 supervisor |
| Dialogue timeline + per-char voice cache | M3 |
| Shot planner separate from scene_builder | M3 |
| Episodic YouTube metadata, movie_playlists | M3 |
| Rich checkpoint, run manifest | M3 |
| Continuity report, review-only gate | M3 |
| SRT/thumbnails/docs/SVG | M5 |
| ComfyUI execution | M5 |

---

## Missed components review (v2 audit)

Audit against [`ClawUpload_System_Design copy.md`](ClawUpload_System_Design%20copy.md), [`harness/state/phases.json`](harness/state/phases.json), and current `app/` (no `app/api/` yet). Items below were **not** spelled out in the v2 plan body or need explicit acceptance criteria.

### A. Platform dependencies (block M4 if ignored)

| Miss | Why it matters | Phase fix |
|------|----------------|-----------|
| **Control API does not exist** | M4 assumes FastAPI + `/v1/movie/runs`; repo has CLI-only today; phone roadmap **P0–P3** describe the HTTP stack | **M4 must include** thin Control service bootstrap (health, auth, runs job id) **or** insert **M3.5 / P0-min** before movie UI; document in `phases.json` as `depends_on` |
| **`POST /v1/runs` + progress** | Movie runs are long; phone needs async job + stage polling like phases **P3** | M4: reuse same run-id contract for movie; optional Celery task **after** sync CLI path works (M5 or backlog) |
| **StudioState `config_allowlist`** | Only `shorts.*` / `long.*` documented; no `movie.*` keys | M2/M4: add allowlist entries e.g. `active_configurations.movie.last_universe` (**TTY hint only**, never auto-run); `movie_scene_limits` in `phases.json` parallel to `long_scene_limits` |
| **Omni Settings / BYOK** | Upload still needs `YOUTUBE_ACCESS_TOKEN_JSON_<CHANNEL>` per [`playlists.yaml`](app/configs/playlists.yaml) pattern | M3: `movie_playlists[].channel` required; **explicit `--channel` or universe-bound channel** on every upload run (no silent default channel) |

### B. User inputs still underspecified

| Miss | Recommendation |
|------|----------------|
| **Episode premise** | Require **`--premise`** (or interactive prompt): one-sentence “what happens this episode”; feeds beat sheet; no auto-generated premise |
| **YouTube destination** | Require **`--channel`** (or pick from `movie_playlists` in TTY) in addition to universe |
| **Optional creative flags** | Document `--review-only`, `--write-memory`, `--dry-run`, `--no-upload` in strict selection section (already partial) |
| **num_images / num_videos** | **Not** user flags by default—**duration budgeter** derives scene count and image/clip split (like long `num_scenes`/`num_images`); optional `--num-scenes` override with profile max caps |

### C. Audio / voice integration gaps

| Miss | Recommendation |
|------|----------------|
| **`VoiceConfig` is single `speaker_wav`** | M3: `DialogueVoicePlan` or extend cache in `voice_generator` with **`character_id` + `speaker_wav` in `_content_hash`**; avoid breaking shorts `get_voice_config_from_pipeline` |
| **`generate_audio` + `Scene.text`** | Dialogue mode needs **`generate_dialogue_audio(dialogue_timeline, voice_plan)`** in `services/cinema/` or `audio_generator` extension; **rolling narrator** mode reuses single-narrator script string + existing scene path |
| **`finalize_successful_run` clears all voice cache** | M3: either namespace cache keys by `run_id` prefix or **selective clear** for movie so multi-episode dev does not flush shorts cache; document in voice-fallback rule |
| **Narrator voice in narrator mode** | Use universe `narrator_speaker_wav` if XTTS up, else gTTS; distinct from character map |
| **phases `voice_plane`** | Status UI (M4) should show **movie effective mode** (`multi_xtts` \| `narrator_gtts`) per run, not only global XTTS reachability |

### D. Video assembly and editorial

| Miss | Recommendation |
|------|----------------|
| **`CinemaShot` → `Scene` adapter** | M3: `cinema_shot_adapter.py` maps shots to `list[Scene]` for `create_video` without changing `scene_builder.build_scenes` for shorts/long |
| **Shots vs scenes** | Plan should state default: **1 shot = 1 composer segment** in M3; multi-shot scenes deferred to M5 |
| **`burn_subtitles` policy** | Define in `pipelines.yaml`: `movie_9x16` → `burn_subtitles: true` (like shorts); `movie_16x9` → `false` + SRT sidecar (M5 upload) |
| **Music** | Reuse `universe.default_music_path` + `CLAWUPLOAD_INCLUDE_MUSIC*` / StudioState `audio.*`; scene-level ducking spec in **M5** (M3: global bed only) |
| **J/L cuts** | Require separate audio stems or offset metadata in `shot_list.json`; composer changes in M5—M3 documents “hard cut only” in manifest |

### E. State, checkpoint, resume

| Miss | Recommendation |
|------|----------------|
| **Single `temp/run_state.json`** | Add `pipeline_type: "movie"` + refuse resume if type mismatch (existing behavior); add stages: `beat_sheet`, `shot_list`, `visuals`, `compose`, `upload` |
| **Partial failure artifacts** | Always write `beat_sheet.json` / `shot_list.json` to `output/movies/...` before visuals; `--resume` from last completed stage (M3 acceptance) |
| **Continuity failure policy** | Default: **fail run** with `continuity_report.json`; optional `--continuity-repair` (one LLM repair pass) in M5 |
| **Episode index** | Auto-assign `episode_number` from series ledger on successful upload; title template `{episode}` in universe YAML |

### F. Canon schema depth

| Miss | Recommendation |
|------|----------------|
| **Props / locations registries** | Add optional `props/<id>.yaml`, `locations/<id>.yaml` or inline lists in universe bible; continuity references IDs |
| **Reference asset governance** | M2: validate paths, max image size, `.gitignore` for `universes/**/refs/**` and `output/universes/**` |
| **Schema versioning** | `schema_version` + harness sensor rejects unknown major versions |
| **OpenRouter model overrides** | Per-profile `image_model` / `video_model` in `pipelines.yaml`; optional per-universe override field |

### G. CLI / ops / docs

| Miss | Recommendation |
|------|----------------|
| **`run.sh` help examples** | M3: add movie + `studio universe` examples |
| **`list` command** | M3: `list universes` or `studio universe list` (duplicate OK); `list` may show movie profiles |
| **`app/main.py` legacy runner** | Minimal `movie` branch like CLI (or deprecate with note) |
| **Scheduler** | Explicit **out of scope** for M1–M5 (Shorts-only scheduler); movie = manual/ API-triggered only |
| **Celery** | No `run_movie_pipeline_task` until post-M3; M4 API may enqueue later |
| **System design / SVG assets** | M5: update [`ClawUpload_System_Design copy.md`](ClawUpload_System_Design%20copy.md) + `assets/svg_files/` third pipeline; M1 stub link in OPERATIONS_MANUAL |
| **`./run.sh list`** vs **`studio`** | Plan assumes Typer app named `studio` inside container—confirm `main.py` entry (`python -m cli.main`) matches `studio universe` nesting (M1 CLI structure task) |

### H. Layering and harness

| Miss | Recommendation |
|------|----------------|
| **`services/cinema` → `services/universe`** | Allowed; **`universe` must not import `cinema`** |
| **`pipelines/movie` → both** | Allowed; no `services` → `pipelines` except whitelisted `tasks.py` |
| **Architecture whitelist** | If movie Celery task added later, whitelist in [`harness/sensors/architecture_fitness.py`](harness/sensors/architecture_fitness.py) |
| **`product_invariants` in phases.json** | M1: add `movie_video` block (aspect, burn_subtitles, duration caps) next to `shorts_video` / `long_video` |

### J. Studio catalog (integration checkpoints)

| Miss | Recommendation |
|------|----------------|
| **Temp wipe vs catalog** | on_gen ingest copies to `output/archive/blobs/` before temp wipe |
| **Vertical isolation** | Publish reuse queries **only** `publish_*`; cinema never mutates publish rows |
| **DB provider swap** | All SQL confined to `studio_catalog/sqlite/`; pipelines use `StudioCatalogPort` only |
| **Semantic embeddings** | Tag JSON in M0; vectors backlog after M5 |
| **Channel repetition** | `publish_reuse_events` aggregates for freshness caps |

### I. Testing and verification

| Miss | Recommendation |
|------|----------------|
| **Regression guard** | M3: dedicated test that shorts + long `create_video` call signatures unchanged |
| **Voice fallback matrix tests** | Four cases: all voices + XTTS; one missing voice; XTTS down; rolling vs dialogue assembly output paths |
| **Mock boundary** | HTTP mock for OpenRouter + YouTube only; do not mock budgeter/continuity/prompt_compiler |
| **Docker verify** | M1 acceptance: `universes/` mount present in `docker-compose.yml` (worker + clawupload) |

---

## AGENTS.md §1.1 carve-out (summary)

**Allowed:** `services/studio_catalog/**`, `services/publish_reuse/**` (if split), `output/clawupload_studio.db`, `output/archive/blobs/**`, thin hooks in image/video/script (M0); plus `movie_pipeline.py`, `services/universe/**`, `services/cinema/**`, additive CLI, `pipelines.yaml` movie + `catalog.publish` keys, `playlists.yaml` movie section, `universes/**`, docker mount, optional composer/voice/cache/checkpoint extensions.

**Forbidden:** changing shorts/long control flow, `scene_builder` contract for existing pipelines, topic_store behavior.

**Register only:** `main.py` / `cli` pipeline enum includes `movie` (minimal wiring).

---

## Master agent prompt (copy to coding agent)

```markdown
You are implementing the parallel Short Movie / Universe engine for ClawUpload.

HARD CONSTRAINTS
1. Zero-touch: Do NOT modify shorts/long pipeline logic or their tests except minimal registration of `--pipeline movie`. New code in `app/pipelines/movie_pipeline.py`, `app/services/universe/`, `app/services/cinema/`, CLI subcommands. Layering: cli -> pipelines -> services -> core/utils.
2. TDD first for every phase.
3. ONE pending phase at a time per harness/state/phases.json (M0 -> M1 -> M2 -> M3 -> M4 -> M5).
4. Strict user selection: never auto-pick universe, series, cast, outfits, aspect (16:9|9:16), max_duration_seconds.
5. Voice fallback matrix: multi-char XTTS only if XTTS up AND all selected characters have speaker_wav; else narrator fallback + rolling_movie assembly; log fallback_reason.
6. Token optimization: static cacheable prefix; sliding-window memory; duration budgeter before script; JSON schemas in prompts.yaml.
7. Run `bash harness/verify.sh` before completing each phase.

START WITH M0 ONLY: StudioCatalogPort + SQLite backend, dual-vertical schema, publish lookup+ingest, portability tests, phases.json M0, studio-catalog .cursor rule. Stop after M0 passes verify.

THEN M1: phases.json movie phases, .cursor cinema rules + skills, AGENTS §1.1, test skeletons, universes docker mount.
```

---

## Success criteria

| Milestone | Criteria |
|-----------|----------|
| End M0 | `clawupload_studio.db` + port layer; publish reuse proven; fake-repo tests; verify green |
| End M1 | Rules/skills exist; phases reprioritized; verify green |
| End M2 | Example universe loads; voice resolver tested; prompts/schemas validated |
| End M3 | Full movie run with explicit CLI flags; manifest + optional upload; voice matrix works |
| End M4 | API/UI parity with CLI required fields |
| End M5 | Optional ComfyUI backend; editorial polish; docs; phone backlog resumed |

---

## Risks

| Risk | Mitigation |
|------|------------|
| OpenRouter weak face lock | Prompt compiler + refs; M5 adapter |
| Long runs cost | max_scenes, max_llm_calls, review-only |
| Composer regression | Optional API; dedicated regression tests |
| M4 scope creep | Freeze CLI DTO in M3 before UI |