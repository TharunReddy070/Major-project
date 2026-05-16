# Security

- All runtime MCP and dashboard APIs require bearer tokens except `/healthz`.
- Tokens are sourced from environment by default.
- Secrets are not logged.
- Drift policy defaults to fail-closed for runtime safety.
- Audit events record policy decisions and latencies for traceability.
