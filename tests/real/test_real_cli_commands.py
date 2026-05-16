from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest


@pytest.mark.real
def test_real_cli_bom_generate_and_verify(tmp_path: Path, free_port: int) -> None:
    servers_yaml = tmp_path / "servers.yaml"
    bom_json = tmp_path / "bom.json"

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

    generate = subprocess.run(
        [
            "uv",
            "run",
            "mcppro",
            "bom",
            "generate",
            "--servers",
            str(servers_yaml),
            "--out",
            str(bom_json),
            "--proxy-port",
            str(free_port),
        ],
        cwd=Path(__file__).resolve().parents[2],
        text=True,
        capture_output=True,
        check=False,
    )
    assert generate.returncode == 0, generate.stderr

    bom_data = json.loads(bom_json.read_text(encoding="utf-8"))
    assert bom_data["tools"], "expected non-empty tool list from real server"

    verify = subprocess.run(
        [
            "uv",
            "run",
            "mcppro",
            "bom",
            "verify",
            "--servers",
            str(servers_yaml),
            "--bom",
            str(bom_json),
            "--proxy-port",
            str(free_port),
        ],
        cwd=Path(__file__).resolve().parents[2],
        text=True,
        capture_output=True,
        check=False,
    )
    assert verify.returncode == 0, verify.stderr
