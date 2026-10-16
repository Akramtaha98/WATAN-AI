# Gates: private H200 vision service
OWNS: deploy/vision_service.py, tests/test_vision_service.py, docs/vision-service/**
Scope: measure GPU capacity, provision a separate supervised vision endpoint and prove coexistence with text inference.

- [x] G1: Capacity, secret handling and supervisor process-isolation tests pass.
  CHECK: /private/tmp/wantan-prod-venv/bin/python -m pytest -q tests/test_vision_service.py && echo VISION_SERVICE_CHECKS_OK
  EXPECT: VISION_SERVICE_CHECKS_OK
  EVIDENCE: Local explicit pytest run: 15 passed, exit 0; macOS zsh, cwd tmp/wantan-production-repair. Native runtime remains gated separately.
- [x] G2: Native GPU allocation supports the measured budget plus headroom.
  EVIDENCE: User-provided H200 audit: GPU 1 total 143771 MiB, free 143154 MiB; ceil(0.25 * total) = 35943 MiB, plus 8192 MiB headroom. Launcher rechecks before starting.
- [ ] G3: Authenticated vision inference is ready on private port 8092 while text model on 8091 remains healthy with unchanged PID.
  EVIDENCE: pending
