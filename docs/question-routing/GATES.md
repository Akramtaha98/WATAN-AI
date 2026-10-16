# Gates: question routing and professional interface
OWNS: api/**, frontend/**, docs/question-routing/**
- [x] G1: Only bounded reviewed questions bypass retrieval; research requests, context, compound questions and unknown inputs retain retrieval.
  CHECK: npm run verify
  EXPECT: /built in/
  EVIDENCE: Explicit execution exited zero: 23 gateway and 23 frontend tests passed, Vite build succeeded; evidence/verification.txt.
- [x] G2: Redesigned preview separates direct questions and research with truthful labels and research-only references.
  EVIDENCE: Final deployment dpl_DsNypxoUqQWHjMTy8KHH5EkssFpD: simple answer has zero links and Tanpa carian; researched comparison has one DBP link and Carian bersumber. Desktop light and narrow dark screenshots saved; route preview inspected before submission.
- [x] G3: Existing backend and repository checks pass.
  CHECK: npm run verify:repository && /private/tmp/wantan-prod-venv/bin/python -m pytest -q tests/test_connection_monitor.py tests/test_production_backend.py tests/test_deployment_config.py
  EXPECT: /31 passed/
  EVIDENCE: Explicit local execution exited zero: repository verified and 31 Python tests passed.
