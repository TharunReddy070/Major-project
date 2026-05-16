# Architecture

## Components
- `mcppro` CLI orchestrates BOM generation, verification, gateway startup, and conformance checks.
- `mcp-proxy` hosts NPX stdio servers and exposes per-server Streamable HTTP endpoints.
- BOM collector uses MCP list endpoints only (`tools/list`, `resources/list`, `resources/templates/list`, `prompts/list`).
- Gateway exposes a single `/mcp` endpoint with runtime allow/deny enforcement.
- Dashboard exposes read-only operational APIs and UI.
- SQLite stores snapshots, policy rows, runtime status, audit events, and gateway sessions.

## Reference alignment
- Tool-listing/session lifecycle uses initialize + `list_tools`-first pattern.
- Real NPX sampling is sourced from `configs/reference_npx_servers.csv` in this repo.
- OAuth module implements discovery, registration, PKCE auth-code, refresh, and client-credentials.
- Runtime implementation reuses `mcp-proxy` internals:
  - `mcp_proxy.httpx_client.custom_httpx_client` for MCP HTTP client behavior.
  - `mcp_proxy.config_loader.load_named_server_configs_from_file` for named server config validation.

## Runtime flow
1. Gateway loads config and policy.
2. Gateway starts `mcp-proxy` with generated named server config.
3. Gateway loads committed BOM and collects live BOM.
4. Drift detector marks drifted servers.
5. MCP calls are enforced by policy + schema checks.
6. Calls are forwarded to upstream through proxied per-server endpoint.
7. Audit entries are recorded for each decision.
