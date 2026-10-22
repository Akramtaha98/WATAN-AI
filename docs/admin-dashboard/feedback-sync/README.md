# H200 feedback inbox sync

The API writes tester votes to its configured SQLite database. The admin dashboard reads Supabase; saved votes are not visible there until the importer runs.

`deploy/feedback_sync.py` is an ingestion-only process. It reads SQLite without changing it, sends votes through `ingest_feedback`, and checkpoints successful batches under `~/.warisan/feedback-sync/`. Replays use stable hashed external IDs and cannot duplicate reviews. It never claims review jobs, trains models, or publishes corrections. All imported votes remain pending without inferred training consent.

Run `deploy/configure_feedback_sync.py` interactively on H200. It requests the legacy service-role key through a hidden prompt, validates connectivity to the intended Supabase project, detects the live API's actual feedback path, and stores configuration with mode 0600. The key must never appear in source, command arguments, frontend variables, or chat. The script adds `feedback` to the existing candidate supervisor's service list using its command and process-pattern overrides. No API or vLLM restart is required. The sync runs with CUDA visibility disabled and retries every ten seconds.

The live activation check must verify the cursor, sync PID, Supabase record count, and authenticated inbox contents. An installed script or successful dry run alone does not establish activation. On 2026-10-22, H200 held 15 valid votes (9 positive, 6 negative); installation and dry-run checks passed. After the user privately configured the server key, live verification confirmed all 15 votes synced as pending, no missing votes, and an active CPU-only process. Authenticated visual inbox confirmation remains pending because the agent-accessible browser sessions have expired.
