from pathlib import Path

import pytest

from mcp_pro.models.config_models import ConfigLoader


def test_load_servers_config(tmp_path: Path) -> None:
    file_path = tmp_path / "servers.yaml"
    file_path.write_text(
        """servers:
  - server_id: demo
    name: Demo
    command: npx
    args: ["-y", "demo-server"]
    env: {}
    enabled: true
    owner: platform
    officiality: unknown
    transport: stdio
""",
        encoding="utf-8",
    )

    config = ConfigLoader.load_servers(file_path)
    assert len(config.servers) == 1
    assert config.servers[0].server_id == "demo"


def test_disallow_non_npx(tmp_path: Path) -> None:
    file_path = tmp_path / "servers.yaml"
    file_path.write_text(
        """servers:
  - server_id: demo
    name: Demo
    command: uvx
    args: ["demo-server"]
    env: {}
    transport: stdio
""",
        encoding="utf-8",
    )

    with pytest.raises(Exception):
        ConfigLoader.load_servers(file_path)


def test_allow_http_remote_server(tmp_path: Path) -> None:
    file_path = tmp_path / "servers.yaml"
    file_path.write_text(
        """servers:
  - server_id: neon
    name: Neon
    transport: http
    url: https://mcp.neon.tech/mcp
    auth:
      mode: oauth_authorization_code
      oauth_authorization_code:
        mcp_url: https://mcp.neon.tech/mcp
""",
        encoding="utf-8",
    )

    config = ConfigLoader.load_servers(file_path)
    assert len(config.servers) == 1
    assert config.servers[0].transport == "http"
    assert config.servers[0].url == "https://mcp.neon.tech/mcp"
