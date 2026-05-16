"""SQLite repositories."""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from mcp_pro.models.bom_models import BomSnapshot


class SqliteRepository:
    """Thin repository layer for dashboard and runtime state."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    def insert_bom_snapshot(self, snapshot: BomSnapshot) -> None:
        payload = snapshot.model_dump_json()
        self.connection.execute(
            "INSERT INTO bom_snapshots (canonical_hash, payload_json) VALUES (?, ?)",
            (snapshot.meta.canonical_hash, payload),
        )
        self.connection.commit()

    def get_latest_bom_snapshot(self) -> dict[str, Any] | None:
        row = self.connection.execute(
            "SELECT payload_json FROM bom_snapshots ORDER BY id DESC LIMIT 1"
        ).fetchone()
        if not row:
            return None
        return json.loads(str(row["payload_json"]))

    def replace_policy_rules(self, rules: list[dict[str, Any]]) -> None:
        self.connection.execute("DELETE FROM policy_rules")
        for rule in rules:
            target = rule.get("target", {})
            self.connection.execute(
                """
                INSERT INTO policy_rules (action, reason, server_id, tool_name)
                VALUES (?, ?, ?, ?)
                """,
                (
                    rule.get("action"),
                    rule.get("reason"),
                    target.get("server_id"),
                    target.get("tool_name"),
                ),
            )
        self.connection.commit()

    def list_policy_rules(self) -> list[dict[str, Any]]:
        rows = self.connection.execute(
            "SELECT id, action, reason, server_id, tool_name, created_at FROM policy_rules"
        ).fetchall()
        return [
            {
                "id": row["id"],
                "action": row["action"],
                "reason": row["reason"],
                "server_id": row["server_id"],
                "tool_name": row["tool_name"],
                "created_at": row["created_at"],
            }
            for row in rows
        ]

    def set_server_runtime_state(self, server_id: str, status: str, details: dict[str, Any]) -> None:
        self.connection.execute(
            """
            INSERT INTO server_runtime_state (server_id, status, details_json)
            VALUES (?, ?, ?)
            ON CONFLICT(server_id) DO UPDATE SET
              status=excluded.status,
              details_json=excluded.details_json,
              updated_at=CURRENT_TIMESTAMP
            """,
            (server_id, status, json.dumps(details, sort_keys=True)),
        )
        self.connection.commit()

    def list_server_runtime_state(self) -> list[dict[str, Any]]:
        rows = self.connection.execute(
            "SELECT server_id, status, updated_at, details_json FROM server_runtime_state"
        ).fetchall()
        output: list[dict[str, Any]] = []
        for row in rows:
            output.append(
                {
                    "server_id": row["server_id"],
                    "status": row["status"],
                    "updated_at": row["updated_at"],
                    "details": json.loads(str(row["details_json"])),
                }
            )
        return output

    def add_audit_event(
        self,
        *,
        event_type: str,
        server_id: str | None,
        tool_name: str | None,
        decision: str,
        reason: str,
        latency_ms: int,
        details: dict[str, Any],
    ) -> None:
        self.connection.execute(
            """
            INSERT INTO audit_events (
                event_type, server_id, tool_name, decision, reason, latency_ms, details_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                event_type,
                server_id,
                tool_name,
                decision,
                reason,
                latency_ms,
                json.dumps(details, sort_keys=True),
            ),
        )
        self.connection.commit()

    def list_audit_events(self, *, limit: int, offset: int) -> list[dict[str, Any]]:
        rows = self.connection.execute(
            """
            SELECT id, created_at, event_type, server_id, tool_name, decision, reason, latency_ms, details_json
            FROM audit_events
            ORDER BY id DESC
            LIMIT ? OFFSET ?
            """,
            (limit, offset),
        ).fetchall()
        output: list[dict[str, Any]] = []
        for row in rows:
            output.append(
                {
                    "id": row["id"],
                    "created_at": row["created_at"],
                    "event_type": row["event_type"],
                    "server_id": row["server_id"],
                    "tool_name": row["tool_name"],
                    "decision": row["decision"],
                    "reason": row["reason"],
                    "latency_ms": row["latency_ms"],
                    "details": json.loads(str(row["details_json"])),
                }
            )
        return output

    def upsert_gateway_session(self, session_id: str, client_info: str | None = None) -> None:
        self.connection.execute(
            """
            INSERT INTO gateway_sessions (session_id, client_info)
            VALUES (?, ?)
            ON CONFLICT(session_id) DO UPDATE SET
              last_seen_at=CURRENT_TIMESTAMP,
              client_info=COALESCE(excluded.client_info, gateway_sessions.client_info)
            """,
            (session_id, client_info),
        )
        self.connection.commit()

    def list_gateway_sessions(self) -> list[dict[str, Any]]:
        rows = self.connection.execute(
            "SELECT session_id, created_at, last_seen_at, client_info FROM gateway_sessions ORDER BY last_seen_at DESC"
        ).fetchall()
        return [
            {
                "session_id": row["session_id"],
                "created_at": row["created_at"],
                "last_seen_at": row["last_seen_at"],
                "client_info": row["client_info"],
            }
            for row in rows
        ]

    # --- Managed server CRUD ---

    def insert_managed_server(self, server_id: str, name: str, config_json: str) -> int:
        cursor = self.connection.execute(
            """
            INSERT INTO managed_servers (server_id, name, config_json)
            VALUES (?, ?, ?)
            """,
            (server_id, name, config_json),
        )
        self.connection.commit()
        return cursor.lastrowid or 0

    def get_managed_server(self, server_id: str) -> dict[str, Any] | None:
        row = self.connection.execute(
            "SELECT id, server_id, name, enabled, config_json, created_at, updated_at FROM managed_servers WHERE server_id = ?",
            (server_id,),
        ).fetchone()
        if not row:
            return None
        return {
            "id": row["id"],
            "server_id": row["server_id"],
            "name": row["name"],
            "enabled": bool(row["enabled"]),
            "config": json.loads(str(row["config_json"])),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def list_managed_servers(self) -> list[dict[str, Any]]:
        rows = self.connection.execute(
            "SELECT id, server_id, name, enabled, config_json, created_at, updated_at FROM managed_servers ORDER BY created_at"
        ).fetchall()
        return [
            {
                "id": row["id"],
                "server_id": row["server_id"],
                "name": row["name"],
                "enabled": bool(row["enabled"]),
                "config": json.loads(str(row["config_json"])),
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
            }
            for row in rows
        ]

    def update_managed_server(self, server_id: str, name: str, config_json: str) -> bool:
        cursor = self.connection.execute(
            """
            UPDATE managed_servers
            SET name = ?, config_json = ?, updated_at = CURRENT_TIMESTAMP
            WHERE server_id = ?
            """,
            (name, config_json, server_id),
        )
        self.connection.commit()
        return cursor.rowcount > 0

    def delete_managed_server(self, server_id: str) -> bool:
        cursor = self.connection.execute(
            "DELETE FROM managed_servers WHERE server_id = ?",
            (server_id,),
        )
        self.connection.commit()
        return cursor.rowcount > 0

    def set_managed_server_enabled(self, server_id: str, enabled: bool) -> bool:
        cursor = self.connection.execute(
            "UPDATE managed_servers SET enabled = ?, updated_at = CURRENT_TIMESTAMP WHERE server_id = ?",
            (1 if enabled else 0, server_id),
        )
        self.connection.commit()
        return cursor.rowcount > 0

    # --- Individual policy rule CRUD ---

    def insert_policy_rule(
        self,
        action: str,
        reason: str,
        server_id: str | None = None,
        tool_name: str | None = None,
    ) -> int:
        cursor = self.connection.execute(
            "INSERT INTO policy_rules (action, reason, server_id, tool_name) VALUES (?, ?, ?, ?)",
            (action, reason, server_id, tool_name),
        )
        self.connection.commit()
        return cursor.lastrowid or 0

    def get_policy_rule(self, rule_id: int) -> dict[str, Any] | None:
        row = self.connection.execute(
            "SELECT id, action, reason, server_id, tool_name, created_at FROM policy_rules WHERE id = ?",
            (rule_id,),
        ).fetchone()
        if not row:
            return None
        return {
            "id": row["id"],
            "action": row["action"],
            "reason": row["reason"],
            "server_id": row["server_id"],
            "tool_name": row["tool_name"],
            "created_at": row["created_at"],
        }

    def update_policy_rule(
        self,
        rule_id: int,
        action: str,
        reason: str,
        server_id: str | None = None,
        tool_name: str | None = None,
    ) -> bool:
        cursor = self.connection.execute(
            """
            UPDATE policy_rules
            SET action = ?, reason = ?, server_id = ?, tool_name = ?
            WHERE id = ?
            """,
            (action, reason, server_id, tool_name, rule_id),
        )
        self.connection.commit()
        return cursor.rowcount > 0

    def delete_policy_rule(self, rule_id: int) -> bool:
        cursor = self.connection.execute(
            "DELETE FROM policy_rules WHERE id = ?",
            (rule_id,),
        )
        self.connection.commit()
        return cursor.rowcount > 0

    # --- Policy config ---

    def get_policy_default_action(self) -> str:
        row = self.connection.execute(
            "SELECT value FROM policy_config WHERE key = 'default_action'"
        ).fetchone()
        if not row:
            return "allow"
        return str(row["value"])

    def set_policy_default_action(self, action: str) -> None:
        self.connection.execute(
            """
            INSERT INTO policy_config (key, value, updated_at)
            VALUES ('default_action', ?, CURRENT_TIMESTAMP)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = CURRENT_TIMESTAMP
            """,
            (action,),
        )
        self.connection.commit()

    # --- BOM history ---

    def list_bom_snapshots(self, *, limit: int = 50, offset: int = 0) -> list[dict[str, Any]]:
        rows = self.connection.execute(
            "SELECT id, canonical_hash, created_at FROM bom_snapshots ORDER BY id DESC LIMIT ? OFFSET ?",
            (limit, offset),
        ).fetchall()
        return [
            {
                "id": row["id"],
                "canonical_hash": row["canonical_hash"],
                "created_at": row["created_at"],
            }
            for row in rows
        ]

    def get_bom_snapshot(self, snapshot_id: int) -> dict[str, Any] | None:
        row = self.connection.execute(
            "SELECT id, canonical_hash, created_at, payload_json FROM bom_snapshots WHERE id = ?",
            (snapshot_id,),
        ).fetchone()
        if not row:
            return None
        return {
            "id": row["id"],
            "canonical_hash": row["canonical_hash"],
            "created_at": row["created_at"],
            "payload": json.loads(str(row["payload_json"])),
        }

    # --- Filtered audit queries ---

    def _build_audit_where(
        self,
        decision: str | None = None,
        server_id: str | None = None,
        tool_name: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
    ) -> tuple[str, list[Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if decision:
            clauses.append("decision = ?")
            params.append(decision)
        if server_id:
            clauses.append("server_id = ?")
            params.append(server_id)
        if tool_name:
            clauses.append("tool_name LIKE ?")
            params.append(f"%{tool_name}%")
        if date_from:
            clauses.append("created_at >= ?")
            params.append(date_from)
        if date_to:
            clauses.append("created_at <= ?")
            params.append(date_to)
        where = " AND ".join(clauses) if clauses else "1=1"
        return where, params

    def list_audit_events_filtered(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
        decision: str | None = None,
        server_id: str | None = None,
        tool_name: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
    ) -> list[dict[str, Any]]:
        where, params = self._build_audit_where(decision, server_id, tool_name, date_from, date_to)
        rows = self.connection.execute(
            f"""
            SELECT id, created_at, event_type, server_id, tool_name, decision, reason, latency_ms, details_json
            FROM audit_events
            WHERE {where}
            ORDER BY id DESC
            LIMIT ? OFFSET ?
            """,
            (*params, limit, offset),
        ).fetchall()
        output: list[dict[str, Any]] = []
        for row in rows:
            output.append(
                {
                    "id": row["id"],
                    "created_at": row["created_at"],
                    "event_type": row["event_type"],
                    "server_id": row["server_id"],
                    "tool_name": row["tool_name"],
                    "decision": row["decision"],
                    "reason": row["reason"],
                    "latency_ms": row["latency_ms"],
                    "details": json.loads(str(row["details_json"])),
                }
            )
        return output

    def get_audit_event(self, event_id: int) -> dict[str, Any] | None:
        row = self.connection.execute(
            "SELECT id, created_at, event_type, server_id, tool_name, decision, reason, latency_ms, details_json FROM audit_events WHERE id = ?",
            (event_id,),
        ).fetchone()
        if not row:
            return None
        return {
            "id": row["id"],
            "created_at": row["created_at"],
            "event_type": row["event_type"],
            "server_id": row["server_id"],
            "tool_name": row["tool_name"],
            "decision": row["decision"],
            "reason": row["reason"],
            "latency_ms": row["latency_ms"],
            "details": json.loads(str(row["details_json"])),
        }

    def count_audit_events_filtered(
        self,
        *,
        decision: str | None = None,
        server_id: str | None = None,
        tool_name: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
    ) -> int:
        where, params = self._build_audit_where(decision, server_id, tool_name, date_from, date_to)
        row = self.connection.execute(
            f"SELECT COUNT(*) as cnt FROM audit_events WHERE {where}",
            params,
        ).fetchone()
        return int(row["cnt"]) if row else 0
