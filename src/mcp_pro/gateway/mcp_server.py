"""Gateway MCP server construction."""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

from mcp import types
from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from mcp.server import Server
from mcp_proxy.httpx_client import custom_httpx_client
from pydantic import AnyUrl

from mcp_pro.gateway.enforcement import PolicyEngine
from mcp_pro.gateway.upstream_registry import UpstreamRegistry
from mcp_pro.models.bom_models import BomSnapshot
from mcp_pro.storage.repositories import SqliteRepository


class GatewayMCPService:
    """Policy-enforced MCP operations backed by a committed BOM."""

    def __init__(
        self,
        *,
        snapshot: BomSnapshot,
        registry: UpstreamRegistry,
        policy_engine: PolicyEngine,
        endpoint_resolver: Callable[[str], str],
        headers_resolver: Callable[[str], dict[str, str] | None],
        repository: SqliteRepository,
    ) -> None:
        self.snapshot = snapshot
        self.registry = registry
        self.policy_engine = policy_engine
        self.endpoint_resolver = endpoint_resolver
        self.headers_resolver = headers_resolver
        self.repository = repository

    def list_allowed_tools(self) -> list[types.Tool]:
        """Return policy-filtered tool list."""
        tools: list[types.Tool] = []
        for tool in self.snapshot.tools:
            decision = self.policy_engine.decide(
                server_id=tool.server_id,
                tool_name=tool.namespaced_name,
            )
            if not decision.allowed:
                continue
            tools.append(
                types.Tool(
                    name=tool.namespaced_name,
                    description=tool.description,
                    inputSchema=tool.input_schema,
                )
            )
        return tools

    def list_allowed_resources(self) -> list[types.Resource]:
        """Return allowlisted resources."""
        output: list[types.Resource] = []
        for resource in self.snapshot.resources:
            if resource.server_id in self.policy_engine.drifted_servers and self.policy_engine.fail_closed_on_drift:
                continue
            output.append(
                types.Resource(
                    uri=AnyUrl(resource.uri),
                    name=resource.name,
                    description=resource.description,
                )
            )
        return output

    def list_allowed_resource_templates(self) -> list[types.ResourceTemplate]:
        """Return allowlisted resource templates."""
        output: list[types.ResourceTemplate] = []
        for template in self.snapshot.resource_templates:
            if template.server_id in self.policy_engine.drifted_servers and self.policy_engine.fail_closed_on_drift:
                continue
            output.append(
                types.ResourceTemplate(
                    uriTemplate=template.uri_template,
                    name=template.name,
                    description=template.description,
                )
            )
        return output

    def list_allowed_prompts(self) -> list[types.Prompt]:
        """Return allowlisted prompts."""
        output: list[types.Prompt] = []
        for prompt in self.snapshot.prompts:
            if prompt.server_id in self.policy_engine.drifted_servers and self.policy_engine.fail_closed_on_drift:
                continue
            output.append(
                types.Prompt(
                    name=prompt.name,
                    description=prompt.description,
                    arguments=[types.PromptArgument(**arg) for arg in prompt.arguments],
                )
            )
        return output

    async def call_tool(
        self,
        namespaced_name: str,
        arguments: dict[str, Any] | None,
    ) -> list[types.Content]:
        """Validate and forward tool call to upstream server."""
        start = time.perf_counter()
        binding = self.registry.get_tool(namespaced_name)

        if binding is None:
            self.repository.add_audit_event(
                event_type="tools/call",
                server_id=None,
                tool_name=namespaced_name,
                decision="deny",
                reason="Unknown tool",
                latency_ms=0,
                details={"arguments": arguments or {}},
            )
            raise ValueError(f"Unknown tool: {namespaced_name}")

        decision = self.policy_engine.decide(
            server_id=binding.server_id,
            tool_name=namespaced_name,
        )
        if not decision.allowed:
            self.repository.add_audit_event(
                event_type="tools/call",
                server_id=binding.server_id,
                tool_name=namespaced_name,
                decision="deny",
                reason=decision.reason,
                latency_ms=0,
                details={"arguments": arguments or {}},
            )
            raise PermissionError(decision.reason)

        normalized_args = arguments or {}
        self.policy_engine.validate_arguments(binding.input_schema, normalized_args)

        endpoint = self.endpoint_resolver(binding.server_id)
        headers = self.headers_resolver(binding.server_id)
        async with streamablehttp_client(
            url=endpoint,
            headers=headers,
            httpx_client_factory=custom_httpx_client,
        ) as (read, write, _):
            async with ClientSession(read, write) as session:
                await session.initialize()
                upstream_result = await session.call_tool(binding.original_name, normalized_args)

        latency_ms = int((time.perf_counter() - start) * 1000)
        self.repository.add_audit_event(
            event_type="tools/call",
            server_id=binding.server_id,
            tool_name=namespaced_name,
            decision="allow",
            reason=decision.reason,
            latency_ms=latency_ms,
            details={"arguments": normalized_args},
        )

        return list(upstream_result.content)


def build_gateway_server(service: GatewayMCPService) -> Server[object]:
    """Build MCP server with runtime-enforced handlers."""
    server: Server[object] = Server("mcp-pro-gateway")

    @server.list_tools()
    async def list_tools() -> list[types.Tool]:
        return service.list_allowed_tools()

    @server.call_tool()
    async def call_tool(name: str, arguments: dict[str, Any] | None) -> list[types.Content]:
        return await service.call_tool(name, arguments)

    @server.list_resources()
    async def list_resources() -> list[types.Resource]:
        return service.list_allowed_resources()

    @server.list_resource_templates()
    async def list_resource_templates() -> list[types.ResourceTemplate]:
        return service.list_allowed_resource_templates()

    @server.list_prompts()
    async def list_prompts() -> list[types.Prompt]:
        return service.list_allowed_prompts()

    return server
