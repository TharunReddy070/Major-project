# Neon E2E Demo

This is the judge-facing path. It demonstrates one real MCP server, Neon, in three stages:

- Direct Cursor to Neon: powerful tools like `run_sql` are visible.
- Cursor through `mcp-pro` gateway: the same Neon server is governed.
- Runtime enforcement: policy can block `neon__run_sql`, and BOM drift can fail closed.

## 1) One-Time Terminal Setup

Run these once in every terminal used for the demo:

```bash
cd /Users/prajwalak/Desktop/major
export UV_CACHE_DIR=data/runtime/uv-cache
export MCP_PRO_BEARER_TOKEN=dev-token
export NEON_API_KEY="<your Neon API key>"
```

What each line does:

- `cd /Users/prajwalak/Desktop/major` moves into this project.
- `UV_CACHE_DIR=data/runtime/uv-cache` keeps uv package cache inside `data/`, matching the project rule that runtime writable output stays under `data/`.
- `MCP_PRO_BEARER_TOKEN=dev-token` is the local gateway token. Cursor uses it through `API_ACCESS_TOKEN`.
- `NEON_API_KEY` lets the gateway start the Neon MCP server without writing the secret into YAML or Git.

## 2) Initialize The Demo

```bash
uv run mcppro demo setup --overwrite
```

This creates both the local demo profile and the Neon profile. For the Neon presentation, show these files:

```bash
cat configs/demo.neon.servers.yaml
cat configs/demo.neon.policy.yaml
cat configs/demo.neon.gateway.yaml
cat data/runtime/cursor.neon.direct.json
cat data/runtime/cursor.neon.gateway.json
```

What to say:

- `configs/demo.neon.servers.yaml` defines where the Neon MCP server comes from: `npx -y @neondatabase/mcp-server-neon start`.
- It references `${env:NEON_API_KEY}` so the secret comes from your shell, not from the repo.
- `configs/demo.neon.policy.yaml` is the gateway policy. By default, it allows everything except `neon__run_sql`.
- `configs/demo.neon.gateway.yaml` wires the gateway to the Neon server config, policy, trusted BOM path, dashboard port `8083`, and fail-closed drift behavior.

## 3) Show Direct Cursor To Neon

Show the direct Cursor config:

```bash
cat data/runtime/cursor.neon.direct.json
```

It is intentionally the plain real-world Neon config:

```json
{
  "mcpServers": {
    "neon": {
      "command": "npx",
      "args": [
        "-y",
        "@neondatabase/mcp-server-neon",
        "start",
        "<YOUR_NEON_API_KEY>"
      ]
    }
  }
}
```

What to do in Cursor:

- Add this as a direct MCP server first.
- Replace `<YOUR_NEON_API_KEY>` locally inside Cursor.
- Reconnect MCP servers.
- Show that Neon tools are visible directly, including the raw `run_sql` tool if Neon exposes it.

What to say:

- This is useful but unmanaged.
- Cursor talks straight to Neon.
- There is no BOM verification, no policy layer, and no drift enforcement in this direct path.

## 4) Generate The Trusted Neon BOM

```bash
uv run mcppro demo neon bom
uv run mcppro demo neon verify
```

What each command does:

- `demo neon bom` starts the Neon MCP server through `npx`, asks it for live capabilities, writes `data/bom/demo.neon.current.json`, and saves a clean backup at `data/bom/demo.neon.current.clean.json`.
- `demo neon verify` discovers Neon live again and compares it to the trusted BOM.

What to show:

```bash
cat data/bom/demo.neon.current.json
```

What to say:

- The BOM is the trusted inventory of Neon MCP capabilities.
- It records what tools exist at approval time.
- Verification proves that live Neon still matches what was approved.

## 5) Start The Governed Neon Gateway

Terminal 1:

```bash
uv run mcppro demo neon gateway
```

Open the dashboard:

```text
http://127.0.0.1:8083/
```

Terminal 2:

```bash
uv run mcppro demo neon status
```

What to show:

- Dashboard loads on port `8083`.
- API auth works with `dev-token`.
- `neon__run_sql` is not visible through the gateway when the block policy is active.

What to say:

- Cursor will now connect to `mcp-pro`, not directly to Neon.
- The gateway verifies the live Neon tool list against the BOM.
- The gateway applies policy before listing or calling tools.

## 6) Cursor Through The Gateway

Show the gateway Cursor config:

```bash
cat data/runtime/cursor.neon.gateway.json
```

Use this config in Cursor:

```json
{
  "mcpServers": {
    "mcp-pro-neon-gateway": {
      "command": "/Users/prajwalak/Desktop/major/.venv/bin/mcp-proxy",
      "args": [
        "--transport",
        "streamablehttp",
        "http://127.0.0.1:8083/mcp"
      ],
      "env": {
        "API_ACCESS_TOKEN": "dev-token"
      }
    }
  }
}
```

What to say:

- This is the wrapper around Neon for Cursor.
- Cursor talks to `mcp-proxy`.
- `mcp-proxy` talks to the HTTP MCP endpoint on the gateway.
- The gateway talks to Neon after enforcing BOM drift and policy.

## 7) Show Policy Block And Allow

With gateway stopped, block `run_sql`:

```bash
uv run mcppro demo neon policy --block-run-sql
uv run mcppro demo neon gateway
```

In Terminal 2:

```bash
uv run mcppro demo neon status
```

Expected:

- `neon__run_sql` is hidden or blocked.
- Other allowed Neon tools can still be exposed.

Now allow `run_sql`:

```bash
uv run mcppro demo neon policy --allow-run-sql
uv run mcppro demo neon gateway
```

In Terminal 2:

```bash
uv run mcppro demo neon status
```

Expected:

- `neon__run_sql` becomes visible if Neon exposes it.

Return to safe block mode:

```bash
uv run mcppro demo neon policy --block-run-sql
```

## 8) Show BOM Drift Fail-Closed

Stop the gateway, then simulate drift:

```bash
uv run mcppro demo neon drift-simulate --tool neon__run_sql
uv run mcppro demo neon verify
```

Expected:

- `demo neon verify` fails.
- The trusted BOM no longer contains `neon__run_sql`.
- Live Neon still exposes it.
- That mismatch is drift.

Start the gateway again:

```bash
uv run mcppro demo neon gateway
```

In Terminal 2:

```bash
uv run mcppro demo neon status
```

Expected:

- The gateway fails closed for the drifted Neon server.
- Tools from the drifted server are hidden or denied until the BOM is restored.

Restore trusted state:

```bash
uv run mcppro demo neon drift-restore
uv run mcppro demo neon policy --block-run-sql
```

## 9) Manual Drift Location

Preferred demo command:

```bash
uv run mcppro demo neon drift-simulate --tool neon__run_sql
```

Manual file to edit if needed:

```bash
data/bom/demo.neon.current.json
```

Manual change:

- Find the object in `tools` where `namespaced_name` is `neon__run_sql`.
- Remove that tool from the trusted BOM.
- Run `uv run mcppro demo neon verify`.
- Verification should fail because live Neon and the trusted BOM no longer match.

## 10) Print The Script

```bash
uv run mcppro demo neon script
```

Use this when presenting without opening this document.
