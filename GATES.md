# Gates: fine-tuned Qwen3 checkpoint integration

OWNS: checkpoints/**, scripts/**, app/**, frontend/**, api/**, docker-compose*.yml, .env*.example, .gitignore, README.md, GATES.md

Scope: Validate the fine-tuned Qwen3-14B artifact, wire it into Warisan serving, safely separate private reasoning from final answers, and prove local inference and regressions.

- [x] G0: this completion ledger contains meaningful runnable outcomes
  CHECK: node /Users/akramtaha/.agents/skills/unlazy/scripts/gate-lint.mjs GATES.md
  EXPECT: LINT OK
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/akramtaha/Work/Project/Warisan/warisan_project; path=d3b2d8083fb8/27 entries; EXPECT=matched; output-sha256=48630b7361dd44ee870917b12c3d19b9d7bdea738aaca16bb04d4cab83b772d2; output-bytes=8

- [ ] G1: the selected checkpoint contains a loadable adapter or model artifact and matches its serving configuration
  CHECK: python3 scripts/verify_checkpoint_artifact.py
  EXPECT: CHECKPOINT ARTIFACT VERIFIED
  EVIDENCE: pending

- [x] G2: reasoning parsing removes raw private thought from the user answer and produces a safe summary contract
  CHECK: python3 scripts/test_checkpoint_inference.py --self-test
  EXPECT: REASONING PARSER VERIFIED
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/akramtaha/Work/Project/Warisan/warisan_project; path=d3b2d8083fb8/27 entries; EXPECT=matched; output-sha256=433722e35235c262757019100a100d328a1beedad54bc11466a992d34fbad867; output-bytes=26

- [ ] G3: the configured fine-tuned model answers the standard DBP grammar question without missing-token or memory errors
  CHECK: python3 scripts/test_checkpoint_inference.py
  EXPECT: CHECKPOINT INFERENCE VERIFIED
  EVIDENCE: pending

- [x] G4: the complete Warisan regression and production-build smoke suite passes
  CHECK: ./smoke-test.sh
  EXPECT: SMOKE TEST PASSED
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/akramtaha/Work/Project/Warisan/warisan_project; path=d3b2d8083fb8/27 entries; EXPECT=matched; output-sha256=7c4911998ef0f9239420d843bfae1d6dd5715537cc7a3f12b3e83c7fe755c06f; output-bytes=13403

- [x] G5: local launch configuration resolves to the newly selected fine-tuned model artifact
  CHECK: python3 scripts/verify_serving_config.py
  EXPECT: SERVING CONFIG VERIFIED
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/akramtaha/Work/Project/Warisan/warisan_project; path=d3b2d8083fb8/27 entries; EXPECT=matched; output-sha256=4e3146c4151063f3643ce5fb8cca04393f64f851c9e2c4bdca3fc09d74452b2a; output-bytes=24

ABANDON: G1 origin/finetune-pipeline contains no adapter config or weight file and explicitly ignores finetune/checkpoints/, so artifact validation requires the trained files from the GPU machine.
ABANDON: G3 no validated adapter or running fine-tuned endpoint exists in this workspace, so live checkpoint inference cannot be truthfully executed here.
