CREATE TABLE IF NOT EXISTS schema_migrations (
    version INTEGER PRIMARY KEY,
    applied_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS media_blobs (
    id TEXT PRIMARY KEY,
    sha256 TEXT NOT NULL UNIQUE,
    file_path TEXT NOT NULL,
    media_type TEXT NOT NULL,
    byte_size INTEGER NOT NULL DEFAULT 0,
    duration_sec REAL,
    width INTEGER,
    height INTEGER,
    integrity_status TEXT NOT NULL DEFAULT 'ok',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS blob_origin (
    blob_id TEXT NOT NULL REFERENCES media_blobs(id),
    origin_vertical TEXT NOT NULL,
    origin_run_id TEXT NOT NULL,
    origin_generation_id TEXT,
    created_at TEXT NOT NULL,
    PRIMARY KEY (blob_id, origin_run_id)
);

CREATE TABLE IF NOT EXISTS publish_runs (
    id TEXT PRIMARY KEY,
    pipeline TEXT NOT NULL,
    profile TEXT NOT NULL,
    channel TEXT,
    niche TEXT,
    topic TEXT NOT NULL,
    aspect_ratio TEXT NOT NULL,
    status TEXT NOT NULL,
    youtube_video_id TEXT,
    started_at TEXT NOT NULL,
    completed_at TEXT
);

CREATE TABLE IF NOT EXISTS publish_generations (
    id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL REFERENCES publish_runs(id),
    kind TEXT NOT NULL,
    scene_index INTEGER,
    canonical_hash TEXT NOT NULL,
    source TEXT NOT NULL,
    reused_from_generation_id TEXT,
    scope TEXT NOT NULL,
    channel TEXT,
    niche TEXT,
    mood TEXT,
    tags_json TEXT,
    prompt_normalized TEXT,
    payload_json TEXT,
    model_id TEXT,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_publish_generations_hash
    ON publish_generations (canonical_hash, kind);

CREATE TABLE IF NOT EXISTS publish_generation_blobs (
    generation_id TEXT NOT NULL REFERENCES publish_generations(id),
    blob_id TEXT NOT NULL REFERENCES media_blobs(id),
    role TEXT NOT NULL,
    PRIMARY KEY (generation_id, blob_id, role)
);

CREATE TABLE IF NOT EXISTS publish_reuse_events (
    id TEXT PRIMARY KEY,
    consumer_run_id TEXT NOT NULL,
    consumer_generation_id TEXT NOT NULL,
    source_generation_id TEXT NOT NULL,
    scene_index INTEGER,
    usage_role TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS cinema_universes (
    id TEXT PRIMARY KEY,
    display_name TEXT NOT NULL,
    root_path TEXT NOT NULL,
    default_aspect_ratio TEXT NOT NULL,
    yaml_revision TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS cinema_series (
    id TEXT PRIMARY KEY,
    universe_id TEXT NOT NULL REFERENCES cinema_universes(id),
    display_name TEXT NOT NULL,
    config_path TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS cinema_runs (
    id TEXT PRIMARY KEY,
    universe_id TEXT NOT NULL REFERENCES cinema_universes(id),
    series_id TEXT REFERENCES cinema_series(id),
    profile TEXT NOT NULL,
    premise TEXT NOT NULL,
    aspect_ratio TEXT NOT NULL,
    duration_budget_sec REAL NOT NULL,
    channel TEXT NOT NULL,
    status TEXT NOT NULL,
    youtube_video_id TEXT,
    started_at TEXT NOT NULL,
    completed_at TEXT
);

CREATE TABLE IF NOT EXISTS cinema_generations (
    id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL REFERENCES cinema_runs(id),
    universe_id TEXT NOT NULL REFERENCES cinema_universes(id),
    kind TEXT NOT NULL,
    scene_index INTEGER,
    shot_index INTEGER,
    canonical_hash TEXT,
    source TEXT NOT NULL,
    reused_from_generation_id TEXT,
    reused_blob_id TEXT REFERENCES media_blobs(id),
    character_id TEXT,
    outfit_preset TEXT,
    payload_json TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS cinema_generation_blobs (
    generation_id TEXT NOT NULL REFERENCES cinema_generations(id),
    blob_id TEXT NOT NULL REFERENCES media_blobs(id),
    role TEXT NOT NULL,
    PRIMARY KEY (generation_id, blob_id, role)
);

CREATE TABLE IF NOT EXISTS cinema_episodes (
    series_id TEXT NOT NULL REFERENCES cinema_series(id),
    run_id TEXT NOT NULL UNIQUE REFERENCES cinema_runs(id),
    episode_number INTEGER NOT NULL,
    title TEXT,
    PRIMARY KEY (series_id, episode_number)
);

CREATE TABLE IF NOT EXISTS cross_vertical_blob_use (
    id TEXT PRIMARY KEY,
    blob_id TEXT NOT NULL REFERENCES media_blobs(id),
    source_vertical TEXT NOT NULL,
    source_generation_id TEXT NOT NULL,
    consumer_vertical TEXT NOT NULL,
    consumer_run_id TEXT NOT NULL,
    consumer_generation_id TEXT NOT NULL,
    usage_role TEXT NOT NULL,
    policy_flag TEXT,
    created_at TEXT NOT NULL
);