# Operations

For full NPX + remote + Neon end-to-end workflows, see `docs/runbook.md`.
For the professional admin demo flow, see `docs/demo.md`.

## Initialize
```bash
UV_CACHE_DIR=data/runtime/uv-cache uv sync --extra dev
UV_CACHE_DIR=data/runtime/uv-cache uv run mcppro init
```

## Generate and verify BOM
```bash
UV_CACHE_DIR=data/runtime/uv-cache uv run mcppro bom generate --servers configs/servers.yaml --out data/bom/current.json
UV_CACHE_DIR=data/runtime/uv-cache uv run mcppro bom verify --bom data/bom/current.json --servers configs/servers.yaml
UV_CACHE_DIR=data/runtime/uv-cache uv run mcppro bom sign --bom data/bom/current.json --out data/bom/current.sig
UV_CACHE_DIR=data/runtime/uv-cache uv run mcppro bom publish --bom data/bom/current.json --destination data/bom/published/current.json
```

## Run gateway + dashboard
```bash
export MCP_PRO_BEARER_TOKEN=change-me
UV_CACHE_DIR=data/runtime/uv-cache uv run mcppro gateway run --config configs/gateway.yaml
```

## Client config helper
```bash
UV_CACHE_DIR=data/runtime/uv-cache uv run mcppro proxy print-client-config --gateway-url http://127.0.0.1:8080/mcp
```

## OAuth workflow
```bash
UV_CACHE_DIR=data/runtime/uv-cache uv run mcppro auth discovery --mcp-url https://example.com/mcp
UV_CACHE_DIR=data/runtime/uv-cache uv run mcppro auth login --mcp-url https://example.com/mcp --no-open-browser
UV_CACHE_DIR=data/runtime/uv-cache uv run mcppro auth client-credentials --token-url https://auth.example.com/token \
  --client-id-env MCP_CLIENT_ID --client-secret-env MCP_CLIENT_SECRET
```

## Neon NPX MCP end-to-end
Use the provided profile files:
- `configs/servers.neon.yaml`
- `configs/policy.neon.yaml`
- `configs/gateway.neon.yaml`

Run in this order:
```bash
export UV_CACHE_DIR=data/runtime/uv-cache
export NEON_API_KEY="<your Neon API key>"
uv run mcppro bom generate --servers configs/servers.neon.yaml --out data/bom/neon.current.json
uv run mcppro bom verify --bom data/bom/neon.current.json --servers configs/servers.neon.yaml
export MCP_PRO_BEARER_TOKEN=dev-token
uv run mcppro gateway run --config configs/gateway.neon.yaml
```

Expected observations:
- BOM generation succeeds with one server and namespaced tools like `neon__*`.
- `neon__run_sql` is present in BOM but denied by policy.
- `/api/servers` returns `401` without bearer and `200` with bearer.
- MCP `tools/list` from gateway excludes `neon__run_sql`.
- MCP `tools/call` for `neon__run_sql` returns `isError=true` with deny reason.
