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
- [ ] G3: H200 API activates without model/tunnel changes and live original failures pass through the current preview.
  EVIDENCE: User confirmed remote 2242abe; computer input intermittent. Pinned API-only helper and exact user command prepared. Awaiting native output before any claim of activation or live verification.
