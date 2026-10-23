# Evidence, context, latency and approved-feedback repair

This release repairs input routing and source guards; it does not certify factual accuracy or make the model hallucination-free.

## Behavior

- Complete supplied passages and sentence-editing targets take precedence over history ambiguity. Genuine unresolved follow-ups still clarify.
- Named source/phrase questions retain source and construction constraints. A reviewed DBP article rule covers noun-phrase heads and modifiers; unrelated generic copula examples cannot replace it.
- News must match its topic, requested publisher and publication window. Dates come from publication metadata, never crawl time. Current-news retrieval can legitimately report that no matching dated evidence was available.
- Dictionary attestation requires an actual headword/definition, not a word appearing in a user's archive question or a rule about unverified forms.
- Synthetic bibliography and inline URLs are filtered. Generated source claims receive separate evidence checks. Supplied passages can still contain legitimate names, titles and dates.
- Old environment values cannot expand the API request budget above 15 seconds or the individual model transport timeout above 10 seconds. The total request cancellation covers model retries, retrieval and verification. Operational failure returns `service_status=temporary_unavailable`, `retryable=true`, no sources and no claim of missing evidence. The examiner counts it as an operational error even with HTTP 200; the frontend labels it and suppresses answer-rating controls.
- Approved corrections precede caches and model generation. The configured gateway also forwards common starter questions so local static answers cannot bypass approved corrections.

## Feedback deployment

The existing ingestion service continues copying votes to Supabase as pending reviews. A separate CPU-only `reviewworker` claims approved deployment jobs, checks evidence/reviewer provenance, and publishes owner-private atomic records. The API reads them on the next matching request. Polling is every 10 seconds plus network/processing time; this is not synchronous with the approval click.

Exact matches are supported. Conservative semantic matching equates function/definition question operators only when the remaining content, entities, numbers, negation and constraints remain identical. It refuses conflicting approvals or stores over 500 records for semantic scanning; exact lookup remains available. It does not broadly apply embedding-similar corrections across document categories.

DPO jobs export eligible consented negative pairs and a ready-for-training manifest. No training or automatic model-weight deployment occurs. No generated answer is added to ChromaDB. Real tester reviews are not approved by this repair.

## Deployment and rollback

`deploy/activate_evidence_repair.py STAGING_DIRECTORY` installs only its explicit file list, preserves unrelated checkout changes, saves source/configuration under `~/.warisan/releases`, and restarts the API/examiner plus the separate CPU worker. vLLM and tunnel process IDs must remain unchanged. Failures restore saved files/configuration and restart the previous API. Existing macOS metadata files are excluded from source compilation.

Manual recovery uses the deployment's `manifest.json` and private `candidate.env` backup. Stop `reviewworker`, restore only the manifest's files and saved environment, then restart the API/examiner through `deploy/warisan_ctl.sh`. Do not reset the entire deployed checkout or restart unrelated GPU workloads.

## Scope of evidence

Backend regression tests use the serving dependencies in an isolated H200 staging directory. The optional local-Chroma sample test is excluded there because the staging tree has no corpus. Live production probes separately exercise real retrieval. Open-ended answers still require independent human review; screening outcomes are never factual-accuracy percentages. See the accompanying validation report for measured results and limitations.
