set shell := ["bash", "-eu", "-o", "pipefail", "-c"]
uv_cache := "data/runtime/uv-cache"

sync:
	UV_CACHE_DIR={{uv_cache}} uv sync --extra dev

lint:
	UV_CACHE_DIR={{uv_cache}} uv run ruff check src tests

type:
	UV_CACHE_DIR={{uv_cache}} uv run mypy src

test:
	UV_CACHE_DIR={{uv_cache}} uv run pytest -q

check: lint type test

# Frontend
frontend-install:
	cd src/mcp_pro/dashboard/frontend && npm ci

frontend-build:
	cd src/mcp_pro/dashboard/frontend && npm ci && npm run build

frontend-dev:
	cd src/mcp_pro/dashboard/frontend && npm run dev

# Development: run gateway with auto-reload
dev:
	MCP_PRO_BEARER_TOKEN=dev-token UV_CACHE_DIR={{uv_cache}} uv run uvicorn mcp_pro.gateway.app:create_gateway_app_default --factory --host 127.0.0.1 --port 8080 --reload
