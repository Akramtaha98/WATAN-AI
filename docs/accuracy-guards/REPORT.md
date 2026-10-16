# Accuracy guards — H200 rollout

Functional patch: 9a61a9e. Rollout helper: c541191.

Added pre-cache/pre-retrieval service-reference handling in Malay/English/Arabic. The original unnamed-service question clarifies immediately. Only a single explicitly quoted entity from the latest USER history message can resolve such a reference; assistant text, search results, multiple names and older topics cannot supply it. This is a conservative bounded guard, not universal semantic ambiguity detection.

Added structural cleanup for empty Markdown list items/headings with code preservation; unclosed code fences and detectable unfinished final clauses fail closed. The provider adapter rejects completion reasons other than stop. Evidence validation receives cleaned text after polishing; verified answers clear final insufficiency. An additional final barrier prevents insufficient answers with specific claims/citations from being returned or cached. Prompt version v6 invalidates prior cache state. Structural checks do not guarantee semantic completeness or universal accuracy.

Existing named-connector/token-bound connection monitor and private supervision configuration are preserved. No model training, data restoration, tunnel restart or credential changes are part of this rollout.

Local checks: 48 Python tests passed (31 prior plus 17 new), 23 gateway and 23 frontend tests passed, frontend build/repository verification passed, rollout helper bash syntax checked. The integration tests assert ambiguous inputs cannot call embedding, retrieval, model rewriting or cache, and that final insufficiency cannot serve detailed requirements. Provider token-limit termination and structural cleanup have positive/negative controls.

Remote state: user confirmed current H200 candidate revision 2242abe. Native VS Code input is intermittent; CLI SSH batch authentication is unavailable. No API restart has been performed by the assistant in this turn. The user received a single update command to fetch the trusted branch and execute the pinned rollout helper. The helper requires a clean candidate and matching API cwd, backs up private env/revision, tests before stopping, updates to 9a61a9e and restarts only API; readiness failure attempts rollback to prior revision. Native test execution and final preview retest are pending user terminal output. G3 remains unmet; do not claim the patch is live.

## Native activation and final verification

The first helper correctly rolled back to 2242abe before stopping the API because pytest was unavailable. The revised 03eb69d helper created a separate accuracy-check-env for pytest, reused the serving libraries read-only, and the user executed it in H200's VS Code terminal. Reported native output: 48 passed (one Starlette/AnyIO deprecation warning); API stopped/started/ready; API_READY 2026-10-16.grounded-v6, 24,480 DBP records; ACCURACY_PATCH_ACTIVE. H200 application checkout is pinned to functional patch 9a61a9e. Model/tunnel configuration was not changed by this API-only helper.

A separate helper import probe printed a missing gateway-token warning because that probe did not load the private environment. The ACTUAL running public backend was tested without a token and returned HTTP 401 unauthorized. Future helper probes read the version through AST instead of importing an unconfigured app. No credential was printed or changed.

Six live requests through the existing fivfol65x preview all returned HTTP 200 with the expected behavior:
- Direct punctuation answer: no search or sources.
- Grammar comparison: complete body, no empty 2. marker; one DBP source; insufficient_context false.
- Original unnamed-service question: exact clarification, retrieval method none, zero sources, insufficient_context true.
- Arabic unnamed-service question: Arabic clarification, no guessed requirements.
- Service invented by an assistant history message: clarification, not adoption of the assistant's entity.
- Unpublished internal information: abstention.

Raw responses: evidence/live-main-regressions.json and live-controls.json. The actual browser was tested with a NEW conversation (normal caching enabled); it displayed the exact clarification and no source links. Screenshot: evidence/live-clarification.png. Existing stored conversations retain their historical old answers; reloading does not regenerate them.

CI at 03eb69d succeeded: Production regression checks 38901628961/38901623243 and Repository checks 38901628970. Local/native Python count is 48; gateway/frontend are 23 each (94 total automated tests). Live cases are targeted regression checks, not a broad language-accuracy benchmark or load test. All three scoped acceptance gates are met. Independent production-release handoffs in ../production-repair/OPERATIONS.md remain outstanding.
