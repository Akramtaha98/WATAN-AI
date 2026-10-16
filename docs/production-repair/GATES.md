# Gates: H200 production repair

OWNS: api/**, frontend/**, deploy/**, tests/**, scripts/**, docs/production-repair/**, warisan_pipeline/**, requirements.txt, Dockerfile, vercel.json

Scope: Repair observed live regressions, harden runtime boundaries, validate locally and on H200, and publish a staging preview with a truthful launch assessment. Runnable commands are recorded for explicit execution; no gate-checker approval store was created.

- [x] G1: Source identity, preserved user changes and rollback baseline are recorded.
  EVIDENCE: PLAN.md and REPORT.md identify original d03ea53, isolated checkout and original dirty files; OPERATIONS.md records recovery/rollback and private snapshot location.
- [x] G2: Backend regression tests cover grounding, follow-ups, cache persistence and security.
  CHECK: /private/tmp/wantan-prod-venv/bin/python -m pytest -q tests/test_production_backend.py tests/test_deployment_config.py
  EXPECT: 18 passed
  EVIDENCE: Explicit local execution exited 0; 18 passed; real Python 3.12 CI also succeeded at af328c7. See evidence/final-local-checks.json for command/output fingerprints.
- [x] G3: Gateway and frontend tests cover source mapping, truthful transport errors, translation failure and cross-tab storage.
  CHECK: npm run verify
  EXPECT: /# pass 19/
  EVIDENCE: Explicit local execution exited 0: gateway 20 passed, frontend 19 passed and Vite build passed. See evidence/final-local-checks.json.
- [ ] G4: Deployment, crawler recovery and a fixed evaluation runner are checked against their real dependencies.
  EVIDENCE: Native API and model used live; SQLite queue/ingestion-failure regressions pass; evaluator ran 10 HTTP cases. Real Chroma replacement/failure/replay and actual SQLite queue reopen passed locally and in Ubuntu CI (38803097010) using scripts/verify_crawler_storage.py with fixed embeddings. Native H200 execution of that new check, full feed/NLP ingestion and GPU container build remain unverified; crawler disabled.
- [x] G5: Remote candidate serves authenticated requests and the new preview passes live regressions, with rollback instructions.
  EVIDENCE: af328c7 activated; cache-free archive, preposition, follow-up, correction and abstention checks passed targeted review. Actual archive labels visible. Verified candidate PID 1285165 stopped gracefully and watchdog started 1286105 with ready health; evidence/h200-watchdog-recovery.png and v5-live-checks.json. Counts remain 24480 and 563. Rollback in OPERATIONS.md.
- [x] G6: Final launch assessment lists unmet operational and human-review requirements without claiming universal correctness.
  EVIDENCE: REPORT.md and OPERATIONS.md explicitly report retention incident/recovery, failed unseen case, active final backend patch, model-checker failure and outstanding release requirements. PR 3 remains a draft.
- [ ] G7: Persistent hosting, stable routing, rotated credentials, independent language evaluation, capacity/outage testing and off-host restore are verified.
  EVIDENCE: Not verified; temporary quick tunnel and OnDemand allocation remain. Provider/admin access and independent reviewers are required.

ABANDON: G4 Full live crawler/container integration requires a disposable GPU/Chroma staging setup; retain as release handoff with crawler disabled.
ABANDON: G7 Persistent UKM service, provider revocation, independent review and approved off-host recovery/capacity acceptance remain release handoffs; no public launch claim is made.
