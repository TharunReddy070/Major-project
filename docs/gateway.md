# Gateway

## Endpoint
- MCP Streamable HTTP endpoint: `/mcp`
- Health endpoint: `/healthz`

## Enforcement
- Tool names are namespaced as `server_id__tool_name`.
- Runtime call path validates:
  - tool exists in committed BOM
  - policy allows server/tool
  - args satisfy BOM `input_schema`
- Drifted servers are fail-closed when enabled.

## Auth
- `/mcp` requires `Authorization: Bearer <token>`.
- Token comes from `gateway.bearer_token` or `gateway.bearer_token_env`.
- Upstream calls can use per-server auth config:
  - `none`
  - `bearer_env`
  - `oauth_client_credentials`
  - `oauth_authorization_code` (uses stored tokens from `mcppro auth login`)

## Upstream transport
- `stdio` servers are hosted behind one local `mcp-proxy` process.
- `http` servers are called directly at configured `url`.
- Mixed `stdio` + `http` catalogs are supported in one gateway instance.
