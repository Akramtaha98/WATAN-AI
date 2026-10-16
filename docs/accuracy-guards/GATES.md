# Gates: H200 ambiguity and output guards
OWNS: api/**, tests/**, docs/accuracy-guards/**
- [x] G1: Ambiguous service questions clarify before cache, embedding, retrieval or model calls; explicit user context is handled conservatively.
  CHECK: /private/tmp/wantan-prod-venv/bin/python -m pytest -q tests/test_response_guards.py tests/test_production_backend.py tests/test_deployment_config.py tests/test_connection_monitor.py
  EXPECT: /passed/
  EVIDENCE: Explicit local execution exited zero; 48 passed, including 17 new guard checks.
- [x] G2: Gateway, frontend and deployment regressions pass.
  CHECK: npm run verify && npm run verify:repository
  EXPECT: /Repository documentation, migration and deployment references verified/
  EVIDENCE: Explicit local execution exited zero; 23 gateway and 23 frontend checks plus build passed; repository verification succeeded.
- [x] G3: H200 API activates without model/tunnel changes and live original failures pass through the current preview.
  EVIDENCE: User executed corrected helper: native 48 tests passed and API ready on 9a61a9e / grounded-v6. Existing preview passed six targeted live cases; browser shows the exact clarification, no links. Actual unauthenticated backend request rejected HTTP 401. API-only helper preserved model/tunnel configuration; see REPORT.md and evidence/.
