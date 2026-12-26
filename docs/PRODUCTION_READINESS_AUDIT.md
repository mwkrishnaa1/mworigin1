# MWOrigin Production Readiness Audit

> **2026-12-26 follow-up:** The baseline findings below are historical for the code snapshot at
> `667ff03`. Phase 1 public-data/proof protections and Phase 2 webhook/proxy limiter defenses are
> now present in the working tree and the current backend suite passes. Schema metadata is clean on
> fresh SQLite at `crm003`; PostgreSQL is unverified. Evidence provenance, production egress/proxy
> configuration, Redis/worker reliability, readiness, backup/restore, browser E2E and production
> deployment remain open. See [current handover](../MWORIGIN_NEXT_AGENT_HANDOVER.md) and
> [completion tracker](../MWORIGIN_COMPLETION_TRACKER.md).

- **Audit date:** 2026-12-25
- **Repository:** `mwkrishnaa1/mworigin1`
- **Branch / HEAD:** `main` / `667ff03585eb0f9a72daad921de9a56d6cbb68eb` (`Hide seller entry points from customer accounts`)
- **Scope:** Read-only repository, migration, test, privacy, security, and deployment audit. No production database, provider, DNS, or deployment was accessed.

**Follow-on update:** this document records the audit snapshot above. Phase 1 code-level privacy changes made after that snapshot are summarized in [SECURITY_PRIVACY_AUDIT.md](./SECURITY_PRIVACY_AUDIT.md) and [PRODUCTION_RELEASE_PLAN.md](./PRODUCTION_RELEASE_PLAN.md); they are uncommitted and not deployed.

## Decision

**Not production-ready for public launch.** Core marketplace and seller commerce flows have meaningful local test coverage, and the current worktree passes the executed backend/frontend tests and build. However, direct public seller responses include tax and personal/business data without a field allowlist; verification files are under public static storage; configurable webhooks can reach unvalidated network destinations; manual seller-entered payment/fulfilment states feed “verified” trust reporting; the migration graph has reproducible ORM drift; PostgreSQL behavior and production recovery operations have not been verified.

This is a code/configuration review, not a penetration test or production deployment assessment. No exploitation was attempted. P0/P1 findings below are release gates, not assertions that a live deployment is currently exposed.

## Baseline and preservation

- `git status` reports `main...origin/main`; HEAD is `667ff03`. No fetch, commit, push, merge, reset, clean, or revert was performed.
- The worktree was already dirty with advertising and Customer CRM code/docs, including uncommitted `crm002`. Those changes were preserved. Validation was against this dirty worktree, not a pristine checkout.
- The only intended repository deliverables created by this audit are these six reports; test outputs were confined to disposable paths and build output is ignored. The older `MINUTEWAY_CURRENT_STATE_AUDIT.md` and `MINUTEWAY_NEXT_IMPLEMENTATION_PLAN.md` still describe the pre-CRM `ads002` state and are superseded by this report; they were left untouched.
- Configured remote: `https://github.com/mwkrishnaa1/mworigin1`. No remote operation was performed.

## Highest-priority blockers

| Priority | Finding and evidence | Impact | Required action and verification |
|---|---|---|---|
| **P0** | Public seller detail serializes `SellerOut` from `/sellers/{slug}`. `SellerOut` includes address, phone, WhatsApp, GSTIN, PAN and exact coordinates (`backend/app/api/v1/public.py:212`, `backend/app/schemas/models.py:218`). Published site payloads reuse the same schema (`backend/app/services/website.py:233`). | Anonymous callers can retrieve fields that should not be public by default, notably PAN/GSTIN and exact location. | Define a public response allowlist; keep private seller/admin data on separately authorized schemas. Add anonymous response-contract tests that assert sensitive fields are absent while approved public contact fields still work. |
| **P1** | Verification proof uploads are accepted in the `proofs` folder (`backend/app/api/v1/uploads.py:9`) and `/uploads` is mounted as unauthenticated static content (`backend/app/main.py:83`). Verification records store proof paths (`backend/app/schemas/models.py:1441`). | Anyone who learns a proof path can fetch the file without owner/admin authorization. Random names are not access control. | Move proofs to private storage and serve via owner/admin-authorized retrieval; stop public serving of existing proof paths. Test anonymous, owner, admin, and cross-seller access. |
| **P1** | Webhook URLs are checked for HTTP(S) scheme only (`backend/app/schemas/models.py:2125`); seller and app deliveries call `httpx.post` without destination/IP validation (`backend/app/services/tasks.py:51`, `:94`). | An authenticated tenant can induce requests to private, link-local, or metadata services from the application network. | Apply a shared send-time destination policy, block unsafe IP ranges and DNS rebinding, and enforce outbound egress controls. Keep redirects disabled or validate each hop. Test without contacting real external hosts. |
| **P1** | Seller order updates record seller-entered delivery/payment states as `verified` and may create `payment.captured` (`backend/app/api/v1/seller_commerce.py:260`, `:274`); trust summaries count status values as verified orders (`backend/app/services/trust_engine.py:318`). External tracking has no explicit evidence-provenance field in its response (`backend/app/schemas/models.py:2458`). | Seller-reported/manual claims can be confused with buyer handover verification or independent payment-provider evidence. | Preserve actor and source; distinguish seller-reported, supplier-reported, buyer-code-verified and provider-verified evidence in ledger, tracking, and analytics. Never imply a supplier callback independently verifies payment. |
| **P1** | Fresh SQLite `alembic check` fails at `crm002` with 20 migration-present/ORM-absent Brand/Creator columns, an enquiry status length mismatch, and index differences. No disposable PostgreSQL result is available. | Autogenerate cannot safely guide future migrations; production PostgreSQL compatibility is unknown. | Reconcile model intent and migration history before schema-dependent work. Test fresh and representative upgrade paths on disposable SQLite and PostgreSQL. Do not auto-apply generated column drops or uniqueness changes. |
| **P1** | Root `docker-compose.yml` uses fixed PostgreSQL credentials, a weak secret fallback, `COOKIE_SECURE=false`, and publishes backend ports; the safer `deploy/docker-compose.prod.yml` requires secrets and enables secure cookies. Neither path supplies verified backup/restore automation. | Using the root stack publicly would expose an unsafe configuration; even the production-oriented stack lacks demonstrated recovery readiness. | Document and enforce one supported production deployment path; remove unsafe production ambiguity; add tested backups/restores, health/readiness, and incident rollback gates. |
| **P1** | Rate limits are process-local and use the first `X-Forwarded-For` value without a trusted-proxy boundary (`backend/app/core/rate_limit.py:14`). The task queue falls back to an in-process daemon worker (`backend/app/services/queue.py:29`); the Redis worker runner exists but is not configured in production Compose (`backend/app/workers/runner.py:22`, `deploy/docker-compose.prod.yml`). `/health` returns a static `ok` (`backend/app/main.py:86`). | Limits can be spoofed or diverge across workers; in-process jobs can be lost at restart, and Redis jobs can stall without a running worker; health can be green while dependencies are unavailable. | Trust forwarding headers only from configured proxies, use shared production rate-limit state, deploy a durable worker with retry/dead-letter visibility, and make readiness check actual dependencies. Test proxy spoofing, worker restart/recovery, and dependency failure. |

## What is working and should be preserved

- A canonical `User` with separate seller, product/catalogue, enquiry/quotation, and order records is used for the core marketplace (`backend/app/models/entities.py:28`, `:54`, `:628`, `:723`, `:797`, `:1074`).
- The marketplace remains discovery/enquiry-oriented; seller websites own checkout. External checkout is recorded as a referral and supplier-reported events map to the canonical `Order`; this is not MWOrigin payment capture.
- Seller ownership checks, customer enquiry owner-or-admin access, role checks, CSRF protection for cookie-authenticated mutations, API-key hashing, and admin audit calls exist. Preserve these boundaries while adding capability membership or reporting.
- The Customer CRM implementation reuses canonical `User`, `Enquiry`, `Quotation`, `Order`, and append-only activity records. It does not introduce a separate customer/order system. Customer list/detail/export and lead history are covered by backend tests.
- Native sponsored ads have campaign, creative, placement, funding, event, conversion and admin review structures. They are distinct from Brand marketing campaigns and from third-party AdSense.
- Brand, Creator, App, trust, and seller website workspaces have real models/routes, but provider approval and production operation remain unverified.

## Verification performed

| Check | Result |
|---|---|
| Backend suite, run from a disposable temporary working directory so the repository’s ignored `backend/test_minuteway.db` was not touched | **75 passed**, one Starlette/httpx `TestClient` deprecation warning. |
| `cd frontend && npm test` | **10 passed**, 4 test files. |
| `cd frontend && npm run build` | TypeScript check and Vite production build passed. Vite warned that the main JavaScript bundle is **780.09 kB**, over the 500 kB advisory threshold. |
| Disposable SQLite `alembic upgrade head → downgrade ads002 → upgrade head → current` | Passed; current revision is **`crm002 (head)`**. |
| Disposable SQLite `alembic check` | **Failed, exit 255**, with the exact drift summarized in [DATABASE_INTEGRITY_AUDIT.md](./DATABASE_INTEGRITY_AUDIT.md). No generated migration was applied. |
| PostgreSQL migration/restore validation | **Not verified**; no safe disposable PostgreSQL instance was available. |
| Browser end-to-end, penetration test, production deployment, live OAuth/payment/carrier/provider validation | **Not run**. No external provider calls or production access were made. |

## Google AdSense: separate and not launch-ready

The AdSense slot helper is gated to three editorial guide paths, explicit configuration, and a consent event; the default consent state is false (`frontend/src/lib/ads.ts:40`, `frontend/src/components/AdSlot.tsx:13`). This is a fail-closed integration hook, not proof of an active consent-management platform, publisher approval, valid account/slots, page eligibility, or policy compliance. Do not enable it globally or place it in checkout, payment, order confirmation, authentication, CRM, inbox, or admin workflows. Review content originality, responsive layout, ad density, accidental-click risk, privacy/consent and Google policy independently before any activation.

## Architecture and next decision

Keep the current modular FastAPI/React application and canonical commerce records. The production target and ordered plan are documented in [PLATFORM_ARCHITECTURE.md](./PLATFORM_ARCHITECTURE.md) and [PRODUCTION_RELEASE_PLAN.md](./PRODUCTION_RELEASE_PLAN.md).

**Recommended first three tasks:**

1. **Close public-data exposure:** explicit public seller/site schemas and private proof storage. This addresses the direct anonymous disclosure and is the P0 gate.
2. **Contain outbound SSRF and harden proxy/rate-limit boundaries:** fix seller and app webhook paths together; add deployment egress controls.
3. **Reconcile database metadata and evidence provenance:** document each drift item, test PostgreSQL on disposable data, and correct trust/payment semantics before expanding analytics or monetization.

Only after these gates should MWOrigin expand first-party analytics, ad billing/reconciliation, AdSense, provider integrations, or cross-workspace capabilities.

## Release acceptance gates

- Public API contract tests prove no PAN, GSTIN, private address, exact coordinates, or proof path is exposed by default.
- Proof storage is private, existing public paths are closed, and owner/admin/cross-tenant tests pass.
- Webhook and app-webhook send paths reject loopback, private, link-local, metadata, unsafe DNS answers and redirect re-entry; egress policy is independently verified.
- Seller/manual/supplier/provider evidence is distinctly labelled; manual “paid” does not create provider-verified or `payment.captured` evidence.
- `crm002` and the full chain upgrade from supported snapshots on disposable SQLite and PostgreSQL; schema check has no unexplained drift; downgrade/re-upgrade is tested where reversible.
- Production secrets, secure cookies, TLS, database exposure, backup/restore, readiness, queue durability, shared rate limits, logs/alerts and rollback are rehearsed in staging.
- Backend/frontend tests, TypeScript, production build, browser journeys, authorization/isolation tests, and deployment smoke tests pass. No browser or production claim is made from unit tests alone.
