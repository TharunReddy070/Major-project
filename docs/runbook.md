```bash
uv run mcppro demo setup --overwrite
```

```bash
uv run mcppro demo neon bom
uv run mcppro demo neon verify
```

```bash
uv run mcppro demo neon gateway
```

```bash
uv run mcppro demo neon status
```

```bash
uv run mcppro demo neon policy --block-run-sql
```

```bash
uv run mcppro demo neon policy --allow-run-sql
uv run mcppro demo neon gateway
uv run mcppro demo neon status
```

```bash
uv run mcppro demo neon drift-simulate --tool neon__run_sql
uv run mcppro demo neon verify
```