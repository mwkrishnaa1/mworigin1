# MWOrigin Complete Defect and Gap Inventory

**Updated:** 2026-12-26
This is the consolidated starting index, not a claim that every row is a production vulnerability. Findings are based on repository code and disposable local checks; no penetration test or production access occurred.

## P0 — Public data and document exposure

| ID | Finding | State / next action | Evidence |
|---|---|---|---|
| P0-01 | Baseline public seller/site serializers exposed fields outside the intended public allowlist. | Code-level allowlists and regression tests are present. Validate the deployed API and confirm public contact policy before release. | `backend/app/api/v1/public.py`, `backend/app/services/website.py`, `backend/app/schemas/models.py`; [security audit](docs/SECURITY_PRIVACY_AUDIT.md). |
| P0-02 | Verification documents were publicly reachable through static uploads. | New proof paths are protected and public `/uploads/proofs/*` is denied. Still validate legacy local/S3 objects, storage policy and malformed-file rejection. | `backend/app/api/v1/uploads.py`, `backend/app/services/verification_documents.py`, `backend/app/main.py`. |

## P1 — Security, trust and data integrity

| ID | Finding | State / next action | Evidence |
|---|---|---|---|
| P1-01 | Webhook SSRF risk from configurable seller/app destinations. | URL policy, send-time resolution, IP pinning, redirects disabled and redaction are locally tested. Add deployment egress restriction and dependency compatibility check. | `backend/app/core/webhook_urls.py`, `backend/app/services/safe_webhooks.py`, `backend/app/services/tasks.py`, network tests. |
| P1-02 | Forwarded-IP spoofing and process-local rate limiting. | Untrusted XFF ignored; Redis shared limiter path fails closed. Production still lacks verified proxy CIDRs and Redis service. | `backend/app/core/rate_limit.py`, `backend/app/core/config.py`, `deploy/docker-compose.prod.yml`. |
| P1-03 | Manual seller or supplier claims can be misread as independent trust/payment verification. | **Unresolved; start here.** Trace order update -> trust ledger -> public/admin/ad reporting; separate manual, supplier-reported, handover-verified and provider-verified evidence. | `backend/app/api/v1/seller_commerce.py`, `backend/app/services/trust_engine.py`, seller trust and public tracking schemas. |
| P1-04 | ORM/migration drift blocked safe release comparison. | Fresh SQLite is reconciled and clean at `crm003`; PostgreSQL and supported historical snapshots remain unverified. | [Database audit](docs/DATABASE_INTEGRITY_AUDIT.md), `backend/alembic/versions/crm003_remove_redundant_indexes.py`. |
| P1-05 | Jobs may be lost after destructive Redis `BLPOP` if worker crashes. | Unresolved; implement acknowledged queue/retry/dead-letter behavior and test worker restart. | `backend/app/workers/runner.py`, `backend/app/services/queue.py`. |
| P1-06 | Static `/health` does not establish DB/queue readiness. | Unresolved; preserve liveness and add dependency-aware readiness. | `backend/app/main.py`, `backend/Dockerfile`. |
| P1-07 | Production deployment and recovery policy are not verified. | Production Compose is a template; add Redis/worker, fail-closed settings, backups, restore, alerts and rollback rehearsal only in isolated environments. | `deploy/docker-compose.prod.yml`, [release plan](docs/PRODUCTION_RELEASE_PLAN.md). |
| P1-08 | PostgreSQL schema compatibility is unknown. | No safe disposable PostgreSQL was available; test before production migration. | Alembic chain, current source head `crm003`. |

## P2 — Privacy, access review and product completeness

| ID | Finding | State / next action | Evidence |
|---|---|---|---|
| P2-01 | General consent, privacy requests, export/deletion and retention are incomplete. | Obtain legal/product decisions; implement workflows using canonical User, with audit and retention tests. | [Security/privacy audit](docs/SECURITY_PRIVACY_AUDIT.md). |
| P2-02 | Admin PII read/export audit coverage is not fully inventoried across every route. | Complete route-by-route access audit, permissions and masking tests. | `backend/app/api/v1/admin.py`, CRM tests. |
| P2-03 | Native Ads billing/reconciliation/fraud/qualified-lead/verified-ROAS support is partial. | Continue only with product/commercial decisions; preserve organic ranking and source labels. | [Ads audit](docs/MINUTEWAY_SPONSORED_ADS_CURRENT_AUDIT.md), `backend/app/api/v1/ads.py`. |
| P2-04 | Brand/Creator memberships, collaboration and reporting are incomplete. | Compare against approved scope; keep compensation/payout and external metrics explicitly sourced. | Brand/collaboration/creator APIs and pages; [feature matrix](docs/FEATURE_GAP_MATRIX.md). |
| P2-05 | Full customer/seller/Brand/Creator/Admin browser acceptance is missing. | Browser automation was not available; run approved journeys and tenant/role checks when available. | Frontend pages and existing unit suites. |
| P2-06 | Main frontend JS chunk is 780.70 kB minified. | Measure and code-split; do not merely raise Vite’s warning limit. | `npm run build` output. |
| P2-07 | Provider integrations remain unverified or unimplemented. | Meta requires authorized app/account/scopes/KMS; payment/carrier/CRM/messaging need provider approval and real sandbox runs. | Config and integration foundations only. |

## P3 — Gated expansion

- Unified visitor/acquisition intelligence, broad event collection and AI recommendations: do not implement until legal basis/consent, minimization, retention, deletion, access and aggregation are decided.
- AdSense: keep disabled and limited to eligible public editorial pages until publisher approval, verified CMP, original-content/policy review, slot setup and accidental-click review.
- Additional checkout, escrow, payouts or marketplace payments: out of scope without explicit product/financial approval.

## Separate unmerged work

- `origin/fix/registration-500-audit`: commits `867cac8` and `e239a09`. Review before selectively integrating.
- `origin/issue-4-app-ecosystem-phase-0-1`: commits `daf0095` and `4ed9dbb`. Review sandbox isolation, migration, rate limits and CI before integrating.
- `origin/agents/minuteway-brand-creator-platform-complete-functi` and `origin/branding/mworigin-ebay-inspired` have no commits unique to the current `main` baseline.

See [MWORIGIN_COMPLETION_TRACKER.md](MWORIGIN_COMPLETION_TRACKER.md) for the immediate next actions and [MWORIGIN_NEXT_AGENT_HANDOVER.md](MWORIGIN_NEXT_AGENT_HANDOVER.md) for setup and architecture.
