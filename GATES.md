# Gates: production chatbot recovery

OWNS: api/**, frontend/**, scripts/**, package.json, vercel.json, README.md, GATES.md

Scope: identify the failed Vercel deployment, restore the production website, and verify a real chatbot request succeeds safely.

- [x] G0: this completion ledger contains meaningful runnable outcomes
  CHECK: node /Users/akramtaha/.agents/skills/unlazy/scripts/gate-lint.mjs GATES.md
  EXPECT: LINT OK
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/akramtaha/Work/Project/Warisan/warisan_project; path=4fc6f7b27e1f/27 entries; EXPECT=matched; output-sha256=45f2f0b23659d603aebd358a717e9093af5a69c8ff812ab8199510941e171ecc; output-bytes=150

- [x] G1: the current production application builds and all regression tests pass
  CHECK: ./smoke-test.sh
  EXPECT: SMOKE TEST PASSED
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/akramtaha/Work/Project/Warisan/warisan_project; path=4fc6f7b27e1f/27 entries; EXPECT=matched; output-sha256=64eae1bd204c94978d69d73e1fc4525cd578f7d81d659cfed71d5b2998aaa25b; output-bytes=13577

- [x] G2: the production deployment reports a ready health endpoint
  CHECK: node scripts/verify-production-chat.mjs --health-only
  EXPECT: PRODUCTION HEALTH VERIFIED
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/akramtaha/Work/Project/Warisan/warisan_project; path=4fc6f7b27e1f/27 entries; EXPECT=matched; output-sha256=ca968fa1af8de69cf6ddbb52fe998a9c7c264ff05a1862a9f468dea7eae31b42; output-bytes=27

- [x] G3: the production chatbot accepts a Malay grammar question and returns a non-empty answer
  CHECK: node scripts/verify-production-chat.mjs
  EXPECT: PRODUCTION CHAT VERIFIED
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/akramtaha/Work/Project/Warisan/warisan_project; path=4fc6f7b27e1f/27 entries; EXPECT=matched; output-sha256=2ae86ac86ab849acb44c0c8b475ea306e34983f2f5b0d70606dbec351f84f944; output-bytes=25

- [x] G4: the repaired production deployment is pushed to the configured GitHub deployment branch
  EVIDENCE: commit 721caef was pushed to origin/finetune-pipeline and deployed as production dpl_HKKDz2zH3CN9R8UBP6krM1JuC6aA.
