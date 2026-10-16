# Accuracy guards — H200 rollout

Functional patch: 9a61a9e. Rollout helper: c541191.

Added pre-cache/pre-retrieval service-reference handling in Malay/English/Arabic. The original unnamed-service question clarifies immediately. Only a single explicitly quoted entity from the latest USER history message can resolve such a reference; assistant text, search results, multiple names and older topics cannot supply it. This is a conservative bounded guard, not universal semantic ambiguity detection.

Added structural cleanup for empty Markdown list items/headings with code preservation; unclosed code fences and detectable unfinished final clauses fail closed. The provider adapter rejects completion reasons other than stop. Evidence validation receives cleaned text after polishing; verified answers clear final insufficiency. An additional final barrier prevents insufficient answers with specific claims/citations from being returned or cached. Prompt version v6 invalidates prior cache state. Structural checks do not guarantee semantic completeness or universal accuracy.

Existing named-connector/token-bound connection monitor and private supervision configuration are preserved. No model training, data restoration, tunnel restart or credential changes are part of this rollout.

Local checks: 48 Python tests passed (31 prior plus 17 new), 23 gateway and 23 frontend tests passed, frontend build/repository verification passed, rollout helper bash syntax checked. The integration tests assert ambiguous inputs cannot call embedding, retrieval, model rewriting or cache, and that final insufficiency cannot serve detailed requirements. Provider token-limit termination and structural cleanup have positive/negative controls.

Remote state: user confirmed current H200 candidate revision 2242abe. Native VS Code input is intermittent; CLI SSH batch authentication is unavailable. No API restart has been performed by the assistant in this turn. The user received a single update command to fetch the trusted branch and execute the pinned rollout helper. The helper requires a clean candidate and matching API cwd, backs up private env/revision, tests before stopping, updates to 9a61a9e and restarts only API; readiness failure attempts rollback to prior revision. Native test execution and final preview retest are pending user terminal output. G3 remains unmet; do not claim the patch is live.
