# Gates: H200 production repair

OWNS: api/**, frontend/**, deploy/**, tests/**, scripts/**, docs/production-repair/**, warisan_pipeline/**, requirements.txt, Dockerfile, vercel.json

Scope: Repair observed live regressions, harden runtime boundaries, validate locally and on H200, and publish a staging preview with a truthful launch assessment. Runnable commands are recorded for explicit execution; no gate-checker approval store was created.

- [x] G1: Source identity, preserved user changes and rollback baseline are recorded.
  EVIDENCE: PLAN.md and REPORT.md identify original d03ea53, isolated checkout and original dirty files; OPERATIONS.md records recovery/rollback and private snapshot location.
- [x] G2: Backend regression tests cover grounding, follow-ups, cache persistence and security.
  CHECK: /private/tmp/wantan-prod-venv/bin/python -m pytest -q tests/test_production_backend.py tests/test_deployment_config.py
  EXPECT: 16 passed
  EVIDENCE: Explicit local execution exited 0; 16 passed; real Python 3.12 CI also succeeded at 90e1aae. See evidence/final-local-checks.json for command/output fingerprints.
- [x] G3: Gateway and frontend tests cover source mapping, truthful transport errors, translation failure and cross-tab storage.
  CHECK: npm run verify
  EXPECT: /# pass 19/
  EVIDENCE: Explicit local execution exited 0: gateway 20 passed, frontend 19 passed and Vite build passed. See evidence/final-local-checks.json.
- [ ] G4: Deployment, crawler recovery and a fixed evaluation runner are checked against their real dependencies.
  EVIDENCE: Native API and model used live; SQLite queue/ingestion-failure regressions pass; evaluator ran 10 HTTP cases. Full real crawler/Chroma failure/restart integration and GPU container build remain unverified; crawler disabled.
- [ ] G5: H200 candidate serves authenticated requests and the new preview passes live regressions, with rollback instructions.
  EVIDENCE: Authenticated preview and 401 direct rejection verified; 2572bef active and main regressions recorded. Final 90e1aae H200 activation/unseen archive retest and watchdog recovery are pending because the Mac locked. See REPORT.md.
- [x] G6: Final launch assessment lists unmet operational and human-review requirements without claiming universal correctness.
  EVIDENCE: REPORT.md and OPERATIONS.md explicitly report retention incident/recovery, failed unseen case, inactive final backend patch and outstanding release requirements. PR 3 remains a draft.
- [ ] G7: Persistent hosting, stable routing, rotated credentials, independent language evaluation, capacity/outage testing and off-host restore are verified.
  EVIDENCE: Not verified; temporary quick tunnel and OnDemand allocation remain. Provider/admin access and independent reviewers are required.

ABANDON: G4 Full live crawler/container integration requires a disposable GPU/Chroma staging setup; retain as release handoff with crawler disabled.
ABANDON: G5 Final remote activation and its regression checks require the user to unlock the Mac and restore terminal access.
ABANDON: G7 Persistent UKM service, provider revocation, independent review and approved off-host recovery/capacity acceptance remain release handoffs; no public launch claim is made.
