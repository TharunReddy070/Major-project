"""V1 CRUD API routes for the governance dashboard."""

from __future__ import annotations

import csv
import io
import json
import logging
from collections.abc import Callable
from typing import Any, Protocol

import yaml  # type: ignore[import-untyped]
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse

from mcp_pro.bom.collector import collect_bom
from mcp_pro.bom.diff import diff_bom
from mcp_pro.gateway.auth import validate_bearer_header
from mcp_pro.models.api_models import (
    AuditEventResponse,
    AuditListResponse,
    AuthDiscoveryRequest,
    AuthDiscoveryResponse,
    AuthStatusEntry,
    BomDiffResponse,
    BomGenerateResponse,
    BomSnapshotSummary,
    BomVerifyResponse,
    ConfigValidationError,
    ConfigValidationRequest,
    ConfigValidationResponse,
    DefaultActionUpdate,
    HealthResponse,
    PolicyConfigResponse,
    PolicyRuleCreateRequest,
    PolicyRuleResponse,
    PolicyRuleUpdateRequest,
    ServerCreateRequest,
    ServerResponse,
    ServerTestResponse,
    ServerUpdateRequest,
)
from mcp_pro.models.bom_models import BomSnapshot
from mcp_pro.models.config_models import PolicyConfig, ServersConfig

logger = logging.getLogger(__name__)


class V1RuntimeLike(Protocol):
    """Runtime contract for v1 API routes."""

    repository: Any
    committed_bom: Any
    live_bom: Any
    policy: Any
    drift_diff: dict[str, object]
    drifted_servers: set[str]
    supervisor: Any
    servers: Any
    settings: Any
    endpoint_resolver: Any
    upstream_headers: Any


def create_v1_api_router(
    get_runtime: Callable[[], V1RuntimeLike],
    expected_token: str,
) -> APIRouter:
    """Create CRUD API router for v1 endpoints."""
    router = APIRouter(prefix="/api/v1", tags=["v1"])

    def require_auth(request: Request) -> None:
        validate_bearer_header(request, expected_token)

    # ------------------------------------------------------------------ #
    # Servers
    # ------------------------------------------------------------------ #

    @router.get("/servers", dependencies=[Depends(require_auth)])
    def list_servers() -> list[ServerResponse]:
        runtime = get_runtime()
        managed = runtime.repository.list_managed_servers()
        runtime_states = {
            s["server_id"]: s for s in runtime.repository.list_server_runtime_state()
        }
        results: list[ServerResponse] = []
        for srv in managed:
            rs = runtime_states.get(srv["server_id"])
            results.append(ServerResponse(
                server_id=srv["server_id"],
                name=srv["name"],
                enabled=srv["enabled"],
                config=srv["config"],
                created_at=srv["created_at"],
                updated_at=srv["updated_at"],
                status=rs["status"] if rs else None,
                runtime_details=rs["details"] if rs else None,
            ))
        # Also include YAML-loaded servers that aren't in managed_servers
        managed_ids = {s["server_id"] for s in managed}
        for srv in runtime.servers:
            if srv.server_id not in managed_ids:
                rs = runtime_states.get(srv.server_id)
                results.append(ServerResponse(
                    server_id=srv.server_id,
                    name=srv.name,
                    enabled=srv.enabled,
                    config=srv.model_dump(exclude={"server_id", "name", "enabled"}),
                    created_at="",
                    updated_at="",
                    status=rs["status"] if rs else None,
                    runtime_details=rs["details"] if rs else None,
                ))
        return results

    @router.get("/servers/{server_id}", dependencies=[Depends(require_auth)])
    def get_server(server_id: str) -> ServerResponse:
        runtime = get_runtime()
        srv = runtime.repository.get_managed_server(server_id)
        runtime_states = {
            s["server_id"]: s for s in runtime.repository.list_server_runtime_state()
        }
        rs = runtime_states.get(server_id)
        if srv:
            return ServerResponse(
                server_id=srv["server_id"],
                name=srv["name"],
                enabled=srv["enabled"],
                config=srv["config"],
                created_at=srv["created_at"],
                updated_at=srv["updated_at"],
                status=rs["status"] if rs else None,
                runtime_details=rs["details"] if rs else None,
            )
        # Check YAML-loaded servers
        for yaml_srv in runtime.servers:
            if yaml_srv.server_id == server_id:
                return ServerResponse(
                    server_id=yaml_srv.server_id,
                    name=yaml_srv.name,
                    enabled=yaml_srv.enabled,
                    config=yaml_srv.model_dump(exclude={"server_id", "name", "enabled"}),
                    created_at="",
                    updated_at="",
                    status=rs["status"] if rs else None,
                    runtime_details=rs["details"] if rs else None,
                )
        raise HTTPException(status_code=404, detail="server not found")

    @router.post("/servers", dependencies=[Depends(require_auth)], status_code=201)
    def create_server(body: ServerCreateRequest) -> ServerResponse:
        runtime = get_runtime()
        existing = runtime.repository.get_managed_server(body.server_id)
        if existing:
            raise HTTPException(status_code=409, detail="server_id already exists")
        config = body.model_dump(exclude={"server_id", "name", "enabled"})
        runtime.repository.insert_managed_server(
            server_id=body.server_id,
            name=body.name,
            config_json=json.dumps(config, sort_keys=True),
        )
        if not body.enabled:
            runtime.repository.set_managed_server_enabled(body.server_id, False)
        created = runtime.repository.get_managed_server(body.server_id)
        return ServerResponse(
            server_id=created["server_id"],
            name=created["name"],
            enabled=created["enabled"],
            config=created["config"],
            created_at=created["created_at"],
            updated_at=created["updated_at"],
        )

    @router.put("/servers/{server_id}", dependencies=[Depends(require_auth)])
    def update_server(server_id: str, body: ServerUpdateRequest) -> ServerResponse:
        runtime = get_runtime()
        existing = runtime.repository.get_managed_server(server_id)
        if not existing:
            raise HTTPException(status_code=404, detail="server not found")
        current_config = existing["config"]
        updates = body.model_dump(exclude_none=True)
        name = updates.pop("name", None) or existing["name"]
        if "enabled" in updates:
            runtime.repository.set_managed_server_enabled(server_id, updates.pop("enabled"))
        current_config.update(updates)
        runtime.repository.update_managed_server(
            server_id=server_id,
            name=name,
            config_json=json.dumps(current_config, sort_keys=True),
        )
        updated = runtime.repository.get_managed_server(server_id)
        return ServerResponse(
            server_id=updated["server_id"],
            name=updated["name"],
            enabled=updated["enabled"],
            config=updated["config"],
            created_at=updated["created_at"],
            updated_at=updated["updated_at"],
        )

    @router.delete("/servers/{server_id}", dependencies=[Depends(require_auth)], status_code=204)
    def delete_server(server_id: str) -> None:
        runtime = get_runtime()
        deleted = runtime.repository.delete_managed_server(server_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="server not found")

    @router.post("/servers/{server_id}/test", dependencies=[Depends(require_auth)])
    def test_server(server_id: str) -> ServerTestResponse:
        runtime = get_runtime()
        try:
            url = runtime.endpoint_resolver(server_id)
            return ServerTestResponse(
                server_id=server_id,
                reachable=True,
                message=f"Endpoint resolved: {url}",
            )
        except Exception as exc:
            return ServerTestResponse(
                server_id=server_id,
                reachable=False,
                message=str(exc),
            )

    # ------------------------------------------------------------------ #
    # Policy
    # ------------------------------------------------------------------ #

    @router.get("/policy", dependencies=[Depends(require_auth)])
    def get_policy() -> PolicyConfigResponse:
        runtime = get_runtime()
        default_action = runtime.repository.get_policy_default_action()
        rules_raw = runtime.repository.list_policy_rules()
        rules = [PolicyRuleResponse(**r) for r in rules_raw]
        return PolicyConfigResponse(default_action=default_action, rules=rules)

    @router.put("/policy/default-action", dependencies=[Depends(require_auth)])
    def update_default_action(body: DefaultActionUpdate) -> dict[str, str]:
        runtime = get_runtime()
        runtime.repository.set_policy_default_action(body.action)
        return {"default_action": body.action}

    @router.get("/policy/rules", dependencies=[Depends(require_auth)])
    def list_policy_rules() -> list[PolicyRuleResponse]:
        runtime = get_runtime()
        rules_raw = runtime.repository.list_policy_rules()
        return [PolicyRuleResponse(**r) for r in rules_raw]

    @router.post("/policy/rules", dependencies=[Depends(require_auth)], status_code=201)
    def create_policy_rule(body: PolicyRuleCreateRequest) -> PolicyRuleResponse:
        runtime = get_runtime()
        rule_id = runtime.repository.insert_policy_rule(
            action=body.action,
            reason=body.reason,
            server_id=body.server_id,
            tool_name=body.tool_name,
        )
        rule = runtime.repository.get_policy_rule(rule_id)
        return PolicyRuleResponse(**rule)

    @router.put("/policy/rules/{rule_id}", dependencies=[Depends(require_auth)])
    def update_policy_rule(rule_id: int, body: PolicyRuleUpdateRequest) -> PolicyRuleResponse:
        runtime = get_runtime()
        existing = runtime.repository.get_policy_rule(rule_id)
        if not existing:
            raise HTTPException(status_code=404, detail="rule not found")
        updates = body.model_dump(exclude_none=True)
        updated = runtime.repository.update_policy_rule(
            rule_id=rule_id,
            action=updates.get("action", existing["action"]),
            reason=updates.get("reason", existing["reason"]),
            server_id=updates.get("server_id", existing["server_id"]),
            tool_name=updates.get("tool_name", existing["tool_name"]),
        )
        if not updated:
            raise HTTPException(status_code=404, detail="rule not found")
        rule = runtime.repository.get_policy_rule(rule_id)
        return PolicyRuleResponse(**rule)

    @router.delete("/policy/rules/{rule_id}", dependencies=[Depends(require_auth)], status_code=204)
    def delete_policy_rule(rule_id: int) -> None:
        runtime = get_runtime()
        deleted = runtime.repository.delete_policy_rule(rule_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="rule not found")

    # ------------------------------------------------------------------ #
    # BOM
    # ------------------------------------------------------------------ #

    @router.get("/bom/latest", dependencies=[Depends(require_auth)])
    def bom_latest() -> dict[str, Any] | None:
        runtime = get_runtime()
        return runtime.repository.get_latest_bom_snapshot()

    @router.get("/bom/history", dependencies=[Depends(require_auth)])
    def bom_history(
        limit: int = Query(default=50, le=200),
        offset: int = Query(default=0, ge=0),
    ) -> list[BomSnapshotSummary]:
        runtime = get_runtime()
        rows = runtime.repository.list_bom_snapshots(limit=limit, offset=offset)
        return [BomSnapshotSummary(**r) for r in rows]

    @router.get("/bom/{snapshot_id}", dependencies=[Depends(require_auth)])
    def bom_by_id(snapshot_id: int) -> dict[str, Any]:
        runtime = get_runtime()
        snapshot = runtime.repository.get_bom_snapshot(snapshot_id)
        if not snapshot:
            raise HTTPException(status_code=404, detail="snapshot not found")
        return snapshot

    @router.post("/bom/generate", dependencies=[Depends(require_auth)])
    async def bom_generate() -> BomGenerateResponse:
        runtime = get_runtime()
        bom = await collect_bom(
            runtime.servers,
            runtime.endpoint_resolver,
            headers_resolver=lambda sid: runtime.upstream_headers.get(sid),
        )
        runtime.repository.insert_bom_snapshot(bom)
        latest = runtime.repository.get_latest_bom_snapshot()
        return BomGenerateResponse(
            id=latest.get("meta", {}).get("id", 0) if latest else 0,
            canonical_hash=bom.meta.canonical_hash,
            created_at=bom.meta.generated_at,
            tool_count=len(bom.tools),
            server_count=len(bom.servers),
        )

    @router.post("/bom/verify", dependencies=[Depends(require_auth)])
    async def bom_verify() -> BomVerifyResponse:
        runtime = get_runtime()
        if not runtime.committed_bom:
            raise HTTPException(status_code=400, detail="no committed BOM to verify against")
        live = await collect_bom(
            runtime.servers,
            runtime.endpoint_resolver,
            headers_resolver=lambda sid: runtime.upstream_headers.get(sid),
        )
        from mcp_pro.gateway.drift import detect_drift
        drifted, drift_diff = detect_drift(runtime.committed_bom, live)
        return BomVerifyResponse(
            passed=len(drifted) == 0,
            committed_hash=runtime.committed_bom.meta.canonical_hash,
            live_hash=live.meta.canonical_hash,
            drifted_servers=sorted(drifted),
            diff=drift_diff,
        )

    @router.get("/bom/diff/{old_id}/{new_id}", dependencies=[Depends(require_auth)])
    def bom_diff(old_id: int, new_id: int) -> BomDiffResponse:
        runtime = get_runtime()
        old_snap = runtime.repository.get_bom_snapshot(old_id)
        new_snap = runtime.repository.get_bom_snapshot(new_id)
        if not old_snap or not new_snap:
            raise HTTPException(status_code=404, detail="one or both snapshots not found")
        old_bom = BomSnapshot.model_validate(old_snap["payload"])
        new_bom = BomSnapshot.model_validate(new_snap["payload"])
        diff = diff_bom(old_bom, new_bom)
        return BomDiffResponse(
            old_id=old_id,
            new_id=new_id,
            old_hash=old_bom.meta.canonical_hash,
            new_hash=new_bom.meta.canonical_hash,
            diff=diff,
        )

    # ------------------------------------------------------------------ #
    # Audit
    # ------------------------------------------------------------------ #

    @router.get("/audit", dependencies=[Depends(require_auth)])
    def list_audit(
        limit: int = Query(default=50, le=200),
        offset: int = Query(default=0, ge=0),
        decision: str | None = None,
        server_id: str | None = None,
        tool_name: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
    ) -> AuditListResponse:
        runtime = get_runtime()
        items = runtime.repository.list_audit_events_filtered(
            limit=limit, offset=offset,
            decision=decision, server_id=server_id, tool_name=tool_name,
            date_from=date_from, date_to=date_to,
        )
        total = runtime.repository.count_audit_events_filtered(
            decision=decision, server_id=server_id, tool_name=tool_name,
            date_from=date_from, date_to=date_to,
        )
        return AuditListResponse(
            items=[AuditEventResponse(**i) for i in items],
            total=total,
            limit=limit,
            offset=offset,
        )

    @router.get("/audit/export", dependencies=[Depends(require_auth)])
    def export_audit(
        decision: str | None = None,
        server_id: str | None = None,
        tool_name: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
    ) -> StreamingResponse:
        runtime = get_runtime()
        items = runtime.repository.list_audit_events_filtered(
            limit=10000, offset=0,
            decision=decision, server_id=server_id, tool_name=tool_name,
            date_from=date_from, date_to=date_to,
        )

        def generate_csv():
            output = io.StringIO()
            writer = csv.writer(output)
            writer.writerow(["id", "created_at", "event_type", "server_id", "tool_name", "decision", "reason", "latency_ms"])
            yield output.getvalue()
            output.seek(0)
            output.truncate(0)
            for item in items:
                writer.writerow([
                    item["id"], item["created_at"], item["event_type"],
                    item["server_id"], item["tool_name"], item["decision"],
                    item["reason"], item["latency_ms"],
                ])
                yield output.getvalue()
                output.seek(0)
                output.truncate(0)

        return StreamingResponse(
            generate_csv(),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=audit_export.csv"},
        )

    @router.get("/audit/{event_id}", dependencies=[Depends(require_auth)])
    def get_audit_event(event_id: int) -> AuditEventResponse:
        runtime = get_runtime()
        event = runtime.repository.get_audit_event(event_id)
        if not event:
            raise HTTPException(status_code=404, detail="audit event not found")
        return AuditEventResponse(**event)

    # ------------------------------------------------------------------ #
    # Gateway
    # ------------------------------------------------------------------ #

    @router.get("/gateway/health", dependencies=[Depends(require_auth)])
    def gateway_health() -> HealthResponse:
        runtime = get_runtime()
        return HealthResponse(
            proxy_running=runtime.supervisor.is_running(),
            proxy_status=runtime.supervisor.status(),
            drifted_servers=sorted(runtime.drifted_servers),
            sessions=runtime.repository.list_gateway_sessions(),
        )

    @router.get("/gateway/sessions", dependencies=[Depends(require_auth)])
    def gateway_sessions() -> list[dict[str, Any]]:
        runtime = get_runtime()
        return runtime.repository.list_gateway_sessions()

    # ------------------------------------------------------------------ #
    # Config validation
    # ------------------------------------------------------------------ #

    @router.post("/config/validate", dependencies=[Depends(require_auth)])
    def validate_config(body: ConfigValidationRequest) -> ConfigValidationResponse:
        try:
            data = yaml.safe_load(body.content)
        except yaml.YAMLError as exc:
            return ConfigValidationResponse(
                valid=False,
                errors=[ConfigValidationError(field="yaml", message=str(exc))],
            )

        if data is None:
            return ConfigValidationResponse(
                valid=False,
                errors=[ConfigValidationError(field="yaml", message="empty document")],
            )

        errors: list[ConfigValidationError] = []
        try:
            if body.config_type == "servers":
                ServersConfig.model_validate(data)
            else:
                PolicyConfig.model_validate(data)
        except Exception as exc:
            for error in _extract_validation_errors(exc):
                errors.append(error)

        return ConfigValidationResponse(valid=len(errors) == 0, errors=errors)

    @router.get("/config/servers", dependencies=[Depends(require_auth)])
    def get_servers_config() -> dict[str, Any]:
        runtime = get_runtime()
        path = runtime.settings.servers_config
        if not path.exists():
            raise HTTPException(status_code=404, detail="servers config not found")
        content = path.read_text(encoding="utf-8")
        return {"path": str(path), "content": content}

    @router.get("/config/policy", dependencies=[Depends(require_auth)])
    def get_policy_config() -> dict[str, Any]:
        runtime = get_runtime()
        path = runtime.settings.policy_config
        if not path.exists():
            raise HTTPException(status_code=404, detail="policy config not found")
        content = path.read_text(encoding="utf-8")
        return {"path": str(path), "content": content}

    # ------------------------------------------------------------------ #
    # Auth
    # ------------------------------------------------------------------ #

    @router.get("/auth/status", dependencies=[Depends(require_auth)])
    def auth_status() -> list[AuthStatusEntry]:
        runtime = get_runtime()
        entries: list[AuthStatusEntry] = []
        for srv in runtime.servers:
            has_token = srv.server_id in runtime.upstream_headers and runtime.upstream_headers[srv.server_id] is not None
            entries.append(AuthStatusEntry(
                server_id=srv.server_id,
                auth_mode=srv.auth.mode,
                has_token=has_token,
            ))
        return entries

    @router.post("/auth/discovery", dependencies=[Depends(require_auth)])
    async def auth_discovery(body: AuthDiscoveryRequest) -> AuthDiscoveryResponse:
        from mcp_pro.auth.mcp_auth import MCPAuth
        from mcp_pro.auth.token_storage import FileTokenStorage

        runtime = get_runtime()
        storage = FileTokenStorage(runtime.settings.data_dir / "runtime" / "oauth_tokens.json")
        auth = MCPAuth(storage)
        try:
            metadata = await auth.get_discovery(body.mcp_url, refresh=True)
            return AuthDiscoveryResponse(
                mcp_url=body.mcp_url,
                metadata=metadata.model_dump(mode="json"),
            )
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    return router


def _extract_validation_errors(exc: Exception) -> list[ConfigValidationError]:
    """Extract field-level errors from Pydantic ValidationError or generic exceptions."""
    errors: list[ConfigValidationError] = []
    if hasattr(exc, "errors"):
        for err in exc.errors():
            field = " -> ".join(str(loc) for loc in err.get("loc", []))
            errors.append(ConfigValidationError(field=field or "root", message=err.get("msg", str(err))))
    else:
        errors.append(ConfigValidationError(field="root", message=str(exc)))
    return errors
