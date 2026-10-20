# Gates: useful answers and live knowledge ingestion
OWNS: api/**, frontend/src/**, tests/**, warisan_pipeline/**, deploy/**
Scope: Diagnose screenshot questions, reduce false refusals without inventing facts, hide DBP URLs in the UI, and verify crawler-to-API ingestion.

- [x] G1: Screenshot questions receive relevant answers in live testing, while missing-service and fabricated-attribute controls remain safe.
  EVIDENCE: Public v8 endpoint: six targeted checks passed, including four screenshot questions and two negative controls. Lexical ambiguity and unverified derived forms receive qualified answers; no claim of universal accuracy. Saved language-v8-live-report.json.
- [x] G2: Frontend hides DBP URLs while preserving other source links and internal provenance.
  EVIDENCE: 29 frontend tests and build passed; DBP URLs removed from rendered Markdown, DBP source anchors, clipboard and translation input. Other source URLs remain clickable. Raw provenance retained.
- [x] G3: H200 crawler fetches Wikipedia and news/article sources and successful chunks reach the API knowledge collection.
  EVIDENCE: H200 read-only SQLite check: all 78 new Wikipedia chunks and 86 RSS chunks were persisted. API general collection 563 -> 727. Crawler/API/tunnel/model healthy; watchdog active. API is sole Chroma writer.
- [x] G4: Regression tests and deployment readiness pass; final report records limitations.
  EVIDENCE: H200 regression: 142 passed and 3 subtests passed. 29 gateway tests passed. Active prompt 2026-10-20.language-v8, API PID 2247764. Preview mix2tmz33 ready. Same-model review is a heuristic, not independent accuracy certification.
