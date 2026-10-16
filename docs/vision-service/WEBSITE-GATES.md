# Gates: website image activation
OWNS: api/main.py, api/vision.py, .github/workflows/production-checks.yml, docs/conversational-ui/INTEGRATION.md, frontend/src/lib/image-input.js, frontend/src/App.jsx, frontend/tests/image-input.test.js, tests/test_multimodal.py, deploy/activate_vision.sh, scripts/evaluate-images.py, docs/vision-service/**

- [x] G1: Small-image checks and existing backend, gateway and frontend regressions pass.
  CHECK: /private/tmp/wantan-prod-venv/bin/python -m pytest -q tests/test_multimodal.py tests/test_rag_quality_v7.py tests/test_response_guards.py tests/test_production_backend.py tests/test_deployment_config.py tests/test_connection_monitor.py tests/test_vision_service.py && npm run verify && bash -n deploy/activate_vision.sh && npm run verify:repository && echo WEBSITE_LOCAL_CHECKS_OK
  EXPECT: WEBSITE_LOCAL_CHECKS_OK
  EVIDENCE: website-checks-local.json; explicit local command exit 0 and success marker matched. 167 Python, 29 gateway and 29 frontend tests passed.
- [x] G2: Feature candidate activated on H200 with private vision credentials, healthy text model and passing native tests.
  EVIDENCE: native-activation.json: user-provided activation output confirms build multimodal-ui-3, API PID 1504481, 152 native tests and all six backend checks passed.
- [x] G3: Public preview accepts image questions, rejects tiny images and answers controlled Malay and Arabic document questions correctly.
  EVIDENCE: public-checks-final.json: six public integration checks passed with expected HTTP status and answer/flag checks; live-arabic-website.png records actual browser upload, correct Arabic answer and image-analysis label.
