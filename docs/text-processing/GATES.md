# Gates: isolated text processing and grammar-choice repair

OWNS: .vercelignore, api/correction.py, api/language_assistance.py, api/text_processing.py, api/main.py, api/chat.js, api/translate.js, frontend/src/App.jsx, frontend/src/conversational.css, tests/test_text_processing.py, tests/test_language_assistance.py, tests/test_malay_policy.py, tests/test_production_backend.py, api/tests/text-processing.test.js, docs/text-processing/**

Scope: Repair the screenshot's choice/correction routing, process supplied text without outside retrieval or invented facts, enable explicit supplied-text translation, and verify the deployed candidate when H200 authentication is available. Preserve existing unrelated work.

- [x] G1: Supported single/list grammar choices answer without a sentence-validation refusal; unclear fragments remain explicit and unguessed.
  CHECK: PYTHONPATH=/tmp/watan-policy-deps /usr/local/bin/python3 -m pytest -q tests/test_language_assistance.py tests/test_text_processing.py && /usr/local/bin/python3 -c "print('TEXT_CHOICE_GATE_PASSED')"
  EXPECT: TEXT_CHOICE_GATE_PASSED
  EVIDENCE: final G1 exited 0 with TEXT_CHOICE_GATE_PASSED; 50 targeted tests passed.
- [x] G2: Isolated transformation preserves source-bound facts, rejects added numbers and failed reviews, and never sends conversation history or retrieval to the model.
  CHECK: PYTHONPATH=/tmp/watan-policy-deps /usr/local/bin/python3 -m pytest -q tests/test_text_processing.py && /usr/local/bin/python3 -c "print('TEXT_ISOLATION_GATE_PASSED')"
  EXPECT: TEXT_ISOLATION_GATE_PASSED
  EVIDENCE: final G2 exited 0 with TEXT_ISOLATION_GATE_PASSED; 32 isolated-processing controls passed, including negative numeric/fact/literal checks.
- [x] G3: Backend and gateway regressions and the frontend production build pass with translation restricted to supplied text.
  CHECK: PYTHONPATH=/tmp/watan-policy-deps /usr/local/bin/python3 -m pytest -q tests && /opt/homebrew/bin/npm run verify && /usr/local/bin/python3 -c "print('TEXT_REGRESSION_GATE_PASSED')"
  EXPECT: TEXT_REGRESSION_GATE_PASSED
  EVIDENCE: TEXT_REGRESSION_GATE_PASSED; local 439 passed/one skipped/three subtests, H200 440 passed/three subtests, gateway 36 passed, frontend 30 passed and production build passed. One benign deprecation warning remains.
- [x] G4: The final candidate is activated without disturbing the text model/tunnel, and the screenshot questions and transformation controls work through the public website.
  CHECK: /usr/local/bin/python3 /Users/akramtaha/Work/Project/Warisan/artifacts/watan-text-processing-2026-10-22/verify-final.py
  EXPECT: TEXT_PUBLIC_GATE_PASSED
  EVIDENCE: final public checks 12/12; screenshot question and literal-preserving English translation verified in browser; API PID 3069991, original model/tunnel preserved, 17 source hashes matched. Original wording mismatch and unsafe initial translation are retained in artifacts/editorial notes. These are functional screens, not factual accuracy certification.

Gate result: four met, zero unmet, zero abandoned within this patch scope. Broader production acceptance remains an explicit handoff: the previous full development exam retained a Rukun Negara refusal and requires independent linguistic/factual review and operational staging tests.
