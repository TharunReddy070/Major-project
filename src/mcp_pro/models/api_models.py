"""Request and response models for the v1 REST API."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

# --- Server models ---


class ServerCreateRequest(BaseModel):
    server_id: str = Field(pattern=r"^[a-z0-9-]+$")
    name: str
    command: str | None = None
    args: list[str] = Field(default_factory=list)
    env: dict[str, str] = Field(default_factory=dict)
    enabled: bool = True
    owner: str = "platform"
    transport: Literal["stdio", "http"] = "stdio"
    url: str | None = None
    description: str = ""
    timeouts: dict[str, int] = Field(default_factory=lambda: {
        "connect_seconds": 15,
        "list_seconds": 45,
        "call_seconds": 60,
    })
    auth: dict[str, Any] = Field(default_factory=lambda: {"mode": "none"})


class ServerUpdateRequest(BaseModel):
    name: str | None = None
    command: str | None = None
    args: list[str] | None = None
    env: dict[str, str] | None = None
    enabled: bool | None = None
    owner: str | None = None
    transport: Literal["stdio", "http"] | None = None
    url: str | None = None
    description: str | None = None
    timeouts: dict[str, int] | None = None
    auth: dict[str, Any] | None = None


class ServerResponse(BaseModel):
    server_id: str
    name: str
    enabled: bool
    config: dict[str, Any]
    created_at: str
    updated_at: str
    status: str | None = None
    runtime_details: dict[str, Any] | None = None


class ServerTestResponse(BaseModel):
    server_id: str
    reachable: bool
    message: str


# --- Policy models ---


class PolicyRuleCreateRequest(BaseModel):
    action: str = Field(pattern=r"^(allow|deny)$")
    reason: str
    server_id: str | None = None
    tool_name: str | None = None


class PolicyRuleUpdateRequest(BaseModel):
    action: str | None = Field(default=None, pattern=r"^(allow|deny)$")
    reason: str | None = None
    server_id: str | None = None
    tool_name: str | None = None


class PolicyRuleResponse(BaseModel):
    id: int
    action: str
    reason: str
    server_id: str | None
    tool_name: str | None
    created_at: str


class DefaultActionUpdate(BaseModel):
    action: str = Field(pattern=r"^(allow|deny)$")


class PolicyConfigResponse(BaseModel):
    default_action: str
    rules: list[PolicyRuleResponse]


# --- BOM models ---


class BomSnapshotSummary(BaseModel):
    id: int
    canonical_hash: str
    created_at: str


class BomGenerateResponse(BaseModel):
    id: int
    canonical_hash: str
    created_at: str
    tool_count: int
    server_count: int


class BomVerifyResponse(BaseModel):
    passed: bool
    committed_hash: str
    live_hash: str
    drifted_servers: list[str]
    diff: dict[str, Any]


class BomDiffResponse(BaseModel):
    old_id: int
    new_id: int
    old_hash: str
    new_hash: str
    diff: dict[str, Any]


# --- Audit models ---


class AuditEventResponse(BaseModel):
    id: int
    created_at: str
    event_type: str
    server_id: str | None
    tool_name: str | None
    decision: str
    reason: str
    latency_ms: int
    details: dict[str, Any]


class AuditListResponse(BaseModel):
    items: list[AuditEventResponse]
    total: int
    limit: int
    offset: int


# --- Config validation ---


class ConfigValidationRequest(BaseModel):
    content: str
    config_type: Literal["servers", "policy"]


class ConfigValidationError(BaseModel):
    field: str
    message: str


class ConfigValidationResponse(BaseModel):
    valid: bool
    errors: list[ConfigValidationError] = Field(default_factory=list)


# --- Gateway ---


class HealthResponse(BaseModel):
    proxy_running: bool
    proxy_status: dict[str, Any]
    drifted_servers: list[str]
    sessions: list[dict[str, Any]]


# --- Auth ---


class AuthStatusEntry(BaseModel):
    server_id: str
    auth_mode: str
    has_token: bool
    token_expiry: str | None = None


class AuthDiscoveryRequest(BaseModel):
    mcp_url: str


class AuthDiscoveryResponse(BaseModel):
    mcp_url: str
    metadata: dict[str, Any]
