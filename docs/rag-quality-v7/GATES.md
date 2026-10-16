# Gates: contextualization, task alignment and evidence enforcement
OWNS: api/**, tests/**, docs/rag-quality-v7/**, .github/workflows/**

Scope: Deliver typed, tested Python modules integrated with the existing async vLLM/FastAPI pipeline and document the Vercel access-setting change; do not change project protection or claim live activation.

Execute CHECK commands from the repository root; recorded checks used that root explicitly. For gate execution use --root . --cwd .; for non-executing status omit --cwd and use --status.

- [x] G1: Contextualization resolves the reported follow-up before retrieval, preserves task/count/entities, and fails closed on unsupported rewrites.
  CHECK: /private/tmp/wantan-prod-venv/bin/python -m pytest -q tests/test_rag_quality_v7.py -k contextual
  EXPECT: /passed/
  EVIDENCE: Explicit execution exited zero and matched EXPECT; 24 passed, 37 deselected. Shell/cwd/PATH/output fingerprints: evidence/checks.json, G1, sha256 075bdf8abc2f9f8c269fab95dbaa77bb96f3dd79b677db422ef76e10d94c2386.
- [x] G2: Administrative reranking rewards actual required-item evidence and rejects irrelevant or unofficial sources; strict post-processing rejects unsupported claims without modifying quotations or negation.
  CHECK: /private/tmp/wantan-prod-venv/bin/python -m pytest -q tests/test_rag_quality_v7.py -k 'intent or evidence or processor'
  EXPECT: /passed/
  EVIDENCE: Explicit execution exited zero and matched EXPECT; 37 passed, 24 deselected. Shell/cwd/PATH/output fingerprints: evidence/checks.json, G2, sha256 190256870e313f55cf7573aede9c8e5e6eccf1a75e1764d65ca2f0ffd1a91dfe.
- [x] G3: Integrated handler regressions, existing security/monitor checks and website build pass.
  CHECK: /private/tmp/wantan-prod-venv/bin/python -m pytest -q tests/test_rag_quality_v7.py tests/test_response_guards.py tests/test_production_backend.py tests/test_deployment_config.py tests/test_connection_monitor.py && npm run verify && npm run verify:repository
  EXPECT: /Repository documentation, migration and deployment references verified/
  EVIDENCE: Explicit execution exited zero and matched EXPECT; 109 passed; # tests 23; # pass 23; # fail 0; # tests 23; # pass 23; # fail 0; built in 845ms; Repository documentation, migration and deployment references verified. Shell/cwd/PATH/output fingerprints: evidence/checks.json, G3, sha256 7364aee8be654e25baef80af804f7b0842835b03f2d873386a2fe243f021ef58.
- [x] G4: Integration and Vercel instructions match the implemented interfaces and official documentation, with deployment and accuracy limits explicit.
  EVIDENCE: INTEGRATION.md reviewed against actual handler calls and typed interfaces. VERCEL.md checked against official Vercel Authentication/Exceptions documentation on 2026-10-16; no settings changed. Limits and native-activation status explicit in REPORT.md.
