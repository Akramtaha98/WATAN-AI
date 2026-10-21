# Isolated supplied-text processing

Build `2026-10-22.text-processing-3`, prompt `2026-10-22.text-v3`.

The short whiteboard exercise was mistakenly sent to the whole-sentence editor. Explicit single or numbered alternatives now use the relevant reviewed grammar rule before sentence editing. The surface rule distinguishes the supported expression from general location usage; it does not declare every use of `di` wrong. A fragment such as `para bilah` is reported as ambiguous rather than silently changed to `pada bilah`.

Explicit correction, rephrasing and translation requests with supplied text use `api/text_processing.py` before the normal RAG route. No history, cache or retrieved source is supplied. Text is data, including any instructions quoted inside it. Preserve names, numbers, negation, conditions, uncertainty and attribution. A model generates schema-constrained output; deterministic checks reject added numerical values, invalid ambiguity fragments and reasoning tags; a separate source-faithfulness review must pass before serving the result. Known orthographic joins are applied for Malay correction. Quoted language forms/examples are masked with server-owned identifiers during translation and restored verbatim before review; ordinary reported speech is translated normally. Changed/dropped identifiers are rejected. No generated text is indexed or used for training.

Examples:

- `Betulkan ayat: Ali di minta membawa buku ke pada guru.`
- `Tulis semula: Ali tiba pada hari Isnin.`
- `Terjemahkan ke bahasa Inggeris: Ali tidak hadir pada hari Isnin.`
- `Translate to Malay: الطالب لم يحضر يوم الاثنين.`

For translation, the target must be explicit in chat. `/api/translate` accepts `{text, target_language}` with `ms`, `en` or `ar`; its existing “Translate to English” client defaults to `en`. Supported source text is limited to 4,000 characters. The model receives at most 2,048 completion tokens after an actual-token preflight against its existing context window. Incomplete, rejected or timed-out output returns an operational error, never a fabricated fallback. Ambiguity notes identify exact source fragments without guessing. A transform does not verify whether the source itself is true in the outside world.

The website labels transformed text separately from retrieval and enables the English translation button only when the backend advertises that capability. Processing and connection statuses are English. User-facing Malay answers retain their Malay content; explicit translations use the requested target language. Ordinary non-Malay open-domain questions remain under the existing conversational policy.

These checks reduce errors; the same model's review is not independent human verification and cannot establish an absolute zero-hallucination guarantee. The broader production evaluation still needs independent linguistic/factual review and operational staging acceptance. See `GATES.md` and the local release artifacts for measured activation/test results.

Reviewed grammar references: [DBP advice on writing on a whiteboard](https://prpm.dbp.gov.my/Cari1.aspx?d=175768&keyword=papan+putih), [DBP definition of menampal](https://prpm.dbp.gov.my/Cari1?d=206468&keyword=menampal). Source links remain outside the chatbot answer body.

## Measured release result

Activated on H200 with API PID **3069991**; model supervisor **2254377** and tunnel **2193400** were preserved. **440 H200 tests** passed (three subtests, one benign deprecation warning); local **439 passed**, one skipped; gateway **36 passed**, frontend **30 passed** plus its production build. Seventeen relevant deployed source hashes match the tested local code. Twelve public functional checks passed, including both screenshot questions, source isolation, number/negation preservation, ambiguity, quote fidelity and the unverified-fee control. Browser verification also exercised the English translation button.

Preview: [WATAN AI text-processing candidate](https://warisanproject-7xf9gmi75-akramtaha98s-projects.vercel.app/). Local raw results and screenshots: `artifacts/watan-text-processing-2026-10-22`. The first literal negative-control screen expected one refusal wording too narrowly; the original 10/11 report is retained. The final screen accepts either documented refusal while still requiring abstention and rejecting an asserted fee.

The browser exposed an initial whiteboard-to-blackboard mistranslation; quote binding now preserves the literal Malay example before translation review. A rejected intermediate review and its repair are retained. This release is not a zero-error or unrestricted production-readiness certificate: the broad Rukun Negara retrieval issue and formal Malay editorial review remain open, as do load/recovery staging checks.
