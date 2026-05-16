from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from mcp_pro.gateway.app import create_gateway_app
from mcp_pro.settings import GatewaySettings


@pytest.mark.real
def test_real_dashboard_api_with_live_runtime(tmp_path: Path, free_port: int) -> None:
    servers_yaml = tmp_path / "servers.yaml"
    policy_yaml = tmp_path / "policy.yaml"

    servers_yaml.write_text(
        """servers:
  - server_id: server-memory
    name: Server Memory
    description: Real memory server
    command: npx
    args:
      - "-y"
      - "@modelcontextprotocol/server-memory"
    env: {}
    enabled: true
    owner: real-test
    officiality: unknown
    transport: stdio
    timeouts:
      connect_seconds: 15
      list_seconds: 45
      call_seconds: 60
""",
        encoding="utf-8",
    )

    policy_yaml.write_text(
        """default_action: allow
rules: []
""",
        encoding="utf-8",
    )

    os.environ["MCP_PRO_REAL_TEST_TOKEN"] = "real-token"

    settings = GatewaySettings(
        host="127.0.0.1",
        port=free_port,
        bearer_token_env="MCP_PRO_REAL_TEST_TOKEN",
        proxy_host="127.0.0.1",
        proxy_port=free_port + 1,
        proxy_status_timeout_seconds=120,
        servers_config=servers_yaml,
        policy_config=policy_yaml,
        bom_path=tmp_path / "bom.json",
        data_dir=tmp_path / "data",
        db_path=tmp_path / "mcp.db",
        fail_closed_on_drift=True,
    )

    app = create_gateway_app(settings)

    with TestClient(app) as client:
        health = client.get("/healthz")
        assert health.status_code == 200

        unauthorized = client.get("/api/servers")
        assert unauthorized.status_code == 401

        authorized = client.get(
            "/api/servers",
            headers={"Authorization": "Bearer real-token"},
        )
        assert authorized.status_code == 200
        assert isinstance(authorized.json(), list)
