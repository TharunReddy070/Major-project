"""Database row models for typed repository outputs."""

from __future__ import annotations

from pydantic import BaseModel


class BomSnapshotRow(BaseModel):
    id: int
    created_at: str
    canonical_hash: str
    payload_json: str


class AuditEventRow(BaseModel):
    id: int
    created_at: str
    event_type: str
    server_id: str | None
    tool_name: str | None
    decision: str
    reason: str
    latency_ms: int
    details_json: str
