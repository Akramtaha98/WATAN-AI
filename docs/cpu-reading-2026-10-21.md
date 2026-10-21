# CPU retrieval and passage comprehension — 21 October 2026

The H200 API retrieval encoder was moved from CUDA/FP16 to CPU/FP32 in its private persistent configuration:

```dotenv
RAG_DEVICE=cpu
RAG_USE_FP16=false
```

The text LLM remains in vLLM on GPU 0. No model weights, context budget, tunnel or unrelated GPU jobs were changed. The initial controlled API-only restart released 3,496 MiB (about 3.4 GiB) of GPU 0 allocation: 39,713 MiB before versus 36,217 MiB after. The vLLM supervisor PID remained 2254377. A private configuration/code backup was created on H200 before activation; it is not committed. Do not print its environment file.

## Supplied-passage questions

The website accepts a clearly delimited question, for example:

```text
Petikan: Untuk meminjam buku, pelajar perlu membawa kad pelajar yang masih sah.
Soalan: Apakah yang perlu dibawa?
```

Arabic `النص: ... السؤال: ...`, quoted passages followed by a question, question-first labelled passages, and explicit `Ringkaskan petikan berikut: ...` / `لخص النص التالي: ...` summaries are supported. API clients can also send a separate `context` string up to 12,000 characters with the existing question (up to 2,000 characters). This does not enlarge the model context window; oversized/token-heavy input can still exceed serving capacity.

The reading handler runs before service-ambiguity checks and vector retrieval. It uses supplied text as evidence for that reading task, not as externally verified official truth. Instructions embedded in passages remain untrusted data. It validates exact supporting quotes, checks numeric claims and asks a separate semantic support question, allowing supported paraphrases, translations and labelled inferences. These checks reduce risk; they do not prove zero hallucinations. Unsupported outputs are not silently stripped into a different meaning. Model outages remain operational errors rather than being presented as missing facts.

No passage or answer is cached, automatically inserted in ChromaDB or used for training by this path. Existing browser history/feedback retention is unchanged. Reading answers are labelled `Analisis petikan anda`, without claiming a DBP lookup or web search. DBP links in grounded answers and source panels are clickable again; unsafe URL schemes and model-supplied image loading remain blocked.

## Verification scope

The CPU migration was followed by the complete existing 43-case public development exam plus controlled Malay/Arabic, provided-news, provided-administrative, missing-fee and embedded-instruction cases. Raw responses and performance observations are stored outside Git under `artifacts/watan-cpu-2026-10-21/`. Local regression results and the native H200 test results are included there. The subsequent parser/outage-hardening build is identified separately in the final findings; results must not be silently attributed to a different build.

Passing a small supplied-passage suite is not a production accuracy certification. Existing unnecessary refusals on external-source questions and incomplete grammar corrections require further repair and independent expert review. The CPU move does not itself solve those defects or establish concurrent-user capacity.

## Measured results

- Initial CPU build `2026-10-21.cpu-reading-1`: full 43-case public exam completed with 9 automatic passes, 23 requiring expert review, 11 failed screens and zero service errors. HTTP 200 latency median 2.607 s, observed p95 8.895 s, maximum 11.621 s (one client, not a capacity test).
- Pre-migration comparison on the same fixed suite: 9 passes, 24 reviews, 10 failed screens; median 3.717 s and p95 8.21 s. The extra failed screen was an incomplete grammar correction retaining `di minta`. Model generation is not deterministic and these observations do not isolate a causal CPU-versus-GPU accuracy effect. The additional failure is not hidden or counted as a pass.
- Build `2026-10-21.cpu-reading-3` adds complete explicit passage formats, short-source handling and correct operational errors on LLM outage. Complete H200 backend suite: 274 passed, three subtests, one nonblocking anyio warning. Local suite: 273 passed, one DOCX-dependency skip, three subtests and one warning. Web/gateway: 61 passed and production build succeeded.
- The full 43-case report belongs to initial CPU build 1. Final build 3 has the native regressions and a separate supplied-passage live suite; this is not represented as a new full 43-case run on build 3.

Current public preview: https://warisanproject-2gcpm9366-akramtaha98s-projects.vercel.app/

Remaining release blockers include external-source refusals, the Arabic grammar explanation without supplied text, sentence-ambiguity analysis and incomplete multi-error corrections. Do not infer production readiness from successful service or unit checks. The new path addresses supplied text, not absent external evidence.

Final build 3 supplied-passage retest: **11/11 controlled checks passed**, all HTTP 200, including Malay/Arabic comprehension and summaries, supplied administrative text, missing-fee refusal, embedded-instruction handling, logical inference, short text and numeric-only text. This is a bounded functional check, not universal factual accuracy. The raw response log records build 3 explicitly.
