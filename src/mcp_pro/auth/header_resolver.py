"""Resolve per-server outbound Authorization headers."""

from __future__ import annotations

import os
from pathlib import Path

from mcp_pro.auth.mcp_auth import MCPAuth
from mcp_pro.auth.token_storage import FileTokenStorage
from mcp_pro.models.config_models import ServerSpec


class AuthHeaderResolver:
    """Build static header map for current run from server auth config."""

    def __init__(self, storage_path: Path) -> None:
        self.auth = MCPAuth(FileTokenStorage(storage_path))

    async def build_header_map(self, servers: list[ServerSpec]) -> dict[str, dict[str, str] | None]:
        """Resolve headers for all servers once at startup."""
        output: dict[str, dict[str, str] | None] = {}
        for server in servers:
            output[server.server_id] = await self._headers_for_server(server)
        return output

    async def _headers_for_server(self, server: ServerSpec) -> dict[str, str] | None:
        auth = server.auth
        if auth.mode == "none":
            return None

        if auth.mode == "bearer_env":
            token_env = auth.token_env
            if not token_env:
                raise ValueError(f"Missing token_env for server {server.server_id}")
            bearer_token = os.getenv(token_env)
            if not bearer_token:
                raise ValueError(
                    f"Missing bearer token env {token_env} for server {server.server_id}"
                )
            return {"Authorization": f"Bearer {bearer_token}"}

        if auth.mode == "oauth_client_credentials":
            cc_config = auth.oauth_client_credentials
            if cc_config is None:
                raise ValueError(
                    "Missing oauth_client_credentials config for "
                    f"server {server.server_id}"
                )
            client_id = os.getenv(cc_config.client_id_env)
            client_secret = os.getenv(cc_config.client_secret_env)
            if not client_id or not client_secret:
                raise ValueError(
                    "Missing OAuth client credentials envs "
                    f"{cc_config.client_id_env}/{cc_config.client_secret_env} for {server.server_id}"
                )
            oauth_token = await self.auth.client_credentials_token(
                token_url=cc_config.token_url,
                client_id=client_id,
                client_secret=client_secret,
                scope=cc_config.scope,
            )
            return {"Authorization": f"Bearer {oauth_token.access_token}"}

        if auth.mode == "oauth_authorization_code":
            auth_code_config = auth.oauth_authorization_code
            if auth_code_config is None:
                raise ValueError(
                    "Missing oauth_authorization_code config for "
                    f"server {server.server_id}"
                )
            mcp_url = auth_code_config.mcp_url or server.url
            if not mcp_url:
                raise ValueError(
                    "oauth_authorization_code requires auth.oauth_authorization_code.mcp_url "
                    f"or server.url for {server.server_id}"
                )

            token = await self.auth.get_tokens(mcp_url)
            if not token:
                raise ValueError(
                    "No stored OAuth tokens found for "
                    f"{server.server_id} ({mcp_url}). Run: mcppro auth login --mcp-url {mcp_url}"
                )

            if auth_code_config.refresh_on_start and token.refresh_token:
                token = await self.auth.refresh_tokens(
                    mcp_url,
                    redirect_uri=auth_code_config.redirect_uri,
                )

            return {"Authorization": f"Bearer {token.access_token}"}

        raise ValueError(f"Unsupported auth mode for {server.server_id}: {auth.mode}")
