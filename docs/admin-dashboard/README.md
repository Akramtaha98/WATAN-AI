# WATAN AI Review Studio

A standalone, dark Tailwind/Lucide administration application, backed by Supabase Auth and PostgreSQL. UI, processing status and logs are English; corrected answers remain Bahasa Melayu. **The preview demo is synthetic. Live storage is unavailable until the migration, admin account, environment variables and H200 worker are configured.** No production GPU process is restarted by building or opening this dashboard.

## Files and build

- `admin/index.html`, `admin/app.js`, `admin/styles.css`: maintainable HTML/JS/Tailwind sources.
- `frontend/public/admin.html`: generated standalone application, with bundled Lucide SVGs, compiled Tailwind and a hash-based script CSP. No CDN, runtime Tailwind compiler or browser service-role key.
- `admin/domain.js`: categorization and JavaScript DPO exporter.
- `api/admin.js`, `api/_lib/admin-service.js`: Vercel admin API boundary.
- `supabase/migrations/202610220001_feedback_admin.sql`: transactional schema, RLS, audit and worker RPCs.
- `deploy/feedback_worker.py`, `deploy/import_feedback.py`: CPU-only processing and SQLite feedback bridge.
- `api/verified_feedback.py`: exact-query RAG patch reader, integrated before the normal answer cache.

```bash
npm ci
npm run build:admin
npm run verify
python -m unittest discover -s tests -p test_verified_feedback.py
```

`npm run build` includes the admin build before Vite. Visit `/admin` or `/admin.html`. Choose **Explore the demo** to exercise synthetic review records, filters, modal editing, approvals, rejection, the job queue and JSONL downloads. Demo actions live only in the current tab and never enter the production dataset. Authentication errors never fall back to demo mode automatically.

## 1. Provision PostgreSQL / Supabase

Apply the migration with the Supabase CLI (`supabase db push` against your explicitly linked project) or paste its contents into that project's SQL editor. The migration is versioned and runs once; do not repeatedly paste it into an already migrated database.

Create a confirmed reviewer in Supabase Authentication. Obtain its user UUID from Authentication → Users, then grant membership **from the SQL editor**, never from the browser:

```sql
insert into public.feedback_admins(user_id)
values ('REPLACE_WITH_AUTH_USER_UUID');
```

Revoke access immediately with `update public.feedback_admins set active=false where user_id='UUID';`. Every API request rechecks membership. Never expose membership writes through client policies. Enable MFA and appropriate Auth/WAF sign-in rate limits for your organization before public use. RLS prevents non-admin reads, while writes and approvals are limited to transaction-scoped RPCs. Admin audit records have no browser mutation permission.

Set these **server-side** Vercel environment variables on the existing project, then redeploy:

```dotenv
SUPABASE_URL=https://YOUR_PROJECT.supabase.co
SUPABASE_ANON_KEY=YOUR_PROJECT_ANON_KEY
```

The admin API uses the signed-in user's token and an anon key, never a service-role key. Sign-in returns a short-lived access token kept in tab memory, with no localStorage/sessionStorage persistence. No refresh token is returned; expired sessions require sign-in. Do not put credentials into source, URLs, logs or client configuration. Dashboard HTML is public; feedback and mutation endpoints require membership. `/api/v1/admin/:action` is rewritten to one Vercel function to conserve the function budget.

## 2. Activate the CPU-only H200 worker

Review and copy the repository files to the intended H200 checkout. The included systemd unit assumes `/home/akramtaha/wantan-production-candidate` and `/home/akramtaha/rag_env/bin/python`. Adjust these paths to the real installation before installing the unit.

Create these owner-private directories:

```bash
install -d -m 700 /home/akramtaha/.warisan/feedback-artifacts /home/akramtaha/.warisan/verified-feedback
install -m 600 /dev/null /home/akramtaha/.warisan/feedback-worker.env
```

Edit the environment file **privately** with:

```dotenv
SUPABASE_URL=https://YOUR_PROJECT.supabase.co
SUPABASE_SERVICE_ROLE_KEY=PRIVATE_SERVER_ONLY_SERVICE_ROLE_KEY
WATAN_FEEDBACK_SQLITE=/ABSOLUTE/PATH/TO/THE/EXISTING/feedback.sqlite3
WATAN_FEEDBACK_ARTIFACT_DIR=/home/akramtaha/.warisan/feedback-artifacts
WATAN_VERIFIED_FEEDBACK_DIR=/home/akramtaha/.warisan/verified-feedback
```

Locate `WATAN_FEEDBACK_SQLITE` using the running API's `FEEDBACK_PATH` setting; do not assume the process working directory. The importer uses read-only SQLite and a durable row cursor. It hashes message IDs into stable external IDs, so retries do not duplicate reviews. Existing corrections enter **pending**, without inferred training consent. The new optional tester comment is persisted by the included `FeedbackRequest.user_comment` backend change. The frontend only offers the comment form when backend health advertises `feedback_comments: true`, so an older backend cannot silently discard a tester’s comment. Deploy the included backend to enable this form.

Set `WATAN_VERIFIED_FEEDBACK_DIR` to the same path in the API's private environment. Deploy the included API module/import, run backend regression tests, then use the existing supervisor's normal API restart procedure. The worker does not restart vLLM or the API.

With operator/root access, install and enable the reviewed unit:

```bash
sudo install -m 644 deploy/watan-feedback-worker.service /etc/systemd/system/watan-feedback-worker.service
sudo systemctl daemon-reload
sudo systemctl enable --now watan-feedback-worker
sudo systemctl status watan-feedback-worker --no-pager
sudo journalctl -u watan-feedback-worker -n 30 --no-pager
```

The unit has no GPU access through CUDA visibility and imports no GPU libraries. It is limited to 512 MB / 50% of a CPU core. If root/systemd is unavailable, run `python -m deploy.feedback_worker` under the existing persistent supervisor. For a smoke cycle use `python -m deploy.feedback_worker --once`.

### RAG hot-fix semantics

An approved `rag_hotfix`/`both` job writes a private atomic record keyed by the SHA-256 of the normalized **exact query**. The API reads it before cached/generated answers, only for standalone text queries. Provided passages, images and dependent conversation turns cannot be overridden by an unrelated correction. The source evidence stays in the review record, with no inline URLs added to the answer. A newer approval wins even when jobs execute out of order.

This is a deterministic RAG correction overlay, not an unrestricted semantic Chroma ingestion path. Human answers are not automatically treated as source documents or spread to semantically similar questions. Broader corrections require reviewed retrieval/prompt changes and regression tests. This design avoids concurrent writes into the live embedded Chroma store and uses no additional VRAM.

To withdraw a published hot-fix, stop the worker, remove its specific query-hash record, and restart the worker only after the underlying issue is resolved; preserve the audit record. Never bulk-delete the correction directory. The current UI reviews pending records; reversing a completed decision requires an operator-controlled follow-up correction.

### DPO semantics

A `dpo` job writes one `<review-id>.jsonl` preference pair and a provenance manifest marked `ready_for_training`. These are durable H200 training-queue artifacts, **not a launched training process**. A separate controlled trainer consumes these manifests, splits by topic/user/query to avoid leakage, evaluates a candidate against held-out tests, and promotes only a passing version. Keep the serving model isolated. The exporter does not promise that human preference equals factual truth.

Jobs use database row locks, `SKIP LOCKED`, expiring five-minute leases, bounded retries and lease tokens. Artifacts are idempotent. A crash after publishing but before acknowledgment can safely replay the same job. Inspect `failed` jobs in the queue; correct the cause before an operator requeues them. The dashboard shows artifact preparation state, not a claim that a model was trained.

## 3. Review and source verification

1. Testers select **Tidak tepat** and may supply a comment and proposed correction. **Betul** records a positive rating.
2. The worker mirrors new votes into PostgreSQL and suggests a category. Suggestions never approve feedback or create knowledge.
3. A reviewer checks the original query, answer, correction and original evidence in the source site. The application does not fetch supplied URLs or trust a URL as automatic factual proof.
4. The reviewer edits the Malay correction, chooses the category and target, records HTTPS source URL(s) and an evidence note, and confirms verification.
5. DPO also requires a negative original answer, a distinct preferred answer, and explicit permission/de-identification. Reject context-dependent prompts that cannot stand alone unless a separately reviewed dataset includes their full conversation.
6. Approval updates the review, audit and jobs in **one transaction**, with version conflict detection. A second reviewer cannot silently overwrite the decision.

Allowed categories: `retrieval_failure`, `guardrail_overstrictness`, `format_error`. The latter includes linguistic errors. Approval rate is approved / (approved + rejected), not factual accuracy. Category distribution covers all ingested feedback.

## 4. Endpoint specification

All responses are JSON with `Cache-Control: no-store`. All endpoints except login require `Authorization: Bearer <Supabase access token>` from a confirmed active reviewer. Cross-origin browser requests are denied.

| Endpoint | Method | Purpose |
|---|---|---|
| `/api/v1/admin/login` | POST | Email/password sign-in; admin membership required |
| `/api/v1/admin/list?status=pending&offset=0&category=format_error&search=ayat` | GET | Server-filtered inbox, 25 rows/page |
| `/api/v1/admin/stats` | GET | Complete-dataset counts, not just the current page |
| `/api/v1/admin/approve-feedback` | POST | Verified correction + transactional job creation |
| `/api/v1/admin/reject-feedback` | POST | Reject pending review, with audit and no job |
| `/api/v1/admin/jobs?offset=0` | GET | Worker queue state |
| `/api/v1/admin/export?offset=0` | GET | Approved DPO candidates, 500 rows/page |
| `/api/v1/admin/logout` | POST | Revoke session and clear client state |

Approval body:

```json
{
  "id": "11111111-1111-4111-8111-111111111111",
  "version": 1,
  "corrected_response": "Tanda soal digunakan pada akhir ayat tanya.",
  "error_category": "guardrail_overstrictness",
  "deployment_type": "both",
  "evidence_urls": ["https://prpm.dbp.gov.my/"],
  "evidence_note": "Replace with the specific source passage checked by the reviewer.",
  "evidence_verified": true,
  "dataset_consent": true
}
```

The example homepage URL is illustrative; reviewers must record the specific source page that actually supports their correction. `reviewed_by` is derived from the authenticated session in PostgreSQL, never accepted from the request.

Successful response:

```json
{"review":{"status":"approved","version":2},"processing":"queued","automatically_trained":false}
```

Status codes: 400 invalid JSON/parameters, 401 sign-in required/expired, 403 non-admin/cross-origin, 404 unknown review, 409 stale/already reviewed, 413 oversized body, 422 evidence/target/consent validation, 429 throttled, 503 storage/configuration unavailable. The UI does not claim success until the server confirms the transaction.

## 5. JavaScript DPO exporter

```js
import {exportDPO} from './admin/domain.js';
const {content, count, excluded} = exportDPO(approvedReviews, 'jsonl');
// content: one {prompt,chosen,rejected} per line; excluded: counts by reason.
```

The dashboard paginates all approved DPO candidates independently of current inbox filters and exports a downloadable JSON/JSONL Blob. It filters unapproved/unverified/unconsented records, non-negative originals, empty/identical pairs and exact duplicates. Keep export files private. Demo downloads carry `demo` in their filename and must never be used for training.

Schema and authentication follow [Supabase RLS](https://supabase.com/docs/guides/database/postgres/row-level-security) and [database function guidance](https://supabase.com/docs/guides/database/functions); preference records use the [Hugging Face TRL DPO format](https://huggingface.co/docs/trl/dpo_trainer).

## Verification and release limits

The migration is executed in an embedded PostgreSQL engine (PGlite) with test Auth users/roles: non-admin RLS, direct-write denial, evidence gating, stale versions, audit/job atomicity, and worker leases are exercised. This does not substitute for applying it and testing real Supabase Auth in your project. API tests cover revoked sessions, role denial, safe errors and pagination. CPU worker tests cover provenance, incremental ingestion, scope and replay. The browser demo tests validate interaction, not factual accuracy of corrections.

Before live activation: configure Supabase, grant reviewer accounts, set sign-in protections, back up and verify the migration on staging, activate the H200 worker, approve one source-verified staging correction, verify its exact-query answer and artifact provenance, then validate a signed-out browser cannot read live feedback. No credentials or provisioned Supabase instance are supplied by this repository.
