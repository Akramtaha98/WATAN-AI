# WATAN AI repair validation — 23 October 2026

The repair is deployed on H200 and [the public WATAN website](https://watan-ai-akram.vercel.app/). The tested application commit is `32cb9235b0f2eaf40b1e36854547bf9fa90ce3c2`; the runtime build is `2026-10-23.evidence-repair-1`. All 19 deployed repair-source hashes match the tested source.

## Measured checks

- 463 backend regression tests passed against the serving dependencies in an isolated H200 staging directory. Three subtests also passed. The corpus-dependent sample-Chroma test was excluded because staging contains no corpus; live probes exercised the real deployment separately.
- 84 JavaScript/admin/frontend checks passed: 44 API, 9 admin/database, 31 frontend. Admin and frontend builds succeeded.
- All 10 targeted live repair screens met their declared checks. No operational fallbacks or HTTP 503 responses occurred in that run. Median response time was 1.063 seconds; maximum was 6.067 seconds. These are screening outcomes, not an accuracy percentage or a concurrency/load certification.
- Public health returned 200 on the repaired build. The published bundle contains the new temporary-service labels. Public correction and article probes returned 200 in 2.62 and 1.21 seconds. Admin HTML returned 200 and anonymous inbox access returned 401.
- The approved-feedback worker successfully exercised Supabase's claim RPC. Its process is alive with GPU visibility disabled. Existing vote ingestion remains alive; all 15 real tester reviews remain pending.
- The separate fixture published an approved correction through the worker into a private temporary store and retrieved it through the main chatbot service for exact and conservatively equivalent queries, including a standalone query with history. Pending/unverified or changed-entity cases did not override answers. No real tester review was approved, no production test correction was published, and no model training or generated-answer ingestion occurred.

## What the live probes demonstrated

The news passage returned Melaka and 40 teachers. The multi-error correction returned diambil, dihantar and kepada with the correct reviewed explanations. The short whiteboard correction returned “Siti diminta menulis di papan putih.” Exact phrase analysis used the source-reviewed [DBP article on kata pemeri](https://dewanbahasa.jendeladbp.my/2022/04/11/3186/) and distinguished the head from its modifier. Unverified dictionary attestation was qualified. Missing fees were not invented. Ambiguous services clarified promptly. Follow-up examples retained ialah/adalah. The Wikipedia comparison no longer admitted user sandbox/draft pages or the previously invented bibliography.

The current-news probe disclosed that matching dated evidence could not be verified. It did not substitute unrelated tourism stories. That is a source-coverage limitation, not a substantive news answer.

## Runtime and deployment evidence

The effective request/model budgets are 15/10 seconds. A cancelled synthetic slow request and a model-outage control returned explicitly retryable operational responses, not factual answers or missing-evidence refusals. The examiner treats them as operational errors. These controls demonstrate cancellation and response classification; they do not establish throughput under sustained peak traffic.

vLLM PID 3362249 and tunnel PID 2193400 were preserved. Final API PID was 1592506; approved-feedback worker PID was 1579788. GPU 0 used 0 MiB in the final runtime snapshot. Embeddings remained on CPU. Vision remained off. Other GPU workloads were preserved.

The first deployment preflight encountered existing macOS metadata files and rolled back successfully. Compilation was restricted to actual repair files. The final successful rollback snapshot is `/home/akramtaha/.warisan/releases/evidence-repair-20261023-113925`.

## Practical limits

This release is ready for further reviewer testing; it is not certified hallucination-free or universally production-ready. Regex bibliography filters and model evidence review are safeguards, not proofs of every claim. Open-ended technical comparisons and source reliability still need independent human review. Current-news coverage depends on reachable relevant publications with usable dates. No complete public approval-to-production workflow was exercised by approving a real tester record; local publication/pipeline integration, database job contracts and live worker RPC access were verified separately.

Approved corrections propagate on the worker's 10-second polling cycle plus processing time. Semantic matching is intentionally restricted to same-subject function/definition paraphrases, not arbitrary embedding-similar questions. DPO jobs prepare consented datasets; they do not train or release model weights.

Acceptance ledger: 7 met, 0 unmet, 0 abandoned repair gates. Raw live responses and non-secret runtime/public checks are retained in the local `artifacts/watan-repair-2026-10-23` directory.
