# Gates: live feedback inbox synchronization

OWNS: docs/admin-dashboard/feedback-sync/**, deploy/feedback_sync.py, deploy/feedback_sync.sh, deploy/configure_feedback_sync.py, tests/test_feedback_sync.py

Scope: Connect the existing H200 feedback store to the Supabase review inbox without assuming training consent or publishing unreviewed corrections.

- [x] S1: Import and worker regressions pass, including incremental import and no inferred consent
  CWD: ../../..
  CHECK: python3 -c "import unittest; result=unittest.TextTestRunner().run(unittest.defaultTestLoader.discover('tests', pattern='test_*feedback*.py')); print('FEEDBACK_SYNC_TESTS_PASS' if result.wasSuccessful() else 'FEEDBACK_SYNC_TESTS_FAILED'); raise SystemExit(0 if result.wasSuccessful() else 1)"
  EXPECT: FEEDBACK_SYNC_TESTS_PASS
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/akramtaha/Work/Project/Warisan/tmp/wantan-production-repair; path=cab1c64e0359/29 entries; EXPECT=matched; output-sha256=ab463a149edf844218abaf2781e4d5b14008980eebecddb5f82ef72e478ddae8; output-bytes=132

- [ ] S2: The active API feedback database and persistent sync process are verified on H200
  EVIDENCE: pending; authenticated H200 connection is required. Do not expose credentials or feedback contents in logs.

- [ ] S3: Stored tester votes appear as pending reviews in the authenticated live dashboard
  EVIDENCE: pending; Supabase server-side ingestion credential must be configured privately before sync can run.
