# Calibration release status

Code revision: `0a2f168`. Prompt version: `2026-10-16.grounded-v7`. Required runtime build: `2026-10-16.v7-calibration-2`.

Local regression: 126 tests passed. Both GitHub integration runs and repository layout checks passed; see `ci.json`. A direct inspection of the current official Immigration page found 21 categorized list sections; all four panels contain no leftover text after their complete section containers are selected. Parser output retains item wording, applicant groups and qualifiers.

Deployment uses the existing supervised API-only restart with private configuration preserved. The rollback helper verifies the runtime build, changed PID and matching startup log. It does not restart vLLM or tunnel processes.

H200 native tests, new PID and live stress results: pending the operator's final bundle activation. The previous v7 release has known completeness failures and cannot stand in for this calibration's live test evidence.

The automated suite is `live_stress.py`. It makes seven bounded chat requests for four required vectors (grammar has an initial turn and a follow-up), plus fake-fee and assistant-entity controls. It disables request caching, saves complete JSON responses, checks exact refusal/clarification, source metadata, rules and example counts. Its results require independent evidence review. It is not a load-capacity benchmark or a proof of universal zero hallucinations.
