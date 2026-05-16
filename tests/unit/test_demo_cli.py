from __future__ import annotations

import json
from pathlib import Path

import yaml  # type: ignore[import-untyped]
from typer.testing import CliRunner

from mcp_pro.bom.canonicalize import build_snapshot
from mcp_pro.cli import app
from mcp_pro.demo import DEMO_BOM_BACKUP_PATH, DEMO_BOM_PATH, NEON_BOM_BACKUP_PATH, NEON_BOM_PATH
from mcp_pro.models.bom_models import BomServerResult, BomTool
from mcp_pro.models.config_models import ServerSpec
from mcp_pro.proxy.named_server_config import build_named_server_config

runner = CliRunner()


def test_demo_setup_add_server_policy_and_cursor_config(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)

    setup = runner.invoke(app, ["demo", "setup", "--overwrite"])
    assert setup.exit_code == 0, setup.output
    assert Path("configs/demo.servers.yaml").exists()
    assert Path("configs/demo.policy.yaml").exists()
    assert Path("configs/demo.gateway.yaml").exists()
    assert Path("configs/demo.neon.servers.yaml").exists()
    assert Path("configs/demo.neon.policy.yaml").exists()
    assert Path("configs/demo.neon.gateway.yaml").exists()
    assert Path("data/runtime/cursor.neon.direct.json").exists()
    assert Path("data/runtime/cursor.neon.gateway.json").exists()

    add_server = runner.invoke(
        app,
        [
            "demo",
            "add-server",
            "--server-id",
            "demo-everything",
            "--package",
            "@modelcontextprotocol/server-everything",
        ],
    )
    assert add_server.exit_code == 0, add_server.output
    servers_payload = yaml.safe_load(Path("configs/demo.servers.yaml").read_text())
    server_ids = [server["server_id"] for server in servers_payload["servers"]]
    assert server_ids == ["demo-memory", "demo-everything"]

    block = runner.invoke(
        app,
        ["demo", "policy", "block", "--tool", "demo-memory__delete_entities"],
    )
    assert block.exit_code == 0, block.output
    policy_payload = yaml.safe_load(Path("configs/demo.policy.yaml").read_text())
    assert policy_payload["rules"][0]["target"]["tool_name"] == "demo-memory__delete_entities"

    allow = runner.invoke(app, ["demo", "policy", "allow"])
    assert allow.exit_code == 0, allow.output
    policy_payload = yaml.safe_load(Path("configs/demo.policy.yaml").read_text())
    assert policy_payload == {"default_action": "allow", "rules": []}

    cursor = runner.invoke(app, ["demo", "cursor-config"])
    assert cursor.exit_code == 0, cursor.output
    cursor_payload = json.loads(Path("data/runtime/cursor.mcp.demo.json").read_text())
    gateway = cursor_payload["mcpServers"]["mcp-pro-gateway"]
    assert gateway["args"] == ["--transport", "streamablehttp", "http://127.0.0.1:8082/mcp"]
    assert gateway["env"] == {"API_ACCESS_TOKEN": "dev-token"}


def test_demo_neon_setup_writes_direct_and_gateway_configs(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)

    setup = runner.invoke(app, ["demo", "neon", "setup", "--overwrite", "--block-run-sql"])
    assert setup.exit_code == 0, setup.output

    servers_payload = yaml.safe_load(Path("configs/demo.neon.servers.yaml").read_text())
    assert servers_payload["servers"][0]["server_id"] == "neon"
    assert servers_payload["servers"][0]["command"] == "npx"
    assert servers_payload["servers"][0]["args"] == [
        "-y",
        "@neondatabase/mcp-server-neon",
        "start",
        "${env:NEON_API_KEY}",
    ]
    assert servers_payload["servers"][0]["env"] == {"NEON_API_KEY": "${env:NEON_API_KEY}"}
    assert servers_payload["servers"][0]["transport"] == "stdio"

    policy_payload = yaml.safe_load(Path("configs/demo.neon.policy.yaml").read_text())
    assert policy_payload["rules"][0]["target"] == {
        "server_id": "neon",
        "tool_name": "neon__run_sql",
    }

    gateway_payload = yaml.safe_load(Path("configs/demo.neon.gateway.yaml").read_text())
    assert gateway_payload["gateway"]["port"] == 8083
    assert gateway_payload["gateway"]["db_path"] == "data/demo_neon_mcp_pro.db"

    direct_payload = json.loads(Path("data/runtime/cursor.neon.direct.json").read_text())
    assert direct_payload == {
        "mcpServers": {
            "neon": {
                "command": "npx",
                "args": [
                    "-y",
                    "@neondatabase/mcp-server-neon",
                    "start",
                    "<YOUR_NEON_API_KEY>",
                ],
            }
        }
    }

    gateway_cursor = json.loads(Path("data/runtime/cursor.neon.gateway.json").read_text())
    gateway = gateway_cursor["mcpServers"]["mcp-pro-neon-gateway"]
    assert gateway["args"] == ["--transport", "streamablehttp", "http://127.0.0.1:8083/mcp"]
    assert gateway["env"] == {"API_ACCESS_TOKEN": "dev-token"}

    allow = runner.invoke(app, ["demo", "neon", "policy", "--allow-run-sql"])
    assert allow.exit_code == 0, allow.output
    policy_payload = yaml.safe_load(Path("configs/demo.neon.policy.yaml").read_text())
    assert policy_payload == {"default_action": "allow", "rules": []}


def test_demo_drift_simulate_and_restore(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    DEMO_BOM_PATH.parent.mkdir(parents=True)

    snapshot = build_snapshot(
        servers=[BomServerResult(server_id="demo-memory", status="ok", endpoint="http://x")],
        tools=[
            BomTool(
                server_id="demo-memory",
                namespaced_name="demo-memory__read_graph",
                original_name="read_graph",
                input_schema={"type": "object"},
            ),
            BomTool(
                server_id="demo-memory",
                namespaced_name="demo-memory__search_nodes",
                original_name="search_nodes",
                input_schema={"type": "object"},
            ),
        ],
        resources=[],
        resource_templates=[],
        prompts=[],
    )
    DEMO_BOM_PATH.write_text(snapshot.model_dump_json(indent=2), encoding="utf-8")

    drift = runner.invoke(
        app,
        ["demo", "drift", "simulate", "--tool", "demo-memory__read_graph"],
    )
    assert drift.exit_code == 0, drift.output
    assert DEMO_BOM_BACKUP_PATH.exists()
    drifted_payload = json.loads(DEMO_BOM_PATH.read_text())
    drifted_names = [tool["namespaced_name"] for tool in drifted_payload["tools"]]
    assert drifted_names == ["demo-memory__search_nodes"]

    restore = runner.invoke(app, ["demo", "drift", "restore"])
    assert restore.exit_code == 0, restore.output
    restored_payload = json.loads(DEMO_BOM_PATH.read_text())
    restored_names = [tool["namespaced_name"] for tool in restored_payload["tools"]]
    assert restored_names == ["demo-memory__read_graph", "demo-memory__search_nodes"]


def test_demo_neon_drift_simulate_and_restore(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    NEON_BOM_PATH.parent.mkdir(parents=True)

    snapshot = build_snapshot(
        servers=[BomServerResult(server_id="neon", status="ok", endpoint="http://x")],
        tools=[
            BomTool(
                server_id="neon",
                namespaced_name="neon__run_sql",
                original_name="run_sql",
                input_schema={"type": "object"},
            ),
            BomTool(
                server_id="neon",
                namespaced_name="neon__list_projects",
                original_name="list_projects",
                input_schema={"type": "object"},
            ),
        ],
        resources=[],
        resource_templates=[],
        prompts=[],
    )
    NEON_BOM_PATH.write_text(snapshot.model_dump_json(indent=2), encoding="utf-8")

    drift = runner.invoke(
        app,
        ["demo", "neon", "drift-simulate", "--tool", "neon__run_sql"],
    )
    assert drift.exit_code == 0, drift.output
    assert NEON_BOM_BACKUP_PATH.exists()
    drifted_payload = json.loads(NEON_BOM_PATH.read_text())
    drifted_names = [tool["namespaced_name"] for tool in drifted_payload["tools"]]
    assert drifted_names == ["neon__list_projects"]

    restore = runner.invoke(app, ["demo", "neon", "drift-restore"])
    assert restore.exit_code == 0, restore.output
    restored_payload = json.loads(NEON_BOM_PATH.read_text())
    restored_names = [tool["namespaced_name"] for tool in restored_payload["tools"]]
    assert restored_names == ["neon__list_projects", "neon__run_sql"]


def test_named_server_config_resolves_env_placeholders(monkeypatch) -> None:
    monkeypatch.setenv("NEON_API_KEY", "test-neon-key")
    server = ServerSpec.model_validate(
        {
            "server_id": "neon",
            "name": "Neon MCP",
            "command": "npx",
            "args": ["-y", "@neondatabase/mcp-server-neon", "start", "${env:NEON_API_KEY}"],
            "env": {"NEON_API_KEY": "${env:NEON_API_KEY}"},
            "transport": "stdio",
        }
    )

    payload = build_named_server_config([server])

    assert payload["mcpServers"]["neon"]["args"] == [
        "-y",
        "@neondatabase/mcp-server-neon",
        "start",
        "test-neon-key",
    ]
    assert payload["mcpServers"]["neon"]["env"] == {"NEON_API_KEY": "test-neon-key"}


def test_named_server_config_fails_when_required_env_missing(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("NEON_API_KEY", raising=False)
    server = ServerSpec.model_validate(
        {
            "server_id": "neon",
            "name": "Neon MCP",
            "command": "npx",
            "args": ["-y", "@neondatabase/mcp-server-neon", "start", "${env:NEON_API_KEY}"],
            "env": {"NEON_API_KEY": "${env:NEON_API_KEY}"},
            "transport": "stdio",
        }
    )

    try:
        build_named_server_config([server])
    except ValueError as exc:
        assert str(exc) == "Missing required environment variable NEON_API_KEY"
    else:
        raise AssertionError("expected missing NEON_API_KEY to fail")
