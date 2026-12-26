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
    return applied