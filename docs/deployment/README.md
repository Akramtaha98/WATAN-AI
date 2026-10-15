# Deployment options

Run commands from the repository root unless a guide explicitly says otherwise.

| Environment | Entry point | State |
|---|---|---|
| Vercel website | Root `vercel.json`, `api/*.js`, `frontend/` | Build configuration is present; provider credentials/configuration are external. |
| H200 research engine | `uvicorn api.main:app` | Requires a prepared Python/GPU environment, data stores and a model server. No reproducible full API dependency lock is provided here. |
| AMD/Vulkan container | Root Dockerfile and `docker-compose.yml` | Historical path uses `app/`; root `requirements.txt` is missing. |

- [Vercel website](vercel.md)
- [H200 engine](h200.md)
- [Historical AMD/Vulkan guide](amd-vulkan.md)

`.env.example` belongs to the older deployment configuration. It is not a complete template for every environment. Inspect the relevant component settings and keep real credentials outside Git.

Docker/Compose/Vercel configuration stays at the root. Shell tools now live in `scripts/deployment/` and resolve the repository root automatically. Update external commands to their new paths. Review configuration before running a script: deployment tools can overwrite local environment files or start/stop services.
