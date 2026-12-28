from __future__ import annotations

import os
import sqlite3
from urllib.parse import urlparse

from core.logger import get_logger

logger = get_logger(__name__)

DEFAULT_DSN = "sqlite:///output/clawupload_studio.db"


def resolve_sqlite_path(dsn: str | None = None) -> str:
    raw: str = dsn or os.getenv("CLAWUPLOAD_CATALOG_DSN") or DEFAULT_DSN
    if not raw.startswith("sqlite:"):
        raise ValueError(
            f"Only sqlite DSN is supported by the sqlite backend; got {raw!r}. "
            "Use CLAWUPLOAD_CATALOG_DSN=sqlite:///path/to.db or memory:// for tests."
        )
    if raw.startswith("sqlite:////"):
        return raw[len("sqlite://") :]
    if raw.startswith("sqlite:///"):
        return raw[len("sqlite:///") :]
    parsed = urlparse(raw)
    return str(parsed.path or "output/clawupload_studio.db")


def connect(dsn: str | None = None) -> sqlite3.Connection:
    path = resolve_sqlite_path(dsn)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn