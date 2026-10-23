<div align="center">

![WATAN AI — WaRiSAN Melayu](docs/assets/warisan-banner.svg)

# WATAN AI

**A Bahasa Melayu conversational assistant with evidence-grounded retrieval, document comprehension, and human-reviewed improvements.**

Developed by Akram Taha for the WaRiSAN Melayu project.

[**Open chatbot**](https://watan-ai-akram.vercel.app/) · [**Admin / Review Studio**](https://watan-ai-akram.vercel.app/admin) · [**API health**](https://watan-ai-akram.vercel.app/api/health)

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![React](https://img.shields.io/badge/React-18-149ECA?logo=react&logoColor=white)
![Serving](https://img.shields.io/badge/Serving-vLLM_on_H200-76B900)
![Status](https://img.shields.io/badge/Status-deployed_candidate_under_evaluation-D8AF62)

</div>

## Project overview

WATAN AI combines Malay language references, a Qwen3 language model, and retrieval-augmented generation (RAG). It supports spelling and grammar assistance, contextual conversations, and comprehension of supplied passages. Answers distinguish retrieved evidence from labelled model knowledge and acknowledge missing information.

The project brings together a React website, a FastAPI backend on NVIDIA H200 infrastructure, ChromaDB reference collections, public-source ingestion, Qwen3/LoRA research, and a Supabase-backed administrator review workflow.

**Repository name:** `WANTAN-AI`. **Product name:** WATAN AI. DBP/PRPM material is used as reference evidence; the project does not claim DBP endorsement or complete coverage of its archives.

> **Branch guide:** `main` contains an earlier application snapshot. The latest deployed implementation and the setup described below are on [`codex/malaysian-multimodal-ui`](https://github.com/Akramtaha98/WANTAN-AI/tree/codex/malaysian-multimodal-ui), reviewed in [PR #4](https://github.com/Akramtaha98/WANTAN-AI/pull/4) on top of the infrastructure work in [PR #3](https://github.com/Akramtaha98/WANTAN-AI/pull/3). Publishing this README does not merge those application changes.

## Live applications

| Application | URL | Access |
| --- | --- | --- |
| WATAN AI chatbot | https://watan-ai-akram.vercel.app/ | Public testing |
| Admin / Review Studio | https://watan-ai-akram.vercel.app/admin | Supabase sign-in and active reviewer membership |
| Service health | https://watan-ai-akram.vercel.app/api/health | Public readiness and capability summary |

There is no shared default administrator password. Reviewers use their own configured account. Administrator credentials and server keys are never included in the repository.

## What has been developed

| Area | Implemented work |
| --- | --- |
| Chat experience | Responsive React interface, dark/light themes, conversation history, source previews, answer copying, feedback buttons, and answer comparisons. |
| Malay language support | Spelling, word usage, grammar explanations and examples, and correction of multiple errors in a supplied sentence. |
| Supplied-text processing | Isolated reading comprehension, correction, rephrasing, and explicit translation operations with source-faithfulness checks. Main conversational responses follow the Malay-language policy. |
| Context handling | Follow-up query reformulation retains the intended terms from earlier turns. Complete passages and editing targets are detected before history-ambiguity checks. |
| Evidence retrieval | DBP/PRPM-first language retrieval, ChromaDB reference collections, source-aware filtering, reviewed language rules, and bounded public-web fallback. |
| Response safeguards | Evidence validation, topic/document-category checks, missing-fact handling, filtering of inline URLs and synthetic bibliography, and clean output without reasoning tags. |
| Serving and operations | Private vLLM model endpoint, authenticated FastAPI gateway, supervised services, monitoring, rollback snapshots, and bounded request handling. |
| Knowledge ingestion | Public DBP, government, Wikipedia, news and article ingestion tools, plus support for provided files. Source cleaning, chunking, deduplication, provenance and configurable retention are separate from chat generation. |
| Human review | Feedback inbox, search/filtering, review editing, evidence verification, approval/rejection, audit records, and deployment-job views. |
| Verified improvements | Approved corrections can override normal generation through a private correction overlay. Eligible preference pairs export to DPO JSONL; publishing datasets does not train or release model weights. |
| Quality evaluation | Regression suites, targeted live probes, and a resumable continuous examiner that separates automatic screens from expert review. |
| Model research | Qwen3 LoRA adaptation, adapter merging, evaluation, and GGUF export utilities. These are separate from the deployed RAG application. |

## How WATAN AI works

```mermaid
flowchart TD
    User[User] --> UI[React chatbot on Vercel]
    UI --> Gateway[Same-origin API gateway]
    Gateway --> API[Authenticated FastAPI on H200]
    API --> Text[Supplied-text processing]
    API --> Overlay[Approved correction lookup]
    API --> Retrieve[DBP / general retrieval]
    Retrieve --> Chroma[ChromaDB + BM25 + reviewed rules]
    Retrieve --> Web[Allowlisted public sources]
    API --> Model[Qwen3 + LoRA through vLLM]
    Text --> Validate[Response validation and presentation]
    Overlay --> Validate
    Retrieve --> Validate
    Model --> Validate
    Validate --> UI
    Sources[Public sources / provided documents] --> Ingest[Ingestion and retention services]
    Ingest --> Chroma
    UI --> Votes[Feedback stored for review]
    Votes --> Supabase[Supabase / PostgreSQL]
    Admin[Admin Review Studio] --> Supabase
    Supabase --> Worker[Approved-job worker]
    Worker --> Overlay
    Worker --> DPO[Reviewed DPO dataset artifacts]
```

The selected request path depends on the task; not every request runs every component. Supplied passages remain isolated from global corrections and retrieval. The main conversation path resolves references before lookup and retrieval.

### Models and retrieval methods

| Component | Method / role |
| --- | --- |
| Language generation | Qwen3-14B served through a local OpenAI-compatible vLLM endpoint; the deployed service exposes the `warisan3` adapter. |
| Adaptation research | LoRA adapters and merge/export tools. Actual weights are provisioned separately. |
| Dense retrieval | BGE-M3 embeddings and ChromaDB vector search. |
| Sparse retrieval | Okapi BM25 over reference text, rules and knowledge-graph triples. |
| Hybrid ranking | Reciprocal Rank Fusion (RRF), followed by task/source-aware selection. |
| Contextualization | Deterministic term retention and bounded, validated reformulation for dependent follow-up questions. |
| Verified corrections | Exact lookup plus conservative intent-equivalent matching that preserves subjects, numbers, negation and constraints. |
| Answer validation | Deterministic output/evidence guards supplemented by model-based checking. These checks do not prove universal factual correctness. |

## Feedback: from a user vote to a verified improvement

1. A tester marks an answer **Betul** or **Tidak tepat**, optionally adding a comment or correction.
2. The backend saves the vote; the ingestion service copies it to Supabase as **pending**.
3. An authorized reviewer checks the question, original answer, proposed correction and supporting evidence.
4. The reviewer approves or rejects the record and selects an eligible deployment target.
5. The CPU-only worker processes approved jobs: a RAG hot-fix publishes a correction overlay; a DPO job prepares a consented `prompt` / `chosen` / `rejected` dataset and manifest.
6. Training and model release remain separate evaluation and deployment steps.

**A click does not automatically teach the model.** Raw votes and generated answers are not treated as verified facts or added automatically to ChromaDB. Approved overlays normally become available on the worker's next polling cycle, currently every 10 seconds plus processing/network time.

## Current deployment and validation

The following describes the **23 October 2026 validation snapshot**, not a live capacity guarantee:

- The text model runs through vLLM on the last physical GPU, **GPU 3**. GPU 0 was free in the recorded runtime check.
- Retrieval embeddings run on CPU. Feedback ingestion and approved-job publishing have GPU visibility disabled.
- Vision support exists as an optional separate service; it was **disabled** in this validation snapshot.
- The API enforces a total request budget of **15 seconds** and a model transport timeout of **10 seconds**. Temporary failures are labelled retryable operational outcomes, not factual answers or missing-evidence verdicts.
- **463 backend regression tests**, **84 JavaScript/admin/frontend checks**, and **10 targeted live repair screens** passed. The targeted live run had a median of **1.064 seconds** and maximum of **6.067 seconds**.
- Real user feedback remains subject to human review. No automatic model training was activated.

These results do not establish an accuracy percentage, exhaustive DBP coverage, sustained multi-user throughput, or unrestricted production readiness. Current news requires matching, dated evidence; unavailable evidence is disclosed rather than replaced with unrelated material.

[Read the full measured validation report](https://github.com/Akramtaha98/WANTAN-AI/blob/codex/malaysian-multimodal-ui/docs/release-repair-2026-10-23/VALIDATION.md).

## Local development

### 1. Clone the current implementation

```bash
git clone --branch codex/malaysian-multimodal-ui https://github.com/Akramtaha98/WANTAN-AI.git
cd WANTAN-AI
```

The repository is private; your GitHub account needs access. Use Node.js 22+ and Python 3.10+; the serving Python environment must satisfy the API dependency requirements.

### 2. Install and start the frontend

```bash
npm ci
npm --prefix frontend ci
npm run build:admin
npm --prefix frontend run dev
```

Open `http://localhost:5173`. Vite proxies `/api` to `http://localhost:8501`. The frontend does not start FastAPI, vLLM, a reference database or a public tunnel.

### 3. Prepare the backend

Follow [deployment documentation](https://github.com/Akramtaha98/WANTAN-AI/blob/codex/malaysian-multimodal-ui/docs/deployment/README.md) before starting an API process. A working deployment needs the model/adapter weights, reference collections, appropriate Python dependencies and private configuration; these are not bundled as a complete runtime in Git.

For the hosted path, set `RAG_BACKEND_URL` and `GATEWAY_TOKEN` **server-side** in Vercel. The H200 API uses the matching gateway token. Configure Supabase reviewer membership, database migrations and the private feedback worker separately using [Review Studio setup](https://github.com/Akramtaha98/WANTAN-AI/blob/codex/malaysian-multimodal-ui/docs/admin-dashboard/README.md).

### 4. Run checks

```bash
npm run verify:repository
npm run verify
python -m pytest tests
```

Install the backend dependencies and a compatible test environment first. Corpus/model-dependent checks require their actual artifacts; offline tests do not substitute for live inference or independent answer review.

## Knowledge collection and continuous evaluation

Ingestion services can run independently of the browser chat interface and text-model process. They still require a running host, network access, configured credentials where necessary, and their own supervisor. Public-source access respects allowlists, source permissions, robots restrictions and extraction limits.

Retention is configurable. A 90-day policy applies to eligible non-permanent knowledge/evaluation records; permanent source-type exceptions and collection limits must be reviewed in the deployment configuration. The system does not claim to crawl every DBP document or bypass restricted content.

To run the examiner from a separate computer:

```bash
python -m scripts.continuous_exam   --url https://watan-ai-akram.vercel.app   --output Output/Exam
```

Add `--continuous --interval 300` for a resumable periodic run. Reports distinguish **pass**, **review**, **fail**, and **error** screens. These are not factual-accuracy percentages. Keep reports containing private prompts out of public hosting. See [Continuous examination](https://github.com/Akramtaha98/WANTAN-AI/blob/codex/malaysian-multimodal-ui/docs/continuous-examination.md).

## Repository map

```text
WANTAN-AI/
├── api/                 # FastAPI engine + Vercel gateway/admin functions
├── frontend/            # React/Vite chatbot, public assets and UI tests
├── admin/               # Review Studio source and dataset-export logic
├── supabase/            # PostgreSQL migrations, RLS and review-job functions
├── deploy/              # Service supervision, activation, workers and configuration templates
├── warisan_pipeline/    # Crawling, cleaning, chunking and knowledge ingestion
├── evaluation/          # Versioned examiner questions and review rubrics
├── scripts/             # Training, export, evaluation and operations utilities
├── models/              # Model/adapter metadata; large weights stored separately
├── datasets/            # Dataset documentation and preparation artifacts
├── notebooks/           # Research experiments
├── tests/               # Backend, retrieval, policy, worker and admin regressions
├── docs/                # Architecture, operating guides and validation records
└── app/                 # Earlier backend/demo compatibility code
```

## Documentation

| Topic | Guide |
| --- | --- |
| Latest repair, limits and rollback | [Evidence and context repair](https://github.com/Akramtaha98/WANTAN-AI/blob/codex/malaysian-multimodal-ui/docs/release-repair-2026-10-23/README.md) |
| Deployment options | [deployment documentation](https://github.com/Akramtaha98/WANTAN-AI/blob/codex/malaysian-multimodal-ui/docs/deployment/README.md) |
| Admin setup and review workflow | [Review Studio setup](https://github.com/Akramtaha98/WANTAN-AI/blob/codex/malaysian-multimodal-ui/docs/admin-dashboard/README.md) |
| Feedback ingestion | [Feedback sync](https://github.com/Akramtaha98/WANTAN-AI/blob/codex/malaysian-multimodal-ui/docs/admin-dashboard/feedback-sync/README.md) |
| Continuous examination | [Continuous examination](https://github.com/Akramtaha98/WANTAN-AI/blob/codex/malaysian-multimodal-ui/docs/continuous-examination.md) |
| Memory, vLLM and GGUF trade-offs | [Memory and serving](https://github.com/Akramtaha98/WANTAN-AI/blob/codex/malaysian-multimodal-ui/docs/memory-and-serving.md) |
| Data provenance | [Datasets](https://github.com/Akramtaha98/WANTAN-AI/blob/codex/malaysian-multimodal-ui/datasets/README.md) |
| Model artifacts | [Models](https://github.com/Akramtaha98/WANTAN-AI/blob/codex/malaysian-multimodal-ui/models/README.md) |

## Security, data and licensing

Keep passwords, service-role keys, gateway tokens, databases, private documents, runtime logs and model weights out of Git. Supabase service-role credentials stay on the server; opening the admin page does not grant reviewer access. Refer to [SECURITY.md](.github/SECURITY.md) and [CONTRIBUTING.md](.github/CONTRIBUTING.md).

GGUF is a model format, not a package of the entire chatbot. Converting weights does not include the website, ChromaDB, crawler, feedback workflow or authentication, and does not automatically improve answer quality or concurrency.

Respect source permissions and model/dataset terms. No repository-wide software license has been declared; confirm redistribution rights with the maintainers. Synthetic training material, user feedback and development tests are not independent evidence of accuracy.
