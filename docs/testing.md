# Testing

## Unit coverage
- config validation
- NPX parsing
- BOM canonical hash determinism
- policy decision logic

## Integration coverage
- sqlite repository writes/reads
- drift detection behavior
- namespaced mapping logic

## Run tests
```bash
UV_CACHE_DIR=data/runtime/uv-cache uv run pytest -q
```

Pytest is configured to collect only `tests/`, so project-local runtime caches under `data/` are never treated as test suites.

## Run real end-to-end tests (live NPX servers)
These tests use real servers selected from the reference catalog CSV and verify:
- BOM generation with live tool discovery
- gateway policy filtering with real tool surfaces
- live tool call forwarding through runtime enforcement
- dashboard API behavior with live runtime startup
- CLI `bom generate` and `bom verify` against real servers

```bash
UV_CACHE_DIR=data/runtime/uv-cache MCP_PRO_RUN_REAL_TESTS=1 uv run pytest -q tests/real -s
```

## Auth-required integration tests
Local integration test covers OAuth discovery, registration, auth-code exchange, refresh, client-credentials, and authenticated MCP access:

```bash
UV_CACHE_DIR=data/runtime/uv-cache uv run pytest -q tests/integration/test_oauth_auth_required.py -s
```
