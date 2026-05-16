"""Dashboard read-only API routes."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Protocol

from fastapi import APIRouter, Depends, Request

from mcp_pro.gateway.auth import validate_bearer_header


class RuntimeLike(Protocol):
    """Protocol-like runtime contract for API routes."""

    repository: Any
    committed_bom: Any
    policy: Any
    drift_diff: dict[str, object]
    drifted_servers: set[str]
    supervisor: Any


def create_dashboard_api_router(
    get_runtime: Callable[[], RuntimeLike],
    expected_token: str,
) -> APIRouter:
    """Create read-only dashboard APIs."""
    router = APIRouter(prefix="/api")

    def require_auth(request: Request) -> None:
        validate_bearer_header(request, expected_token)

    @router.get("/servers", dependencies=[Depends(require_auth)])
    def list_servers() -> list[dict[str, object]]:
        runtime = get_runtime()
        return runtime.repository.list_server_runtime_state()

    @router.get("/bom/latest", dependencies=[Depends(require_auth)])
    def latest_bom() -> dict[str, object] | None:
        runtime = get_runtime()
        return runtime.repository.get_latest_bom_snapshot()

    @router.get("/policy", dependencies=[Depends(require_auth)])
    def policy() -> dict[str, object]:
        runtime = get_runtime()
        return {
            "default_action": runtime.policy.default_action,
            "rules": runtime.repository.list_policy_rules(),
            "drift": runtime.drift_diff,
        }

    @router.get("/audit", dependencies=[Depends(require_auth)])
    def audit(limit: int = 50, offset: int = 0) -> list[dict[str, object]]:
        runtime = get_runtime()
        return runtime.repository.list_audit_events(limit=limit, offset=offset)

    @router.get("/gateway/health", dependencies=[Depends(require_auth)])
    def gateway_health() -> dict[str, object]:
        runtime = get_runtime()
        proxy_status = runtime.supervisor.status()
        return {
            "proxy_running": runtime.supervisor.is_running(),
            "proxy_status": proxy_status,
            "drifted_servers": sorted(runtime.drifted_servers),
            "sessions": runtime.repository.list_gateway_sessions(),
        }

    return router
