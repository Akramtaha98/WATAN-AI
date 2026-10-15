# Deployment options

Run commands from the repository root unless a guide explicitly says otherwise.

| Environment | Entry point | State |
|---|---|---|
| Vercel website | Root `vercel.json`, `api/*.js`, `frontend/` | Build configuration is present; provider credentials/configuration are external. |
| H200 research engine | `uvicorn api.main:app` | Requires a prepared Python/GPU environment, data stores and a model server. API dependency ranges and native service manager are provided under deploy/; freeze the tested host environment. |
| H200 container | Root Dockerfile and `docker-compose.yml` | Root API; requires tested vLLM image digest and model/data provisioning. |
| Archived AMD/Vulkan | `docs/legacy/compose.amd.yml` | Historical reference; not the current production entry point. |

- [Vercel website](vercel.md)
- [H200 engine](h200.md)
- [Historical AMD/Vulkan guide](amd-vulkan.md)

`.env.example` belongs to the older deployment configuration. It is not a complete template for every environment. Inspect the relevant component settings and keep real credentials outside Git.

Docker/Compose/Vercel configuration stays at the root. Shell tools now live in `scripts/deployment/` and resolve the repository root automatically. Update external commands to their new paths. Review configuration before running a script: deployment tools can overwrite local environment files or start/stop services.
