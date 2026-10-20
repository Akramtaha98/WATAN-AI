# Independent knowledge growth and human preferences

The machine must remain powered on and connected. Stopping only `api`/`vllm`
leaves `crawler` and `knowledge` running. `stop all` deliberately stops everything.
The crawler requires no LLM. When API is stopped, the separate CPU indexing worker
owns a shared file lease, embeds queued text, writes Chroma, and expires old chunks.
When API owns the lease, the worker skips its cycle. No two embedded Chroma clients
may write concurrently. Only start the worker after activating the patched API.
Services survive terminal disconnection. The current user supervisor does not
provide boot activation; after a host reboot start the watchdog again, or have
UKM configure an approved boot service. A powered-off H200 needs an external
CPU server and network Chroma service for continued indexing.

Newly crawled Wikipedia/news/DBP documents and provided files expire from the
active general collection after 90 days, checked every six hours. Recrawling a
source refreshes its acquisition timestamp. The original curated DBP collection
is separate and retained. Raw crawler staging files, inventory and feedback are
not deleted by Chroma expiry; this is not a 90-day personal-data deletion policy.
Expired chunks are archived before deletion from the active index. Archives and staging files need a separate storage/deletion policy.

The website has Betul / Tidak tepat ratings (+1 / -1, human labels, not truth).
Negative ratings need no correction. Sourced complex answers offer an explicit
comparison: primary guarded RAG response, and a differently written response
checked against retrieved evidence. If primary evidence is missing, no pair is shown. If a factual alternative fails validation, the same validated facts may be offered in a different layout, explicitly labelled as a presentation-only comparison; these preferences measure style, not factual accuracy. A/B order is random; neither is supported. Server-owned pairs preserve
question, history, sources, model and build. Votes are one-time, expire after
seven days, and remain pending expert review. Public anonymous feedback can be
biased or manipulated; do not train directly from votes or insert them into Chroma.

## Training workflow

1. Collect ratings/pairs. Have a Malay-language expert verify both answers,
   sources, privacy, and whether a preference is actually meaningful.
2. Deduplicate questions; split by topic/conversation into train/validation/test.
   Exclude private identifiers, contradictory votes and neither pairs from DPO.
3. Put reviewed pair IDs into a private JSON array. Export explicitly:
   `python -m scripts.export_preferences --database PATH --approved-ids IDs.json --output Output/reviewed-preferences.jsonl`
4. Train a new, offline LoRA candidate. DPO consumes prompt/chosen/rejected
   directly; traditional RLHF additionally trains a reward model and optimizes
   a policy with an RL algorithm such as PPO. Choosing A/B alone is neither.
   See https://huggingface.co/docs/trl/main/en/dpo_trainer .
5. Compare against the active adapter on held-out DBP correctness, follow-up,
   unsupported-attribute, refusal, latency and concurrency tests. Release only
   if those gates pass; preserve the current adapter for rollback.

This release collects and exports reviewed preference data. It does not train
or replace model weights automatically. No minimum sample count guarantees
quality; validate coverage and inter-reviewer agreement before training.
