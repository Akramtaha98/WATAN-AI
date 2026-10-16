# Gates: chatbot answer links
OWNS: frontend/**, docs/chatbot-link-repair/**

- [x] G1: Rendered answers autolink web URLs, preserve punctuation and reject unsafe schemes.
  CHECK: npm --prefix frontend test
  EXPECT: /# fail 0/
  EVIDENCE: Explicit execution exited zero; frontend 22 passed, 0 failed; local-checks.txt.
- [x] G2: Gateway regressions and production frontend build pass.
  CHECK: npm run verify
  EXPECT: /built in/
  EVIDENCE: Explicit execution exited zero; gateway 20 passed, frontend 22 passed and Vite build succeeded; local-checks.txt.
- [x] G3: Updated preview is deployed and its chat integration is checked.
  EVIDENCE: Final deployment dpl_5JV51SaQNRZHYumyRFRJ4ViRrRCD ready; actual browser answer links inspected and screenshot saved; five additional cache-free live regressions HTTP 200. See REPORT.md and evidence/.
- [ ] G4: Full production release requirements are independently verified.
  EVIDENCE: Existing production-repair G4/G7 remain unresolved; no blanket readiness claim.
ABANDON: G4 Persistent hosting, credential rotation, independent language review and off-host recovery require external verification; see ../production-repair/OPERATIONS.md.
