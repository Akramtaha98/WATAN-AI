# Website vision activation

The prepared build is `2026-10-17.multimodal-ui-2`. Transfer its Git bundle over SSH, fetch the release branch from that bundle, then extract and run `deploy/activate_vision.sh REVISION` from the exact release commit. This avoids the stale H200 GitHub credential helper.

The script requires a clean candidate checkout and reachable private vision model. It targets only missing Pillow/BeautifulSoup application dependencies, copies the existing private configuration to a mode-600 backup, and appends vision settings using the server-side key file. It never prints credentials. The tested API updater checks out the target, runs regression tests, restarts only the API and checks the new process/build. This is a brief API interruption, not a zero-downtime rollout.

Six controlled checks run after activation: vision health, Malay-document meaning, Arabic-document meaning, absent fee abstention, tiny-image rejection and text-chat availability. The full JSON report is saved in `~/.warisan/vision/website-checks.json`. Any failed activation/check restores the previous private environment and restarts the API; the vision and text models and tunnels are preserved. A quality-check failure may leave the new backend code installed with vision disabled by the restored environment.

Fixtures are synthetic, authored for integration checks. They do not replace a human-reviewed dataset of scanned documents, photographs, handwriting, blurry text and prompt injection cases. The observed 64-pixel blue-image failure remains recorded in README; the website now rejects inputs below 224 pixels per side rather than silently upscaling them.

Run `scripts/evaluate-images.py --url PUBLIC_PREVIEW --report REPORT_PATH` to exercise the same public gateway after activation. It sends no gateway credential to public URLs. Do not publish image uploads until these native and public checks have actually passed.
