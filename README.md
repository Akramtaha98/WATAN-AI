<div align="center">

![WANTAN AI — WaRiSAN Melayu](docs/assets/warisan-banner.svg)

**Malay language assistance, grounded in reference material.**

A research platform for DBP-first retrieval, Qwen3 adaptation, and conversational language support.

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![React](https://img.shields.io/badge/React-18-149ECA?logo=react&logoColor=white)
![Node](https://img.shields.io/badge/Node.js-22-417E38?logo=nodedotjs&logoColor=white)
![Status](https://img.shields.io/badge/Status-research_%26_integration-D8AF62)

[Get started](#get-started) · [Architecture](docs/architecture.md) · [Deployment](docs/deployment/README.md) · [Contribute](.github/CONTRIBUTING.md)

</div>

---

## What is WANTAN AI?

WANTAN AI brings Malay language references, retrieval, and language models into one research workspace for the WaRiSAN Melayu project. Its conversational assistant lets users ask about spelling, grammar, and usage, while the system retrieves material to support an explanation.

The repository includes a React interface, Vercel JavaScript functions, an H200-oriented FastAPI RAG engine, data collection tools, and Qwen3 LoRA training experiments. The release candidate connects the Vercel gateway to the authenticated H200 engine; older demo and AMD paths are retained for research.

> **Project status:** release candidate under evaluation. See the [repair record and launch gates](docs/production-repair/PLAN.md). A working interface or passing unit test does not establish production readiness, linguistic accuracy, or DBP endorsement. Verify the active model, evidence, security, and recovery behavior before release.

## Inside the project

| Area | What it does | Entry point |
|---|---|---|
| Chat interface | Malay-only conversations, browser history, separate source previews, feedback and themes; no inline URL citations | [frontend/](frontend/) |
| Website functions | Same-origin chat, health and feedback endpoints; translation is disabled (403); authenticated H200 transport | [api/](api/) |
| DBP-first engine | Intent routing, dense/rule/KG retrieval, caching, model generation, and web fallback | [api/main.py](api/main.py) |
| Knowledge pipeline | Crawl, clean, chunk, deduplicate, and prepare reference material | [warisan_pipeline/](warisan_pipeline/) |
| Dataset tools | Scraping and synthetic training-data preparation | [scripts/datasets/](scripts/datasets/) |
| Model research | Qwen3 adaptation, adapter merging, and evaluation utilities | [scripts/](scripts/README.md), [models/](models/README.md) |

The active product policy is Malay-only: foreign-language questions are rejected in Malay and translation is disabled. Generated explanations and user feedback still require validation. Feedback is stored for human review and does not automatically retrain the model. Jawi conversion is explicitly unsupported until validated.

The open-domain candidate distinguishes source-backed semantic answers from labelled general model knowledge. It can read allowlisted public DBP, government, Wikipedia and news pages on demand, subject to robots rules and bounded extraction. Current facts and administrative details still require suitable evidence. See [open-domain behavior and limits](docs/open-domain-2026-10-21.md).

## Architecture

```mermaid
flowchart LR
    U[User] --> UI[React interface]
    UI --> API[Configured API path]
    API --> JS[Vercel functions]
    API --> RAG[H200 DBP-first FastAPI]
    JS --> QA[Synthetic QA retrieval]
    JS --> Provider[Configured Qwen provider]
    RAG --> Evidence[Rules + knowledge graph + ChromaDB]
    RAG --> VLLM[vLLM / OpenAI-compatible model server]
    RAG --> Web[Web fallback]
    Crawl[Knowledge pipeline] --> Evidence
```

Set server-only `RAG_BACKEND_URL` and `GATEWAY_TOKEN` for the H200 path. The gateway fails closed on backend errors. See [operations and rollback](docs/production-repair/OPERATIONS.md).

## Get started

### 1. Clone and inspect

```bash
git clone https://github.com/Akramtaha98/WANTAN-AI.git
cd WANTAN-AI
```

This is a private repository; your GitHub account needs access. Review the [deployment options](docs/deployment/README.md) before choosing a backend.

### 2. Run the frontend locally

Use Node.js 22 for the commands below:

```bash
npm --prefix frontend ci
npm --prefix frontend run dev
```

Open `http://localhost:5173`. Vite forwards `/api` requests to `http://localhost:8501`; chat therefore needs a running backend at that address. The frontend development server does not start FastAPI or vLLM.

### 3. Check the repository

```bash
npm run verify:repository
npm run test:api
npm --prefix frontend test
npm --prefix frontend run build
python3 -m unittest discover -s tests
```

The root `requirements.txt` now includes the H200 API dependency list. Run `python -m pytest tests/test_production_backend.py tests/test_deployment_config.py` for the new backend regression checks. See [verification notes](docs/testing.md). GPU training and live model tests are separate from these local checks.

### 4. Choose an execution path

| Path | Use it for | Read first |
|---|---|---|
| Vercel | Website and JavaScript API deployment using the root `vercel.json` | [Vercel setup](docs/deployment/vercel.md) |
| H200 + vLLM | DBP-first engine and model research in a prepared GPU environment | [H200 setup](docs/deployment/h200.md) |
| AMD + Vulkan | Archived research path with **Qwen3 8B (Q5_K_M GGUF)** | [Historical AMD guide](docs/deployment/amd-vulkan.md) |

The existing Dockerfile copies `app/`, not the newer root `api/main.py`. Its dependency file is also missing from this checkout. Treat it as the older deployment path, not a ready-made H200 container.

## Repository map

```text
WANTAN-AI/
├── api/                  # Vercel functions + H200 api/main.py
├── frontend/             # React/Vite application and UI tests
├── app/                  # Older container backend; preserved for compatibility
├── warisan_pipeline/     # Crawl, clean, chunk, rules and knowledge graph tools
├── scripts/
│   ├── datasets/         # DBP scraping and dataset generation
│   ├── training/         # Unsloth training and adapter merging
│   ├── evaluation/       # Local model evaluation utilities
│   ├── deployment/       # Deployment, server survey and smoke checks
│   ├── inference/        # Direct model-server query utility
│   └── maintenance/      # Explicit, potentially mutating maintenance tools
├── datasets/             # Source, scraped, generated, and training data
├── models/               # Versioned adapter metadata; weights stored separately
├── notebooks/            # Exploratory notebooks
├── tests/                # Python API/retrieval/deployment tests
├── docs/                 # Architecture, setup, migration and archived guides
└── .github/              # Contribution templates and repository checks
```

Docker, Compose and Vercel configuration remain at the root. Deployment shell tools are grouped under `scripts/deployment/`. [Migration notes](docs/repository-layout.md) list the moved files and updated commands.

## Data and model artifacts

- Review [dataset provenance and splits](datasets/README.md) before training. Synthetic data and historical outputs are not independent validation sets.
- Chroma databases, caches, runtime logs, and model weights are not supplied as a complete working deployment. Provision them separately.
- The versioned [v3 adapter directory](models/qwen_dbp_v3/adapter/) contains configuration/tokenizer metadata. It does not include the adapter weight file needed for inference.
- Respect source permissions and record the license/provenance of datasets and model artifacts. This repository does not grant blanket redistribution rights.

## Before release

Validate answer correctness and citations with human-reviewed examples. Confirm conversation handling, authentication, rate limits, cache freshness, crawler retries, monitoring, backups, and recovery on the actual deployment. The [release checklist](docs/production-readiness.md) records these as acceptance work, not completed claims.

## Contributing and security

Read [CONTRIBUTING.md](.github/CONTRIBUTING.md) for development and pull-request guidance. Report vulnerabilities privately using [SECURITY.md](.github/SECURITY.md); never paste credentials into issues, notebooks, or logs.

No repository-wide software license has been declared. Confirm permissions with the maintainers before redistributing code or data. Dependency, model, and source-data terms apply separately.

## Production candidate

The current Dockerfile and root Compose configuration target the root H200 API. The archived AMD Compose file is `docs/legacy/compose.amd.yml`. Native deployment uses `deploy/warisan_ctl.sh` and the private [environment template](deploy/env.example). Actual model weights and reference collections are provisioned separately.

The candidate adds post-generation evidence checks, safe cache persistence, durable crawler queues, real source links and conflict-safe browser history. Model verification is not independent proof of linguistic accuracy. Public launch still requires stable hosting, provider credential rotation, a reviewed benchmark, capacity/outage tests and off-host recovery validation. See [candidate operations](docs/production-repair/OPERATIONS.md).

### Continuous quality checks

The [continuous examiner](docs/continuous-examination.md) runs a versioned
43-case development exam and a low-rate, resumable day-and-night monitor from
any computer with Python. Reports distinguish closed checks, failures, operational
errors and answers requiring expert review; they do not claim a factual accuracy
percentage. Only source documents enter ChromaDB, never generated test answers.

### Release verification and memory

- [21 October retest findings and unresolved release blockers](docs/retest-2026-10-21.md)
- [H200 memory reduction and vLLM versus GGUF](docs/memory-and-serving.md)

- [CPU retrieval migration and supplied-passage verification](docs/cpu-reading-2026-10-21.md)

- [Dasar Bahasa Melayu sahaja dan pembetulan ayat](docs/malay-policy-2026-10-21.md)
- [Kelengkapan jawapan dan kategori dokumen](docs/completeness-and-scope-2026-10-21.md)
