"""FastAPI gateway application wiring."""

from __future__ import annotations

import logging
from collections.abc import Callable
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from starlette.routing import Mount, Route
from starlette.types import Receive, Scope, Send

from mcp_pro.auth import AuthHeaderResolver
from mcp_pro.bom.collector import collect_bom
from mcp_pro.bom.verifier import load_bom_snapshot
from mcp_pro.catalog.loader import load_servers_yaml
from mcp_pro.dashboard.api import create_dashboard_api_router
from mcp_pro.dashboard.api_v1 import create_v1_api_router
from mcp_pro.dashboard.views import create_dashboard_view_router
from mcp_pro.gateway.drift import detect_drift
from mcp_pro.gateway.enforcement import PolicyEngine
from mcp_pro.gateway.mcp_server import GatewayMCPService, build_gateway_server
from mcp_pro.gateway.upstream_registry import UpstreamRegistry
from mcp_pro.models.bom_models import BomSnapshot
from mcp_pro.models.config_models import ConfigLoader, PolicyConfig, ServerSpec
from mcp_pro.proxy.endpoints import build_endpoint_resolver, split_servers_by_transport
from mcp_pro.proxy.supervisor import ProxySupervisor
from mcp_pro.settings import GatewaySettings
from mcp_pro.storage.engine import open_connection
from mcp_pro.storage.repositories import SqliteRepository

logger = logging.getLogger(__name__)
HTTP_METHODS = ["DELETE", "GET", "HEAD", "OPTIONS", "PATCH", "POST", "PUT", "TRACE"]


class _ASGIEndpointAdapter:
    """Wrap coroutine endpoint as ASGI app."""

    def __init__(self, endpoint: Any) -> None:
        self._endpoint = endpoint

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        await self._endpoint(scope, receive, send)


class GatewayRuntime:
    """Mutable runtime state for gateway process."""

    def __init__(self, settings: GatewaySettings) -> None:
        self.settings = settings
        self.connection = open_connection(settings.db_path)
        self.repository = SqliteRepository(self.connection)
        self.servers: list[ServerSpec] = []
        self.policy: PolicyConfig = PolicyConfig(default_action="allow")
        self.supervisor = ProxySupervisor(
            host=settings.proxy_host,
            port=settings.proxy_port,
            runtime_dir=settings.data_dir / "runtime",
            startup_timeout_seconds=settings.proxy_status_timeout_seconds,
        )
        self.committed_bom: BomSnapshot | None = None
        self.live_bom: BomSnapshot | None = None
        self.drifted_servers: set[str] = set()
        self.drift_diff: dict[str, object] = {}
        self.http_manager: StreamableHTTPSessionManager | None = None
        self.expected_token = settings.resolved_bearer_token()
        self.upstream_headers: dict[str, dict[str, str] | None] = {}
        self.endpoint_resolver: Callable[[str], str] = self.supervisor.server_url

    async def start(self) -> None:
        """Start runtime dependencies and load policy/bom state."""
        smithery_key = None
        self.servers = load_servers_yaml(self.settings.servers_config, smithery_key=smithery_key)
        self.policy = ConfigLoader.load_policy(self.settings.policy_config)
        self.repository.replace_policy_rules(self.policy.model_dump().get("rules", []))
        self.upstream_headers = await AuthHeaderResolver(
            self.settings.data_dir / "runtime" / "oauth_tokens.json"
        ).build_header_map(self.servers)

        stdio_servers, _ = split_servers_by_transport(self.servers)
        self.supervisor.start(stdio_servers)
        self.endpoint_resolver = build_endpoint_resolver(self.servers, self.supervisor.server_url)

        if self.settings.bom_path.exists():
            self.committed_bom = load_bom_snapshot(self.settings.bom_path)
        else:
            self.committed_bom = await collect_bom(
                self.servers,
                self.endpoint_resolver,
                headers_resolver=lambda server_id: self.upstream_headers.get(server_id),
            )
            self.settings.bom_path.parent.mkdir(parents=True, exist_ok=True)
            self.settings.bom_path.write_text(
                self.committed_bom.model_dump_json(indent=2),
                encoding="utf-8",
            )

        self.live_bom = await collect_bom(
            self.servers,
            self.endpoint_resolver,
            headers_resolver=lambda server_id: self.upstream_headers.get(server_id),
        )
        self.drifted_servers, self.drift_diff = detect_drift(self.committed_bom, self.live_bom)

        policy_engine = PolicyEngine(
            policy=self.policy,
            drifted_servers=self.drifted_servers,
            fail_closed_on_drift=self.settings.fail_closed_on_drift,
        )
        registry = UpstreamRegistry(self.committed_bom)
        service = GatewayMCPService(
            snapshot=self.committed_bom,
            registry=registry,
            policy_engine=policy_engine,
            endpoint_resolver=self.endpoint_resolver,
            headers_resolver=lambda server_id: self.upstream_headers.get(server_id),
            repository=self.repository,
        )

        mcp_server = build_gateway_server(service)
        self.http_manager = StreamableHTTPSessionManager(
            app=mcp_server,
            event_store=None,
            json_response=True,
            stateless=False,
        )

        self.repository.insert_bom_snapshot(self.committed_bom)
        for server in self.live_bom.servers:
            status = "drifted" if server.server_id in self.drifted_servers else server.status
            details = {
                "endpoint": server.endpoint,
                "error": server.error,
                "drift": self.drift_diff.get(server.server_id),
            }
            self.repository.set_server_runtime_state(server.server_id, status, details)

    async def stop(self) -> None:
        """Shutdown runtime dependencies."""
        self.supervisor.stop()
        self.connection.close()

    async def handle_mcp_request(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Handle MCP streamable HTTP requests with auth and session auditing."""
        if self.http_manager is None:
            await JSONResponse({"detail": "gateway runtime unavailable"}, status_code=503)(
                scope,
                receive,
                send,
            )
            return

        headers = {k.decode("utf-8").lower(): v.decode("utf-8") for k, v in scope.get("headers", [])}
        auth = headers.get("authorization", "")
        if auth != f"Bearer {self.expected_token}":
            await JSONResponse({"detail": "unauthorized"}, status_code=401)(scope, receive, send)
            return

        session_id = headers.get("mcp-session-id")
        if session_id:
            self.repository.upsert_gateway_session(session_id)

        updated_scope = scope
        if scope.get("type") == "http":
            path = scope.get("path", "")
            if path and path.rstrip("/") == "/mcp" and not path.endswith("/"):
                updated_scope = dict(scope)
                updated_scope["path"] = path + "/"
                raw_path = scope.get("raw_path")
                if raw_path and b"?" not in raw_path:
                    updated_scope["raw_path"] = raw_path + b"/"

        await self.http_manager.handle_request(updated_scope, receive, send)


def create_gateway_app(settings: GatewaySettings) -> FastAPI:
    """Create configured FastAPI app."""
    runtime = GatewayRuntime(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        await runtime.start()
        assert runtime.http_manager is not None
        async with runtime.http_manager.run():
            yield
        await runtime.stop()

    app = FastAPI(title="mcp-pro", version="0.1.0", lifespan=lifespan)

    @app.get("/healthz")
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    dashboard_dir = Path(__file__).parent.parent / "dashboard"

    app.include_router(create_dashboard_view_router(dashboard_dir))
    app.include_router(create_dashboard_api_router(lambda: runtime, runtime.expected_token))
    app.include_router(create_v1_api_router(lambda: runtime, runtime.expected_token))

    app.router.routes.append(
        Route(
            "/mcp",
            endpoint=_ASGIEndpointAdapter(runtime.handle_mcp_request),
            methods=HTTP_METHODS,
            include_in_schema=False,
        )
    )
    app.router.routes.append(Mount("/mcp", app=runtime.handle_mcp_request))

    return app


def create_gateway_app_default() -> FastAPI:
    """Zero-argument factory for uvicorn --factory / hot-reload.

    Loads settings from configs/gateway.yaml if it exists, otherwise
    falls back to GatewaySettings defaults (reads MCP_PRO_BEARER_TOKEN
    from the environment).
    """
    from mcp_pro.settings import load_gateway_settings

    config_path = Path("configs/gateway.yaml")
    settings = load_gateway_settings(config_path) if config_path.exists() else GatewaySettings()
    return create_gateway_app(settings)


def run_gateway(settings: GatewaySettings) -> None:
    """Run uvicorn server for gateway app."""
    app = create_gateway_app(settings)
    uvicorn.run(app, host=settings.host, port=settings.port, log_level=settings.log_level.lower())
