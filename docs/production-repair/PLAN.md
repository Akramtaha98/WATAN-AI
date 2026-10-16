# Production repair contract

Starting revision: d03ea5388495f8b025febb2086eb164d521d0155, hardening-steps-1-4. Work isolated on codex/production-hardening. Existing local finetune-pipeline and remote edits must be preserved.

Sequential work boundaries:
1. Backend: authoritative grammar evidence, topic filtering, standalone follow-ups, post-generation validation, bounded/authenticated requests, safe cache persistence/invalidation.
2. Website: shared proxy/health/error contract, complete translation or explicit unavailable result, clickable safe sources, conflict-safe browser history and honest metadata.
3. Operations: supported H200 startup/dependencies, durable crawler retry/version behavior, benchmark runner, deployment/rollback and explicit external prerequisites.
4. Integration: local tests/build, candidate on H200 reusing existing models/data safely, staging preview, live regression and bounded concurrency tests.

Contract: answer + model/adapter + sources[{title,url,excerpt,kind,score}] + retrieval_method + cached + insufficient_context + reasoning mode. All reference URLs must be http(s); grammar evidence must be authoritative and topical. Unsupported features must abstain explicitly. No silent synthetic fallback. No claims that self-verification alone proves factual accuracy.

External constraints: credential rotation is provider-owned; persistent host allocation, a stable domain/tunnel route, off-host backup destination and human language evaluation may require user action. Complete all independent repairs first; preserve these as unmet release gates if unavailable. No destructive data cleanup or broad GPU process termination.

Execution: solo sequential implementation with integration checks. Manual live gates use saved HTTP/UI evidence; local test commands will be inspected and run explicitly. Do not execute inherited ledger commands blindly.
