"""Endpoint resolution helpers across stdio and HTTP upstreams."""

from __future__ import annotations

from collections.abc import Callable

from mcp_pro.models.config_models import ServerSpec


def split_servers_by_transport(servers: list[ServerSpec]) -> tuple[list[ServerSpec], list[ServerSpec]]:
    """Split servers into stdio (proxy-backed) and direct HTTP groups."""
    stdio_servers = [server for server in servers if server.transport == "stdio"]
    http_servers = [server for server in servers if server.transport == "http"]
    return stdio_servers, http_servers


def build_endpoint_resolver(
    servers: list[ServerSpec],
    proxy_endpoint_resolver: Callable[[str], str],
) -> Callable[[str], str]:
    """Build endpoint resolver for mixed upstream transport types."""
    server_map = {server.server_id: server for server in servers}

    def resolve(server_id: str) -> str:
        server = server_map.get(server_id)
        if server is None:
            raise ValueError(f"Unknown server_id: {server_id}")
        if server.transport == "stdio":
            return proxy_endpoint_resolver(server_id)
        if not server.url:
            raise ValueError(f"HTTP server {server_id} is missing url")
        return server.url

    return resolve
