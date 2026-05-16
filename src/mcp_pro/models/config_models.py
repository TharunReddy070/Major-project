"""Configuration models."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml  # type: ignore[import-untyped]
from pydantic import BaseModel, Field, field_validator, model_validator


class ServerTimeouts(BaseModel):
    """Timeouts for server interactions."""

    connect_seconds: int = 15
    list_seconds: int = 45
    call_seconds: int = 60


class OAuthClientCredentialsConfig(BaseModel):
    """Client credentials auth config for upstream HTTP MCP servers."""

    token_url: str
    client_id_env: str
    client_secret_env: str
    scope: str | None = None


class OAuthAuthorizationCodeConfig(BaseModel):
    """Authorization-code token usage for upstream HTTP MCP servers."""

    mcp_url: str | None = None
    refresh_on_start: bool = False
    redirect_uri: str | None = None


class ServerAuth(BaseModel):
    """Authentication config for a server spec."""

    mode: Literal[
        "none",
        "bearer_env",
        "oauth_client_credentials",
        "oauth_authorization_code",
    ] = "none"
    token_env: str | None = None
    oauth_client_credentials: OAuthClientCredentialsConfig | None = None
    oauth_authorization_code: OAuthAuthorizationCodeConfig | None = None

    @model_validator(mode="after")
    def validate_auth_fields(self) -> ServerAuth:
        if self.mode == "bearer_env" and not self.token_env:
            raise ValueError("auth.token_env is required when auth.mode=bearer_env")
        if self.mode == "oauth_client_credentials" and not self.oauth_client_credentials:
            raise ValueError(
                "auth.oauth_client_credentials is required when "
                "auth.mode=oauth_client_credentials"
            )
        if self.mode == "oauth_authorization_code" and not self.oauth_authorization_code:
            raise ValueError(
                "auth.oauth_authorization_code is required when "
                "auth.mode=oauth_authorization_code"
            )
        return self


class ServerSpec(BaseModel):
    """Single MCP server spec for V1."""

    server_id: str = Field(pattern=r"^[a-z0-9-]+$")
    name: str
    command: str | None = None
    args: list[str] = Field(default_factory=list)
    env: dict[str, str] = Field(default_factory=dict)
    enabled: bool = True
    owner: str = "platform"
    officiality: str = "unknown"
    transport: Literal["stdio", "http"] = "stdio"
    type: Literal["stdio", "http"] | None = None
    url: str | None = None
    description: str = ""
    timeouts: ServerTimeouts = Field(default_factory=ServerTimeouts)
    auth: ServerAuth = Field(default_factory=ServerAuth)

    @field_validator("url")
    @classmethod
    def validate_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not (value.startswith("http://") or value.startswith("https://")):
            raise ValueError("url must start with http:// or https://")
        return value

    @model_validator(mode="after")
    def validate_transport(self) -> ServerSpec:
        if self.type and self.type != self.transport:
            raise ValueError("type and transport must match when both are provided")

        if self.transport == "stdio":
            if self.command != "npx":
                raise ValueError("stdio transport requires command=npx in V1")
            if self.url:
                raise ValueError("stdio transport must not set url")
            return self

        if self.transport == "http":
            if not self.url:
                raise ValueError("http transport requires url")
            return self

        raise ValueError(f"Unsupported transport: {self.transport}")


class ServersConfig(BaseModel):
    """Servers config file."""

    servers: list[ServerSpec]

    @model_validator(mode="after")
    def unique_server_ids(self) -> ServersConfig:
        ids = [server.server_id for server in self.servers]
        if len(ids) != len(set(ids)):
            raise ValueError("server_id values must be unique")
        return self


class RuleTarget(BaseModel):
    """Policy selector for server/tool combinations."""

    server_id: str | None = None
    tool_name: str | None = None


class PolicyRule(BaseModel):
    """Allow/deny rule."""

    action: str = Field(pattern=r"^(allow|deny)$")
    reason: str
    target: RuleTarget


class PolicyConfig(BaseModel):
    """Policy file."""

    default_action: str = Field(default="allow", pattern=r"^(allow|deny)$")
    rules: list[PolicyRule] = Field(default_factory=list)


class ConfigLoader:
    """Config file loader facade."""

    @staticmethod
    def load_servers(path: Path) -> ServersConfig:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        return ServersConfig.model_validate(data)

    @staticmethod
    def load_policy(path: Path) -> PolicyConfig:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        return PolicyConfig.model_validate(data)
