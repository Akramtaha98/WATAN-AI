# Gates: live Supabase reviewer access

OWNS: docs/admin-dashboard/activation/**

Scope: Activate review storage and authenticated dashboard access in the user-authorized Supabase project sgsgofrvnqrufnlxrhvk. Password entry stays with the user. H200 feedback ingestion and artifact workers are separate from Supabase account activation and must not be represented as running without verification.

- [x] A1: Reviewed migration and access-control regression tests pass before installation
  CWD: ../../..
  CHECK: node --test tests/admin/database.test.mjs api/tests/admin.test.js
  EXPECT: # fail 0
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/akramtaha/Work/Project/Warisan/tmp/wantan-production-repair; path=cab1c64e0359/29 entries; EXPECT=matched; output-sha256=bd5017d964ce215354a4103b89316d9168b44b9d13d39698d90908217ebb926a; output-bytes=2839

- [x] A2: Live review tables exist with row-level security and intended RPC permissions
  EVIDENCE: Supabase SQL editor returned review_tables=4, rls_tables=4, anon_reviewer_rpc=false, authenticated_ingest_rpc=false. Applied migration SHA-256 95a36d168999f1877ca78f79d7b3cc6199eb2b4ff52ec5a5888555b9d8a3ef51; exact editor text verified before execution. Screenshot in workspace artifacts/watan-admin-activation-2026-10-22/schema-verified.jpg.

- [x] A3: User-created authentication identity has the intended reviewer membership
  EVIDENCE: Confirmed Auth identity matched the requested email and was email-confirmed. Transaction enabled its feedback_admins membership; authenticated-role admin_is_reviewer() and feedback_reviews SELECT passed. SQL returned reviewer_access_enabled=true. Screenshot: workspace artifacts/watan-admin-activation-2026-10-22/reviewer-access-confirmed.jpg. Password entry and sign-in were completed privately by the user.

- [x] A4: Readable dashboard deployment uses the selected Supabase project and rejects anonymous review access
  EVIDENCE: Vercel Preview SUPABASE_URL and SUPABASE_ANON_KEY stored as protected variables. Deployment warisanproject-a1q1ghqlu is aliased to watan-ai-akram.vercel.app. Public Auth settings validates key with HTTP 200; anonymous review GET and synthetic-invalid login POST both return 401. See workspace artifacts/watan-admin-activation-2026-10-22/connected-api-checks.json.

- [x] A5: User signs in privately and the live dashboard loads persisted review statistics
  EVIDENCE: Live /admin displayed Authenticated session, Total reviews 0, Awaiting review 0, and No reviews here. Refresh completed and returned the same persisted empty statistics with no access error. Screenshot: workspace artifacts/watan-admin-activation-2026-10-22/authenticated-dashboard.jpg. H200 feedback ingestion remains unactivated; no imported votes or running training is claimed.
