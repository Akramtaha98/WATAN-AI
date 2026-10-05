# Gates: production chatbot recovery

OWNS: api/**, frontend/**, scripts/**, package.json, vercel.json, README.md, GATES.md

Scope: identify the failed Vercel deployment, restore the production website, and verify a real chatbot request succeeds safely.

- [ ] G0: this completion ledger contains meaningful runnable outcomes
  CHECK: node /Users/akramtaha/.agents/skills/unlazy/scripts/gate-lint.mjs GATES.md
  EXPECT: LINT OK
  EVIDENCE: pending

- [ ] G1: the current production application builds and all regression tests pass
  CHECK: ./smoke-test.sh
  EXPECT: SMOKE TEST PASSED
  EVIDENCE: pending

- [ ] G2: the production deployment reports a ready health endpoint
  CHECK: node scripts/verify-production-chat.mjs --health-only
  EXPECT: PRODUCTION HEALTH VERIFIED
  EVIDENCE: pending

- [ ] G3: the production chatbot accepts a Malay grammar question and returns a non-empty answer
  CHECK: node scripts/verify-production-chat.mjs
  EXPECT: PRODUCTION CHAT VERIFIED
  EVIDENCE: pending

- [ ] G4: the repaired production deployment is pushed to the configured GitHub deployment branch
  EVIDENCE: pending
