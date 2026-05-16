"""Application settings and loaders."""

from __future__ import annotations

import os
from datetime import date
from pathlib import Path

import yaml  # type: ignore[import-untyped]
from pydantic import BaseModel, Field, field_validator


class GatewaySettings(BaseModel):
    """Runtime settings for gateway and dashboard."""

    host: str = "127.0.0.1"
    port: int = 8080
    log_level: str = "INFO"
    bearer_token: str | None = None
    bearer_token_env: str = "MCP_PRO_BEARER_TOKEN"
    protocol_version: str = "2025-11-25"
    proxy_host: str = "127.0.0.1"
    proxy_port: int = 8787
    proxy_status_timeout_seconds: int = 20
    servers_config: Path = Path("configs/servers.yaml")
    policy_config: Path = Path("configs/policy.yaml")
    bom_path: Path = Path("data/bom/current.json")
    data_dir: Path = Path("data")
    db_path: Path = Path("data/mcp_pro.db")
    fail_closed_on_drift: bool = True

    @field_validator("protocol_version", mode="before")
    @classmethod
    def normalize_protocol_version(cls, value: str | date) -> str:
        """Normalize YAML date values into protocol-version strings."""
        if isinstance(value, date):
            return value.isoformat()
        return str(value)

    def resolved_bearer_token(self) -> str:
        """Resolve bearer token from direct value or env."""
        if self.bearer_token:
            return self.bearer_token
        token = os.getenv(self.bearer_token_env)
        if token:
            return token
        raise ValueError(
            "No gateway bearer token configured. Set bearer_token or env "
            f"{self.bearer_token_env}."
        )


class GatewayConfigFile(BaseModel):
    """Config file wrapper."""

    gateway: GatewaySettings = Field(default_factory=GatewaySettings)


def load_gateway_settings(path: Path) -> GatewaySettings:
    """Load gateway settings from YAML."""
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    config = GatewayConfigFile.model_validate(data)
    return config.gateway
