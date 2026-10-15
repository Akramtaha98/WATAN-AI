# WANTAN AI

Malay language assistance using DBP retrieval, Qwen3 and LoRA adapters on H200, with a React website on Vercel.

**Status: release candidate under evaluation.** No guarantee of universally correct answers. See [production acceptance](docs/production-repair/PLAN.md).

## Runtime

Website → same-origin JavaScript gateway → authenticated H200 FastAPI (`api/main.py`) → DBP evidence + vLLM.

- H200 native deployment: [configuration](deploy/env.example), [manager](deploy/warisan_ctl.sh).
- Python dependencies: `python -m pip install -r requirements.txt` in the API environment; vLLM uses a separate CUDA environment.
- React: `npm --prefix frontend ci && npm --prefix frontend run build`.
- Vercel server secrets: `RAG_BACKEND_URL`, `GATEWAY_TOKEN`. Never put them in `VITE_*` browser variables.
- Native H200: copy `deploy/env.example` to a private environment file, set real model/data paths, then use `bash deploy/warisan_ctl.sh start api`.
- Keep vLLM and API bound to loopback; expose only the authenticated API through a configured stable tunnel.

The legacy AMD/Vulkan deployment is preserved in `README_DEPLOY.md` and `docs/legacy/compose.amd.yml`. The current backend is the root `api/main.py`, not `app/api/main.py`.

## Safety and evidence

Grammar retrieval prioritizes reviewed DBP rules and authoritative DBP passages. Final answers are checked after polishing before caching; verifier failure returns insufficient information. This automated check complements independent human evaluation. Semantic cache reuse and automatic web indexing are off by default. Jawi conversion is explicitly unsupported until validated. Feedback is stored for review, not automatically used as training truth.

## Verification

```sh
npm run test:api
npm --prefix frontend run verify
python -m pytest tests/test_production_backend.py tests/test_deployment_config.py
```

Use `scripts/evaluate_h200.py` on H200 for cache-free staging evaluation. Keep credentials in the environment. Read [operations and rollback](docs/production-repair/OPERATIONS.md) before switching services.
