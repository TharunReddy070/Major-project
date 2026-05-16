# NOTE Coverage

This maps `NOTE.md` expectations to current implementation status.

## Dashboard + CLI
- Dashboard (Servers, BOM snapshots, Policy/Drift, Audit, Gateway health): implemented.
- CLI generate/diff/sign/publish/start gateway/conformance: implemented.

## Runtime enforcement chokepoint
- Clients are expected to connect to `/mcp` gateway endpoint.
- Gateway enforces allow/deny + schema checks + drift fail-closed.
- Audit records are persisted.

## Cursor/Windsurf testing model
- `mcppro proxy print-client-config` emits `mcp-proxy` stdio wrapper config to route clients to gateway.
- Real end-to-end tests validate gateway behavior and tool listing/calling paths.

## mcp-proxy role
- `mcp-proxy` is used as runtime stdio host and transport bridge.
- mcp-proxy code is reused directly for HTTP client factory and named-server config parsing.
- For remote HTTP MCP servers (for example Neon), gateway can connect directly while still using
  mcp-proxy for any stdio entries in the same catalog.

## Gaps / deferred
- Optional approvals UI workflow is not implemented in V1.
- Enterprise config governance for specific clients is documented as an operational control, not enforced by this repo.
