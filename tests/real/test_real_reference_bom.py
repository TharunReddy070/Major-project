from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from mcp_pro.bom.collector import collect_bom
from mcp_pro.catalog.reference_seed import load_reference_servers
from mcp_pro.proxy.supervisor import ProxySupervisor

REFERENCE_PACKAGES = [
    "@modelcontextprotocol/server-memory",
    "@modelcontextprotocol/server-sequential-thinking",
    "@modelcontextprotocol/server-everything",
]


@pytest.mark.real
def test_real_bom_collects_tools_from_reference_servers(free_port: int, tmp_path: Path) -> None:
    servers = load_reference_servers(package_allowlist=REFERENCE_PACKAGES, limit=3)

    supervisor = ProxySupervisor(
        host="127.0.0.1",
        port=free_port,
        runtime_dir=tmp_path / "runtime",
        startup_timeout_seconds=120,
    )
    supervisor.start(servers)

    try:
        snapshot = asyncio.run(collect_bom(servers, supervisor.server_url))
    finally:
        supervisor.stop()

    statuses = {server.server_id: server.status for server in snapshot.servers}
    for server in servers:
        assert statuses[server.server_id] == "ok"

    for server in servers:
        server_tools = [tool for tool in snapshot.tools if tool.server_id == server.server_id]
        assert len(server_tools) > 0, f"expected tools for {server.server_id}"
