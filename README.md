# mcp-pro

`mcp-pro` is a self-contained governance layer for MCP servers.

## What it includes
- BOM generation from live MCP discovery endpoints only.
- Runtime gateway enforcement with fail-closed drift behavior.
- `mcp-proxy` based local server hosting for NPX servers.
- Read-only governance dashboard and operational CLI.
- SQLite-backed state under `data/`.

## Quick start
```bash
UV_CACHE_DIR=data/runtime/uv-cache uv sync --extra dev
UV_CACHE_DIR=data/runtime/uv-cache uv run mcppro init
UV_CACHE_DIR=data/runtime/uv-cache uv run mcppro bom generate --servers configs/servers.yaml --out data/bom/current.json
UV_CACHE_DIR=data/runtime/uv-cache uv run mcppro gateway run --config configs/gateway.yaml
```

## Professional demo
```bash
UV_CACHE_DIR=data/runtime/uv-cache uv run mcppro demo setup --overwrite
UV_CACHE_DIR=data/runtime/uv-cache uv run mcppro demo bom
UV_CACHE_DIR=data/runtime/uv-cache uv run mcppro demo policy allow
UV_CACHE_DIR=data/runtime/uv-cache uv run mcppro demo gateway
```

Open `http://127.0.0.1:8082/` for the dashboard. Use `mcppro demo cursor-config` to generate a Cursor MCP config that routes Cursor through the gateway. Full demo steps are documented in `/Users/prajwalak/Desktop/major/docs/demo.md`.

For a real-world Neon demo, run `uv run mcppro demo neon setup --overwrite --block-run-sql`. It creates a direct Cursor config for `@neondatabase/mcp-server-neon` and a gateway Cursor config where `neon__run_sql` is blocked by policy.

## Neon end-to-end profile
```bash
export UV_CACHE_DIR=data/runtime/uv-cache
export NEON_API_KEY="<your Neon API key>"
uv run mcppro demo setup --overwrite
uv run mcppro demo neon bom
export MCP_PRO_BEARER_TOKEN=dev-token
uv run mcppro demo neon gateway
```

## OAuth support
- Discovery + registration + auth-code (PKCE) + refresh + client-credentials are available via `mcppro auth`.
- See `/Users/prajwalak/Desktop/major/docs/oauth.md`.
- Full terminal runbook is in `/Users/prajwalak/Desktop/major/docs/runbook.md`.

## NOTE coverage
- `NOTE.md` implementation mapping is documented in `/Users/prajwalak/Desktop/major/docs/note-coverage.md`.

## Root policy
Only two markdown files are kept at root:
- `README.md`
- `AGENTS.md`

All other docs live in `docs/`.
