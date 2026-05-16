# OAuth

`mcp-pro` includes an internal OAuth client module for MCP servers.

## Supported flows
- Discovery document resolution (`.well-known/oauth-authorization-server` and OIDC fallback)
- Dynamic client registration
- Authorization code + PKCE
- Refresh token grant
- Client credentials grant

## CLI
```bash
mcppro auth discovery --mcp-url https://example.com/mcp
mcppro auth login --mcp-url https://example.com/mcp --no-open-browser
mcppro auth refresh --mcp-url https://example.com/mcp
mcppro auth client-credentials --token-url https://auth.example.com/token \
  --client-id-env MCP_CLIENT_ID --client-secret-env MCP_CLIENT_SECRET
```

## Upstream header resolution
Server specs can define auth modes:
- `none`
- `bearer_env`
- `oauth_client_credentials`
- `oauth_authorization_code`

For `oauth_authorization_code`, run:
```bash
mcppro auth login --mcp-url https://<server>/mcp --no-open-browser
```

Then configure server auth:
```yaml
auth:
  mode: oauth_authorization_code
  oauth_authorization_code:
    mcp_url: https://<server>/mcp
```

Resolved headers are injected into BOM collection and gateway upstream calls.
