from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

import pytest

from mcp_pro.bom.collector import collect_bom
from mcp_pro.catalog.reference_seed import load_reference_servers
from mcp_pro.gateway.enforcement import PolicyEngine
from mcp_pro.gateway.mcp_server import GatewayMCPService
from mcp_pro.gateway.upstream_registry import UpstreamRegistry
from mcp_pro.models.config_models import PolicyConfig, PolicyRule, RuleTarget
from mcp_pro.proxy.supervisor import ProxySupervisor
from mcp_pro.storage.engine import open_connection
from mcp_pro.storage.repositories import SqliteRepository


def _build_args_from_schema(input_schema: dict[str, Any]) -> dict[str, Any]:
    required = input_schema.get("required", [])
    properties = input_schema.get("properties", {})
    args: dict[str, Any] = {}

    for name in required:
        prop = properties.get(name, {})
        prop_type = prop.get("type")
        if prop_type == "string":
            args[name] = "test"
        elif prop_type == "integer":
            args[name] = 1
        elif prop_type == "number":
            args[name] = 1.0
        elif prop_type == "boolean":
            args[name] = True
        elif prop_type == "array":
            args[name] = []
        elif prop_type == "object":
            args[name] = {}
        else:
            args[name] = "test"

    return args


@pytest.mark.real
def test_real_gateway_list_enforces_deny_rule(free_port: int, tmp_path: Path) -> None:
    servers = load_reference_servers(
        package_allowlist=["@modelcontextprotocol/server-everything"],
        limit=1,
    )
    supervisor = ProxySupervisor(
        host="127.0.0.1",
        port=free_port,
        runtime_dir=tmp_path / "runtime",
        startup_timeout_seconds=120,
    )
    supervisor.start(servers)

    try:
        snapshot = asyncio.run(collect_bom(servers, supervisor.server_url))
        assert snapshot.tools, "expected tools in real snapshot"

        denied_tool = snapshot.tools[0].namespaced_name
        policy = PolicyConfig(
            default_action="allow",
            rules=[
                PolicyRule(
                    action="deny",
                    reason="real-test deny",
                    target=RuleTarget(
                        server_id=snapshot.tools[0].server_id,
                        tool_name=denied_tool,
                    ),
                )
            ],
        )

        service = GatewayMCPService(
            snapshot=snapshot,
            registry=UpstreamRegistry(snapshot),
            policy_engine=PolicyEngine(
                policy=policy,
                drifted_servers=set(),
                fail_closed_on_drift=True,
            ),
            endpoint_resolver=supervisor.server_url,
            headers_resolver=lambda _server_id: None,
            repository=SqliteRepository(open_connection(tmp_path / "gateway.db")),
        )

        allowed_names = {tool.name for tool in service.list_allowed_tools()}
        assert denied_tool not in allowed_names
        assert len(allowed_names) >= 1
    finally:
        supervisor.stop()


@pytest.mark.real
def test_real_gateway_calls_live_tool(free_port: int, tmp_path: Path) -> None:
    servers = load_reference_servers(
        package_allowlist=["@modelcontextprotocol/server-everything"],
        limit=1,
    )
    supervisor = ProxySupervisor(
        host="127.0.0.1",
        port=free_port,
        runtime_dir=tmp_path / "runtime",
        startup_timeout_seconds=120,
    )
    supervisor.start(servers)

    try:
        snapshot = asyncio.run(collect_bom(servers, supervisor.server_url))
        service = GatewayMCPService(
            snapshot=snapshot,
            registry=UpstreamRegistry(snapshot),
            policy_engine=PolicyEngine(
                policy=PolicyConfig(default_action="allow", rules=[]),
                drifted_servers=set(),
                fail_closed_on_drift=True,
            ),
            endpoint_resolver=supervisor.server_url,
            headers_resolver=lambda _server_id: None,
            repository=SqliteRepository(open_connection(tmp_path / "gateway.db")),
        )

        last_error: Exception | None = None
        called = False

        for tool in snapshot.tools:
            args = _build_args_from_schema(tool.input_schema)
            try:
                result = asyncio.run(service.call_tool(tool.namespaced_name, args))
                assert result is not None
                called = True
                break
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                continue

        assert called, f"could not successfully call any real tool: {last_error}"
    finally:
        supervisor.stop()
