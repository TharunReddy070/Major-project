"""Drift detection between committed and live BOM."""

from __future__ import annotations

from mcp_pro.models.bom_models import BomSnapshot


def detect_drift(committed: BomSnapshot, live: BomSnapshot) -> tuple[set[str], dict[str, object]]:
    """Return drifted servers and diff payload."""
    committed_tools: dict[str, set[str]] = {}
    live_tools: dict[str, set[str]] = {}

    for tool in committed.tools:
        committed_tools.setdefault(tool.server_id, set()).add(tool.namespaced_name)

    for tool in live.tools:
        live_tools.setdefault(tool.server_id, set()).add(tool.namespaced_name)

    servers = {server.server_id for server in committed.servers} | {server.server_id for server in live.servers}
    drifted: set[str] = set()
    diff: dict[str, object] = {}

    for server_id in sorted(servers):
        expected = committed_tools.get(server_id, set())
        observed = live_tools.get(server_id, set())
        missing = sorted(expected - observed)
        unexpected = sorted(observed - expected)
        if missing or unexpected:
            drifted.add(server_id)
            diff[server_id] = {
                "missing_tools": missing,
                "unexpected_tools": unexpected,
            }

    return drifted, diff
