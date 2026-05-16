"""Lifecycle management for mcp-proxy subprocess."""

from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path

from mcp_proxy.config_loader import load_named_server_configs_from_file

from mcp_pro.models.config_models import ServerSpec
from mcp_pro.proxy.health import fetch_status
from mcp_pro.proxy.named_server_config import write_named_server_config


class ProxySupervisor:
    """Start and monitor mcp-proxy with named server config."""

    def __init__(
        self,
        *,
        host: str,
        port: int,
        runtime_dir: Path,
        startup_timeout_seconds: int,
    ) -> None:
        self.host = host
        self.port = port
        self.runtime_dir = runtime_dir
        self.startup_timeout_seconds = startup_timeout_seconds
        self.process: subprocess.Popen[str] | None = None
        self._log_file: object | None = None

    @property
    def named_config_path(self) -> Path:
        return self.runtime_dir / "named_servers.json"

    @property
    def log_path(self) -> Path:
        return self.runtime_dir / "proxy.log"

    def start(self, servers: list[ServerSpec]) -> None:
        """Start mcp-proxy and block until healthy."""
        if not servers:
            return
        self.runtime_dir.mkdir(parents=True, exist_ok=True)
        write_named_server_config(self.named_config_path, servers)
        # Reuse mcp-proxy parser for upfront config validation.
        load_named_server_configs_from_file(self.named_config_path, {})

        self._log_file = self.log_path.open("a", encoding="utf-8")
        cmd = [
            "mcp-proxy",
            "--host",
            self.host,
            "--port",
            str(self.port),
            "--named-server-config",
            str(self.named_config_path),
        ]

        self.process = subprocess.Popen(
            cmd,
            stdout=self._log_file,
            stderr=subprocess.STDOUT,
            text=True,
            env=os.environ.copy(),
        )

        deadline = time.time() + self.startup_timeout_seconds
        while time.time() < deadline:
            if self.process.poll() is not None:
                raise RuntimeError("mcp-proxy exited before becoming healthy")
            status = fetch_status(self.host, self.port, timeout_seconds=1)
            if status is not None:
                return
            time.sleep(0.3)

        raise RuntimeError("Timed out waiting for mcp-proxy /status readiness")

    def stop(self) -> None:
        """Stop mcp-proxy if running."""
        try:
            if not self.process:
                return
            if self.process.poll() is not None:
                return

            self.process.terminate()
            try:
                self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=5)
        finally:
            if self._log_file and hasattr(self._log_file, "close"):
                self._log_file.close()
            self._log_file = None
            self.process = None

    def is_running(self) -> bool:
        """Return whether process is alive."""
        return self.process is not None and self.process.poll() is None

    def status(self) -> dict[str, object] | None:
        """Return mcp-proxy /status payload."""
        return fetch_status(self.host, self.port, timeout_seconds=2)

    def server_url(self, server_id: str) -> str:
        """Build per-server streamable-http URL for mcp-proxy named server."""
        return f"http://{self.host}:{self.port}/servers/{server_id}/mcp/"
