# Gates: DBP coverage and lower memory
OWNS: api/**, warisan_pipeline/**, tests/**, deploy/**
Scope: Repair typo-sensitive multipart answers, formalize language style, expand auditable public DBP ingestion and reduce measured H200 memory without changing the text model.

- [x] G1: Exact screenshot wording gets an answer identifying the typo and addressing all three parts; negative controls remain safe.
  EVIDENCE: Exact screenshot wording with para bilah passed the public six-case retest: explicit typo assumption, all three parts answered, missing-service and invented-edition controls remain safe. Artifact dbp-memory-live-report.json.
- [x] G2: Public DBP documents can be discovered, parsed and persisted with provenance and retry/coverage status, without overwriting original DBP archives.
  EVIDENCE: Native PDF/DOCX parsing and filtered-retrieval tests passed on H200. All 549 chunks of a real public DBP PDF persisted in Chroma. Sitemap inventory: 1,402 pending, 13 blocked, 36 needing review at audit. DBP-Inbox ready but no user files supplied. Flipbook-wrapper chunks withdrawn through API-only ingestion. Coverage is ongoing, not complete.
- [x] G3: Measured GPU 0 VRAM falls while the same text model, API and crawler stay healthy and live answers pass.
  EVIDENCE: GPU 0 used memory measured 53,585 MiB before and 38,689 MiB after under ingestion load: 14,896 MiB reduction, same Qwen3-14B and adapters and 8,192-token context. vLLM/API/tunnel/crawler healthy; GPU 3 allocation unchanged.
- [x] G4: New regressions, style and deployment checks pass, and coverage limitations are reported.
  EVIDENCE: H200 production-dependency suite: 161 passed, three subtests passed, one dependency deprecation warning. Native Chroma recovery and scoped withdrawal smoke passed. Existing public preview uses updated backend. Model knowledge remains fallible and is not an official DBP ruling.
