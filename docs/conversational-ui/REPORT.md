# Implementation and validation — 17 October 2026

Feature branch: `codex/malaysian-multimodal-ui`; stacked PR #4 on production-hardening PR #3.

- 143 Python regression/vision tests passed, including malformed/oversized images, MIME mismatch, EXIF removal, visual-token bounds, failed model verification, truncated reasoning output, private gateway authentication and chunked-body size enforcement.
- 28 gateway tests and 27 frontend tests passed; production frontend build and repository reference checks passed.
- Desktop light/dark and 390x844 mobile light/dark reviewed. Synthetic image selection, thumbnail/removal, default summary, real elapsed timer and completed SSE response verified using a labelled local UI fixture. `mobile-image-result-fixture.png` is not live vision inference.
- Public preview: https://warisanproject-5wgji1qad-akramtaha98s-projects.vercel.app/ . Anonymous access and H200 health return HTTP 200. Live direct response uses status/delta/result events; a contextual follow-up returns four examples and a DBP source. Image request against the current text-only backend returns an explicit SSE error with status 503, no answer/result event. Full gateway event records are in `live-gateway.json`.
- `public-preview.png` shows the actual deployed frontend, current H200 readiness and the disabled image control. Browser test of real text chat also exercises the SSE parser. Sources remain clickable and internal reasoning is hidden.

The source and integration deliverables are complete. H200 has NOT been upgraded to the new optional vision backend and no vision model/GPU allocation was provisioned. Image capability remains disabled until private model setup, feature API deployment and a human-reviewed image benchmark are completed. The same-model visual verifier reduces risk but cannot certify universal correctness. The earlier v7 calibration activation/release gates are separate and not certified by this frontend change.

See INTEGRATION.md for exact files, settings, vision service command template, private environment, supervised deployment and live smoke-test steps. Streaming is verified delivery after answer validation, not unvalidated model-token exposure or a claim of faster inference.
