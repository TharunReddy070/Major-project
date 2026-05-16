from __future__ import annotations

import pytest

from mcp_pro.models.config_models import ServerSpec
from mcp_pro.proxy.endpoints import build_endpoint_resolver, split_servers_by_transport


def test_split_servers_by_transport() -> None:
    servers = [
        ServerSpec.model_validate(
            {
                "server_id": "stdio-one",
                "name": "Stdio One",
                "command": "npx",
                "args": ["-y", "@modelcontextprotocol/server-fetch"],
                "transport": "stdio",
            }
        ),
        ServerSpec.model_validate(
            {
                "server_id": "neon",
                "name": "Neon",
                "transport": "http",
                "url": "https://mcp.neon.tech/mcp",
            }
        ),
    ]
    stdio_servers, http_servers = split_servers_by_transport(servers)
    assert [server.server_id for server in stdio_servers] == ["stdio-one"]
    assert [server.server_id for server in http_servers] == ["neon"]


def test_build_endpoint_resolver_mixed() -> None:
    servers = [
        ServerSpec.model_validate(
            {
                "server_id": "pkg",
                "name": "Pkg",
                "command": "npx",
                "args": ["-y", "@modelcontextprotocol/server-fetch"],
                "transport": "stdio",
            }
        ),
        ServerSpec.model_validate(
            {
                "server_id": "neon",
                "name": "Neon",
                "transport": "http",
                "url": "https://mcp.neon.tech/mcp",
            }
        ),
    ]

    resolver = build_endpoint_resolver(servers, lambda server_id: f"http://127.0.0.1:8787/servers/{server_id}/mcp/")
    assert resolver("pkg") == "http://127.0.0.1:8787/servers/pkg/mcp/"
    assert resolver("neon") == "https://mcp.neon.tech/mcp"

    with pytest.raises(ValueError, match="Unknown server_id"):
        resolver("missing")
