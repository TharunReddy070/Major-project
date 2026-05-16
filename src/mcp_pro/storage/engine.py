"""SQLite engine helpers."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from mcp_pro.storage.migrations import run_migrations


def open_connection(db_path: Path) -> sqlite3.Connection:
    """Open a sqlite connection and ensure schema exists."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(db_path, check_same_thread=False)
    connection.row_factory = sqlite3.Row
    run_migrations(connection)
    return connection
