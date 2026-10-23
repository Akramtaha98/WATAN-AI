# H200 contract for the WaRiSAN platform adapter

Build `2026-10-23.h200-platform-1` adds measured token accounting to the existing
`POST /api/chat` response without changing its answer fields or prompt version.
This supports the server-side adapter in
[warisan_archi PR #106](https://github.com/airielazieq/warisan_archi/pull/106).

The optional response field `usage` contains `prompt_tokens`, `completion_tokens`,
`total_tokens`, `generations` and `measured`. A request-local collector sums all
vLLM completion attempts, including grounding checks, repairs and rejected drafts.
It resets between requests and isolates concurrent requests. A cached or
rule-based answer may legitimately report zero generations and zero tokens.
Transport loss, cancellation or invalid/missing model counters mark `measured`
false; consumers must never substitute estimated or zero usage for that case.
Health advertises `capabilities.token_usage: true` for contract discovery.

The platform must call the authenticated FastAPI origin with its private
`X-Gateway-Token`; it must not use the public frontend URL or raw vLLM port.
Platform authentication, thread ownership, quota enforcement and PostgreSQL
feedback remain in the monorepo. This change does not mirror platform feedback
into Supabase, train a model, or alter GPU placement.

Validation on 2026-10-23: the pre-existing API suite and new usage meter tests
passed in isolated H200 staging. A live check using the exact platform adapter
passed readiness, Malay punctuation, supplied-text summary and history-dependent
`ialah`/`adalah` examples. These are integration screens, not an accuracy score or
production certification. API activation preserved the running vLLM and tunnel
processes and retained the 15-second request budget.

Activation uses `deploy/activate_evidence_repair.py` from a tested staging tree.
It backs up changed files and private configuration and restores them if health
fails. Keep rollback backups and operational credentials outside Git. Configure
the sandbox host separately following the monorepo adapter documentation; a code
merge alone does not enable its opt-in H200 mode.
