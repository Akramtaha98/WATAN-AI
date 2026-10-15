# WANTAN AI repair handoff · 16 October 2026

**Status: tested staging candidate, not approved for public production.** No production alias was moved. The original H200 checkout, model server, named tunnel and existing local edits were preserved.

## Review and staging

- Draft review: https://github.com/Akramtaha98/WANTAN-AI/pull/3
- Protected preview: https://warisanproject-4drw4o8cd-akramtaha98s-projects.vercel.app
- Frontend/backend source branch: `codex/production-hardening`; frontend preview built from `90e1aae`.
- Last confirmed active H200 candidate: `2572bef`, `/home/akramtaha/wantan-production-candidate`.
- Newer supervisor-switch and DBP archive-provenance repairs are committed but **not yet confirmed active on H200**. The Mac locked before the final activation; remote terminal access requires the user to unlock it.

The new frontend is compatible with the running backend. Archive records may still abstain until the backend provenance fix is activated. Do not mistake the final preview's successful health check for proof that every branch change is running remotely.

## Repairs delivered

1. Website requests preserve bounded conversation history, reasoning selection and conversation identity. Sources, actual model and cache status use one mapped response contract.
2. H200 grammar retrieval filters evidence, supplements the corpus with reviewed DBP rules and validates the final answer after polishing. Verifier failure abstains. General web content cannot silently replace authoritative grammar evidence.
3. Older DBP records retain archive provenance and IDs. The latest patch labels generated PRPM search URLs as lookups rather than original article pages. Original-page traceability still needs source metadata recovery.
4. Authentication defaults closed; timing-safe shared-secret checks, usage limits and bounded typed inputs protect chat, translation and feedback. Model serving remains on loopback. This is not a complete penetration test; chunked-body hard limits and distributed rate limiting were not validated.
5. Cache restoration preserves original age, sparse slots and clear/save behavior. History/model/prompt/evidence changes prevent unsafe reuse. Semantic reuse and automatic web indexing remain disabled in staging.
6. Browser history merges per-message records across tabs; deletion tombstones prevent stale resurrection. Storage errors are visible. Long-term storage quota/garbage collection is not an unlimited-history guarantee.
7. Translation uses the actual model or reports unavailable. Feedback persists for human review and is not represented as automatic training. Jawi is explicitly unsupported.
8. Crawler discovery queues persist RSS payloads and Wikipedia revisions. Failed ingestion does not acknowledge completion; document replacement waits for successful new chunks. Live crawler ingestion remains disabled pending integration acceptance.
9. Native activation scopes changes to the known API, with rollback instructions and an API-only watchdog. Container entrypoint/dependencies point to the current API. Reorganized main and modern README are retained.

## Verification

| Check | Observed result | Limit |
|---|---|---|
| Python backend/deployment regressions | 16 passed | Uses lightweight doubles for model/Chroma integration; one local library deprecation warning |
| Gateway suite | 20 passed | Includes explicit legacy/demo tests; deployed production proxy is separately exercised |
| Interface suite | 19 passed | Includes stale-tab merge/delete regression |
| Frontend build and repository checks | Passed | No GPU/container build |
| GitHub production and repository workflows | Passed at `90e1aae` | Later documentation-only updates have their own checks |
| Final protected preview health and browser | HTTP 200, `warisan3`, DBP collection, 24,480 records; kerjasama answer displayed correctly | Backend still last confirmed `2572bef`; evidence/final-preview.png |
| Direct unauthenticated API request | HTTP 401 | Not a comprehensive security audit |
| Live bounded batch, two requests concurrently | Six chat cases behaved as expected; blank input 422; feedback 201 | Not a capacity benchmark |
| Actual browser multi-tab race | Completed answer survived another tab writing and a reload | Saved screenshots/text in evidence |
| Native cache-free evaluator | 10/10 HTTP responses recorded | HTTP success is not factual correctness; independent review required |

Live checked topics include prefix/preposition spacing, multiple spelling corrections, ialah/adalah follow-ups, plural/sentence correction, kerjasama, justeru, a proverb, full English translation, abstention on unpublished information and unsupported Jawi. The unseen `urus setia` case still abstained under the running older backend. That failure led to the provenance fix; its remote retest is pending.

Evidence is retained in `evidence/`, including failed intermediate cases. Tests are targeted regressions, not proof that all answers are correct. Existing curated fixtures are not a blind evaluation set.

## Data incident and recovery

Setting zero retention during activation exposed a bug that treated zero as immediate expiry. The general collection fell from 563 to 167 chunks. All 396 affected IDs were found in the archive and restored with the API stopped, after saving an offline snapshot. The recovery tool verified all IDs and the count returned to 563; DBP stayed at 24,480. Zero/negative retention now disables pruning, with regression coverage. See [operations](OPERATIONS.md) and `evidence/h200-archive-recovery.png`. This was additive local recovery, not an off-host disaster-recovery exercise.

## Required next actions

1. Unlock the Mac and retain VS Code's H200 terminal access. Fetch the repair branch into the isolated candidate, inspect the revision, and run the updated activation script **without** the archive-restoration flag. Verify health and general/DBP counts; retest unseen archive questions and the UI archive label. Check controlled API watchdog recovery.
2. Provision a persistent UKM allocation/service and stable authenticated route. The quick tunnel and user-space watchdog do not survive allocation termination. Configure production website environment only after staging acceptance.
3. Rotate previously exposed provider credentials privately and verify revocation. Removal from code is not rotation.
4. Run crawler failure/restart/document-replacement integration against a disposable real Chroma collection; then enable it deliberately. Build/test the chosen GPU container image if using containers.
5. Restore an encrypted off-host backup into isolated staging; test rollback and dependency outage behavior. Add operator alerts and complete a measured capacity test with defined traffic/latency targets.
6. Obtain independent DBP/Malay review of a fixed unseen benchmark, including archive citations and English translation. Compare base/v2/v3 with identical retrieval and caching disabled. Decide the supported feature boundary before advertising Jawi or universal coverage.

The remaining steps are release requirements, not optional polish. Do not merge or promote solely because automated tests are green.

Acceptance ledger: **4 met, 0 pending, 3 abandoned as explicit handoffs** (`G4`, `G5`, `G7`). Abandonment means unmet release requirements, not successful completion. Ledger lint passed with two expected manual-evidence warnings.
