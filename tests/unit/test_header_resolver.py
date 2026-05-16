from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from mcp.shared.auth import OAuthToken

from mcp_pro.auth.header_resolver import AuthHeaderResolver
from mcp_pro.auth.token_storage import FileTokenStorage
from mcp_pro.models.config_models import ServerSpec


def test_oauth_authorization_code_header_from_stored_token(tmp_path: Path) -> None:
    storage = FileTokenStorage(tmp_path / "oauth_tokens.json")
    asyncio.run(
        storage.set_tokens(
            "https://mcp.neon.tech/mcp",
            OAuthToken(
                access_token="token-123",
                token_type="Bearer",
                expires_in=3600,
            ),
        )
    )

    resolver = AuthHeaderResolver(tmp_path / "oauth_tokens.json")
    server = ServerSpec.model_validate(
        {
            "server_id": "neon",
            "name": "Neon",
            "transport": "http",
            "url": "https://mcp.neon.tech/mcp",
            "auth": {
                "mode": "oauth_authorization_code",
                "oauth_authorization_code": {"mcp_url": "https://mcp.neon.tech/mcp"},
            },
        }
    )
    headers = asyncio.run(resolver._headers_for_server(server))
    assert headers == {"Authorization": "Bearer token-123"}


def test_oauth_authorization_code_requires_stored_token(tmp_path: Path) -> None:
    resolver = AuthHeaderResolver(tmp_path / "oauth_tokens.json")
    server = ServerSpec.model_validate(
        {
            "server_id": "neon",
            "name": "Neon",
            "transport": "http",
            "url": "https://mcp.neon.tech/mcp",
            "auth": {
                "mode": "oauth_authorization_code",
                "oauth_authorization_code": {"mcp_url": "https://mcp.neon.tech/mcp"},
            },
        }
    )
    with pytest.raises(ValueError, match="No stored OAuth tokens"):
        asyncio.run(resolver._headers_for_server(server))
