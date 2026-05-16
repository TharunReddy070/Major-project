"""BOM models."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, Field


class BomMeta(BaseModel):
    protocol_version: str
    generated_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
    generator_version: str = "0.1.0"
    profile: str = "default"
    canonical_hash: str = ""


class BomServerResult(BaseModel):
    server_id: str
    status: str
    error: str | None = None
    endpoint: str


class BomTool(BaseModel):
    server_id: str
    namespaced_name: str
    original_name: str
    title: str | None = None
    description: str | None = None
    input_schema: dict[str, Any] = Field(default_factory=dict)


class BomResource(BaseModel):
    server_id: str
    uri: str
    name: str
    description: str | None = None


class BomResourceTemplate(BaseModel):
    server_id: str
    uri_template: str
    name: str
    description: str | None = None


class BomPrompt(BaseModel):
    server_id: str
    name: str
    description: str | None = None
    arguments: list[dict[str, Any]] = Field(default_factory=list)


class BomSnapshot(BaseModel):
    meta: BomMeta
    servers: list[BomServerResult] = Field(default_factory=list)
    tools: list[BomTool] = Field(default_factory=list)
    resources: list[BomResource] = Field(default_factory=list)
    resource_templates: list[BomResourceTemplate] = Field(default_factory=list)
    prompts: list[BomPrompt] = Field(default_factory=list)
