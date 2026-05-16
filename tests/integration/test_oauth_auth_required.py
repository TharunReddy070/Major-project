from __future__ import annotations

import asyncio
import contextlib
import typing as t
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse

import httpx
import pytest
import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, RedirectResponse
from mcp import types
from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from mcp.server import Server
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from starlette.routing import Mount, Route
from starlette.types import Receive, Scope, Send

from mcp_pro.auth import FileTokenStorage, MCPAuth


class BackgroundServer(uvicorn.Server):
    def install_signal_handlers(self) -> None:
        return

    @contextlib.asynccontextmanager
    async def run_in_background(self) -> t.AsyncIterator[None]:
        task = asyncio.create_task(self.serve())
        try:
            while not self.started:
                await asyncio.sleep(0.01)
            yield
        finally:
            self.should_exit = self.force_exit = True
            await task

    @property
    def url(self) -> str:
        host, port = next(
            iter([sock.getsockname() for server in self.servers for sock in server.sockets])
        )
        return f"http://{host}:{port}"


class _ASGIEndpointAdapter:
    def __init__(self, endpoint: t.Callable[[Scope, Receive, Send], t.Awaitable[None]]) -> None:
        self._endpoint = endpoint

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        await self._endpoint(scope, receive, send)


def make_auth_required_mcp_server() -> BackgroundServer:
    issued_tokens: set[str] = set()
    refresh_map: dict[str, str] = {}
    auth_codes: dict[str, str] = {}
    clients: dict[str, str] = {}

    app = FastAPI()

    @app.get("/.well-known/oauth-authorization-server")
    async def discovery(request: Request) -> dict[str, object]:
        base = str(request.base_url).rstrip("/")
        return {
            "issuer": base,
            "authorization_endpoint": f"{base}/authorize",
            "token_endpoint": f"{base}/token",
            "registration_endpoint": f"{base}/register",
            "grant_types_supported": [
                "authorization_code",
                "refresh_token",
                "client_credentials",
            ],
            "token_endpoint_auth_methods_supported": ["client_secret_post"],
            "scopes_supported": ["user"],
            "response_types_supported": ["code"],
            "code_challenge_methods_supported": ["S256"],
        }

    @app.post("/register")
    async def register(request: Request) -> JSONResponse:
        body = await request.json()
        client_id = "test-client-id"
        client_secret = "test-client-secret"
        clients[client_id] = client_secret
        response = {
            "client_id": client_id,
            "client_secret": client_secret,
            "redirect_uris": body.get("redirect_uris", []),
            "grant_types": body.get("grant_types", []),
            "response_types": body.get("response_types", []),
            "scope": body.get("scope", "user"),
            "client_name": body.get("client_name", "test-client"),
            "token_endpoint_auth_method": "client_secret_post",
        }
        return JSONResponse(response)

    @app.get("/authorize")
    async def authorize(request: Request) -> RedirectResponse:
        params = request.query_params
        client_id = params.get("client_id")
        redirect_uri = params.get("redirect_uri")
        if not redirect_uri:
            return RedirectResponse(url="http://127.0.0.1/invalid")

        if client_id not in clients:
            return RedirectResponse(url=f"{redirect_uri}?error=invalid_client")

        code = "auth-code-1"
        auth_codes[code] = client_id
        query = urlencode({"code": code, "state": params.get("state", "")})
        return RedirectResponse(url=f"{redirect_uri}?{query}")

    @app.post("/token")
    async def token(request: Request) -> JSONResponse:
        body = parse_qs((await request.body()).decode("utf-8"))
        grant_type = body.get("grant_type", [""])[0]

        if grant_type == "authorization_code":
            client_id = body.get("client_id", [""])[0]
            client_secret = body.get("client_secret", [""])[0]
            code = body.get("code", [""])[0]
            if clients.get(client_id) != client_secret or code not in auth_codes:
                return JSONResponse({"error": "invalid_grant"}, status_code=400)
            access_token = "access-auth-code"
            refresh_token = "refresh-auth-code"
            issued_tokens.add(access_token)
            refresh_map[refresh_token] = access_token
            return JSONResponse(
                {
                    "access_token": access_token,
                    "token_type": "Bearer",
                    "expires_in": 3600,
                    "scope": "user",
                    "refresh_token": refresh_token,
                }
            )

        if grant_type == "refresh_token":
            refresh_token = body.get("refresh_token", [""])[0]
            if refresh_token not in refresh_map:
                return JSONResponse({"error": "invalid_grant"}, status_code=400)
            access_token = "access-refreshed"
            issued_tokens.add(access_token)
            return JSONResponse(
                {
                    "access_token": access_token,
                    "token_type": "Bearer",
                    "expires_in": 3600,
                    "scope": "user",
                    "refresh_token": refresh_token,
                }
            )

        if grant_type == "client_credentials":
            client_id = body.get("client_id", [""])[0]
            client_secret = body.get("client_secret", [""])[0]
            if clients.get(client_id) != client_secret:
                return JSONResponse({"error": "invalid_client"}, status_code=400)
            access_token = "access-client-credentials"
            issued_tokens.add(access_token)
            return JSONResponse(
                {
                    "access_token": access_token,
                    "token_type": "Bearer",
                    "expires_in": 3600,
                    "scope": body.get("scope", ["user"])[0],
                }
            )

        return JSONResponse({"error": "unsupported_grant_type"}, status_code=400)

    mcp_server: Server[object] = Server("auth-required-mcp")

    @mcp_server.list_tools()  # type: ignore[misc,no-untyped-call]
    async def list_tools() -> list[types.Tool]:
        return [
            types.Tool(
                name="ping",
                description="Ping tool",
                inputSchema={"type": "object", "properties": {}},
            )
        ]

    manager = StreamableHTTPSessionManager(
        app=mcp_server,
        event_store=None,
        json_response=True,
        stateless=False,
    )

    async def mcp_endpoint(scope: Scope, receive: Receive, send: Send) -> None:
        headers = {k.decode("utf-8").lower(): v.decode("utf-8") for k, v in scope.get("headers", [])}
        auth_header = headers.get("authorization", "")
        if not auth_header.startswith("Bearer "):
            await JSONResponse({"detail": "unauthorized"}, status_code=401)(scope, receive, send)
            return
        token = auth_header.removeprefix("Bearer ").strip()
        if token not in issued_tokens:
            await JSONResponse({"detail": "invalid token"}, status_code=401)(scope, receive, send)
            return
        await manager.handle_request(scope, receive, send)

    @contextlib.asynccontextmanager
    async def lifespan(_app: FastAPI) -> t.AsyncIterator[None]:
        async with manager.run():
            yield

    app.router.lifespan_context = lifespan
    app.router.routes.append(
        Route(
            "/mcp",
            endpoint=_ASGIEndpointAdapter(mcp_endpoint),
            methods=["DELETE", "GET", "HEAD", "OPTIONS", "PATCH", "POST", "PUT"],
            include_in_schema=False,
        )
    )
    app.router.routes.append(Mount("/mcp", app=mcp_endpoint))

    config = uvicorn.Config(app, host="127.0.0.1", port=0, log_level="error")
    return BackgroundServer(config)


@pytest.mark.asyncio
async def test_oauth_auth_code_refresh_and_client_credentials(tmp_path: Path) -> None:
    server = make_auth_required_mcp_server()

    async with server.run_in_background():
        storage = FileTokenStorage(tmp_path / "oauth_tokens.json")
        auth = MCPAuth(storage)
        mcp_url = f"{server.url}/mcp/"

        metadata = await auth.get_discovery(mcp_url, auth_server_url=server.url)
        assert metadata.token_endpoint is not None

        redirect_uri = "http://127.0.0.1:3101/callback"
        client_info = await auth.get_client_info(
            mcp_url,
            redirect_uri=redirect_uri,
            force_revalidate=True,
        )
        assert client_info.client_id == "test-client-id"

        auth_url, verifier, _state = await auth.generate_authorization_url(
            mcp_url,
            redirect_uri=redirect_uri,
        )
        async with httpx.AsyncClient(follow_redirects=False, timeout=10.0) as client:
            auth_response = await client.get(auth_url)
        assert auth_response.status_code in {302, 307}

        location = auth_response.headers["location"]
        code = parse_qs(urlparse(location).query)["code"][0]

        exchanged = await auth.exchange_code_for_tokens(
            mcp_url,
            auth_code=code,
            code_verifier=verifier,
            redirect_uri=redirect_uri,
        )
        assert exchanged.access_token

        async with streamablehttp_client(
            url=mcp_url,
            headers={"Authorization": f"Bearer {exchanged.access_token}"},
        ) as (read, write, _):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = await session.list_tools()
                assert any(tool.name == "ping" for tool in tools.tools)

        refreshed = await auth.refresh_tokens(mcp_url, redirect_uri=redirect_uri)
        assert refreshed.access_token == "access-refreshed"

        cc = await auth.client_credentials_token(
            token_url=f"{server.url}/token",
            client_id="test-client-id",
            client_secret="test-client-secret",
        )
        assert cc.access_token == "access-client-credentials"
