# MWOrigin Production Release Plan

> **Handover update (2026-12-26):** The user explicitly authorized a reviewed preservation commit
> and push to the existing `origin/main`; this is not production deployment authorization. Phases
> 1 and 2 have code-level implementations and local test evidence. Phase 3 migration drift is
> reconciled on fresh SQLite at `crm003` and its downgrade/re-upgrade was tested. Phase 2 deployment
> topology/egress, Phase 3 PostgreSQL/evidence provenance, and Phase 4 operations remain open.
> Consult the [next-agent handover](../MWORIGIN_NEXT_AGENT_HANDOVER.md) and
> [completion tracker](../MWORIGIN_COMPLETION_TRACKER.md).

**Decision:** No public-production release from the audited state. This plan is gated; it is not authorization to modify production, deploy, or enable external providers.

## Current release posture

- Current worktree has working core marketplace, seller website/commerce, customer/seller enquiry, Customer CRM, trust, native ads, Brand/Creator, and app foundations.
- P0 public seller-data exposure and multiple P1 security, migration, evidence, and operations gaps remain.
- The current dirty worktree passed backend and frontend checks, but a passing unit suite does not establish PostgreSQL, browser, deployment, or provider readiness.
- `deploy/docker-compose.prod.yml` is more suitable than root Compose as a starting template, but production readiness still requires deployment-specific review, secrets, network, backups, monitoring, and recovery evidence.

## Ordered implementation phases

### Phase 0 — Approve scope and build a safe staging baseline

**No production mutation.**

- Preserve the dirty-tree baseline; review/commit work only under separate explicit approval.
- Create disposable SQLite and PostgreSQL environments plus a production-like staging environment with no production credentials/data.
- Define approved public seller fields, proof retention, privacy requests, trust evidence vocabulary, supported proxy topology, and production runbook owner.
- Capture current API/schema/backup baselines and agree on rollback/restore criteria.

**Gate:** written decisions and staging environment are available; no unresolved instruction to use a live database.

### Phase 1 — Close public data and proof-file exposure (P0)

- Replace `SellerOut` reuse in anonymous seller and published-site payloads with allowlisted public schemas.
- Keep private seller fields on authenticated seller/admin APIs; preserve only approved public contact/location data.
- Move verification proofs to private storage and add authorized owner/admin retrieval. Disable static access to legacy proof paths without deleting files.
- Harden upload decoding and size checks.

**Working-tree update:** the public seller allowlist, private seller schema, public product/catalogue/site owner-name, tax and exact-inventory field exclusion, trust/creator payload redaction, private proof upload/retrieval routes, static proof denial and access audit events are implemented. Backend tests: **77 passed**; frontend tests: **10 passed**; TypeScript and production build passed. The build retains the existing **780.70 kB** main-chunk advisory. No schema migration was required. Business phone/WhatsApp and explicitly configured published website contact remain public. This work is uncommitted and has not been deployed.

**Remaining acceptance:** verify malformed image content handling; test existing S3 proof retrieval against the actual private storage configuration; run browser journeys when a browser environment is available; confirm existing product/site media still renders.

### Phase 2 — Contain outbound requests and abuse boundaries (P1)

- Apply one URL safety policy to seller webhooks and app webhooks at configuration and dispatch.
- Revalidate resolved A/AAAA addresses at send time, reject unsafe/mixed results and userinfo, prevent redirect re-entry, defend against DNS rebinding, and constrain network egress.
- Configure trusted proxy ranges and shared rate limiting. Do not trust arbitrary `X-Forwarded-For`.
- Redact network errors and secrets from seller-readable failures.

**Working-tree update:** the shared URL policy, send-time DNS validation/pinning, redirect refusal, environment proxy isolation and redacted delivery errors are implemented for seller/app webhooks. Trusted-proxy extraction and Redis-backed atomic rate limiting fail closed on configured Redis errors. Focused tests are included in the full passing backend suite. Actual production proxy CIDRs, Redis service, outbound egress rules and deployed behavior remain unverified.

**Acceptance:** deterministic resolver/transport tests cover local/private/link-local/metadata, IPv4-mapped IPv6, DNS changes and redirects; safe public test endpoint succeeds; no cross-tenant access; proxy spoof test passes.

### Phase 3 — Reconcile schema and evidence provenance (P1)

- Resolve each drift item in [DATABASE_INTEGRITY_AUDIT.md](./DATABASE_INTEGRITY_AUDIT.md) on disposable SQLite and PostgreSQL.
- Do not generate or apply destructive migrations from the current autogenerate output. Check duplicate data before any uniqueness constraint.
- Keep trust ledger append-only. Distinguish manual seller action, supplier-reported callback, handover-code verification and independent provider verification.
- Update trust pages, order tracking, Admin CRM, campaign reports and conversion metrics to retain the evidence source.

**Working-tree update:** ORM omissions and the status-width declaration were reconciled to the existing migrated schema. New `crm003` removes only six redundant non-unique indexes already backed by preserved unique constraints. Fresh disposable SQLite `upgrade head`, `alembic check`, `downgrade crm002`, re-upgrade and canonical enquiry preservation pass. PostgreSQL and representative historical data remain unverified. Evidence provenance changes are still pending; seller/manual payment must not be reported as independent provider verification.

**Acceptance:** fresh and supported prior-schema upgrade tests pass on both databases; no unexplained drift; the migration downgrade/re-upgrade is tested where safe; seller-entered “paid” does not become provider-verified `payment.captured`; public/reporting UI labels provenance.

### Phase 4 — Production reliability and operations (P1)

- Enforce a single documented production deployment path; fail closed on missing secrets and insecure cookie/configuration settings.
- Remove direct public access to the database and backend service ports; verify TLS, CORS, trusted proxy, security headers and outbound egress.
- Add PostgreSQL backup schedule, retention, encryption and restore drills; verify file/object backup separately.
- Wire the existing Redis worker runner into production operations; add database/queue readiness, durable jobs and worker lifecycle, retry/dead-letter visibility, structured redacted logs, metrics and alerts.
- Rehearse schema rollout, smoke tests, rollback and incident response in staging.

**Acceptance:** restore drill meets agreed RPO/RTO; worker restart/outage does not silently drop critical jobs; readiness fails when database/queue requirements are unavailable; staged deployment and rollback are demonstrated.

### Phase 5 — Product expansion only after release gates

- Add unified, privacy-conscious first-party analytics only after consent, retention, deletion, access and aggregation are approved.
- Complete native advertising billing/reconciliation, fraud controls, policy moderation and reliable conversion attribution as a separate business launch.
- Evaluate AdSense independently for selected editorial pages only; no workspace-wide script.
- Add provider-specific integrations only with provider approval, scoped credentials, webhook security, retries, idempotency and an owner for operations.
- Add generalized multi-business/capability membership only when product access requirements and migration paths are specified.

## Test and release matrix

| Layer | Required evidence |
|---|---|
| Backend unit/API | Full suite plus focused public-data, proof access, webhook SSRF, proxy trust, CRM masking/export, trust provenance, payment/order integrity, role and tenant-isolation tests |
| Frontend | Unit tests, TypeScript, production build, responsive/accessibility review, customer/seller/brand/creator/developer/admin browser journeys |
| Database | Fresh and supported prior-version upgrade on disposable SQLite and PostgreSQL; schema comparison; uniqueness/data checks; safe downgrade/re-upgrade; backup restore |
| Security | Dependency review, auth/CSRF/access-control tests, SSRF/DNS/redirect tests, upload content validation, secret/log review, rate-limit proxy tests |
| Operations | TLS and network review, readiness, Redis worker restart/retry, logs/alerts, backup/restore, deployment smoke test and rollback rehearsal |
| External providers | Sandbox/approval and credential verification for each provider; do not infer live capability from local configuration or mocks |

## Exact production acceptance criteria

1. All P0/P1 findings are closed or have a formally approved, time-bounded risk exception; no unresolved direct public disclosure or SSRF path.
2. `alembic check` reports no unexplained differences on a fresh supported schema; PostgreSQL upgrade and restore rehearsal pass on a disposable/staging copy.
3. Backend/frontend tests, TypeScript, build, browser smoke journeys, authorization/isolation and security tests pass; bundle warning is addressed or explicitly accepted with measured impact.
4. Only strong managed secrets are used; cookies are secure; TLS, CORS, trusted proxies, egress restrictions and database network isolation are verified.
5. Database and media backup/restore, queue durability, readiness, monitoring, incident response and rollback are exercised and documented.
6. Privacy notice, approved public data policy, consent, retention, deletion/export and admin access auditing are reviewed and signed off.
7. Payments, orders, ad revenue and provider reports identify whether amounts/states are manual, supplier-reported, provider-verified, or unverified.
8. No production deployment, migration, domain/DNS change or provider enablement occurs without separate explicit approval.

## Must not build or enable yet

- Do not enable Google AdSense or inject third-party ads across the app.
- Do not build broad visitor tracking, fingerprinting, user intelligence dashboards, or AI recommendations before privacy/data lifecycle approval.
- Do not add platform payments, escrow, payouts, marketplace checkout, or seller balance accounting.
- Do not report clicks, referrals, seller-entered payment states or supplier callbacks as confirmed sales/provider-verified revenue.
- Do not add new analytics/membership/schema tables until migration drift is resolved.
- Do not claim live Meta, Shopify, CRM, messaging, shipping, payment, or production integrations without provider and end-to-end evidence.
