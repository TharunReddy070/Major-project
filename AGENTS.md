# AGENTS

## Working Rules
- Follow best coding practices.
- No monkey patching.
- Keep the codebase clean; no scattered file generation.
- Keep all runtime writable outputs in `data/`.
- Continuously update docs for every feature or behavior change.
- Root markdown policy: only `README.md` and `AGENTS.md`.

## Engineering Discipline
- Use explicit typing.
- Prefer small modules with clear responsibilities.
- Keep behavior deterministic where possible.
- Validate config with strict models and fail early.
- Never log secrets or tokens.

## Testing and Quality
- Add or update tests for behavior changes.
- Run lint and tests before committing.
- Keep test fixtures deterministic and minimal.

## Git Hygiene
- Commit frequently with meaningful messages.
- Keep commits scoped and reviewable.
- Do not rewrite history unless explicitly requested.

## Documentation
- Keep architecture, operations, testing, and security docs current.
- Document assumptions and defaults clearly.
