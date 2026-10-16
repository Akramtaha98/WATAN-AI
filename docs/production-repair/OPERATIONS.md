# H200 candidate deployment and rollback

The candidate must not overwrite the current checkout or run two Chroma PersistentClient processes against the same directory. Keep model serving on the existing authenticated loopback port. Stop only the old API before starting a candidate that shares its Chroma directory. Model weights and source data are preserved.

Candidate requirements:
- Python environment from `deploy/requirements-api.txt` and an already tested CUDA/vLLM environment.
- Private configuration outside Git with gateway/model credentials, absolute Chroma/cache/feedback paths, reviewed rules and KG paths.
- `REQUIRE_GATEWAY_TOKEN=true`, `ANSWER_VERIFICATION=true`, `WEB_AUTO_INDEX=false`, `SEMANTIC_CACHE_ENABLED=false`.
- A unique candidate cache path; changing prompt version invalidates old answers.
- Single API worker; readiness must confirm the intended adapter and DBP collection.

Before switching, record current API PID, executable/cwd, revision and environment-file path without printing secrets. Save a copy of the prior checkout and preserve uncommitted edits. Never stop the shared named tunnel or unrelated model jobs. Use only the API PID recorded by the service manager, verify its command/cwd, then terminate gracefully.

Validate `/api/health`, unauthorized rejection, cache-free regression questions, follow-up isolation, translation, and browser persistence. If candidate readiness or regressions fail, stop that API and restart the original API with its existing configuration. The immutable Vercel preview URL can be returned to its previous deployment for rollback; no production alias should move before acceptance.

## Durable operation still requires external setup

A quick tunnel and an OnDemand allocation are temporary. For launch, provision a stable route and a persistent allocation/service supervisor permitted by UKM. A user-space watchdog cannot survive allocation termination. The optional Compose configuration requires a tested `VLLM_IMAGE` digest; it has not been container-tested on this workstation.

Store encrypted/off-host backups in an approved destination. With the API/crawler stopped, copy the Chroma directory, crawler SQLite queue, feedback database and configuration using their supported backup methods. Restore into an isolated staging directory, verify document counts and sample retrieval, then test rollback. Do not copy a live Chroma directory and call that a proven backup. Credential rotation must be completed with the credential providers; code removal does not revoke old keys.

Human release review must assess unseen Malay questions and citations. Automated model checking can still make mistakes. Jawi remains unsupported. Translation is model-generated and needs independent evaluation. Do not advertise universal correctness or complete production readiness until these gates pass.

## Retention incident and verified recovery (2026-10-16)

During candidate activation, setting retention to zero exposed an existing bug: zero was interpreted as immediate expiry. The general collection dropped from 563 to 167 chunks. The DBP collection remained at 24,480 records. This was reported during the session.

The corrected retention manager disables cleanup for zero or negative values, including direct calls to its pruning method. With the API stopped, the recovery tool saved an offline snapshot and reinserted all 396 archived chunk IDs. It verified every archived ID and a final general count of 563. The snapshot is at `/home/akramtaha/.warisan/backups/before-archive-restore-20261016-035121`; proof is in `evidence/h200-archive-recovery.png`. Original archive files were retained. This additive recovery is not a substitute for an off-host disaster-recovery test.

## Older DBP source records

The original DBP corpus contains `DBP_KhidmatNasihat` provenance and stable record IDs, but lacks original article URLs. The candidate accepts that provenance only from the configured DBP collection. It labels generated PRPM search links as archive lookups, preserving the record ID and evidence excerpt. These links are not exact original-page citations. Recover original source URLs from the ingestion source before claiming full original-page traceability.
