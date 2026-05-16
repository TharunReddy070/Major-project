"""mcp-pro CLI."""

from __future__ import annotations

import asyncio
import json
import os
import shutil
from datetime import UTC, datetime
from pathlib import Path

import httpx
import typer
from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from mcp_pro.auth import AuthHeaderResolver, FileTokenStorage, MCPAuth
from mcp_pro.bom.collector import collect_bom
from mcp_pro.bom.diff import diff_bom
from mcp_pro.bom.verifier import BomVerificationError, load_bom_snapshot, verify_bom
from mcp_pro.catalog.loader import load_servers_yaml
from mcp_pro.demo import (
    DEMO_BOM_BACKUP_PATH,
    DEMO_BOM_PATH,
    DEMO_CURSOR_CONFIG_PATH,
    DEMO_ENV_PATH,
    DEMO_GATEWAY_PATH,
    DEMO_PACKAGE,
    DEMO_POLICY_PATH,
    DEMO_PROXY_PORT,
    DEMO_SERVER_ID,
    DEMO_SERVERS_PATH,
    DEMO_TOKEN,
    NEON_API_KEY_PLACEHOLDER,
    NEON_BOM_BACKUP_PATH,
    NEON_BOM_PATH,
    NEON_DIRECT_CURSOR_CONFIG_PATH,
    NEON_GATEWAY_CURSOR_CONFIG_PATH,
    NEON_GATEWAY_PATH,
    NEON_PACKAGE,
    NEON_POLICY_PATH,
    NEON_PROXY_PORT,
    NEON_SERVER_ID,
    NEON_SERVERS_PATH,
    add_npx_server_to_config,
    backup_clean_bom,
    demo_gateway_url,
    load_demo_env_file,
    neon_gateway_url,
    restore_clean_bom,
    simulate_bom_drift,
    summarize_bom,
    write_cursor_config,
    write_demo_env_file,
    write_demo_policy,
    write_demo_profile,
    write_neon_demo_profile,
    write_neon_direct_cursor_config,
    write_neon_gateway_cursor_config,
)
from mcp_pro.gateway.app import run_gateway
from mcp_pro.logging import configure_logging
from mcp_pro.proxy.endpoints import build_endpoint_resolver, split_servers_by_transport
from mcp_pro.proxy.supervisor import ProxySupervisor
from mcp_pro.settings import GatewaySettings, load_gateway_settings
from mcp_pro.storage.engine import open_connection
from mcp_pro.storage.repositories import SqliteRepository

app = typer.Typer(help="mcp-pro governance CLI")
bom_app = typer.Typer(help="BOM operations")
gateway_app = typer.Typer(help="Gateway operations")
dashboard_app = typer.Typer(help="Dashboard operations")
proxy_app = typer.Typer(help="Proxy helper operations")
conformance_app = typer.Typer(help="Conformance checks")
auth_app = typer.Typer(help="OAuth operations")
demo_app = typer.Typer(help="Professional end-to-end demo workflows")
demo_policy_app = typer.Typer(help="Demo policy presets")
demo_drift_app = typer.Typer(help="Demo drift scenarios")
demo_neon_app = typer.Typer(help="Neon real-world MCP demo")

app.add_typer(bom_app, name="bom")
app.add_typer(gateway_app, name="gateway")
app.add_typer(dashboard_app, name="dashboard")
app.add_typer(proxy_app, name="proxy")
app.add_typer(conformance_app, name="conformance")
app.add_typer(auth_app, name="auth")
app.add_typer(demo_app, name="demo")
demo_app.add_typer(demo_policy_app, name="policy")
demo_app.add_typer(demo_drift_app, name="drift")
demo_app.add_typer(demo_neon_app, name="neon")


def _default_settings() -> GatewaySettings:
    return GatewaySettings()


def _oauth_storage() -> FileTokenStorage:
    return FileTokenStorage(Path("data/runtime/oauth_tokens.json"))


def _raise_on_bom_collection_errors(snapshot_path: Path, errors: list[str]) -> None:
    if not errors:
        return
    typer.echo(f"BOM collection failed; refusing to write trusted BOM at {snapshot_path}.", err=True)
    for error in errors:
        typer.echo(f"  - {error}", err=True)
    raise typer.Exit(code=1)


def _snapshot_collection_errors(snapshot: object) -> list[str]:
    errors: list[str] = []
    servers = getattr(snapshot, "servers", [])
    for server in servers:
        status = getattr(server, "status", "")
        if status == "ok":
            continue
        server_id = getattr(server, "server_id", "unknown")
        error = getattr(server, "error", None) or "unknown collection error"
        errors.append(f"{server_id}: {error}")
    return errors


def _init_default_files() -> None:
    Path("configs").mkdir(parents=True, exist_ok=True)
    Path("data/runtime").mkdir(parents=True, exist_ok=True)
    Path("data/bom").mkdir(parents=True, exist_ok=True)

    servers_path = Path("configs/servers.yaml")
    policy_path = Path("configs/policy.yaml")
    gateway_path = Path("configs/gateway.yaml")

    if not servers_path.exists():
        servers_path.write_text(
            """servers:
  - server_id: sample-memory
    name: Sample Memory
    description: Sample MCP server via npx
    command: npx
    args:
      - \"-y\"
      - \"@modelcontextprotocol/server-memory\"
    env: {}
    enabled: true
    owner: platform
    officiality: unknown
    transport: stdio
    timeouts:
      connect_seconds: 15
      list_seconds: 45
      call_seconds: 60
""",
            encoding="utf-8",
        )

    if not policy_path.exists():
        policy_path.write_text(
            """default_action: allow
rules:
  - action: deny
    reason: Example deny rule for destructive tools
    target:
      server_id: sample-memory
      tool_name: sample-memory__delete_everything
""",
            encoding="utf-8",
        )

    if not gateway_path.exists():
        gateway_path.write_text(
            """gateway:
  host: 127.0.0.1
  port: 8080
  log_level: INFO
  bearer_token_env: MCP_PRO_BEARER_TOKEN
  protocol_version: \"2025-11-25\"
  proxy_host: 127.0.0.1
  proxy_port: 8787
  proxy_status_timeout_seconds: 20
  servers_config: configs/servers.yaml
  policy_config: configs/policy.yaml
  bom_path: data/bom/current.json
  data_dir: data
  db_path: data/mcp_pro.db
  fail_closed_on_drift: true
""",
            encoding="utf-8",
        )


@app.command("init")
def init_project() -> None:
    """Create default configs and data directories."""
    _init_default_files()
    typer.echo("Initialized mcp-pro default files.")


@bom_app.command("generate")
def bom_generate(
    servers: Path = typer.Option(Path("configs/servers.yaml"), "--servers"),
    out: Path = typer.Option(Path("data/bom/current.json"), "--out"),
    proxy_host: str = typer.Option("127.0.0.1", "--proxy-host"),
    proxy_port: int = typer.Option(8787, "--proxy-port"),
) -> None:
    """Generate canonical BOM from live server discovery."""
    configure_logging("INFO")
    loaded_servers = load_servers_yaml(servers)
    supervisor = ProxySupervisor(
        host=proxy_host,
        port=proxy_port,
        runtime_dir=Path("data/runtime"),
        startup_timeout_seconds=20,
    )
    stdio_servers, _ = split_servers_by_transport(loaded_servers)
    supervisor.start(stdio_servers)
    endpoint_resolver = build_endpoint_resolver(loaded_servers, supervisor.server_url)

    try:
        header_map = asyncio.run(
            AuthHeaderResolver(Path("data/runtime/oauth_tokens.json")).build_header_map(
                loaded_servers
            )
        )
        snapshot = asyncio.run(
            collect_bom(
                loaded_servers,
                endpoint_resolver,
                headers_resolver=lambda server_id: header_map.get(server_id),
            )
        )
    finally:
        supervisor.stop()

    _raise_on_bom_collection_errors(out, _snapshot_collection_errors(snapshot))

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(snapshot.model_dump_json(indent=2), encoding="utf-8")

    repository = SqliteRepository(open_connection(Path("data/mcp_pro.db")))
    repository.insert_bom_snapshot(snapshot)

    typer.echo(f"BOM generated at {out} (hash={snapshot.meta.canonical_hash})")


@bom_app.command("diff")
def bom_diff(
    old: Path = typer.Option(..., "--old"),
    new: Path = typer.Option(..., "--new"),
) -> None:
    """Diff two BOM snapshots."""
    old_snapshot = load_bom_snapshot(old)
    new_snapshot = load_bom_snapshot(new)
    report = diff_bom(old_snapshot, new_snapshot)
    typer.echo(json.dumps(report, indent=2))


@bom_app.command("verify")
def bom_verify(
    bom: Path = typer.Option(Path("data/bom/current.json"), "--bom"),
    servers: Path = typer.Option(Path("configs/servers.yaml"), "--servers"),
    proxy_host: str = typer.Option("127.0.0.1", "--proxy-host"),
    proxy_port: int = typer.Option(8787, "--proxy-port"),
) -> None:
    """Verify committed BOM against live discovery."""
    loaded_servers = load_servers_yaml(servers)
    supervisor = ProxySupervisor(
        host=proxy_host,
        port=proxy_port,
        runtime_dir=Path("data/runtime"),
        startup_timeout_seconds=20,
    )
    stdio_servers, _ = split_servers_by_transport(loaded_servers)
    supervisor.start(stdio_servers)
    endpoint_resolver = build_endpoint_resolver(loaded_servers, supervisor.server_url)

    try:
        header_map = asyncio.run(
            AuthHeaderResolver(Path("data/runtime/oauth_tokens.json")).build_header_map(
                loaded_servers
            )
        )
        live_snapshot = asyncio.run(
            collect_bom(
                loaded_servers,
                endpoint_resolver,
                headers_resolver=lambda server_id: header_map.get(server_id),
            )
        )
        _raise_on_bom_collection_errors(bom, _snapshot_collection_errors(live_snapshot))
        verify_bom(bom, live_snapshot)
    except BomVerificationError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=1) from exc
    finally:
        supervisor.stop()

    typer.echo("BOM verification passed.")


@bom_app.command("sign")
def bom_sign(
    bom: Path = typer.Option(Path("data/bom/current.json"), "--bom"),
    out: Path | None = typer.Option(None, "--out"),
) -> None:
    """Create a BOM signature metadata file from canonical hash."""
    snapshot = load_bom_snapshot(bom)
    signature_path = out or Path(f"{bom}.sig")
    payload = {
        "bom_path": str(bom),
        "canonical_hash": snapshot.meta.canonical_hash,
        "signed_at": datetime.now(UTC).isoformat(),
        "signer": "mcp-pro",
    }
    signature_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    typer.echo(f"Signature written to {signature_path}")


@bom_app.command("publish")
def bom_publish(
    bom: Path = typer.Option(Path("data/bom/current.json"), "--bom"),
    destination: Path = typer.Option(..., "--destination"),
) -> None:
    """Publish BOM file to target path."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(bom, destination)
    typer.echo(f"Published BOM to {destination}")


@gateway_app.command("run")
def gateway_run(config: Path = typer.Option(Path("configs/gateway.yaml"), "--config")) -> None:
    """Run gateway API + MCP endpoint."""
    settings = load_gateway_settings(config)
    configure_logging(settings.log_level)
    run_gateway(settings)


@dashboard_app.command("run")
def dashboard_run(config: Path = typer.Option(Path("configs/gateway.yaml"), "--config")) -> None:
    """Run dashboard (served by same process as gateway in V1)."""
    settings = load_gateway_settings(config)
    configure_logging(settings.log_level)
    run_gateway(settings)


@conformance_app.command("run")
def conformance_run(config: Path = typer.Option(Path("configs/gateway.yaml"), "--config")) -> None:
    """Run lightweight conformance checks for local setup."""
    settings = load_gateway_settings(config)
    load_servers_yaml(settings.servers_config)
    load_bom_snapshot(settings.bom_path) if settings.bom_path.exists() else None
    typer.echo("Conformance checks passed: config parse + optional BOM parse")


@proxy_app.command("print-client-config")
def proxy_print_client_config(
    gateway_url: str = typer.Option(..., "--gateway-url"),
    server_name: str = typer.Option("mcp-pro-gateway", "--server-name"),
) -> None:
    """Print stdio client config that routes to gateway through mcp-proxy."""
    payload = {
        "mcpServers": {
            server_name: {
                "command": "mcp-proxy",
                "args": ["--transport", "streamablehttp", gateway_url],
                "env": {"API_ACCESS_TOKEN": "${env:MCP_PRO_BEARER_TOKEN}"},
            }
        }
    }
    typer.echo(json.dumps(payload, indent=2))


@auth_app.command("discovery")
def auth_discovery(
    mcp_url: str = typer.Option(..., "--mcp-url"),
    auth_server_url: str | None = typer.Option(None, "--auth-server-url"),
    refresh: bool = typer.Option(False, "--refresh"),
) -> None:
    """Resolve and print OAuth discovery metadata for an MCP server."""
    auth = MCPAuth(_oauth_storage())
    metadata = asyncio.run(
        auth.get_discovery(
            mcp_url,
            auth_server_url=auth_server_url,
            refresh=refresh,
        )
    )
    typer.echo(json.dumps(metadata.model_dump(mode="json"), indent=2))


@auth_app.command("login")
def auth_login(
    mcp_url: str = typer.Option(..., "--mcp-url"),
    scope: str | None = typer.Option(None, "--scope"),
    open_browser: bool = typer.Option(True, "--open-browser/--no-open-browser"),
) -> None:
    """Run full OAuth authorization-code flow and persist tokens."""
    auth = MCPAuth(_oauth_storage())
    token = asyncio.run(
        auth.complete_oauth_flow(
            mcp_url,
            scope=scope,
            open_browser=open_browser,
        )
    )
    typer.echo(
        json.dumps(
            {
                "token_type": token.token_type,
                "expires_in": token.expires_in,
                "scope": token.scope,
                "has_refresh_token": bool(token.refresh_token),
            },
            indent=2,
        )
    )


@auth_app.command("refresh")
def auth_refresh(
    mcp_url: str = typer.Option(..., "--mcp-url"),
    redirect_uri: str = typer.Option("http://127.0.0.1:3000/callback", "--redirect-uri"),
) -> None:
    """Refresh stored OAuth token via refresh_token grant."""
    auth = MCPAuth(_oauth_storage())
    token = asyncio.run(auth.refresh_tokens(mcp_url, redirect_uri=redirect_uri))
    typer.echo(
        json.dumps(
            {
                "token_type": token.token_type,
                "expires_in": token.expires_in,
                "scope": token.scope,
                "has_refresh_token": bool(token.refresh_token),
            },
            indent=2,
        )
    )


@auth_app.command("client-credentials")
def auth_client_credentials(
    token_url: str = typer.Option(..., "--token-url"),
    client_id_env: str = typer.Option(..., "--client-id-env"),
    client_secret_env: str = typer.Option(..., "--client-secret-env"),
    scope: str | None = typer.Option(None, "--scope"),
) -> None:
    """Fetch OAuth token using client-credentials grant."""
    client_id = os.getenv(client_id_env)
    client_secret = os.getenv(client_secret_env)
    if not client_id or not client_secret:
        raise typer.BadParameter(
            f"Missing client credentials in env: {client_id_env}/{client_secret_env}"
        )
    auth = MCPAuth(_oauth_storage())
    token = asyncio.run(
        auth.client_credentials_token(
            token_url=token_url,
            client_id=client_id,
            client_secret=client_secret,
            scope=scope,
        )
    )
    typer.echo(
        json.dumps(
            {
                "token_type": token.token_type,
                "expires_in": token.expires_in,
                "scope": token.scope,
                "access_token_prefix": token.access_token[:10],
            },
            indent=2,
        )
    )


@demo_app.command("setup")
def demo_setup(
    server_id: str = typer.Option(DEMO_SERVER_ID, "--server-id"),
    package: str = typer.Option(DEMO_PACKAGE, "--package"),
    overwrite: bool = typer.Option(False, "--overwrite"),
) -> None:
    """Create polished local and Neon demo profiles under configs/demo.*.yaml."""
    written = write_demo_profile(server_id=server_id, package=package, overwrite=overwrite)
    neon_written = write_neon_demo_profile(overwrite=overwrite, block_run_sql=True)
    env_path = write_demo_env_file(overwrite=False)
    load_demo_env_file()
    write_neon_direct_cursor_config()
    write_neon_gateway_cursor_config()
    typer.echo("Demo profile is ready.")
    typer.echo(f"  Servers: {DEMO_SERVERS_PATH}")
    typer.echo(f"  Policy:  {DEMO_POLICY_PATH}")
    typer.echo(f"  Gateway: {DEMO_GATEWAY_PATH}")
    typer.echo(f"  BOM:     {DEMO_BOM_PATH}")
    typer.echo("Neon profile is ready too.")
    typer.echo(f"  Servers:        {NEON_SERVERS_PATH}")
    typer.echo(f"  Policy:         {NEON_POLICY_PATH}")
    typer.echo(f"  Gateway:        {NEON_GATEWAY_PATH}")
    typer.echo(f"  BOM:            {NEON_BOM_PATH}")
    typer.echo(f"  Direct Cursor:  {NEON_DIRECT_CURSOR_CONFIG_PATH}")
    typer.echo(f"  Gateway Cursor: {NEON_GATEWAY_CURSOR_CONFIG_PATH}")
    typer.echo(f"  Env file:       {env_path}")
    typer.echo("Neon demo commands auto-load data/runtime/neon-demo.env for MCP_PRO_BEARER_TOKEN and NEON_API_KEY.")
    written_paths = [*written, *neon_written]
    if written_paths:
        typer.echo("Written files:")
        for path in written_paths:
            typer.echo(f"  - {path}")
    else:
        typer.echo("No files overwritten. Pass --overwrite to regenerate the profile.")


@demo_app.command("add-server")
def demo_add_server(
    server_id: str = typer.Option(..., "--server-id"),
    package: str = typer.Option(..., "--package"),
    name: str | None = typer.Option(None, "--name"),
    servers: Path = typer.Option(DEMO_SERVERS_PATH, "--servers"),
) -> None:
    """Add or update an NPX MCP server in the demo servers config."""
    action = add_npx_server_to_config(
        servers_path=servers,
        server_id=server_id,
        package=package,
        name=name,
    )
    typer.echo(f"Server {server_id} {action} in {servers}.")
    typer.echo("Next: run `mcppro demo bom` to generate a fresh BOM.")


@demo_app.command("bom")
def demo_bom(
    servers: Path = typer.Option(DEMO_SERVERS_PATH, "--servers"),
    out: Path = typer.Option(DEMO_BOM_PATH, "--out"),
    proxy_host: str = typer.Option("127.0.0.1", "--proxy-host"),
    proxy_port: int = typer.Option(DEMO_PROXY_PORT, "--proxy-port"),
) -> None:
    """Generate and verify the demo BOM from live MCP discovery."""
    bom_generate(servers=servers, out=out, proxy_host=proxy_host, proxy_port=proxy_port)
    backup_clean_bom(bom_path=out, backup_path=DEMO_BOM_BACKUP_PATH)
    snapshot = load_bom_snapshot(out)
    summary = summarize_bom(snapshot)
    typer.echo("Demo BOM summary:")
    typer.echo(json.dumps(summary, indent=2))
    typer.echo("Clean BOM backup saved for drift demo:")
    typer.echo(f"  {DEMO_BOM_BACKUP_PATH}")


@demo_app.command("verify")
def demo_verify(
    bom: Path = typer.Option(DEMO_BOM_PATH, "--bom"),
    servers: Path = typer.Option(DEMO_SERVERS_PATH, "--servers"),
    proxy_host: str = typer.Option("127.0.0.1", "--proxy-host"),
    proxy_port: int = typer.Option(DEMO_PROXY_PORT, "--proxy-port"),
) -> None:
    """Verify the demo BOM against live MCP discovery."""
    bom_verify(bom=bom, servers=servers, proxy_host=proxy_host, proxy_port=proxy_port)


@demo_policy_app.command("allow")
def demo_policy_allow(
    policy: Path = typer.Option(DEMO_POLICY_PATH, "--policy"),
) -> None:
    """Allow all tools in the demo policy."""
    write_demo_policy(mode="allow", policy_path=policy)
    typer.echo(f"Demo policy set to allow all tools: {policy}")
    typer.echo("Restart `mcppro demo gateway` for the policy change to take effect.")


@demo_policy_app.command("block")
def demo_policy_block(
    server_id: str = typer.Option(DEMO_SERVER_ID, "--server-id"),
    tool: str = typer.Option(f"{DEMO_SERVER_ID}__delete_entities", "--tool"),
    policy: Path = typer.Option(DEMO_POLICY_PATH, "--policy"),
) -> None:
    """Block one demo tool while leaving the rest allowed."""
    write_demo_policy(mode="block", policy_path=policy, server_id=server_id, tool_name=tool)
    typer.echo(f"Demo policy blocks {tool}: {policy}")
    typer.echo("Restart `mcppro demo gateway` for the policy change to take effect.")


@demo_drift_app.command("simulate")
def demo_drift_simulate(
    bom: Path = typer.Option(DEMO_BOM_PATH, "--bom"),
    backup: Path = typer.Option(DEMO_BOM_BACKUP_PATH, "--backup"),
    tool: str | None = typer.Option(None, "--tool"),
) -> None:
    """Modify the committed BOM so live discovery fails drift enforcement."""
    removed = simulate_bom_drift(bom_path=bom, backup_path=backup, tool_name=tool)
    typer.echo("Demo drift simulated.")
    typer.echo(f"  Removed committed tool: {removed}")
    typer.echo(f"  Drifted BOM: {bom}")
    typer.echo(f"  Clean backup: {backup}")
    typer.echo("Restart `mcppro demo gateway`; fail-closed drift will hide/deny that server.")


@demo_drift_app.command("restore")
def demo_drift_restore(
    bom: Path = typer.Option(DEMO_BOM_PATH, "--bom"),
    backup: Path = typer.Option(DEMO_BOM_BACKUP_PATH, "--backup"),
) -> None:
    """Restore the clean demo BOM after a drift simulation."""
    restore_clean_bom(bom_path=bom, backup_path=backup)
    snapshot = load_bom_snapshot(bom)
    typer.echo("Clean demo BOM restored.")
    typer.echo(json.dumps(summarize_bom(snapshot), indent=2))
    typer.echo("Restart `mcppro demo gateway`; tools should be allowed again if policy allows them.")


@demo_app.command("cursor-config")
def demo_cursor_config(
    out: Path = typer.Option(DEMO_CURSOR_CONFIG_PATH, "--out"),
    gateway_url: str = typer.Option(demo_gateway_url(), "--gateway-url"),
    token: str = typer.Option(DEMO_TOKEN, "--token"),
    server_name: str = typer.Option("mcp-pro-gateway", "--server-name"),
) -> None:
    """Generate real Cursor MCP config that routes Cursor through the gateway."""
    payload = write_cursor_config(
        out=out,
        gateway_url=gateway_url,
        token=token,
        server_name=server_name,
    )
    typer.echo(f"Cursor MCP config written to {out}")
    typer.echo(json.dumps(payload, indent=2))
    typer.echo("Use this JSON in Cursor MCP settings, then restart/reconnect MCP servers.")


@demo_app.command("gateway")
def demo_gateway(
    config: Path = typer.Option(DEMO_GATEWAY_PATH, "--config"),
    token: str = typer.Option(DEMO_TOKEN, "--token"),
) -> None:
    """Run the demo gateway and dashboard."""
    os.environ.setdefault("MCP_PRO_BEARER_TOKEN", token)
    settings = load_gateway_settings(config)
    configure_logging(settings.log_level)
    typer.echo("Starting demo gateway.")
    typer.echo(f"  Dashboard: http://{settings.host}:{settings.port}/")
    typer.echo(f"  MCP URL:   http://{settings.host}:{settings.port}/mcp")
    typer.echo(f"  Token:     {os.environ[settings.bearer_token_env]}")
    typer.echo("Leave this terminal running during the admin/Cursor demo.")
    run_gateway(settings)


async def _demo_probe_mcp(gateway_url: str, token: str, tool_name: str) -> dict[str, object]:
    async with streamablehttp_client(
        url=gateway_url,
        headers={"Authorization": f"Bearer {token}"},
    ) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            names = [tool.name for tool in tools.tools]
            call_status = "skipped"
            if tool_name in names:
                try:
                    result = await session.call_tool(tool_name, {})
                    call_status = "allowed" if not result.isError else "error-result"
                except Exception as exc:  # noqa: BLE001
                    call_status = f"blocked: {exc}"
            return {
                "tool_count": len(names),
                "has_tool": tool_name in names,
                "sample_tools": names[:10],
                "call_status": call_status,
            }


@demo_app.command("status")
def demo_status(
    base_url: str = typer.Option("http://127.0.0.1:8082", "--base-url"),
    token: str = typer.Option(DEMO_TOKEN, "--token"),
    tool: str = typer.Option(f"{DEMO_SERVER_ID}__read_graph", "--tool"),
) -> None:
    """Probe the running dashboard/API/MCP gateway for demo readiness."""
    headers = {"Authorization": f"Bearer {token}"}
    try:
        with httpx.Client(timeout=20) as client:
            healthz = client.get(f"{base_url}/healthz")
            dashboard = client.get(f"{base_url}/")
            unauthorized = client.get(f"{base_url}/api/servers")
            servers = client.get(f"{base_url}/api/servers", headers=headers)
            policy = client.get(f"{base_url}/api/policy", headers=headers)
            gateway_health = client.get(f"{base_url}/api/gateway/health", headers=headers)
    except httpx.ConnectError as exc:
        typer.echo(f"Gateway is not running at {base_url}.", err=True)
        typer.echo("Start it first with `uv run mcppro demo neon gateway`.", err=True)
        raise typer.Exit(code=1) from exc

    mcp_report = asyncio.run(_demo_probe_mcp(f"{base_url}/mcp", token, tool))
    report = {
        "healthz": healthz.status_code,
        "dashboard": dashboard.status_code,
        "api_servers_unauth": unauthorized.status_code,
        "api_servers_auth": servers.status_code,
        "api_server_count": len(servers.json()) if servers.status_code == 200 else None,
        "api_policy_auth": policy.status_code,
        "api_gateway_health_auth": gateway_health.status_code,
        "mcp": mcp_report,
    }
    typer.echo(json.dumps(report, indent=2))


@demo_neon_app.command("setup")
def demo_neon_setup(
    overwrite: bool = typer.Option(False, "--overwrite"),
    block_run_sql: bool = typer.Option(True, "--block-run-sql/--allow-run-sql"),
) -> None:
    """Create Neon demo configs for direct-vs-gateway governance."""
    env_path = write_demo_env_file(overwrite=False)
    load_demo_env_file()
    written = write_neon_demo_profile(overwrite=overwrite, block_run_sql=block_run_sql)
    direct_payload = write_neon_direct_cursor_config()
    gateway_payload = write_neon_gateway_cursor_config()
    typer.echo("Neon demo profile is ready.")
    typer.echo(f"  Servers:        {NEON_SERVERS_PATH}")
    typer.echo(f"  Policy:         {NEON_POLICY_PATH}")
    typer.echo(f"  Gateway:        {NEON_GATEWAY_PATH}")
    typer.echo(f"  BOM:            {NEON_BOM_PATH}")
    typer.echo(f"  Direct Cursor:  {NEON_DIRECT_CURSOR_CONFIG_PATH}")
    typer.echo(f"  Gateway Cursor: {NEON_GATEWAY_CURSOR_CONFIG_PATH}")
    typer.echo(f"  Env file:       {env_path}")
    if written:
        typer.echo("Written config files:")
        for path in written:
            typer.echo(f"  - {path}")
    typer.echo("Direct Cursor config:")
    typer.echo(json.dumps(direct_payload, indent=2))
    typer.echo("Gateway Cursor config:")
    typer.echo(json.dumps(gateway_payload, indent=2))
    typer.echo("Before gateway-side Neon commands, put your key in:")
    typer.echo(f"  {DEMO_ENV_PATH}")
    typer.echo("For direct Cursor only, replace the placeholder locally in Cursor:")
    typer.echo(f"  {NEON_API_KEY_PLACEHOLDER}")
    typer.echo("Do not commit or paste real Neon API keys into repository files.")


@demo_neon_app.command("direct-config")
def demo_neon_direct_config(
    out: Path = typer.Option(NEON_DIRECT_CURSOR_CONFIG_PATH, "--out"),
) -> None:
    """Write the direct Neon Cursor MCP config that exposes raw Neon tools."""
    payload = write_neon_direct_cursor_config(out=out)
    typer.echo(f"Direct Neon Cursor MCP config written to {out}")
    typer.echo(json.dumps(payload, indent=2))
    typer.echo("Use this first to show Cursor talking directly to Neon; run_sql is visible there.")
    typer.echo(f"Replace {NEON_API_KEY_PLACEHOLDER} locally in Cursor with your Neon API key.")


@demo_neon_app.command("gateway-config")
def demo_neon_gateway_config(
    out: Path = typer.Option(NEON_GATEWAY_CURSOR_CONFIG_PATH, "--out"),
    gateway_url: str = typer.Option(neon_gateway_url(), "--gateway-url"),
    token: str = typer.Option(DEMO_TOKEN, "--token"),
) -> None:
    """Write Cursor MCP config that routes Neon through mcp-pro gateway."""
    payload = write_neon_gateway_cursor_config(out=out, gateway_url=gateway_url, token=token)
    typer.echo(f"Gateway Neon Cursor MCP config written to {out}")
    typer.echo(json.dumps(payload, indent=2))
    typer.echo("Use this second to show Cursor talking to the gateway; neon__run_sql is blocked by policy.")


@demo_neon_app.command("policy")
def demo_neon_policy(
    block_run_sql: bool = typer.Option(True, "--block-run-sql/--allow-run-sql"),
) -> None:
    """Switch Neon demo policy between blocking and allowing run_sql."""
    mode = "block" if block_run_sql else "allow"
    write_demo_policy(
        mode=mode,
        policy_path=NEON_POLICY_PATH,
        server_id=NEON_SERVER_ID,
        tool_name="neon__run_sql",
    )
    action = "blocks" if block_run_sql else "allows"
    typer.echo(f"Neon gateway policy now {action} neon__run_sql: {NEON_POLICY_PATH}")
    typer.echo("Restart `mcppro demo neon gateway` for the policy change to take effect.")


@demo_neon_app.command("bom")
def demo_neon_bom(
    servers: Path = typer.Option(NEON_SERVERS_PATH, "--servers"),
    out: Path = typer.Option(NEON_BOM_PATH, "--out"),
) -> None:
    """Generate the Neon BOM using NEON_API_KEY from the shell."""
    write_demo_env_file(overwrite=False)
    load_demo_env_file()
    bom_generate(servers=servers, out=out, proxy_host="127.0.0.1", proxy_port=NEON_PROXY_PORT)
    backup_clean_bom(bom_path=out, backup_path=NEON_BOM_BACKUP_PATH)
    snapshot = load_bom_snapshot(out)
    typer.echo("Neon BOM summary:")
    typer.echo(json.dumps(summarize_bom(snapshot), indent=2))
    typer.echo("Look for `neon__run_sql` in the BOM, then block it at the gateway.")
    typer.echo("Clean Neon BOM backup saved for drift demo:")
    typer.echo(f"  {NEON_BOM_BACKUP_PATH}")


@demo_neon_app.command("verify")
def demo_neon_verify(
    bom: Path = typer.Option(NEON_BOM_PATH, "--bom"),
    servers: Path = typer.Option(NEON_SERVERS_PATH, "--servers"),
) -> None:
    """Verify live Neon discovery against the trusted Neon BOM."""
    write_demo_env_file(overwrite=False)
    load_demo_env_file()
    bom_verify(bom=bom, servers=servers, proxy_host="127.0.0.1", proxy_port=NEON_PROXY_PORT)


@demo_neon_app.command("gateway")
def demo_neon_gateway(
    config: Path = typer.Option(NEON_GATEWAY_PATH, "--config"),
    token: str = typer.Option(DEMO_TOKEN, "--token"),
) -> None:
    """Run the Neon gateway demo."""
    write_demo_env_file(overwrite=False)
    load_demo_env_file()
    demo_gateway(config=config, token=token)


@demo_neon_app.command("status")
def demo_neon_status(
    base_url: str = typer.Option("http://127.0.0.1:8083", "--base-url"),
    token: str = typer.Option(DEMO_TOKEN, "--token"),
    tool: str = typer.Option("neon__run_sql", "--tool"),
) -> None:
    """Probe whether Neon run_sql is visible through the gateway."""
    write_demo_env_file(overwrite=False)
    load_demo_env_file()
    demo_status(base_url=base_url, token=token, tool=tool)


@demo_neon_app.command("drift-simulate")
def demo_neon_drift_simulate(
    bom: Path = typer.Option(NEON_BOM_PATH, "--bom"),
    backup: Path = typer.Option(NEON_BOM_BACKUP_PATH, "--backup"),
    tool: str = typer.Option("neon__run_sql", "--tool"),
) -> None:
    """Modify the trusted Neon BOM so live Neon discovery fails drift enforcement."""
    removed = simulate_bom_drift(bom_path=bom, backup_path=backup, tool_name=tool)
    typer.echo("Neon BOM drift simulated.")
    typer.echo(f"  Removed committed tool: {removed}")
    typer.echo(f"  Drifted BOM: {bom}")
    typer.echo(f"  Clean backup: {backup}")
    typer.echo("Next: run `mcppro demo neon verify`; it should fail because live Neon still has the tool.")
    typer.echo("Then restart `mcppro demo neon gateway`; fail-closed drift hides/denies that server.")


@demo_neon_app.command("drift-restore")
def demo_neon_drift_restore(
    bom: Path = typer.Option(NEON_BOM_PATH, "--bom"),
    backup: Path = typer.Option(NEON_BOM_BACKUP_PATH, "--backup"),
) -> None:
    """Restore the clean Neon BOM after a drift simulation."""
    restore_clean_bom(bom_path=bom, backup_path=backup)
    snapshot = load_bom_snapshot(bom)
    typer.echo("Clean Neon BOM restored.")
    typer.echo(json.dumps(summarize_bom(snapshot), indent=2))
    typer.echo("Next: restart `mcppro demo neon gateway`; drift should be cleared.")


@demo_neon_app.command("script")
def demo_neon_script() -> None:
    """Print the Neon direct-vs-gateway presentation sequence."""
    typer.echo(
        f"""
Neon real-world MCP demo

0. One-time terminal setup
   export UV_CACHE_DIR=data/runtime/uv-cache
   export MCP_PRO_BEARER_TOKEN=dev-token
   export NEON_API_KEY=<your Neon API key>

1. Generate both Cursor configs
   uv run mcppro demo setup --overwrite

2. Show direct Cursor config first
   cat {NEON_DIRECT_CURSOR_CONFIG_PATH}
   This is the raw config:
   {{
     "mcpServers": {{
       "neon": {{
         "command": "npx",
         "args": ["-y", "{NEON_PACKAGE}", "start", "{NEON_API_KEY_PLACEHOLDER}"]
       }}
     }}
   }}
   In Cursor, replace {NEON_API_KEY_PLACEHOLDER} locally with your Neon API key.
   This connects directly to Neon. run_sql is visible.

3. Prepare gateway-side Neon access
   The gateway reads NEON_API_KEY from your shell.
   Show {NEON_SERVERS_PATH}; it contains ${{env:NEON_API_KEY}}, not a raw secret.

4. Generate and verify the trusted Neon BOM
   uv run mcppro demo neon bom
   uv run mcppro demo neon verify
   Show that neon__run_sql exists in the BOM.

5. Start Neon gateway with run_sql blocked
   uv run mcppro demo neon gateway
   Dashboard: http://127.0.0.1:8083/

6. In another terminal, prove gateway blocks run_sql
   uv run mcppro demo neon status
   Expected: has_tool=false for neon__run_sql.

7. Show gateway Cursor config
   cat {NEON_GATEWAY_CURSOR_CONFIG_PATH}
   Cursor now connects to http://127.0.0.1:8083/mcp through mcp-pro.
   neon__run_sql is hidden/blocked by policy.

8. Optional: allow run_sql to show the contrast
   Stop gateway with Ctrl+C
   uv run mcppro demo neon policy --allow-run-sql
   uv run mcppro demo neon gateway
   uv run mcppro demo neon status
   Expected: has_tool=true if Neon exposes run_sql.

9. Show drift fail-closed with Neon
   Stop gateway with Ctrl+C
   uv run mcppro demo neon drift-simulate --tool neon__run_sql
   uv run mcppro demo neon verify
   Expected: verification fails because trusted BOM and live Neon no longer match.
   uv run mcppro demo neon gateway
   uv run mcppro demo neon status
   Expected: fail-closed drift hides/denies the drifted Neon server.

10. Restore trusted state
   Stop gateway with Ctrl+C
   uv run mcppro demo neon drift-restore
   uv run mcppro demo neon policy --block-run-sql
   uv run mcppro demo neon gateway
""".strip()
    )


@demo_app.command("script")
def demo_script() -> None:
    """Print the admin-facing demo sequence."""
    typer.echo(
        """
Admin demo sequence

1. Create demo profile
   UV_CACHE_DIR=data/runtime/uv-cache uv run mcppro demo setup --overwrite

2. Generate the live MCP BOM
   UV_CACHE_DIR=data/runtime/uv-cache uv run mcppro demo bom

3. Start with all tools allowed
   UV_CACHE_DIR=data/runtime/uv-cache uv run mcppro demo policy allow

4. Start gateway in Terminal 1
   export MCP_PRO_BEARER_TOKEN=dev-token
   UV_CACHE_DIR=data/runtime/uv-cache uv run mcppro demo gateway

5. Open dashboard
   http://127.0.0.1:8082/

6. Probe gateway in Terminal 2
   UV_CACHE_DIR=data/runtime/uv-cache uv run mcppro demo status

7. Generate Cursor config
   UV_CACHE_DIR=data/runtime/uv-cache uv run mcppro demo cursor-config

8. Show policy block
   Stop gateway with Ctrl+C
   UV_CACHE_DIR=data/runtime/uv-cache uv run mcppro demo policy block --tool demo-memory__delete_entities
   UV_CACHE_DIR=data/runtime/uv-cache uv run mcppro demo gateway
   In Cursor, reconnect MCP. The blocked tool is hidden/denied.

9. Show drift fail-closed
   Stop gateway with Ctrl+C
   UV_CACHE_DIR=data/runtime/uv-cache uv run mcppro demo drift simulate --tool demo-memory__read_graph
   UV_CACHE_DIR=data/runtime/uv-cache uv run mcppro demo gateway
   The drifted server's tools are hidden/denied.

10. Restore trusted state
   Stop gateway with Ctrl+C
   UV_CACHE_DIR=data/runtime/uv-cache uv run mcppro demo drift restore
   UV_CACHE_DIR=data/runtime/uv-cache uv run mcppro demo policy allow
   UV_CACHE_DIR=data/runtime/uv-cache uv run mcppro demo gateway
   Tools are visible/allowed again because live discovery matches the BOM.
""".strip()
    )


if __name__ == "__main__":
    app()
