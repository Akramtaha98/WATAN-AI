# WATAN AI: contextualized, task-aligned, extractive RAG

The modules are implemented and connected to the candidate FastAPI backend. No new runtime dependency is required. This revision is not yet activated on H200; the last verified live application is grounded-v6 at 9a61a9e. The website's deployment protection has not been changed.

## Files and interfaces

| File | Interface / purpose |
|---|---|
| `api/query_contextualizer.py` | `async reformulate_query(chat_history: list[dict[str, object]], current_query: str, llm_client: ContextualizerClient) -> str`; raises `ContextualizationError` when a dependable rewrite is unavailable. `VLLMContextualizer` adapts existing async `VLLMClient.chat(models, messages, thinking)` to `complete(messages)`. |
| `api/system_prompts.py` | Versioned contextualization, intent alignment, strict evidence and completeness-verifier prompts; typed `TaskContract`; per-question `task_prompt()`. |
| `api/post_processor.py` | `validate_and_clean_response(response_text: str, retrieved_context: str) -> str`; rejects unsupported output via `ResponseValidationError`. Also provides task alignment, authoritative archive-answer extraction and selection of existing reviewed examples. |
| `api/intent_reranker.py` | `rerank_contexts(query, contexts)` ranks copies of evidence records using task content, topic overlap and keyword boosts. Administrative evidence must use HTTPS government/UKM domains. |
| `tests/test_rag_quality_v7.py` | Unit and actual-handler controls for contextualization, count/negation/entity preservation, authority policy, task coverage and strict evidence checks. |

## Actual request flow

```text
Normalize + sanitize history
  -> missing-service guard (clarify before retrieval)
  -> standalone contextualization (or clarification on failure)
  -> intent + context-sensitive cache key
  -> embed standalone query and retrieve candidates
  -> task-aware rerank/filter, then final_n selection
  -> task-aligned generation / reviewed example selection
  -> polishing
  -> model evidence + completeness verification
  -> deterministic evidence and task checks
  -> attach citations -> optional indexing/cache -> response
```

### 1. Contextualize BEFORE the vector retriever

`RagService.chat()` uses `requires_context()` and `_resolve_followup()` before cache lookup and `embedder.aencode()`. The original question remains the frontend question; `resolved_question` records the standalone query. An already-resolved service reference is not rewritten again.

Equivalent use with the existing vLLM client:

```python
from api.query_contextualizer import (
    reformulate_query, ContextualizationError, VLLMContextualizer,
)

try:
    standalone = await reformulate_query(
        history, question,
        VLLMContextualizer(self.llm, self.s.general_model),
    )
except ContextualizationError:
    return ChatResponse(
        answer="Sila nyatakan perkataan atau topik yang anda maksudkan.",
        intent="clarify", model_used="none", retrieval_source="none",
        insufficient_context=True, contexts=[], response_time_ms=0,
        conversation_id=req.conversation_id,
    )
```

Do not put contextualization after retrieval. Do not use assistant-generated services as confirmed user entities.

For the reported example, explicit user history naming `ialah` and `adalah` produces a standalone question retaining `dua contoh` and appending those two terms. Quoted terms or explicit comparison terms can resolve deterministically without a model call. Other rewrites require bounded, validated JSON from vLLM. Rewrites cannot introduce new vocabulary/entities, omit task constraints, change counts or drop explicit terms. Transport failure, timeout or malformed output requests clarification. Cancellation propagates.

### 2. Preserve the requested task during retrieval

`_retrieve_general()` fuses candidates before selecting `final_n`, then applies `rerank_contexts()`. Keyword boosts never replace raw cosine confidence; the confidence gate uses raw dense scores only from eligible selected evidence.

Administrative web fallback restricts search to `gov.my` and `ukm.my`, filters source URLs again, and requires actual task content in passage bodies. It does not fall back to unrestricted blogs when official evidence is missing. Document-definition paragraphs and title-only keyword matches are rejected. Multiple subtasks may be supported across different chunks.

This is a conservative default Malaysian source policy, not a universal agency registry. Extend the server-side policy for other jurisdictions; do not accept arbitrary allowed domains from the browser. Keyword ranking helps locate evidence but cannot establish its factual correctness, currency or applicability. Missing official evidence must produce abstention, not a guessed checklist.

### 3. Use intent and faithfulness prompts

`build_messages()` appends `task_prompt(question)` to generation prompts. The verifier also checks task completeness and rejects definitions as substitutes for document lists. Repair prompts use the same strict evidence constraints. Model instructions request complete source sentences/list items and prohibit external book titles, editions, fees, dates and other additions.

The rules are prompts, not proofs. The deterministic validator is an additional barrier independent of the model checker's approval.

### 4. Validate AFTER polishing and BEFORE citations/cache/indexing

`_validate_generated()` passes only checker-selected evidence to the validator:

```python
from api.post_processor import (
    authoritative_context, validate_and_clean_response,
    validate_task_alignment, ResponseValidationError,
)

try:
    answer = validate_and_clean_response(
        answer_body, authoritative_context(selected_passages)
    )
    validate_task_alignment(standalone_query, answer)
except ResponseValidationError:
    return dataclasses.replace(
        generated, answer=NOT_FOUND, insufficient=True,
        contexts=[], cacheable=False,
    )
```

The implementation compares complete normalized evidence units, not bag-of-words overlap or arbitrary substrings. It preserves proper-name case, negation and quantities. It rejects ungrounded or non-extractive statements instead of silently deleting sentences that could change the answer's meaning. Only empty Markdown artifacts are removed. Archive evidence excludes the user's `Soalan:` field and uses the recorded `Jawapan:` field. Source links are server-added after validation.

`INFORMATION_NOT_SPECIFIED` is the controlled Malay refusal `Maklumat ini tidak dinyatakan dalam sumber.` The current API normalizes final insufficiency into its existing NOT_FOUND response and flag. Never display specific requirements with that flag set. `PROMPT_VERSION=2026-10-16.grounded-v7` invalidates older answer-cache content on activation.

### 5. Exact example counts

For the reviewed `ialah/adalah` topic, the backend can select source examples verbatim. A request for two per term returns two per term, not four of one term. If three per term are requested but evidence provides only two, this path cannot fabricate the missing examples. General example creation remains subject to strict source support and model completeness verification.

## Running checks

```bash
python -m pytest -q tests/test_rag_quality_v7.py tests/test_response_guards.py tests/test_production_backend.py tests/test_deployment_config.py tests/test_connection_monitor.py
npm run verify
npm run verify:repository
```

CI includes the new test module. Use the existing candidate deployment environment; do not install test tooling into the vLLM runtime. The prior `apply_accuracy_patch.sh` pins v6 revision `9a61a9e`: running that old helper is NOT a v7 deployment. Activate this reviewed revision using the established API-only candidate procedure, preserving the existing private environment and model/data paths. Run native tests and the live regression set before promoting any production alias. This deliverable does not claim those native/live v7 checks have already happened.

## Limits and release status

Strict extractive validation intentionally rejects some correct paraphrases and novel examples. It checks lexical support/known structural defects; it cannot prove a source is true/current, resolve every ambiguous phrase, detect every truncated sentence, or guarantee semantic completeness. Administrative keyword checks and general model completeness checks need unseen-case evaluation. Retain the independent production release gates for stable hosting/routing, credential rotation, concurrent capacity, external monitoring and off-host restore. Public access instructions are in VERCEL.md; no settings were changed.
