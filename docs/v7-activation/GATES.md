# Gates: v7 live activation
OWNS: deploy/apply_accuracy_patch.sh, api/main.py, tests/test_production_backend.py, docs/v7-activation/**
Scope: activate v7 on H200, expose public preview and verify three live answer cases.

- [x] G1: Rollback-safe helper and runtime version reporting pass local regression tests.
  CHECK: /private/tmp/wantan-prod-venv/bin/python -m pytest -q tests/test_rag_quality_v7.py tests/test_response_guards.py tests/test_production_backend.py tests/test_deployment_config.py tests/test_connection_monitor.py && echo LOCAL_RELEASE_CHECKS_OK
  EXPECT: LOCAL_RELEASE_CHECKS_OK
  EVIDENCE: local-check.json; 109 passed, Bash syntax validated.
- [ ] G2: H200 runs v7 with measured API PID, native tests and unchanged vLLM/tunnel.
  EVIDENCE: live-results.json confirms ready v7 through the existing port forward. Native pytest/PID/operator transcript pending; gate remains unmet.
- [x] G3: Anonymous visitors can reach the preview without Vercel sign-in.
  EVIDENCE: protection.json; authenticated project PATCH then anonymous curl HTTP 200, no redirect.
- [ ] G4: Live follow-up, passport documents and evidence tests pass with reviewed source support.
  EVIDENCE: live-results.json and REPORT.md; one passes, two abstain. Gate FAILS.
