"""Demo profile helpers for mcp-pro."""

from __future__ import annotations

import json
import os
import shlex
import shutil
from pathlib import Path
from typing import Any

import yaml  # type: ignore[import-untyped]

from mcp_pro.bom.canonicalize import canonicalize_snapshot
from mcp_pro.bom.verifier import load_bom_snapshot
from mcp_pro.models.bom_models import BomSnapshot
from mcp_pro.models.config_models import ServerSpec

DEMO_SERVER_ID = "demo-memory"
DEMO_PACKAGE = "@modelcontextprotocol/server-memory"
DEMO_TOKEN = "dev-token"
DEMO_GATEWAY_PORT = 8082
DEMO_PROXY_PORT = 8788
DEMO_SERVERS_PATH = Path("configs/demo.servers.yaml")
DEMO_POLICY_PATH = Path("configs/demo.policy.yaml")
DEMO_GATEWAY_PATH = Path("configs/demo.gateway.yaml")
DEMO_BOM_PATH = Path("data/bom/demo.current.json")
DEMO_BOM_BACKUP_PATH = Path("data/bom/demo.current.clean.json")
DEMO_CURSOR_CONFIG_PATH = Path("data/runtime/cursor.mcp.demo.json")
DEMO_ENV_PATH = Path("data/runtime/neon-demo.env")
NEON_PACKAGE = "@neondatabase/mcp-server-neon"
NEON_API_KEY_PLACEHOLDER = "<YOUR_NEON_API_KEY>"
NEON_SERVER_ID = "neon"
NEON_GATEWAY_PORT = 8083
NEON_PROXY_PORT = 8789
NEON_SERVERS_PATH = Path("configs/demo.neon.servers.yaml")
NEON_POLICY_PATH = Path("configs/demo.neon.policy.yaml")
NEON_GATEWAY_PATH = Path("configs/demo.neon.gateway.yaml")
NEON_BOM_PATH = Path("data/bom/demo.neon.current.json")
NEON_BOM_BACKUP_PATH = Path("data/bom/demo.neon.current.clean.json")
NEON_DIRECT_CURSOR_CONFIG_PATH = Path("data/runtime/cursor.neon.direct.json")
NEON_GATEWAY_CURSOR_CONFIG_PATH = Path("data/runtime/cursor.neon.gateway.json")


def _shell_quote(value: str) -> str:
    return "'" + value.replace("'", "'\"'\"'") + "'"


def write_demo_env_file(*, overwrite: bool = False) -> Path:
    """Create the local runtime env file used by demo commands."""
    DEMO_ENV_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DEMO_ENV_PATH.exists() and not overwrite:
        return DEMO_ENV_PATH

    values = {
        "UV_CACHE_DIR": os.getenv("UV_CACHE_DIR", "data/runtime/uv-cache"),
        "MCP_PRO_BEARER_TOKEN": os.getenv("MCP_PRO_BEARER_TOKEN", DEMO_TOKEN),
        "NEON_API_KEY": os.getenv("NEON_API_KEY", "<paste your Neon API key here>"),
    }
    lines = [
        "# Local demo environment. This file is runtime-only and must not be committed.",
        *(f"export {key}={_shell_quote(value)}" for key, value in values.items()),
        "",
    ]
    DEMO_ENV_PATH.write_text("\n".join(lines), encoding="utf-8")
    return DEMO_ENV_PATH


def load_demo_env_file(path: Path = DEMO_ENV_PATH) -> dict[str, str]:
    """Load local demo env values into os.environ if they are not already set."""
    loaded: dict[str, str] = {}
    if not path.exists():
        return loaded
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :].strip()
        if "=" not in line:
            continue
        key, raw_value = line.split("=", 1)
        key = key.strip()
        if not key:
            continue
        try:
            parsed = shlex.split(raw_value, posix=True)
        except ValueError:
            parsed = [raw_value]
        value = parsed[0] if parsed else ""
        if value.startswith("<") and value.endswith(">"):
            continue
        os.environ.setdefault(key, value)
        loaded[key] = os.environ[key]
    return loaded


def demo_gateway_url(port: int = DEMO_GATEWAY_PORT) -> str:
    """Return the demo gateway MCP URL."""
    return f"http://127.0.0.1:{port}/mcp"


def neon_gateway_url(port: int = NEON_GATEWAY_PORT) -> str:
    """Return the Neon demo gateway MCP URL."""
    return f"http://127.0.0.1:{port}/mcp"


def build_demo_server_spec(
    *,
    server_id: str = DEMO_SERVER_ID,
    package: str = DEMO_PACKAGE,
    name: str = "Demo Memory",
    owner: str = "platform",
) -> dict[str, Any]:
    """Build one NPX-backed server spec and validate it."""
    payload: dict[str, Any] = {
        "server_id": server_id,
        "name": name,
        "description": f"Demo MCP server from {package}",
        "command": "npx",
        "args": ["-y", package],
        "env": {},
        "enabled": True,
        "owner": owner,
        "officiality": "unknown",
        "transport": "stdio",
        "timeouts": {
            "connect_seconds": 15,
            "list_seconds": 45,
            "call_seconds": 60,
        },
    }
    return ServerSpec.model_validate(payload).model_dump(mode="json", exclude_none=True)


def write_demo_profile(
    *,
    server_id: str = DEMO_SERVER_ID,
    package: str = DEMO_PACKAGE,
    overwrite: bool = False,
) -> list[Path]:
    """Create demo server, policy, and gateway config files."""
    Path("configs").mkdir(parents=True, exist_ok=True)
    Path("data/bom").mkdir(parents=True, exist_ok=True)
    Path("data/runtime").mkdir(parents=True, exist_ok=True)

    written: list[Path] = []
    files = {
        DEMO_SERVERS_PATH: {
            "servers": [
                build_demo_server_spec(
                    server_id=server_id,
                    package=package,
                    name=server_id.replace("-", " ").title(),
                )
            ]
        },
        DEMO_POLICY_PATH: build_policy_payload(
            mode="allow",
            server_id=server_id,
            tool_name=f"{server_id}__delete_entities",
        ),
        DEMO_GATEWAY_PATH: {
            "gateway": {
                "host": "127.0.0.1",
                "port": DEMO_GATEWAY_PORT,
                "log_level": "INFO",
                "bearer_token_env": "MCP_PRO_BEARER_TOKEN",
                "protocol_version": "2025-11-25",
                "proxy_host": "127.0.0.1",
                "proxy_port": DEMO_PROXY_PORT,
                "proxy_status_timeout_seconds": 30,
                "servers_config": str(DEMO_SERVERS_PATH),
                "policy_config": str(DEMO_POLICY_PATH),
                "bom_path": str(DEMO_BOM_PATH),
                "data_dir": "data",
                "db_path": "data/demo_mcp_pro.db",
                "fail_closed_on_drift": True,
            }
        },
    }

    for path, payload in files.items():
        if path.exists() and not overwrite:
            continue
        path.write_text(yaml.safe_dump(payload, sort_keys=False), encoding="utf-8")
        written.append(path)

    return written


def build_neon_server_spec() -> dict[str, Any]:
    """Build the Neon NPX MCP server spec and validate it."""
    payload: dict[str, Any] = {
        "server_id": NEON_SERVER_ID,
        "name": "Neon MCP",
        "description": "Neon MCP server via official NPX package",
        "command": "npx",
        "args": ["-y", NEON_PACKAGE, "start", "${env:NEON_API_KEY}"],
        "env": {"NEON_API_KEY": "${env:NEON_API_KEY}"},
        "transport": "stdio",
        "enabled": True,
        "owner": "external",
        "officiality": "official",
        "timeouts": {
            "connect_seconds": 30,
            "list_seconds": 60,
            "call_seconds": 90,
        },
    }
    return ServerSpec.model_validate(payload).model_dump(mode="json", exclude_none=True)


def write_neon_demo_profile(*, overwrite: bool = False, block_run_sql: bool = True) -> list[Path]:
    """Create demo configs for real-world Neon MCP governance."""
    Path("configs").mkdir(parents=True, exist_ok=True)
    Path("data/bom").mkdir(parents=True, exist_ok=True)
    Path("data/runtime").mkdir(parents=True, exist_ok=True)

    policy_mode = "block" if block_run_sql else "allow"
    files = {
        NEON_SERVERS_PATH: {"servers": [build_neon_server_spec()]},
        NEON_POLICY_PATH: build_policy_payload(
            mode=policy_mode,
            server_id=NEON_SERVER_ID,
            tool_name="neon__run_sql",
        ),
        NEON_GATEWAY_PATH: {
            "gateway": {
                "host": "127.0.0.1",
                "port": NEON_GATEWAY_PORT,
                "log_level": "INFO",
                "bearer_token_env": "MCP_PRO_BEARER_TOKEN",
                "protocol_version": "2025-11-25",
                "proxy_host": "127.0.0.1",
                "proxy_port": NEON_PROXY_PORT,
                "proxy_status_timeout_seconds": 30,
                "servers_config": str(NEON_SERVERS_PATH),
                "policy_config": str(NEON_POLICY_PATH),
                "bom_path": str(NEON_BOM_PATH),
                "data_dir": "data",
                "db_path": "data/demo_neon_mcp_pro.db",
                "fail_closed_on_drift": True,
            }
        },
    }

    written: list[Path] = []
    for path, payload in files.items():
        if path.exists() and not overwrite:
            continue
        path.write_text(yaml.safe_dump(payload, sort_keys=False), encoding="utf-8")
        written.append(path)

    return written


def add_npx_server_to_config(
    *,
    servers_path: Path,
    server_id: str,
    package: str,
    name: str | None = None,
    owner: str = "platform",
) -> str:
    """Add or update one NPX server in a servers YAML file."""
    servers_path.parent.mkdir(parents=True, exist_ok=True)
    payload = yaml.safe_load(servers_path.read_text(encoding="utf-8")) if servers_path.exists() else {}
    if not isinstance(payload, dict):
        payload = {}
    servers = payload.setdefault("servers", [])
    if not isinstance(servers, list):
        raise ValueError(f"{servers_path} must contain a servers list")

    spec = build_demo_server_spec(
        server_id=server_id,
        package=package,
        name=name or server_id.replace("-", " ").title(),
        owner=owner,
    )
    action = "added"
    for index, existing in enumerate(servers):
        if isinstance(existing, dict) and existing.get("server_id") == server_id:
            servers[index] = spec
            action = "updated"
            break
    else:
        servers.append(spec)

    servers_path.write_text(yaml.safe_dump(payload, sort_keys=False), encoding="utf-8")
    return action


def build_policy_payload(*, mode: str, server_id: str, tool_name: str) -> dict[str, Any]:
    """Build allow-all or deny-one-tool policy payload."""
    if mode == "allow":
        return {"default_action": "allow", "rules": []}
    if mode == "block":
        return {
            "default_action": "allow",
            "rules": [
                {
                    "action": "deny",
                    "reason": f"Demo policy block for {tool_name}",
                    "target": {
                        "server_id": server_id,
                        "tool_name": tool_name,
                    },
                }
            ],
        }
    raise ValueError(f"Unsupported demo policy mode: {mode}")


def write_demo_policy(
    *,
    mode: str,
    policy_path: Path = DEMO_POLICY_PATH,
    server_id: str = DEMO_SERVER_ID,
    tool_name: str | None = None,
) -> None:
    """Write a demo allow or block policy."""
    policy_path.parent.mkdir(parents=True, exist_ok=True)
    selected_tool = tool_name or f"{server_id}__delete_entities"
    payload = build_policy_payload(mode=mode, server_id=server_id, tool_name=selected_tool)
    policy_path.write_text(yaml.safe_dump(payload, sort_keys=False), encoding="utf-8")


def build_cursor_config(
    *,
    gateway_url: str,
    token: str = DEMO_TOKEN,
    server_name: str = "mcp-pro-gateway",
    command: str | None = None,
) -> dict[str, Any]:
    """Build Cursor MCP config that routes through the gateway."""
    proxy_command = command or str(Path(".venv/bin/mcp-proxy").resolve())
    return {
        "mcpServers": {
            server_name: {
                "command": proxy_command,
                "args": ["--transport", "streamablehttp", gateway_url],
                "env": {"API_ACCESS_TOKEN": token},
            }
        }
    }


def build_neon_direct_cursor_config() -> dict[str, Any]:
    """Build Cursor config that connects directly to Neon's NPX MCP server."""
    return {
        "mcpServers": {
            "neon": {
                "command": "npx",
                "args": ["-y", NEON_PACKAGE, "start", NEON_API_KEY_PLACEHOLDER],
            }
        }
    }


def write_neon_direct_cursor_config(
    *,
    out: Path = NEON_DIRECT_CURSOR_CONFIG_PATH,
) -> dict[str, Any]:
    """Write the direct Neon Cursor config."""
    payload = build_neon_direct_cursor_config()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def write_neon_gateway_cursor_config(
    *,
    out: Path = NEON_GATEWAY_CURSOR_CONFIG_PATH,
    gateway_url: str = neon_gateway_url(),
    token: str = DEMO_TOKEN,
    server_name: str = "mcp-pro-neon-gateway",
    command: str | None = None,
) -> dict[str, Any]:
    """Write Cursor config that routes Neon through mcp-pro gateway."""
    payload = build_cursor_config(
        gateway_url=gateway_url,
        token=token,
        server_name=server_name,
        command=command,
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def write_cursor_config(
    *,
    out: Path = DEMO_CURSOR_CONFIG_PATH,
    gateway_url: str = demo_gateway_url(),
    token: str = DEMO_TOKEN,
    server_name: str = "mcp-pro-gateway",
    command: str | None = None,
) -> dict[str, Any]:
    """Write Cursor MCP config under data/runtime and return it."""
    payload = build_cursor_config(
        gateway_url=gateway_url,
        token=token,
        server_name=server_name,
        command=command,
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def summarize_bom(snapshot: BomSnapshot) -> dict[str, Any]:
    """Return compact BOM summary for operator output."""
    return {
        "hash": snapshot.meta.canonical_hash,
        "servers": len(snapshot.servers),
        "tools": len(snapshot.tools),
        "resources": len(snapshot.resources),
        "prompts": len(snapshot.prompts),
        "tool_names": [tool.namespaced_name for tool in snapshot.tools],
    }


def backup_clean_bom(
    *,
    bom_path: Path = DEMO_BOM_PATH,
    backup_path: Path = DEMO_BOM_BACKUP_PATH,
) -> None:
    """Save a clean BOM copy for drift demo restore."""
    backup_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(bom_path, backup_path)


def simulate_bom_drift(
    *,
    bom_path: Path = DEMO_BOM_PATH,
    backup_path: Path = DEMO_BOM_BACKUP_PATH,
    tool_name: str | None = None,
) -> str:
    """Remove one tool from the committed BOM to force fail-closed drift."""
    snapshot = load_bom_snapshot(bom_path)
    if not snapshot.tools:
        raise ValueError(f"{bom_path} has no tools to remove")
    if not backup_path.exists():
        backup_clean_bom(bom_path=bom_path, backup_path=backup_path)

    selected_tool = tool_name or snapshot.tools[0].namespaced_name
    remaining_tools = [tool for tool in snapshot.tools if tool.namespaced_name != selected_tool]
    if len(remaining_tools) == len(snapshot.tools):
        raise ValueError(f"Tool {selected_tool} was not found in {bom_path}")

    drifted = snapshot.model_copy(update={"tools": remaining_tools}, deep=True)
    drifted = canonicalize_snapshot(drifted)
    bom_path.write_text(drifted.model_dump_json(indent=2), encoding="utf-8")
    return selected_tool


def restore_clean_bom(
    *,
    bom_path: Path = DEMO_BOM_PATH,
    backup_path: Path = DEMO_BOM_BACKUP_PATH,
) -> None:
    """Restore the clean BOM after a drift demo."""
    if not backup_path.exists():
        raise FileNotFoundError(f"No clean BOM backup found at {backup_path}")
    shutil.copy2(backup_path, bom_path)
