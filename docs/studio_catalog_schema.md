# Studio catalog schema

**Database file:** `output/clawupload_studio.db`  
**DSN:** `CLAWUPLOAD_CATALOG_DSN` (default `sqlite:///output/clawupload_studio.db`; tests may use `memory://`)  
**DDL source:** [`app/services/studio_catalog/migrations/`](../app/services/studio_catalog/migrations/) (`001`, `002_vertical_blob_bridge_audit.sql`, `003_publish_reuse_global.sql`)

## Purpose

The catalog **indexes** generated media and run metadata. It does **not** replace:

- `topics/` (shorts queues)
- `universes/*.yaml` (movie canon)
- `output/voice_cache/` (TTS)

Archived files live at `output/archive/blobs/{sha256[0:2]}/{sha256}.{ext}`.

## Verticals

| Vertical | Pipelines | Tables |
|----------|-----------|--------|
| Publish | shorts, long | `publish_*` |
| Cinema | movie | `cinema_*` |
| Shared archive | both | `media_blobs`, `blob_origin` (bytes dedup only) |
| Legacy bridge audit | dormant under `cinema_only` | `vertical_blob_bridge_audit` |

Reuse is **vertical-local**: shorts/long query `publish_generations` only; movie queries `cinema_generations` only. Normal operation does **not** cross vertical indexes.

```mermaid
erDiagram
  publish_runs ||--o{ publish_generations : has
  publish_generations }o--|| media_blobs : publish_generation_blobs
  cinema_universes ||--o{ cinema_runs : scopes
  cinema_runs ||--o{ cinema_generations : has
  cinema_generations }o--o| media_blobs : cinema_generation_blobs
```

## Tables

### `schema_migrations`

| Column | Type | Notes |
|--------|------|-------|
| version | INTEGER PK | Migration number from filename prefix |
| applied_at | TEXT | UTC ISO timestamp |

### `media_blobs` (shared)

| Column | Type | Notes |
|--------|------|-------|
| id | TEXT PK | UUID |
| sha256 | TEXT UNIQUE | Content hash |
| file_path | TEXT | Archive path or future URI |
| media_type | TEXT | image, video, audio |
| byte_size | INTEGER | |
| duration_sec | REAL | optional |
| width, height | INTEGER | optional |
| integrity_status | TEXT | ok, stale |
| created_at | TEXT | |

**When:** Successful on_gen ingest from publish or cinema generators.

### `blob_origin` (shared)

| Column | Type | Notes |
|--------|------|-------|
| blob_id | TEXT FK | |
| origin_vertical | TEXT | publish \| cinema |
| origin_run_id | TEXT | |
| origin_generation_id | TEXT | nullable |
| created_at | TEXT | |

### `publish_runs`

| Column | Type | Notes |
|--------|------|-------|
| id | TEXT PK | |
| pipeline | TEXT | shorts \| long |
| profile | TEXT | e.g. shorts_idea |
| channel, niche | TEXT | nullable |
| topic | TEXT | |
| aspect_ratio | TEXT | 9:16 or 16:9 |
| status | TEXT | running, completed, failed |
| youtube_video_id | TEXT | optional |
| started_at, completed_at | TEXT | |

**When:** Start of `publish_catalog_session` in shorts/long pipeline.

### `publish_generations`

| Column | Type | Notes |
|--------|------|-------|
| id | TEXT PK | |
| run_id | TEXT FK | publish_runs |
| kind | TEXT | script, image, video_clip |
| scene_index | INTEGER | optional |
| canonical_hash | TEXT | Reuse lookup key (prompt + aspect + pipeline + profile + model; not channel) |
| source | TEXT | openrouter, publish_reuse, publish_reuse_similar |
| reused_from_generation_id | TEXT | optional |
| scope | TEXT | channel_scoped, niche_scoped, generic_broll |
| channel, niche, mood | TEXT | optional |
| tags_json, payload_json | TEXT | optional |
| prompt_normalized | TEXT | optional |
| model_id | TEXT | optional |
| created_at | TEXT | |

**When:** After OpenRouter success (ingest) or on reuse copy.

### `publish_generation_blobs`

Links `publish_generations` to `media_blobs` with `role` (e.g. primary).

### `publish_reuse_events`

Audit trail when a run copies an existing generation (usage_role: reuse).

### `cinema_universes`

| Column | Type | Notes |
|--------|------|-------|
| id | TEXT PK | universe id |
| display_name | TEXT | |
| root_path | TEXT | universes/<id> |
| default_aspect_ratio | TEXT | |
| yaml_revision | TEXT | schema_version from YAML |
| created_at, updated_at | TEXT | |

**When:** `UniverseRegistry.sync_to_catalog()`.

### `cinema_series`

Index of `universes/<id>/spinoffs/<series_id>.yaml`.

### `cinema_runs`

| Column | Type | Notes |
|--------|------|-------|
| id | TEXT PK | |
| universe_id | TEXT FK | |
| series_id | TEXT FK | optional |
| profile | TEXT | movie_16x9, movie_9x16 |
| premise | TEXT | |
| aspect_ratio | TEXT | |
| duration_budget_sec | REAL | |
| channel | TEXT | YouTube channel |
| status | TEXT | |
| youtube_video_id | TEXT | optional |
| started_at, completed_at | TEXT | |

**When:** `cinema_catalog_session` on movie run.

### `cinema_generations`

| Column | Type | Notes |
|--------|------|-------|
| kind | TEXT | beat_sheet, shot_list, image, video_clip, … |
| payload_json | TEXT | Planning artifacts |
| character_id, outfit_preset | TEXT | optional for shots |

**When:** Planning mirror from movie pipeline; visual rows on M3 ingest.

### `cinema_episodes`

Series episode index: `series_id`, `run_id`, `episode_number`, `title`.

### `vertical_blob_bridge_audit`

Legacy audit when one vertical consumed a blob indexed under another. **Not used** when `catalog.cinema.mode` is `cinema_only` (default). Table renamed from `cross_vertical_blob_use` in migration 002.

## Reuse policy

| Vertical | Index | Strictness |
|----------|-------|------------|
| Publish (shorts/long) | `publish_generations` | Cost optimization: exact hash across channels, then similar-prompt overlap |
| Cinema (movie) | `cinema_generations` | Canon: `universe_id` required; flashback uses explicit `generation_id`; establishing match uses universe-scoped `canonical_hash` |

`CinemaCanonReuseService` never queries `publish_*`. `PublishReuseService` never queries `cinema_*`.

Shot list metadata (`reuse`, `flashback` on each scene) references **cinema** generation ids only; continuity supervisor fails closed on `publish_*` ids.

## Publish reuse tiers

| Tier | Status |
|------|--------|
| Exact `canonical_hash` + aspect, any channel when `cross_channel_reuse` | Implemented |
| Similar prompt overlap (`similarity.min_score`) after exact miss | Implemented |
| `reuse_ratio` | `<= 0` disables all publish reuse; otherwise exact always runs, then similarity is attempted with probability `reuse_ratio` |
| Script on_gen | Planned |

Cinema reuse stays exact / flashback-by-id and never reads `publish_*`.

## Code map

- Public imports: [`app/services/studio_catalog/api.py`](../app/services/studio_catalog/api.py)
- Package map: [`app/services/studio_catalog/README.md`](../app/services/studio_catalog/README.md)