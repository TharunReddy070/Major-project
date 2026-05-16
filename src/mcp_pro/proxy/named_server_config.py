"""Named server config generation for mcp-proxy."""

from __future__ import annotations

import json
import os
import shlex
from pathlib import Path

from mcp_pro.models.config_models import ServerSpec

DEMO_ENV_PATH = Path("data/runtime/neon-demo.env")


def _load_runtime_env_file(path: Path = DEMO_ENV_PATH) -> None:
    """Load simple export KEY=value lines from the runtime demo env file."""
    if not path.exists():
        return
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


def _resolve_env_placeholder(value: str) -> str:
    """Resolve ${env:NAME} placeholders without writing secrets into source configs."""
    _load_runtime_env_file()
    prefix = "${env:"
    suffix = "}"
    if not (value.startswith(prefix) and value.endswith(suffix)):
        return value
    env_name = value[len(prefix) : -len(suffix)]
    resolved = os.getenv(env_name)
    if resolved is None:
        raise ValueError(f"Missing required environment variable {env_name}")
    return resolved


def _resolve_env_map(env: dict[str, str]) -> dict[str, str]:
    return {key: _resolve_env_placeholder(value) for key, value in env.items()}


def _resolve_args(args: list[str]) -> list[str]:
    return [_resolve_env_placeholder(value) for value in args]


def build_named_server_config(servers: list[ServerSpec]) -> dict[str, object]:
    """Build mcp-proxy compatible named server config."""
    config_servers: dict[str, dict[str, object]] = {}
    for server in servers:
        config_servers[server.server_id] = {
            "enabled": server.enabled,
            "command": server.command,
            "args": _resolve_args(server.args),
            "env": _resolve_env_map(server.env),
            "transportType": "stdio",
        }

    return {"mcpServers": config_servers}


def write_named_server_config(path: Path, servers: list[ServerSpec]) -> Path:
    """Persist named server config JSON for mcp-proxy."""
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = build_named_server_config(servers)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    return path
