# Gates: punctuation routing repair

OWNS: api/main.py, api/post_processor.py, tests/test_punctuation_routing.py
Scope: Diagnose false abstention and verify punctuation answers across history and deep mode.

- [x] G1: Reproduce production discrepancy.
  EVIDENCE: Public endpoint returned direct answer for fresh auto request; deep and history requests returned GENERAL_KNOW_FLOW and insufficient_context=true.
- [x] G2: Local regression confirms punctuation is routed to reviewed DBP evidence.
  CHECK: /usr/local/bin/python3 -m pytest -q tests/test_punctuation_routing.py
  EXPECT: passed
  EVIDENCE: /usr/local/bin/python3 pytest execution exited 0; 119 passed, one dependency deprecation warning.
- [x] G3: H200 activation and public history/deep requests return supported answers.
  EVIDENCE: H200 119 passed; API PID 2150085 ready; public fresh/history/deep/deep-history all HTTP 200, correct answer, insufficient_context=false. Report: artifacts/watan-release-2026-10-20/punctuation-live-retest.json.
