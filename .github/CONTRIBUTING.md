# Contributing

## Pick the component first

Read [architecture](../docs/architecture.md) and [repository layout](../docs/repository-layout.md). The Vercel functions, H200 engine, and older container are separate paths. Explain which path a change affects.

## Development

1. Create a focused branch and preserve unrelated work.
2. Install frontend dependencies with `npm --prefix frontend ci`.
3. Run `npm run verify:repository`, `npm run test:api`, `npm --prefix frontend run verify`, and relevant Python checks described in [testing](../docs/testing.md).
4. Include reproduction steps, behavior before/after, validation results, and any GPU/deployment checks that were not run.

Run research scripts from the repository root. Keep dataset generation and model artifacts out of application request handlers. Explain schema or path changes and update affected consumers and documentation together.

## Data, models and credentials

Do not commit secrets, databases, caches, logs or model weights. Use explicit example placeholders. Review notebook outputs. Preserve data provenance and verify permission to redistribute source material. Report security issues privately using [SECURITY.md](SECURITY.md).

Do not add a software or dataset license on behalf of the authors without their agreement. This repository currently has no repository-wide license.
