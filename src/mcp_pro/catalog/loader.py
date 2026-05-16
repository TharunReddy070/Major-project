"""Catalog loading and normalization."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

from mcp_pro.catalog.package_parser import inject_smithery_key, parse_npx_command
from mcp_pro.models.config_models import ConfigLoader, ServerSpec


def load_servers_yaml(path: Path, *, smithery_key: str | None = None) -> list[ServerSpec]:
    """Load enabled servers from YAML and apply V1 normalizations."""
    config = ConfigLoader.load_servers(path)
    servers: list[ServerSpec] = []

    for server in config.servers:
        if not server.enabled:
            continue
        if server.transport == "stdio":
            args = inject_smithery_key(server.args, smithery_key)
            parsed = parse_npx_command(server.command or "", args)
            servers.append(server.model_copy(update={"args": parsed.args}))
            continue

        servers.append(server)

    return servers


def import_servers_from_csv(csv_path: Path, yaml_out_path: Path) -> None:
    """Seed servers.yaml from catalog CSV data (NPX-only)."""
    servers: list[dict[str, Any]] = []
    with csv_path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            package_field = (row.get("package") or "").strip()
            if not package_field.startswith("npx"):
                continue

            split = package_field.split()
            if not split:
                continue
            command = split[0]
            args = split[1:]

            try:
                parsed = parse_npx_command(command, args)
            except ValueError:
                continue

            slug = (
                row.get("name", parsed.package_name)
                .lower()
                .replace(" ", "-")
                .replace("_", "-")
            )
            slug = "".join(ch for ch in slug if ch.isalnum() or ch == "-").strip("-")
            if not slug:
                slug = parsed.package_name.replace("/", "-").replace("@", "")

            servers.append(
                {
                    "server_id": slug,
                    "name": row.get("name") or parsed.package_name,
                    "description": row.get("description") or "",
                    "command": "npx",
                    "args": args,
                    "env": {},
                    "enabled": True,
                    "owner": "catalog",
                    "officiality": row.get("officiality") or "unknown",
                    "transport": "stdio",
                    "timeouts": {
                        "connect_seconds": 15,
                        "list_seconds": 45,
                        "call_seconds": 60,
                    },
                }
            )

    yaml_content = "servers:\n"
    for server in servers:
        yaml_content += f"  - server_id: {server['server_id']}\n"
        yaml_content += f"    name: \"{str(server['name']).replace('"', '\\"')}\"\n"
        yaml_content += f"    description: \"{str(server['description']).replace('"', '\\"')}\"\n"
        yaml_content += "    command: npx\n"
        yaml_content += "    args:\n"
        for arg in server["args"]:
            yaml_content += f"      - \"{str(arg).replace('"', '\\"')}\"\n"
        yaml_content += "    env: {}\n"
        yaml_content += "    enabled: true\n"
        yaml_content += f"    owner: {server['owner']}\n"
        yaml_content += f"    officiality: {server['officiality']}\n"
        yaml_content += "    transport: stdio\n"
        yaml_content += "    timeouts:\n"
        yaml_content += "      connect_seconds: 15\n"
        yaml_content += "      list_seconds: 45\n"
        yaml_content += "      call_seconds: 60\n"

    yaml_out_path.parent.mkdir(parents=True, exist_ok=True)
    yaml_out_path.write_text(yaml_content, encoding="utf-8")
