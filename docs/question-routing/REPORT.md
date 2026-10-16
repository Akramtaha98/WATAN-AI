# Question routing and WATAN AI redesign

## Behavior

The gateway now distinguishes reviewed direct answers from retrieval-backed answers. A deliberately small, exact-match rule pack handles greetings, thanks and common punctuation/spelling questions without a model or retrieval request. These answers contain no citation links and explicitly report `answer_mode=direct`, `search_performed=false`, `retrieval_method=reviewed-rule`. Rule summaries come from the existing reviewed api/grounding.py pack; this is not a new model trained to judge all question difficulty.

Explicit reference requests, forced deep mode, conversation context, compound questions and unknown inputs retain the grounded H200 backend. Unknown does not mean difficult: conservative retrieval is used when no reviewed direct answer exists. They show research labels and real references when available. Backend clarification/unsupported responses with no retrieval are not labelled as having searched. Retrieval can use the DBP corpus; it is not necessarily a live internet search. No new backend model/data settings or secrets were changed.

## Interface

Rebranded visible UI to WATAN AI; created a restrained navy/slate workspace with direct-answer and research question panels, distinct examples, a pre-send route indicator, a manual deep-research override, responsive cards, light/dark themes and retained history/translation/feedback. References remain clickable on research answers. Simple reviewed answers have no source panel. Legacy stored messages without new routing metadata retain their evidence rather than silently losing it.

## Verification

- 23 gateway tests and 23 frontend tests passed, plus production build. Tests prove the direct branch does not call fetch and research/context/unknown questions cannot take that shortcut.
- 31 backend/deployment/monitor tests and repository verification passed.
- First preview browser: punctuation question gave reviewed direct answer, zero links and `Tanpa carian`; requested grammar comparison returned H200 answer with DBP link and `Carian bersumber`. Composer predicted research before sending. Desktop two-column and narrow stacked layout inspected.
- Final preview and screenshots recorded below after deployment.

This change does not resolve the independent production-release handoffs in ../production-repair/OPERATIONS.md. The existing temporary H200 tunnel remains; no production alias was moved.

Final protected preview: https://warisanproject-fivfol65x-akramtaha98s-projects.vercel.app
Deployment: dpl_DsNypxoUqQWHjMTy8KHH5EkssFpD (READY). Final browser repeated both paths: direct answer zero links; researched comparison one DBP link. Snapshots in evidence/direct-answer.txt and research-answer.txt. Screenshots show desktop light theme and narrow dark theme; temporary desktop viewport was reset. Three scoped acceptance gates met. Independent production-release gates remain unchanged.
