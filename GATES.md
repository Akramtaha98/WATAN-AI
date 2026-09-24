# Gates: trained adapter website integration

OWNS: api/**, app/**, frontend/**, scripts/**, README.md, package.json, vercel.json, docker-compose.finetuned.yml, .env.finetuned.example, tests/**, GATES.md

Scope: validate the supplied Qwen3 adapter, connect the chatbot to an adapter-serving backend, and prove the existing website remains deployable and honest about model availability.

- [x] G0: this completion ledger contains meaningful runnable outcomes
  CHECK: node /Users/akramtaha/.agents/skills/unlazy/scripts/gate-lint.mjs GATES.md
  EXPECT: LINT OK
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/akramtaha/Work/Project/Warisan/warisan_project; path=d3b2d8083fb8/27 entries; EXPECT=matched; output-sha256=48630b7361dd44ee870917b12c3d19b9d7bdea738aaca16bb04d4cab83b772d2; output-bytes=8

- [x] G1: the supplied adapter is structurally valid and its required base model is identified
  CHECK: node scripts/verify-adapter-integration.mjs --adapter /Users/akramtaha/Downloads/adapter --check-adapter
  EXPECT: ADAPTER VALIDATION PASSED
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/akramtaha/Work/Project/Warisan/warisan_project; path=d3b2d8083fb8/27 entries; EXPECT=matched; output-sha256=7914864a88a7c3eeaff440019bd9a54a9bc8c30523e5503a8de594165bddfdd6; output-bytes=26

- [x] G2: the production API can route generation to the configured trained-model service without exposing private reasoning
  CHECK: node scripts/verify-adapter-integration.mjs --check-api-routing
  EXPECT: ADAPTER API ROUTING PASSED
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/akramtaha/Work/Project/Warisan/warisan_project; path=d3b2d8083fb8/27 entries; EXPECT=matched; output-sha256=0b6bb0453967330741aef0ce15d0fd049f49f978cda70755a0ca92b8681d1b5f; output-bytes=27

- [x] G3: frontend and API regression tests pass after integration
  CHECK: npm run verify
  EXPECT: built in
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/akramtaha/Work/Project/Warisan/warisan_project; path=d3b2d8083fb8/27 entries; EXPECT=matched; output-sha256=31f8f57ccade4406074740f03c72f48b6e51e10a41b433285c1a866048fe4c53; output-bytes=7950

- [x] G4: the production website build succeeds with the adapter integration
  CHECK: npm run build
  EXPECT: built in
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/akramtaha/Work/Project/Warisan/warisan_project; path=d3b2d8083fb8/27 entries; EXPECT=matched; output-sha256=6986424dd817921c758fea1dd5b6933ea2a08c99b227574853949f98fdd6db7e; output-bytes=1009

- [ ] G5: a real inference request completes against the trained Qwen3-14B adapter
  EVIDENCE: pending

ABANDON: G5 this Apple Silicon host has no NVIDIA runtime, Docker service, or running adapter endpoint; live inference requires the lab GPU PC to serve the validated adapter and provide its authenticated HTTPS /v1 URL.
