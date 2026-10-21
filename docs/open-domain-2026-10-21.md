# Open-domain Malay candidate

Build: `2026-10-21.open-domain-6`; prompt: `2026-10-21.malay-v16`.
This local candidate is prepared for H200 activation; the last confirmed active build is `2026-10-21.open-domain-5` (prompt `2026-10-21.malay-v15`).

This is a release candidate, not a claim of unrestricted factual accuracy or DBP endorsement.

## Answer paths

1. Apply Malay-only input policy, service/entity clarification and supplied-passage handling.
2. Prefer reviewed language rules and official category-specific document extraction. Language answers include an explanation and illustrative examples. Illustrations are not represented as quotations from DBP.
3. For eligible retrieved general/DBP evidence, synthesize a Malay paraphrase and require exact supporting quotations mapped to server-owned source IDs. Check numeric membership and bind the answer, query and selected contexts with an immutable fingerprint. A separate model call checks semantic support, number ownership, conditions, task completion and reported claims versus established facts. Validate the fingerprint again at the output boundary.
4. On a web fallback, read up to three relevant public pages before synthesis. Preserve publisher restrictions by checking the actual hostname at DNS-label boundaries, including when a search provider returns results outside its requested sites. Search snippets remain a fallback when full pages cannot be fetched.
5. If evidence cannot answer a stable general question, permit a reviewed answer from model knowledge, labelled **Pengetahuan umum · model**. This is not a source verification and is never presented as a DBP finding. Disable this fallback for evidence-only requests, administrative details, fees, bibliographic attributes, explicit source attribution, current facts and future events. Implicitly time-varying questions, including officeholders, exchange rates, commodity prices and forecasts, also require retrieval even when the user omits “terkini”. If suitable evidence remains unavailable, describe that specific limitation instead of returning the blanket DBP refusal.

All generated answers remain subject to Malay output checks and removal of inline URLs and reasoning tags. References are returned separately in source metadata. Semantic and general-knowledge outputs are not cached or inserted into ChromaDB. The independent crawler continues to ingest source documents under its existing policy; this patch does not train the model or ingest its answers.

## Module integration

- `api/source_reader.py`: allowlisted public publisher reader, robots checks, redirect validation and DNS-pinned TLS connections. Reject private or mixed-public/private DNS results, credentials, non-HTTPS URLs and nonstandard ports. No proxy, publisher credentials or user authorization headers are forwarded.
- `api/semantic_evidence.py`: JSON synthesis, deterministic quotation/source/number guards, model semantic review, source-bound proof.
- `api/general_assistance.py`: stable-knowledge eligibility and two-call generation/review, distinct from sourced retrieval.
- `api/main.py`: attempt semantic synthesis before the previous cosine/lexical rejection, keep strict official-document handling, and use the labelled fallback only after retrieval fails.
- `api/chat.js` and `frontend/src/App.jsx`: retain evidence metadata and display the answer's actual origin.

## Bounds and limitations

Public fetches are limited to registered Malaysian government/UKM/DBP publishers, Malay Wikipedia and selected Malaysian news sites. This is not a crawler for every website or all DBP publications. Robots restrictions, inaccessible pages and publisher errors are respected. Each response is capped at 20 MB including gzip expansion; text extraction at 150,000 characters; synthesis receives selected excerpts. PDFs are limited to 500 pages and only the first 12 pages are extracted. A long document therefore has partial coverage, not a whole-volume guarantee. Per-reader caches are bounded and expire (documents after five minutes, robots after one hour).

Numeric membership alone cannot establish correct attribution. Generic steps and conditions, such as study planning or photosynthesis, are distinguished from official application requirements. The model semantic review is an additional screen using the same model, not an independent fact checker or a zero-hallucination guarantee. Source currency, corrections to news, medical/legal accuracy, and open-ended grammar still need independent human review. Reader timeouts bound individual requests; thread cancellation is not an operating-system process kill, so a native worker semaphore retains its slot until the fetch thread actually exits. Sustained-load behavior needs a separate staging test.

## Verification and operation

Run `python -m pytest -q tests` with the serving dependencies and `npm run verify`. Offline controls cover paraphrase acceptance, proof tampering, invented numbers and quotations, selected-source isolation, robots restrictions, private destinations, publisher boundaries, protected fallback requests, and distinct news article IDs.

Activate only after the H200 regression suite passes. Back up changed source files, restart only the API, confirm a new PID and the expected build/prompt, and verify the text-model and tunnel PIDs remain unchanged. Preserve the private environment and use the source backup for rollback. This deployment is a brief API restart; it is not zero downtime.

Live exam reports and controlled regression responses are saved outside the repository under `artifacts/watan-open-domain-2026-10-21`. Report `pass`, `review`, `fail`, and `error` as automated screening outcomes, never as a factual accuracy percentage. Keep the fixed benchmark unchanged and separate from training data. Operational launch gates including recovery, load and human acceptance still apply.


## Current release evidence

The active v5 candidate passed 371 H200 tests (plus three subtests, one deprecation warning). Its fixed 43-case live development exam recorded 11 pass, 27 review, five fail and zero service errors. Remaining failures concern historical synthesis, institutional source coverage, a specific Bernama numeric question, a DBP PDF summary, and temporary official-document unavailability. These findings prevent a production-readiness claim. The fixed benchmark has not been edited to hide failures.

The local v6 candidate reads full pages before snippet rejection, derives concise search terms without anti-fabrication instructions, accepts equivalent range endpoints while rejecting new years, and retries one transient official-source error. It still rejects access denials and unsupported administrative claims. Activation and a fresh live retest are pending an authenticated H200 connection.
