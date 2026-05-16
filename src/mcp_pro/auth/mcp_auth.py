"""OAuth helpers for MCP auth flows."""

from __future__ import annotations

import base64
import hashlib
import secrets
import threading
import time
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any
from urllib.parse import parse_qs, urlparse

import httpx
from mcp.shared.auth import OAuthClientInformationFull, OAuthMetadata, OAuthToken

from mcp_pro.auth.token_storage import MCPTokenStorageProtocol


class _CallbackHandler(BaseHTTPRequestHandler):
    """Single-request callback capture handler."""

    def __init__(self, callback_data: dict[str, Any], *args: object, **kwargs: object) -> None:
        self.callback_data = callback_data
        super().__init__(*args, **kwargs)  # type: ignore[arg-type]

    def do_GET(self) -> None:  # noqa: N802
        parsed_url = urlparse(self.path)
        params = parse_qs(parsed_url.query)

        if "code" in params:
            self.callback_data["code"] = params["code"][0]
            self.callback_data["state"] = params.get("state", [None])[0]
            self.callback_data["error"] = None
            status = 200
            body = "Authorization successful. You can close this window."
        else:
            self.callback_data["error"] = params.get("error", ["unknown_error"])[0]
            self.callback_data["error_description"] = params.get(
                "error_description",
                ["Unknown error"],
            )[0]
            status = 400
            body = (
                "Authorization failed: "
                f"{self.callback_data['error']} - {self.callback_data['error_description']}"
            )

        self.callback_data["received"] = True

        self.send_response(status)
        self.send_header("Content-type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(body.encode("utf-8"))

    def log_message(self, _format: str, *_args: object) -> None:
        return


class MCPAuth:
    """MCP OAuth manager with discovery, registration, token exchange, and refresh."""

    CLIENT_NAME = "mcp-pro OAuth Client"
    DEFAULT_SCOPE = "user"
    DEFAULT_REDIRECT_URI = "http://127.0.0.1:3000/callback"

    def __init__(self, storage: MCPTokenStorageProtocol) -> None:
        self.storage = storage

    @staticmethod
    def _generate_code_verifier(length: int = 64) -> str:
        random_bytes = secrets.token_bytes(length)
        verifier = base64.urlsafe_b64encode(random_bytes).rstrip(b"=").decode("utf-8")
        return verifier[:128]

    @staticmethod
    def _generate_code_challenge(verifier: str) -> str:
        digest = hashlib.sha256(verifier.encode("utf-8")).digest()
        return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("utf-8")

    @staticmethod
    def _find_free_port(start_port: int = 3000) -> int:
        import socket

        for port in range(start_port, start_port + 200):
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                try:
                    sock.bind(("127.0.0.1", port))
                    return int(port)
                except OSError:
                    continue
        raise RuntimeError("No free callback port found")

    @staticmethod
    def _start_callback_server(port: int) -> tuple[HTTPServer, dict[str, Any], threading.Thread]:
        callback_data: dict[str, Any] = {"received": False}

        def handler(*args: object, **kwargs: object) -> _CallbackHandler:
            return _CallbackHandler(callback_data, *args, **kwargs)

        server = HTTPServer(("127.0.0.1", port), handler)

        def run_server() -> None:
            server.handle_request()

        thread = threading.Thread(target=run_server, daemon=True)
        thread.start()

        return server, callback_data, thread

    @staticmethod
    def _discovery_urls(base_url: str) -> list[str]:
        parsed = urlparse(base_url)
        if not parsed.scheme or not parsed.netloc:
            raise ValueError(f"Invalid URL for OAuth discovery: {base_url}")

        origin = f"{parsed.scheme}://{parsed.netloc}"
        path = parsed.path.rstrip("/")
        urls = [
            f"{origin}/.well-known/oauth-authorization-server",
            f"{origin}/.well-known/openid-configuration",
        ]
        if path:
            urls.insert(0, f"{origin}/.well-known/oauth-authorization-server{path}")
            urls.insert(1, f"{origin}/.well-known/openid-configuration{path}")
        deduped: list[str] = []
        for url in urls:
            if url not in deduped:
                deduped.append(url)
        return deduped

    async def get_discovery(
        self,
        mcp_server_url: str,
        auth_server_url: str | None = None,
        *,
        refresh: bool = False,
    ) -> OAuthMetadata:
        """Fetch discovery metadata and cache it."""
        if not refresh:
            cached = await self.storage.get_discovery(mcp_server_url)
            if cached:
                return cached

        source_url = auth_server_url or mcp_server_url
        async with httpx.AsyncClient(timeout=20.0) as client:
            for discovery_url in self._discovery_urls(source_url):
                response = await client.get(discovery_url)
                if response.status_code == 200:
                    metadata = OAuthMetadata.model_validate(response.json())
                    await self.storage.set_discovery(mcp_server_url, metadata)
                    return metadata

        raise ValueError("Failed to resolve OAuth discovery document")

    async def get_client_info(
        self,
        mcp_server_url: str,
        *,
        redirect_uri: str | None = None,
        scope: str | None = None,
        force_revalidate: bool = False,
    ) -> OAuthClientInformationFull:
        """Get or register OAuth client metadata."""
        effective_redirect_uri = redirect_uri or self.DEFAULT_REDIRECT_URI

        if not force_revalidate:
            cached = await self.storage.get_client_info(mcp_server_url)
            if cached and effective_redirect_uri in [str(uri) for uri in (cached.redirect_uris or [])]:
                return cached

        discovery = await self.get_discovery(mcp_server_url)
        if not discovery.registration_endpoint:
            raise ValueError("OAuth discovery document does not expose registration_endpoint")

        supported_grants = set(discovery.grant_types_supported or [])
        preferred_grants = ["authorization_code", "refresh_token"]
        grant_types = [grant for grant in preferred_grants if not supported_grants or grant in supported_grants]
        if not grant_types:
            grant_types = ["authorization_code"]

        supported_scopes = list(discovery.scopes_supported or [])
        default_scope = self.DEFAULT_SCOPE
        if supported_scopes:
            preferred_scopes = [item for item in supported_scopes if item != "*"]
            default_scope = " ".join(preferred_scopes or supported_scopes)

        registration_payload: dict[str, Any] = {
            "client_name": self.CLIENT_NAME,
            "redirect_uris": [effective_redirect_uri],
            "grant_types": grant_types,
            "response_types": ["code"],
            "scope": scope or default_scope,
            "token_endpoint_auth_method": "client_secret_post",
        }

        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.post(
                str(discovery.registration_endpoint),
                json=registration_payload,
            )
            response.raise_for_status()
            client_info = OAuthClientInformationFull.model_validate(response.json())

        await self.storage.set_client_info(mcp_server_url, client_info)
        return client_info

    async def generate_authorization_url(
        self,
        mcp_server_url: str,
        *,
        redirect_uri: str,
        scope: str | None = None,
    ) -> tuple[str, str, str]:
        """Create PKCE auth URL tuple (url, verifier, state)."""
        discovery = await self.get_discovery(mcp_server_url)
        if not discovery.authorization_endpoint:
            raise ValueError("OAuth discovery document missing authorization_endpoint")

        client_info = await self.get_client_info(
            mcp_server_url,
            redirect_uri=redirect_uri,
            scope=scope,
        )
        supported_scopes = list(discovery.scopes_supported or [])
        default_scope = self.DEFAULT_SCOPE
        if supported_scopes:
            preferred_scopes = [item for item in supported_scopes if item != "*"]
            default_scope = " ".join(preferred_scopes or supported_scopes)
        verifier = self._generate_code_verifier()
        challenge = self._generate_code_challenge(verifier)
        state = secrets.token_urlsafe(16)

        params = {
            "response_type": "code",
            "client_id": client_info.client_id,
            "redirect_uri": redirect_uri,
            "scope": scope or default_scope,
            "state": state,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        }

        auth_url = f"{discovery.authorization_endpoint}?{urllib.parse.urlencode(params)}"
        return auth_url, verifier, state

    async def exchange_code_for_tokens(
        self,
        mcp_server_url: str,
        *,
        auth_code: str,
        code_verifier: str,
        redirect_uri: str,
    ) -> OAuthToken:
        """Exchange auth code for access + refresh tokens."""
        discovery = await self.get_discovery(mcp_server_url)
        if not discovery.token_endpoint:
            raise ValueError("OAuth discovery document missing token_endpoint")

        client_info = await self.get_client_info(
            mcp_server_url,
            redirect_uri=redirect_uri,
        )

        payload = {
            "grant_type": "authorization_code",
            "code": auth_code,
            "redirect_uri": redirect_uri,
            "client_id": client_info.client_id,
            "client_secret": client_info.client_secret,
            "code_verifier": code_verifier,
        }

        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.post(str(discovery.token_endpoint), data=payload)
            response.raise_for_status()
            token = OAuthToken.model_validate(response.json())

        await self.storage.set_tokens(mcp_server_url, token)
        return token

    async def refresh_tokens(
        self,
        mcp_server_url: str,
        *,
        redirect_uri: str | None = None,
    ) -> OAuthToken:
        """Refresh access token using stored refresh token."""
        discovery = await self.get_discovery(mcp_server_url)
        if not discovery.token_endpoint:
            raise ValueError("OAuth discovery document missing token_endpoint")

        current = await self.storage.get_tokens(mcp_server_url)
        if not current or not current.refresh_token:
            raise ValueError("No refresh token available")

        client_info = await self.get_client_info(
            mcp_server_url,
            redirect_uri=redirect_uri,
        )
        payload = {
            "grant_type": "refresh_token",
            "refresh_token": current.refresh_token,
            "client_id": client_info.client_id,
            "client_secret": client_info.client_secret,
        }

        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.post(str(discovery.token_endpoint), data=payload)
            response.raise_for_status()
            data = response.json()
            token = OAuthToken.model_validate(
                {
                    "access_token": data["access_token"],
                    "token_type": data.get("token_type", "Bearer"),
                    "expires_in": data.get("expires_in"),
                    "scope": data.get("scope"),
                    "refresh_token": data.get("refresh_token", current.refresh_token),
                }
            )

        await self.storage.set_tokens(mcp_server_url, token)
        return token

    async def client_credentials_token(
        self,
        *,
        token_url: str,
        client_id: str,
        client_secret: str,
        scope: str | None = None,
    ) -> OAuthToken:
        """Fetch token using OAuth client-credentials grant."""
        payload: dict[str, str] = {
            "grant_type": "client_credentials",
            "client_id": client_id,
            "client_secret": client_secret,
        }
        if scope:
            payload["scope"] = scope

        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.post(token_url, data=payload)
            response.raise_for_status()
            data = response.json()

        return OAuthToken.model_validate(
            {
                "access_token": data["access_token"],
                "token_type": data.get("token_type", "Bearer"),
                "expires_in": data.get("expires_in"),
                "scope": data.get("scope"),
                "refresh_token": data.get("refresh_token"),
            }
        )

    async def get_tokens(self, mcp_server_url: str) -> OAuthToken | None:
        """Fetch stored tokens for server."""
        return await self.storage.get_tokens(mcp_server_url)

    async def complete_oauth_flow(
        self,
        mcp_server_url: str,
        *,
        scope: str | None = None,
        open_browser: bool = True,
        timeout_seconds: int = 300,
    ) -> OAuthToken:
        """Complete authorization code flow using localhost callback."""
        port = self._find_free_port()
        redirect_uri = f"http://127.0.0.1:{port}/callback"
        auth_url, verifier, expected_state = await self.generate_authorization_url(
            mcp_server_url,
            redirect_uri=redirect_uri,
            scope=scope,
        )

        server, callback_data, _thread = self._start_callback_server(port)

        try:
            if open_browser:
                webbrowser.open(auth_url)
            else:
                print(f"Open this URL to authorize:\n{auth_url}")

            start = time.time()
            while not callback_data["received"] and (time.time() - start) < timeout_seconds:
                time.sleep(0.25)

            if not callback_data["received"]:
                raise TimeoutError("OAuth callback timeout")
            if callback_data.get("error"):
                raise ValueError(
                    f"OAuth error: {callback_data['error']} - "
                    f"{callback_data.get('error_description', 'unknown')}"
                )

            code = str(callback_data["code"])
            returned_state = callback_data.get("state")
            if returned_state and returned_state != expected_state:
                raise ValueError("OAuth state mismatch")

            return await self.exchange_code_for_tokens(
                mcp_server_url,
                auth_code=code,
                code_verifier=verifier,
                redirect_uri=redirect_uri,
            )
        finally:
            server.server_close()
