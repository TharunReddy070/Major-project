"""BOM diff helpers."""

from __future__ import annotations

from mcp_pro.models.bom_models import BomSnapshot


def _index_by_key(items: list[dict[str, object]], key: str) -> dict[str, dict[str, object]]:
    return {str(item[key]): item for item in items}


def diff_bom(old_snapshot: BomSnapshot, new_snapshot: BomSnapshot) -> dict[str, object]:
    """Generate a compact diff report between two snapshots."""
    old_tools = _index_by_key(old_snapshot.model_dump()["tools"], "namespaced_name")
    new_tools = _index_by_key(new_snapshot.model_dump()["tools"], "namespaced_name")

    added = sorted(name for name in new_tools if name not in old_tools)
    removed = sorted(name for name in old_tools if name not in new_tools)
    changed = sorted(
        name
        for name in new_tools
        if name in old_tools and new_tools[name]["input_schema"] != old_tools[name]["input_schema"]
    )

    return {
        "old_hash": old_snapshot.meta.canonical_hash,
        "new_hash": new_snapshot.meta.canonical_hash,
        "added_tools": added,
        "removed_tools": removed,
        "changed_tool_schemas": changed,
    }
