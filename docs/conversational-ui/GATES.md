# Gates: Malaysian conversational UI and vision integration
OWNS: frontend/**, api/**, tests/**, deploy/apply_accuracy_patch.sh, deploy/requirements-api.txt, deploy/env.example, .github/workflows/production-checks.yml, docs/conversational-ui/**
Scope: implement responsive Malaysian chat design, bounded vision inputs, validated streaming delivery, timer and integration documentation.

- [x] G1: Image validation, privacy, model verification and existing RAG tests pass.
  CHECK: /private/tmp/wantan-prod-venv/bin/python -m pytest -q tests/test_multimodal.py tests/test_rag_quality_v7.py tests/test_response_guards.py tests/test_production_backend.py tests/test_deployment_config.py tests/test_connection_monitor.py && echo VISION_CHECKS_OK
  EXPECT: VISION_CHECKS_OK
  EVIDENCE: checks.json; successful local Python regression and vision checks.
- [x] G2: Gateway and frontend tests/build pass, including streamed event parsing and image routing.
  CHECK: npm run test:api && npm --prefix frontend run verify && echo UI_CHECKS_OK
  EXPECT: UI_CHECKS_OK
  EVIDENCE: checks.json; gateway/frontend tests and production build succeeded.
- [x] G3: Desktop/mobile, light/dark, composer and timer are visually checked with saved screenshots.
  EVIDENCE: screenshots/; desktop light/dark, 390x844 mobile light/dark, file chooser and removable preview, default image summary, real 0.2s timer and final SSE answer observed against labelled UI fixture. Viewport restored. Actual public frontend and live stream/error vectors verified; see REPORT.md and live-gateway.json.
- [x] G4: Integration documentation names exact setup steps and accurately reports live vision model/deployment limitations.
  EVIDENCE: INTEGRATION.md documents React/Vite files, exact private vision setup, optional model and GPU budget, deployment/tests, bounded streaming and unverified live vision accuracy.
