# Gates: H200 ambiguity and output guards
OWNS: api/**, tests/**, docs/accuracy-guards/**
- [ ] G1: Ambiguous service questions clarify before cache, embedding, retrieval or model calls; explicit user context is handled conservatively.
  CHECK: /private/tmp/wantan-prod-venv/bin/python -m pytest -q tests/test_response_guards.py tests/test_production_backend.py tests/test_deployment_config.py tests/test_connection_monitor.py
  EXPECT: /passed/
- [ ] G2: Gateway, frontend and deployment regressions pass.
  CHECK: npm run verify && npm run verify:repository
  EXPECT: /Repository documentation, migration and deployment references verified/
- [ ] G3: H200 API activates without model/tunnel changes and live original failures pass through the current preview.
  EVIDENCE: Pending remote inspection, isolated candidate update, native checks and live requests.
