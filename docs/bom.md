# BOM

## Generation
- Run: `mcppro bom generate --servers configs/servers.yaml --out data/bom/current.json`
- Collector starts from configured NPX servers hosted by `mcp-proxy`.
- Collector performs MCP initialize + paginated list calls for tools/resources/templates/prompts.

## Canonicalization
- Entries are sorted deterministically.
- `meta.canonical_hash` is SHA-256 over canonical JSON form.
- Volatile hash input fields are normalized before hashing.

## Verification
- Run: `mcppro bom verify --bom data/bom/current.json --servers configs/servers.yaml`
- Verification fails when live snapshot hash diverges from committed BOM hash.
