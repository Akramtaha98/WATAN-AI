# Gates: live feedback inbox synchronization

OWNS: docs/admin-dashboard/feedback-sync/**, deploy/feedback_sync.py, deploy/feedback_sync.sh, deploy/configure_feedback_sync.py, tests/test_feedback_sync.py

Scope: Connect the existing H200 feedback store to the Supabase review inbox without assuming training consent or publishing unreviewed corrections.

- [x] S1: Import and worker regressions pass, including incremental import and no inferred consent
  CWD: ../../..
  CHECK: python3 -c "import unittest; result=unittest.TextTestRunner().run(unittest.defaultTestLoader.discover('tests', pattern='test_*feedback*.py')); print('FEEDBACK_SYNC_TESTS_PASS' if result.wasSuccessful() else 'FEEDBACK_SYNC_TESTS_FAILED'); raise SystemExit(0 if result.wasSuccessful() else 1)"
  EXPECT: FEEDBACK_SYNC_TESTS_PASS
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/akramtaha/Work/Project/Warisan/tmp/wantan-production-repair; path=cab1c64e0359/29 entries; EXPECT=matched; output-sha256=ab463a149edf844218abaf2781e4d5b14008980eebecddb5f82ef72e478ddae8; output-bytes=132

- [x] S2: The active API feedback database and persistent sync process are verified on H200
  EVIDENCE: H200 sync PID 343461 is alive with deploy.feedback_sync command and empty CUDA_VISIBLE_DEVICES. Private config mode 0600 verified. Active API writes to /home/akramtaha/warisan_project/data/feedback.sqlite3. Compared SHA-256-derived external IDs: saved_votes=15, synced_votes=15, missing_votes=0, pending_synced_votes=15; checkpoint rowid=15, last sync age=7 seconds.

- [ ] S3: Stored tester votes appear as pending reviews in the authenticated live dashboard
  EVIDENCE: All 15 imported rows are verified pending in Supabase. Browser tabs available to the agent are signed out; authenticated visual inbox confirmation remains pending. No password requested or retrieved.
