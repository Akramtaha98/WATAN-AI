# Gates: v7 evidence calibration
OWNS: .github/workflows/production-checks.yml, api/**, tests/test_rag_quality_v7.py, deploy/apply_accuracy_patch.sh, docs/v7-calibration/**
Scope: recover supported answers without weakening entity, attribute or official-source boundaries; activate and measure the live release.

- [x] G1: Calibration and adversarial regression tests pass.
  CHECK: /private/tmp/wantan-prod-venv/bin/python -m pytest -q tests/test_rag_quality_v7.py tests/test_response_guards.py tests/test_production_backend.py tests/test_deployment_config.py tests/test_connection_monitor.py && echo CALIBRATION_TESTS_OK
  EXPECT: CALIBRATION_TESTS_OK
  EVIDENCE: local-check.json; 126 tests passed; Bash syntax passed.
- [ ] G2: H200 native tests pass and a new supervised API process serves calibrated v7.
  EVIDENCE: pending
- [ ] G3: All four live vectors pass a source-reviewed evaluation, including the multi-turn grammar exchange.
  EVIDENCE: pending
