"""Token storage primitives for MCP OAuth flows."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Protocol

from mcp.shared.auth import OAuthClientInformationFull, OAuthMetadata, OAuthToken


class MCPTokenStorageProtocol(Protocol):
    """Storage protocol for OAuth material keyed by MCP server URL."""

    async def get_discovery(self, mcp_server_url: str) -> OAuthMetadata | None: ...

    async def set_discovery(self, mcp_server_url: str, discovery: OAuthMetadata) -> None: ...

    async def get_client_info(self, mcp_server_url: str) -> OAuthClientInformationFull | None: ...

    async def set_client_info(
        self,
        mcp_server_url: str,
        client_info: OAuthClientInformationFull,
    ) -> None: ...

    async def get_tokens(self, mcp_server_url: str) -> OAuthToken | None: ...

    async def set_tokens(self, mcp_server_url: str, token: OAuthToken) -> None: ...


class FileTokenStorage(MCPTokenStorageProtocol):
    """File-backed token storage under data/runtime."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def _read(self) -> dict[str, dict[str, object]]:
        if not self.path.exists():
            return {}
        data = json.loads(self.path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return {}
        return data

    def _write(self, payload: dict[str, dict[str, object]]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")

    async def get_discovery(self, mcp_server_url: str) -> OAuthMetadata | None:
        payload = self._read().get(mcp_server_url, {})
        raw = payload.get("discovery")
        if raw is None:
            return None
        return OAuthMetadata.model_validate(raw)

    async def set_discovery(self, mcp_server_url: str, discovery: OAuthMetadata) -> None:
        payload = self._read()
        state = payload.setdefault(mcp_server_url, {})
        state["discovery"] = discovery.model_dump(mode="json")
        self._write(payload)

    async def get_client_info(self, mcp_server_url: str) -> OAuthClientInformationFull | None:
        payload = self._read().get(mcp_server_url, {})
        raw = payload.get("client_info")
        if raw is None:
            return None
        return OAuthClientInformationFull.model_validate(raw)

    async def set_client_info(
        self,
        mcp_server_url: str,
        client_info: OAuthClientInformationFull,
    ) -> None:
        payload = self._read()
        state = payload.setdefault(mcp_server_url, {})
        state["client_info"] = client_info.model_dump(mode="json")
        self._write(payload)

    async def get_tokens(self, mcp_server_url: str) -> OAuthToken | None:
        payload = self._read().get(mcp_server_url, {})
        raw = payload.get("tokens")
        if raw is None:
            return None
        return OAuthToken.model_validate(raw)

    async def set_tokens(self, mcp_server_url: str, token: OAuthToken) -> None:
        payload = self._read()
        state = payload.setdefault(mcp_server_url, {})
        state["tokens"] = token.model_dump(mode="json")
        self._write(payload)
