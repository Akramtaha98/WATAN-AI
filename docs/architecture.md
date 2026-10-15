# Architecture and execution paths

> October 16 update: see [production repair operations](production-repair/OPERATIONS.md) and [current acceptance gates](production-repair/GATES.md). The root requirements file and H200 deployment path have been added; older limitations below describe the earlier audit.

## Website

`frontend/` is a React/Vite client. Local development proxies `/api` to port 8501. On Vercel, the root `api/*.js` functions handle chat, health, feedback and translation. Their retrieval module uses the synthetic sample data under `app/sample_data/`; keep that dependency available when packaging the website.

The JavaScript provider configuration is distinct from the Python engine. Do not assume setting a Python environment variable changes how the website routes requests. Inspect the deployed function configuration and verify actual response metadata.

## H200 DBP-first engine

`api/main.py` is a separate FastAPI application. It routes between DBP grammar and general-knowledge retrieval, combines rules/knowledge-graph/dense context, and calls an OpenAI-compatible model server. The source includes exact/semantic caching, confidence gates, web fallback, background ingestion and retention behavior. These are implementation components, not independently certified accuracy guarantees.

The engine expects model services and data stores provisioned outside Git. `warisan_pipeline/` prepares or ingests reference material. `scripts/datasets/` and `scripts/training/` are offline research utilities, not request handlers.

## Older container backend

The root Dockerfile builds the frontend, then copies `app/` into `/app`. Consequently its `api.main:app` command refers to `app/api/main.py` inside that container. It does not run the newer root `api/main.py`.

The existing Compose configuration uses llama.cpp Vulkan on AMD and names a GGUF model. H200/vLLM and AMD/GGUF are different paths; do not mix their instructions or model assumptions.

## Boundaries to verify

- Request/response contracts, history and source metadata across the chosen path.
- Actual model, adapter, collection and readiness rather than a configured label alone.
- Cache partitioning, expiry and invalidation.
- Final answer support after generation or polishing.
- Authentication, timeouts, source freshness and recovery.

See the [release checklist](production-readiness.md). This repository organization change does not repair those runtime concerns.
