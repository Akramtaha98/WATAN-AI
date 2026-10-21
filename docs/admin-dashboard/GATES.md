# Gates: verified feedback administration

OWNS: admin/**, supabase/**, api/admin.js, api/_lib/admin-service.js, api/verified_feedback.py, deploy/feedback_worker.py, deploy/import_feedback.py, frontend/public/admin.html, scripts/build-admin.mjs, tests/admin/**, api/tests/admin.test.js, tests/test_verified_feedback.py, tests/test_admin_backend_integration.py, docs/admin-dashboard/**, package.json, package-lock.json, vercel.json, frontend/src/App.jsx, frontend/src/conversational.css, api/main.py

Scope: Deliver a standalone dashboard, authenticated review API, transactional Supabase schema, deterministic correction worker, DPO export, integration instructions and verified preview. External Supabase provisioning and H200 service activation require operator configuration and are not represented as completed deployment.

- [x] G1: PostgreSQL migration enforces administrator authorization, evidence gates and atomic review/job transitions
  CWD: ../..
  CHECK: node --test tests/admin/database.test.mjs
  EXPECT: # fail 0
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/akramtaha/Work/Project/Warisan/tmp/wantan-production-repair; path=cab1c64e0359/29 entries; EXPECT=matched; output-sha256=87e9b3c9f6e43f03a16b99a7a6b2dd64bd8bc1f0ee2424c367c958510b203fb5; output-bytes=1467

- [x] G2: Admin HTTP boundary and DPO exporter reject unauthorized or invalid input
  CWD: ../..
  CHECK: node --test api/tests/admin.test.js tests/admin/exporter.test.mjs
  EXPECT: # fail 0
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/akramtaha/Work/Project/Warisan/tmp/wantan-production-repair; path=cab1c64e0359/29 entries; EXPECT=matched; output-sha256=a90dd1846a4191152102f42c505e122894195afb8501ad89d3685161045b5002; output-bytes=2174

- [x] G3: Verified correction reader and worker preserve exact query scope and approved provenance
  CWD: ../..
  CHECK: /usr/local/bin/python3 -m unittest discover -s tests -p test_verified_feedback.py
  EXPECT: /\nOK\s*$/
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/akramtaha/Work/Project/Warisan/tmp/wantan-production-repair; path=cab1c64e0359/29 entries; EXPECT=matched; output-sha256=d1a3bdcaa925bbf92cc120237c5ab1078f911832e5f3bbdd16fd82aab85d59fa; output-bytes=104

- [x] G4: Existing gateway and frontend checks and standalone dashboard build succeed
  CWD: ../..
  CHECK: npm run verify
  EXPECT: built in
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/akramtaha/Work/Project/Warisan/tmp/wantan-production-repair; path=cab1c64e0359/29 entries; EXPECT=matched; output-sha256=817a82108a548b561d41d58b92d7ba3d37f7550f0381b63cd2cf12afca425eef; output-bytes=18025

- [x] G5: Browser verifies responsive inbox, review modal, approval, rejection and dataset export using clearly labelled synthetic demo data
  EVIDENCE: Manual browser review on release preview bmaqo0tk6; synthetic approval, rejection, evidence guard, category filter and RAG/DPO queue verified. JSONL download from i9hunhaez parsed as one distinct preference pair; exporter unchanged in release. Responsive screenshots at 1280x900 and 390x844 and verification.json saved in workspace artifacts/watan-admin-2026-10-22. Live unauthenticated admin API returned HTTP 401. Real Supabase/H200 activation is an explicit operator prerequisite, not a claimed result.

- [x] G6: API integration respects exact-query patches, passage isolation and existing answer/feedback behavior
  CWD: ../..
  CHECK: PYTHONPATH=/tmp/watan-policy-deps /usr/local/bin/python3 -m pytest -q tests/test_admin_backend_integration.py tests/test_production_backend.py tests/test_response_guards.py tests/test_rag_quality_v7.py tests/test_preferences_retention.py
  EXPECT: passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/akramtaha/Work/Project/Warisan/tmp/wantan-production-repair; path=cab1c64e0359/29 entries; EXPECT=matched; output-sha256=fadbb3e013b65cb0a9be068eb1220a724f718708b8677603421a110c10ed4f8e; output-bytes=758
