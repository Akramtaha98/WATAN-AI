# Gates: follow-up repair and GGUF export

Scope: preserve explicit conversational entities in retrieval and export the active text model with its adapter to H200 Output.

- [x] G1: reported follow-up preserves exact target terms and rejects unrelated assistant instructions
  EVIDENCE: 2026-10-20 H200 complete focused suite exited 0: 113 tests and 3 subtests passed in 0.57s. Typed local/deployed helper aligned; H200 source SHA256 28b99a9ac6ab5339ff9b0ca66c4c0a0107abbd45739d1bbc2f393e36c6a354c5.
- [x] G2: deployed chatbot uses the repaired query and remains healthy with vision disabled
  EVIDENCE: 2026-10-20 final public health/entity assertion exited 0 with PUBLIC_HEALTH_AND_ENTITY_REGRESSION_PASS. Health reports model/database ready and vision=false. Live grammar/follow-up/ambiguity/unsupported-edition cases all HTTP 200 with expected behaviour. API PID 2130561, text PID 2127095, tunnel PID 1522312. Evidence saved under shared artifacts/watan-release-2026-10-20.
- [x] G3: active base model and adapter are identified without exposing credentials
  EVIDENCE: Authenticated H200 /v1/models identifies warisan3 parent unsloth/Qwen3-14B and adapter /home/akramtaha/warisan_project/qwen_dbp_v3/adapter; H200 df reports 49T available and memory reports 983Gi available. Existing llama.cpp converter found.
- [x] G4: GGUF in /home/akramtaha/Output loads and generates a nonempty answer with a recorded checksum
  EVIDENCE: 2026-10-20 strict completed-generation CPU check exited 0, GGUF_INFERENCE_PASS, 15,698,534,240 bytes, SHA256 65850d061a2c63a6fb936d988517d8a5cf5f3298f4e42444ec8e720068b7e6b5. Correct spelling choice completed in 5.9s. Quality defects explicitly recorded: failed one-word instruction and added an unverified reference. This gate certifies conversion/load/generation only, not production answer quality.
