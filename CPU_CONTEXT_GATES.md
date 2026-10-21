# Gates: CPU retrieval and supplied-passage answers
OWNS: api/**, frontend/**, tests/**, deploy/**, docs/**
Scope: Move only API retrieval to CPU; preserve text model and unrelated jobs; add bounded supplied-passage comprehension and visible DBP citations; record actual regression and live outcomes.
- [x] G1: Supplied passage bypasses unrelated retrieval, preserves requested language, rejects unsupported details and embedded instructions, and stays out of cache/indexing.
  EVIDENCE: Final build 2026-10-21.cpu-reading-3: 11 live passage checks passed, HTTP 200. Unit tests verify bypass of embedding/cache/Chroma, unsupported claims/quotes, missing fees, Arabic and operational outage behavior. Model review is a risk reduction, not proof of universal faithfulness.
- [x] G2: Backend and web regression suites pass after the integration and DBP citations remain clickable with unsafe URLs blocked.
  EVIDENCE: Final H200 full backend suite: 274 passed, 3 subtests, 1 nonblocking warning; local: 273 passed, 1 DOCX dependency skip. Gateway/frontend: 61 passed, build successful. Browser AX state verified an actual clickable PRPM link and reading answer label; screenshots saved outside Git.
- [x] G3: H200 API runs on CPU, releases its GPU allocation, and text-model PID remains unchanged with rollback available.
  EVIDENCE: Final API PID 2586319 has RAG_DEVICE=cpu and RAG_USE_FP16=false; initial before/after GPU 0 39713 -> 36217 MiB, with no API PID in GPU process list. Model supervisor PID preserved at 2254377. Private rollback backups retained on H200.
- [x] G4: Fresh live exam and Malay/Arabic passage cases have saved actual responses, timings and honest release findings.
  EVIDENCE: Initial CPU build 1 full live exam 9272648b12e48b3f: 43 cases, pass 9/review 23/fail 11/error 0; timings saved. Final build 3 received the full native suite and 11 targeted live passage checks, not a silently relabelled 43-case run. Remaining quality blockers documented in docs/cpu-reading-2026-10-21.md.
