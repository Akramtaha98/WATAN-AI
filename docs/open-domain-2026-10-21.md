# Open-domain Malay candidate

Historical baseline: `2026-10-21.open-domain-14`, prompt `2026-10-21.malay-v23`. It was activated with API PID 2854010 and 408 native tests passed. The later supplied-text release supersedes it; see [text-processing changes](text-processing/README.md). These results are not unrestricted factual-accuracy certification or DBP endorsement.

## Answer paths

1. Apply Malay-only input policy, service/entity clarification and supplied-passage handling.
2. Prefer reviewed language rules and official category-specific document extraction. Language answers include an explanation and illustrative examples. Illustrations are not represented as quotations from DBP.
3. For eligible retrieved general/DBP evidence, synthesize a Malay paraphrase and require supporting source/unit IDs from a server-owned catalogue. Resolve IDs to exact source text on the server; do not depend on the model copying quotation punctuation. Constrain the JSON schema and cap evidence selections before decoding. Check numeric membership; if a structurally valid answer adds an unsupported number, allow one fresh schema-constrained repair using the same fetched evidence and a validation notice. Recover whole passages containing the candidate numeric token when excerpt compaction omitted them, while keeping the same total character budget. A candidate token is only a retrieval hint, not evidence: nonexistent values are not inserted, and ownership, exact support and semantic review remain mandatory. Recheck the entire repaired answer, exact support and semantics; a repeat violation still fails. Never silently delete or authorize a fabricated fact. Bind the answer, query and selected contexts with an immutable fingerprint. Before synthesis and review, use the authenticated vLLM `/tokenize` endpoint to verify that the actual chat template plus reserved output fits the model window. Budget all evidence together at 10,000 characters, not 12,000 characters per source; bind proofs to the excerpts actually supplied. A separate model call checks semantic support, number ownership, conditions, task completion and reported claims versus established facts. Validate the fingerprint again at the output boundary.
4. On a web fallback, read up to three relevant public pages before synthesis. Preserve publisher restrictions by checking the actual hostname at DNS-label boundaries, including when a search provider returns results outside its requested sites. Retain both explicitly named subjects and the requested function/role in comparative searches. A high local cosine score must not prevent live retrieval when evidence fails the requested task. Resolve quoted Bernama titles through the publisher’s public search form when the external index returns a different article. Search snippets remain a fallback when full pages cannot be fetched.
5. If evidence cannot answer a stable general question, permit a reviewed answer from model knowledge, labelled **Pengetahuan umum · model**. This is not a source verification and is never presented as a DBP finding. Disable this fallback for evidence-only requests, administrative details, fees, bibliographic attributes, explicit source attribution, current facts and future events. Implicitly time-varying questions, including officeholders, exchange rates, commodity prices and forecasts, also require retrieval even when the user omits “terkini”. If suitable evidence remains unavailable, describe that specific limitation instead of returning the blanket DBP refusal.

All generated answers remain subject to Malay output checks and removal of inline URLs and reasoning tags. References are returned separately in source metadata. Semantic and general-knowledge outputs are not cached or inserted into ChromaDB. The independent crawler continues to ingest source documents under its existing policy; this patch does not train the model or ingest its answers.

## Module integration

- `api/source_reader.py`: allowlisted public publisher reader, robots checks, redirect validation and DNS-pinned TLS connections. Reject private or mixed-public/private DNS results, credentials, non-HTTPS URLs and nonstandard ports. No proxy, publisher credentials or user authorization headers are forwarded.
- `api/semantic_evidence.py`: schema-constrained synthesis, server-resolved supporting units, deterministic source/number guards, actual-token preflight, model semantic review and source-bound proof.
- `api/query_contextualizer.py`: distinguish a sentence supplied in the current question from genuine references to prior turns, including demonstratives such as “ayat itu”. Preserve the existing anchored follow-up behavior.
- `api/malay_style.py`: narrow classifier-copula and explicit-instrument rewrites for generated educational text. Preserve quoted/code examples and marked incorrect examples; leave strict administrative extracts untouched. Apply source-answer repairs before evidence review/fingerprint creation.
- `api/llm_json.py`: prefer constrained JSON decoding through the serving client while retaining injectable offline test clients.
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


## Release evidence

The unchanged 43-case development exam recorded the following automated outcomes:

| Build | Pass | Review | Fail | Error |
| --- | ---: | ---: | ---: | ---: |
| v5 | 11 | 27 | 5 | 0 |
| v10 | 11 | 32 | 0 | 0 |
| v11 | 11 | 31 | 1 | 0 |
| v12, serial | 11 | 30 | 2 | 0 |
| v14 | 11 | 31 | 1 | 0 |

The v14 failure was an unnecessary refusal on the Rukun Negara principles/date comparison. It remains an open broad answer-quality issue; the earlier green v10 run does not establish stable accuracy. The v14 category/passage controls passed 12/12, Malay/output controls 13/13, and open-domain controls 6/6. Three simultaneous requests passed while readiness remained healthy; this is not sustained-load capacity certification. An overlapping v12 test attempt hit the public rate limit and is retained separately, not scored as answer accuracy.

All original/intermediate/final raw responses remain outside Git under `artifacts/watan-open-domain-2026-10-21`. They are development screens used during debugging, not an unseen independent evaluation set or training material. No generated answer was inserted into ChromaDB or used for model training.

**Production quality remains open:** independent human review of the open-ended answers, linguistic editing (including copula usage), institutional claims against primary sources, sustained load, reboot/startup, backup restoration and operational recovery still require acceptance. The later text-processing release addresses supplied-text and grammar-choice defects, not every broader retrieval failure.
