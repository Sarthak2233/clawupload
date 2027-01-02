from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from core.logger import get_logger

logger = get_logger(__name__)

MIGRATIONS_DIR = Path(__file__).resolve().parents[2] / "migrations"


def _migration_files() -> list[Path]:
    return sorted(MIGRATIONS_DIR.glob("*.sql"))


def current_version(conn: sqlite3.Connection) -> int:
    try:
        row = conn.execute("SELECT MAX(version) FROM schema_migrations").fetchone()
        if row and row[0] is not None:
            return int(row[0])
    except sqlite3.OperationalError:
        pass
    return 0


def migrate(conn: sqlite3.Connection) -> int:
    applied = current_version(conn)
    for path in _migration_files():
        version = int(path.stem.split("_", 1)[0])
        if version <= applied:
            continue
        sql = path.read_text(encoding="utf-8")
        logger.info("Applying studio catalog migration %s", path.name)
        conn.executescript(sql)
        conn.execute(
            "INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?)",
            (version, datetime.now(timezone.utc).isoformat()),
        )
        conn.commit()
        applied = version
        if version == 3:
            recompute_publish_canonical_hashes(conn)
    return applied


def recompute_publish_canonical_hashes(conn: sqlite3.Connection) -> None:
    from services.studio_catalog.application.publish.canonical import scene_visual_hash

    rows = conn.execute(
        """
        SELECT g.id, g.prompt_normalized, g.model_id, r.aspect_ratio, r.pipeline, r.profile
        FROM publish_generations g
        JOIN publish_runs r ON r.id = g.run_id
        """
    ).fetchall()
    for row in rows:
        prompt = row["prompt_normalized"] or ""
        if not prompt:
            continue
        digest = scene_visual_hash(
            visual_prompt=prompt,
            aspect_ratio=row["aspect_ratio"] or "",
            pipeline=row["pipeline"] or "",
            profile=row["profile"] or "",
            model_id=row["model_id"],
        )
        conn.execute(
            "UPDATE publish_generations SET canonical_hash = ? WHERE id = ?",
            (digest, row["id"]),
        )
    conn.commit()