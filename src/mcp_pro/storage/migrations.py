"""Database schema migrations."""

from __future__ import annotations

import sqlite3


def run_migrations(connection: sqlite3.Connection) -> None:
    """Apply idempotent schema setup for V1."""
    cursor = connection.cursor()

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS bom_snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            canonical_hash TEXT NOT NULL,
            payload_json TEXT NOT NULL
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS server_runtime_state (
            server_id TEXT PRIMARY KEY,
            status TEXT NOT NULL,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            details_json TEXT NOT NULL
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS policy_rules (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            action TEXT NOT NULL,
            reason TEXT NOT NULL,
            server_id TEXT,
            tool_name TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS audit_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            event_type TEXT NOT NULL,
            server_id TEXT,
            tool_name TEXT,
            decision TEXT NOT NULL,
            reason TEXT NOT NULL,
            latency_ms INTEGER NOT NULL,
            details_json TEXT NOT NULL
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS gateway_sessions (
            session_id TEXT PRIMARY KEY,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            last_seen_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            client_info TEXT
        )
        """
    )

    # --- V2 tables for UI-managed resources ---

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS managed_servers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            server_id TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            enabled INTEGER NOT NULL DEFAULT 1,
            config_json TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS policy_config (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )

    # Performance indexes for audit filtering
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_audit_decision ON audit_events(decision)"
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_audit_server ON audit_events(server_id)"
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_audit_created ON audit_events(created_at)"
    )

    connection.commit()
