# Release acceptance checklist

> October 16 update: see [production repair operations](production-repair/OPERATIONS.md) and [current acceptance gates](production-repair/GATES.md). The root requirements file and H200 deployment path have been added; older limitations below describe the earlier audit.

This is a checklist of required verification, not a claim that the work is complete. Run against the actual deployment and save evidence.

- [ ] A single intended backend/model/adapter is selected and survives a server restart.
- [ ] Request/response schemas preserve history, model identity and source title/URL/excerpt.
- [ ] Multi-turn and multi-tab conversations preserve context without overwriting history.
- [ ] Final answers and citations match independently reviewed DBP evidence.
- [ ] Unsupported questions clarify or abstain without invented rules or sources.
- [ ] Exposed credentials are revoked; replacements stay outside Git and notebook outputs.
- [ ] Backend authentication, allowed origins, usage limits and private model access are verified.
- [ ] Cache restoration preserves expiry; changed evidence/models invalidate stale answers.
- [ ] Crawler failures retry and checkpoints advance only after successful ingestion.
- [ ] Updated documents replace obsolete chunks without losing failed work.
- [ ] Translation and every advertised feature pass dedicated cases; unsupported features are clearly scoped.
- [ ] Feedback is stored/reviewed as designed and is not described as automatic model training.
- [ ] A fixed, independent benchmark compares base/LoRA versions with caching disabled.
- [ ] Readiness probes, logs and alerts identify real outages and degraded operation.
- [ ] Concurrent requests, timeouts, backup restoration, restart and rollback are tested in staging.

Prioritize integration, evidence correctness and reliability before further training. See [testing](testing.md) for the local checks that can run without an H200.
