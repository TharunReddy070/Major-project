"""Canonical BOM shaping and hashing."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from mcp_pro.models.bom_models import (
    BomMeta,
    BomPrompt,
    BomResource,
    BomResourceTemplate,
    BomServerResult,
    BomSnapshot,
    BomTool,
)

PROTOCOL_VERSION = "2025-11-25"


def _sorted_snapshot_dict(snapshot: BomSnapshot) -> dict[str, Any]:
    """Get deterministic dict representation for hash and diff."""
    data = snapshot.model_dump()
    data["servers"] = sorted(data["servers"], key=lambda row: row["server_id"])
    data["tools"] = sorted(data["tools"], key=lambda row: row["namespaced_name"])
    data["resources"] = sorted(data["resources"], key=lambda row: (row["server_id"], row["uri"]))
    data["resource_templates"] = sorted(
        data["resource_templates"],
        key=lambda row: (row["server_id"], row["uri_template"]),
    )
    data["prompts"] = sorted(data["prompts"], key=lambda row: (row["server_id"], row["name"]))
    return data


def compute_canonical_hash(snapshot: BomSnapshot) -> str:
    """Compute hash from sorted snapshot excluding the existing hash value itself."""
    data = _sorted_snapshot_dict(snapshot)
    data["meta"]["canonical_hash"] = ""
    # Exclude volatile timestamp from hash inputs.
    data["meta"]["generated_at"] = ""
    canonical = json.dumps(data, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def canonicalize_snapshot(snapshot: BomSnapshot) -> BomSnapshot:
    """Return a sorted+hashed copy of BOM snapshot."""
    data = _sorted_snapshot_dict(snapshot)
    normalized = BomSnapshot.model_validate(data)
    normalized.meta.canonical_hash = compute_canonical_hash(normalized)
    return normalized


def build_snapshot(
    *,
    servers: list[BomServerResult],
    tools: list[BomTool],
    resources: list[BomResource],
    resource_templates: list[BomResourceTemplate],
    prompts: list[BomPrompt],
) -> BomSnapshot:
    """Build and canonicalize a snapshot from collected surfaces."""
    snapshot = BomSnapshot(
        meta=BomMeta(protocol_version=PROTOCOL_VERSION),
        servers=servers,
        tools=tools,
        resources=resources,
        resource_templates=resource_templates,
        prompts=prompts,
    )
    return canonicalize_snapshot(snapshot)
