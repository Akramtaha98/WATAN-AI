# RAG quality v7 deliverables — 16 October 2026

The requested modules are implemented, typed and integrated with the existing asynchronous FastAPI/vLLM handler. A fourth helper separates retrieval ranking/source policy from prompts and output validation. No runtime dependencies were added.

## Changes

- Follow-ups: morphological `berikan` and dependent references are contextualized before cache/embedding/retrieval. Explicit user-topic comparisons can resolve without a model call, including quoted/unquoted ialah/adalah. Bounded JSON rewrites reject novel entities, changed counts, dropped task constraints, invalid anchors and malformed/failed/late model responses. Chained follow-ups keep the nearest standalone USER topic; assistant messages cannot establish service identity. Standalone definitions stay standalone. Unresolved inputs clarify; cancellation propagates.
- Task alignment: independent document, eligibility, procedure and example subtasks are added to generation/verifier prompts. Administrative ranking requires actual task content in bodies, not keyword-only titles or background definitions. Domain policy defaults to Malaysian government and UKM HTTPS sites, checked after retrieval as well as in web-search constraints. Multiple subtasks can use different chunks. Raw cosine confidence is not replaced by keyword/fused scores and reflects eligible selected evidence.
- Faithfulness: final selected evidence is checked after polishing. Complete normalized evidence units must support every factual output unit, with proper-name case, negation and qualifications preserved. Empty list artifacts are removed; unsupported/non-extractive claims reject the whole candidate instead of being silently deleted. Invented book editions fail even if the model verifier approves them. Archive Q&A extraction excludes every user question; only the server-owned reviewed grammar pack permits omission of its example label. Arbitrary document examples cannot become required documents by dropping `Contoh:` or adding an unsupported heading. Rejected output cannot be indexed/cached. Source IDs must be correctly typed and belong to actual candidates.
- Examples: existing reviewed grammar examples can be selected verbatim with exact per-term counts. New examples are not fabricated when the source lacks the requested count.
- Integration: api/main.py uses the modules and cache prompt version grounded-v7. CI includes the new tests. One older repair fixture now uses the exact evidence wording instead of a paraphrase, reflecting the explicitly stricter validator contract; its repair/recheck/source-filter assertions remain.
- Deployment instructions: VERCEL.md provides the requested dashboard steps, scope of disabling authentication and signed-out verification. The Vercel configuration was NOT changed.

## Verification

All checks explicitly executed in the recorded /bin/zsh workspace environment. Evidence/checks.json records exact commands, exit/match results, output hashes and byte counts, PATH hash/entry count, and derived test summaries. Raw successful logs are not persisted.

- Contextualization gate: 24 passed, 37 deselected.
- Intent/evidence/processor gate: 37 passed, 24 deselected.
- Full Python regression suite: 109 passed (61 new cases + 48 prior).
- Gateway: 23 passed. Frontend: 23 passed. Total distinct automated cases: 155.
- Frontend production build and repository checks passed.
- GitHub Production regression checks (38913568673) and Repository checks (38913568642) succeeded at functional revision 3475dab. The production workflow uses Python 3.12 / Node 22 and includes real isolated Chroma/SQLite recovery checks. See evidence/ci.json.
- Negative controls cover changed example counts, invented entities/years, malformed JSON/source IDs, unavailable/timeout/cancelled rewrite, dropped example operation, missing user context, lost negation/proper-name case/qualifiers, wrong archive questions, unsupported editions, definition-only administrative evidence, unofficial/lookalike sources, incomplete subtasks and invalid example quotas. Positive controls prove the reported follow-up reaches embeddings with the standalone topic and returns all four existing grammar examples, and that supported official document items pass the integrated handler.

Acceptance: G1–G4 met; 0 unmet, 0 abandoned within this deliverable scope. Gate-checker approval/command execution was not delegated to repository text; checks were inspected and run explicitly. Status-only parsing never executes checks.

## Material limits / deployment state

This is a tested code candidate, not a universal zero-hallucination guarantee. Strict extractive validation intentionally refuses correct paraphrases and novel examples. Keyword-based task checks are bounded heuristics; they do not prove semantic completeness for every request, source truth/currency or applicant applicability. Source-policy and independent held-out language evaluation remain necessary.

No v7 H200 activation or native/live v7 model test has been performed in this request. The last verified live H200 application is v6 at 9a61a9e. No production alias, deployment protection, tunnel, model weights, private credentials or corpus data was changed. The old rollout helper pins v6 and must not be mistaken for a v7 rollout. Follow the established isolated-candidate/API-only process with this reviewed revision, native tests and live retests before production promotion. Existing persistent-hosting, stable-routing, credential-revocation, capacity/external-monitoring and off-host recovery release handoffs still apply.

Walkthrough: INTEGRATION.md. Public-access instructions: VERCEL.md.
