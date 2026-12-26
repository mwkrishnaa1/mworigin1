# MWOrigin — Next Agent Handover

**Prepared:** 2026-12-26
**Repository:** `mwkrishnaa1/mworigin1`
**Working branch:** `main`
**Pre-handover base:** `667ff03585eb0f9a72daad921de9a56d6cbb68eb`
**Current source of truth:** this handover plus [MWORIGIN_COMPLETION_TRACKER.md](MWORIGIN_COMPLETION_TRACKER.md), [MWORIGIN_COMPLETE_DEFECT_INVENTORY.md](MWORIGIN_COMPLETE_DEFECT_INVENTORY.md), and the linked audit reports. This replaces the older snapshot in [PROJECT_HANDOVER.md](PROJECT_HANDOVER.md), which should be treated as historical where it conflicts.

This is a code and documentation handover, not a production release approval. The user explicitly authorized committing and pushing the preserved work to the existing `origin/main`. No production database, deployment, DNS, credentials, external providers, or live webhook destinations were used.

The user-confirmed product name is **MWOrigin**. Older code, API names, environment variables and historical documents still contain `MinuteWay`; do not perform a broad rename as part of preservation.

## A. Project overview

MWOrigin is a B2B/B2C product, seller and supplier discovery platform. Buyers discover businesses/products and submit seller-scoped business enquiries. A seller may operate its own `/site/:slug` storefront and take orders there. MWOrigin is not the marketplace merchant of record and does not provide escrow, platform payouts, or general marketplace checkout.

### Architecture

- `backend/`: FastAPI, SQLAlchemy 2, Alembic; SQLite for local development and PostgreSQL for deployment.
- `frontend/`: React 18, TypeScript, Vite; customer, seller, Brand, Creator, Admin and Developer experiences.
- `deploy/`: production-oriented Docker Compose and Caddy configuration. It is a template, not a verified live deployment.
- `backend/app/api/v1/`: versioned route handlers.
- `backend/app/models/` and `backend/app/schemas/`: canonical ORM entities and API contracts.
- `backend/app/services/`: commerce, trust, advertising, integrations, storage and task logic.
- `backend/alembic/`: migration graph. Current source head is `crm003`.
- `backend/tests/` and `frontend/src/**/*.test.*`: automated tests.
- `docs/`: current-state, security, database, CRM, advertising and release-planning evidence. See Section G for the non-duplicated audit sources.

Canonical `User`, `Seller`, `Product`, `Enquiry`, `Quotation` and `Order` records must remain the source of truth. Enquiries are split per seller. Website orders are distinct from marketplace enquiries. A click, referral or supplier callback is not proof of an independently verified sale or payment.

## B. Completed work and evidence

### Core marketplace and Seller Commerce

- Discovery, seller/product/catalogue pages, basket-to-enquiry flow, per-seller enquiries, enquiry lifecycle, seller quotations, seller CRM, seller websites, website checkout/order records, inventory, tracking, export and seller analytics are implemented in the repository.
- These workflows have backend/frontend automated coverage, but no current browser end-to-end or live-provider verification is claimed.
- Seller website checkout is conditional on site settings; payment methods remain COD/manual. No live payment gateway, escrow or payout implementation is claimed.
- Relevant areas: `backend/app/api/v1/`, `backend/app/services/website.py`, `backend/app/models/entities.py`, `frontend/src/pages/`, `frontend/src/components/WebsiteView.tsx`.

### Customer CRM

- Admin customer list, search/filter/pagination, metrics, masking, Customer 360, canonical enquiries/quotations/orders, lead stage/priority/assignment, manual activities, follow-ups, audit events and CSV export use existing canonical records.
- Migration `crm002` adds lead metadata and customer activities. `crm003` removes redundant indexes already covered by existing unique constraints; it does not delete canonical data.
- Admin CRM is tested by the current backend suite. Browser/E2E and production-scale behavior are not verified.
- Relevant files: `backend/app/api/v1/admin.py`, `backend/alembic/versions/crm002_admin_customer_intelligence.py`, `backend/alembic/versions/crm003_remove_redundant_indexes.py`, `frontend/src/pages/admin/Customers.tsx`.
- Details: [CRM implementation](docs/MINUTEWAY_CUSTOMER_CRM_IMPLEMENTATION.md) and [CRM migration verification](docs/MINUTEWAY_CUSTOMER_CRM_MIGRATION_VERIFICATION.md).

### Public-data and verification-document protections

- Public Seller/site/product/catalogue/trust/creator payloads were narrowed; seller tax identifiers, private address/owner fields, exact coordinates/inventory and internal moderation details are no longer returned in the reviewed public contracts.
- Verification documents use protected seller/admin retrieval; `/uploads/proofs/*` is denied by the public static mount and access is audited.
- This is code-level evidence only. Existing S3/private object policy, legacy proof retrieval, malformed image decoding, browser rendering and deployment behavior were not verified.
- Relevant files: `backend/app/api/v1/public.py`, `backend/app/api/v1/uploads.py`, `backend/app/services/verification_documents.py`, `backend/app/services/storage.py`, `backend/app/main.py`, `backend/app/services/website.py`, `backend/app/api/v1/seller_trust.py`.

### Outbound webhook and rate-limit hardening

- Seller and app webhook URLs receive syntax/policy validation, send-time DNS resolution, non-public address rejection, IP pinning, redirect refusal, proxy-environment isolation and response/error redaction.
- Rate limiting ignores untrusted `X-Forwarded-For`; trusted proxy CIDRs are configurable. When Redis is configured, an atomic shared sliding window is used and Redis failure returns 503 rather than silently switching to process-local state.
- Current full backend tests pass, including the network-security tests. Tests use resolver/transport fakes and do not contact live destinations.
- Remaining deployment requirements: configure actual proxy CIDRs, Redis, restrictive egress and production service topology; compatibility of the pinned httpcore backend hook with future dependency upgrades needs revalidation.
- Relevant files: `backend/app/core/webhook_urls.py`, `backend/app/services/safe_webhooks.py`, `backend/app/core/rate_limit.py`, `backend/app/core/config.py`, `backend/app/services/tasks.py`, `backend/app/services/apps.py`, `backend/tests/test_network_security.py`.

### Schema reconciliation

- ORM now declares the Brand/Creator fields that migrations already create; enquiry status matches the actual 20-character canonical status width (`converted_externally` is 20 characters).
- Redundant non-unique lookup indexes that duplicated unique constraints were removed by forward revision `crm003`; the constraints themselves remain.
- Fresh disposable SQLite `upgrade head` and `alembic check` pass. Downgrade/re-upgrade from `crm003` passed and a canonical `converted_externally` enquiry remained present.
- PostgreSQL and representative pre-existing production/staging data were not available and remain unverified.

### Brand, Creator, sponsored ads, Admin and App Marketplace

- Brand and Creator use separate workspaces backed by canonical MinuteWay/MWOrigin user/business/product relationships. Campaigns, collaboration, creator profile/social/moderation and deliverable revision foundations are implemented, but the complete requested product lifecycle is not.
- Native sponsored ads have campaign/creative/placement/budget/event/conversion structures and advertiser/admin interfaces. Billing/reconciliation, fraud resistance, qualified-lead guarantees, broad placements and verified revenue attribution remain incomplete. Sponsored labels and ad ranking must not silently alter organic relevance.
- Admin verification/moderation, trust, audit, users/customer CRM, apps and ad controls exist. Route-by-route PII audit coverage and retention/deletion are not complete.
- App developer marketplace and installation foundations exist. The separate remote `issue-4-app-ecosystem-phase-0-1` branch contains additional developer test-store work not merged into `main`; see Section E.
- Relevant reports: [feature gap matrix](docs/FEATURE_GAP_MATRIX.md), [sponsored ads audit](docs/MINUTEWAY_SPONSORED_ADS_CURRENT_AUDIT.md), [security/privacy audit](docs/SECURITY_PRIVACY_AUDIT.md).

### Integrations, analytics and AdSense

- External supplier checkout is referral tracking with supplier-reported event ingestion; it is not MWOrigin payment capture.
- Instagram/Meta OAuth and token storage are configuration-gated foundations. No Meta app approval, live OAuth, real account connection, production KMS setup or provider metrics were verified.
- AdSense remains a disabled, editorial-path-only integration hook. No publisher approval, verified CMP, `ads.txt`, slot credentials, or policy review exists. Do not enable globally or on private/workflow pages.
- General visitor intelligence, broad first/last-touch acquisition tracking and evidence-backed AI recommendations are not complete and remain gated on privacy/legal decisions.

### Verification performed for this handover

- Backend: full suite passed (95 tests; one Starlette/httpx deprecation warning).
- Frontend: 10 tests passed in four files.
- Frontend TypeScript and production Vite build passed; Vite reports a 780.70 kB minified JavaScript chunk over its 500 kB advisory.
- Fresh disposable SQLite migration to `crm003`: passed.
- `alembic check` on that fresh schema: “No new upgrade operations detected.”
- Disposable SQLite `crm003 -> crm002 -> crm003`: passed; canonical enquiry data remained.
- `git diff --check` and final staged secret review must be performed before commit.
- Not performed: PostgreSQL checks, browser/E2E, live provider tests, production deployment, backups/restores, security penetration testing.

## C. Current application status

“Complete and verified” below means locally covered by code/tests, not production certification.

| Module | Status | Actual state |
|---|---|---|
| Public marketplace discovery and per-seller enquiries | **COMPLETE AND VERIFIED** | Core automated backend/frontend checks pass; no browser or production verification. |
| Seller Commerce and seller website orders | **PARTIALLY IMPLEMENTED** | Core flows exist; payment gateway, payouts, carrier/vendor sync, browser journeys and production operations are absent/unverified. |
| Admin Customer CRM | **COMPLETE AND VERIFIED** (local code paths) | Canonical records, lead metadata, activities, masking/export and admin checks are present and automated tests pass; privacy lifecycle and browser E2E remain. |
| Brand Platform | **PARTIALLY IMPLEMENTED** | Separate workspace, account/business links and campaign/collaboration foundations exist; full team, lifecycle and reporting acceptance is incomplete. |
| Creator Workspace | **PARTIALLY IMPLEMENTED** | Profiles, social/content/moderation and collaboration foundations exist; complete product lifecycle and provider verification are incomplete. |
| Instagram/Meta | **BLOCKED BY EXTERNAL ACCESS** | Configuration/OAuth foundation only; no approved/connected provider account or verified production KMS/callback. |
| Native sponsored ads | **PARTIALLY IMPLEMENTED** | Campaign, creatives, placements, budget/event/conversion foundations exist; billing, fraud controls and reliable revenue attribution are incomplete. |
| AdSense | **BLOCKED BY EXTERNAL ACCESS** | Disabled configuration hook; publisher approval, consent platform, slots, `ads.txt` and policy sign-off unavailable. |
| Admin verification/trust/moderation | **PARTIALLY IMPLEMENTED** | Local routes and tests exist; evidence provenance, broad sensitive-read logging, privacy retention and deployment checks remain. |
| Developer/App Marketplace | **PARTIALLY IMPLEMENTED** | Base marketplace exists; unmerged remote developer test-store work needs review; vendor integrations are not verified. |
| Schema/migrations | **COMPLETE AND VERIFIED** on fresh SQLite | Single head `crm003`; fresh upgrade/check/round-trip pass. PostgreSQL and real-data snapshot remain unverified. |
| Webhook/limiter hardening | **IMPLEMENTED BUT NOT VERIFIED** for deployment | Code/test paths pass locally; actual egress, proxy chain, Redis and network environment are not configured/verified. |
| Production reliability/operations | **PARTIALLY IMPLEMENTED** | Production Compose template and worker runner exist; Redis/worker wiring, durable ack/retry/dead-letter, readiness, backup/restore rehearsal and alerts remain. |
| Unified analytics and recommendations | **NOT IMPLEMENTED** as a complete system | Existing site/ad/CRM/order/audit records are separate; no general consent-aware event warehouse or recommendation engine. |

## D. Pending work — exact starting point

Priority order is release risk, not feature excitement. The tracker has task IDs and status.

### 1. Critical security and integrity

**SEC-01 — Correct trust/payment evidence provenance**

- **Status/root cause:** unresolved. Seller-entered/manual order updates and supplier callbacks can be confused with independently verified payment/order evidence in trust summaries or event labels.
- **Start:** inspect `backend/app/api/v1/seller_commerce.py`, `backend/app/services/trust_engine.py`, `backend/app/api/v1/seller_trust.py`, public order schemas/tracking and ad conversion reporting.
- **Next action:** trace the seller “paid” and delivery transitions into order/trust records; preserve historical append-only records; distinguish manual seller-reported, supplier-reported, buyer handover verified and payment-provider verified states.
- **Dependencies:** product decision on evidence vocabulary; no provider credential is needed for the local semantic fix.
- **Acceptance/tests:** manual “paid” cannot emit provider-verified `payment.captured`; public/admin summaries label the source; supplier callbacks remain clearly supplier-reported; historical ledger is not silently rewritten; add focused API/service regression tests.

### 2. High-priority security and privacy

**SEC-02 — Complete deployment boundaries for outbound requests and limiter**

- **Status/root cause:** app defenses are locally tested; deployment egress, proxy chain and shared Redis are not configured. `deploy/docker-compose.prod.yml` lacks Redis/worker and trusted-proxy settings.
- **Start:** `backend/app/core/rate_limit.py`, `backend/app/services/safe_webhooks.py`, `deploy/docker-compose.prod.yml`, `frontend/nginx.conf`, `deploy/Caddyfile`.
- **Next action:** document the actual hop/network topology and set only verified trusted proxy CIDRs; add a Redis service with health checks in production Compose; enforce egress policy at the platform/firewall. Do not guess proxy subnets.
- **Dependencies:** deployment owner/network approval; no production access is authorized.
- **Acceptance/tests:** direct spoofed XFF is ignored; trusted chain resolves to the real client; Redis outage fails closed; webhook redirects/private/mixed DNS are rejected; Compose topology is testable without live targets.

**PRIV-01 — Finish privacy and proof lifecycle**

- **Status/root cause:** access protections exist, but existing S3 policy, legacy proof objects, decoded-image validation, customer export/deletion/retention and generalized consent lifecycle are not fully proven.
- **Start:** `backend/app/services/verification_documents.py`, `backend/app/services/storage.py`, upload routes and `docs/SECURITY_PRIVACY_AUDIT.md`.
- **Next action:** add safe image decoding/content validation and a documented legacy proof/S3 migration plan; inventory all admin PII reads/exports; obtain legal/product decisions for consent, retention and deletion before adding broad analytics.
- **Dependencies:** authorized private S3 test bucket and privacy/legal policy approval for external verification.
- **Acceptance/tests:** anonymous/cross-tenant proof access denied; owner/admin retrieval and audit work; malformed files rejected; retention/export/delete flows use canonical user identity and audit records.

### 3. Database and data integrity

**DB-01 — Validate supported PostgreSQL and historical upgrade paths**

- **Status/root cause:** SQLite `crm003` head is clean; there was no safe disposable PostgreSQL DB or representative old snapshot.
- **Start:** `backend/alembic/versions/`, `backend/alembic.ini`, `docs/DATABASE_INTEGRITY_AUDIT.md`.
- **Next action:** provision an isolated disposable PostgreSQL database (no production credentials/data), apply `alembic upgrade head`, run `alembic check`, and exercise the CRM/ads/enquiry writes. Verify a supported prior revision snapshot if available.
- **Dependencies:** isolated Postgres service/version matching deployment; not production credentials.
- **Acceptance/tests:** single head `crm003`; clean schema comparison; foreign keys/indexes/data survive upgrade; safe downgrade/re-upgrade where defined; record exact version and output.

### 4. Authentication and user-role separation

**AUTH-01 — Review unmerged registration fixes**

- **Status/root cause:** `origin/fix/registration-500-audit` has commits `867cac8` and `e239a09` not reachable from `main`; no content from those commits is in current working tree.
- **Start:** compare those commits with `backend/app/api/v1/auth.py`, `backend/app/models/entities.py`, frontend auth APIs, and tests.
- **Next action:** code-review the branch for uniqueness/race, migration and existing-role compatibility; selectively merge/cherry-pick only after tests and schema review. Do not rewrite the branch.
- **Dependencies:** local repo access (already present); no external credentials.
- **Acceptance/tests:** customer/seller/Brand/Creator signup and duplicate/concurrent uniqueness errors are handled correctly; full auth suite and migration check pass.

### 5. Customer and Seller workflows

**FLOW-01 — Browser acceptance and remaining workflow gaps**

- **Status/root cause:** core CRM and commerce routes are automated, but no browser runner was available. Provider communications are not delivery-confirmed.
- **Start:** `frontend/src/pages/admin/Customers.tsx`, customer/seller website checkout, buyer account pages, and `backend/tests/`.
- **Next action:** add/use an approved browser E2E environment and run journeys for enquiry-to-quote, CRM detail/follow-up, website guest/login checkout, order tracking and seller redirects.
- **Dependencies:** browser automation environment; no provider account for local browser flows.
- **Acceptance/tests:** role/tenant boundaries, mobile/responsive behavior, keyboard/accessibility basics and no cross-seller data leakage.

### 6. Brand and Sponsored Ads

**ADS-01 — Close monetization controls without misreporting**

- **Status/root cause:** native ads are partial; billing/reconciliation, robust click fraud controls, complete moderation/targeting, qualified leads and reliable ROAS are missing.
- **Start:** `backend/app/models/advertising.py`, `backend/app/api/v1/ads.py`, `frontend/src/pages/advertising/AdvertiserAds.tsx`, `frontend/src/components/SponsoredAdSlot.tsx`, `docs/MINUTEWAY_SPONSORED_ADS_CURRENT_AUDIT.md`.
- **Next action:** review ad delivery so paid slots are explicitly labelled and organic ranking is unchanged; complete only approved budget/billing/fraud gaps. Keep CPC/CPM/CPL provenance exact and ROAS unavailable absent verified revenue.
- **Dependencies:** product/commercial policy for billing, inventory and fraud; payment provider only if a real payment flow is approved.
- **Acceptance/tests:** no paid organic rank boost; placement labels always visible; impression/click tests are idempotent/rate-limited; supplier referral/click never equals sale; advertiser isolation holds.

**BRAND-01 — Finish Brand and creator collaboration lifecycle**

- **Status/root cause:** workspace, campaign and collaboration foundations exist; complete memberships, lifecycle, verified analytics and compensation/settlement are not established.
- **Start:** `backend/app/api/v1/brand.py`, `backend/app/api/v1/collaborations.py`, `backend/app/api/v1/creator_social.py`, respective frontend Brand/Creator pages.
- **Next action:** compare current routes/pages against the approved product scope; implement missing safe local lifecycle controls before compensation or external metrics.
- **Dependencies:** product choices on seller-linked Brand authority and creator compensation; no Meta access for local lifecycle tests.
- **Acceptance/tests:** canonical account/business ownership, campaign/collaboration transitions, approvals/revisions, permissions, audit and no fabricated metrics.

### 7. Creator and Instagram

**META-01 — Obtain external Meta approval and verify integration**

- **Status/root cause:** OAuth foundation only; no real connection/approval/KMS callback tests.
- **Start:** Instagram/Meta configuration in `backend/app/core/config.py` and connection routes/services.
- **Next action:** after app-owner approval, configure sandbox credentials, callback URL, scopes, token KMS and webhook verification; test least privilege and token rotation.
- **Dependencies:** authorized Meta app and account, approved scopes, secure KMS and callback endpoint.
- **Acceptance/tests:** real test account connects/revokes; tokens never leak; provider data is clearly sourced; no scraping or inferred metrics.

### 8. Admin and App Marketplace

**APP-01 — Review isolated developer test-store branch**

- **Status/root cause:** remote `origin/issue-4-app-ecosystem-phase-0-1` contains commits `daf0095` and `4ed9dbb`, not reachable from `main`.
- **Start:** compare branch migrations, `backend/app/api/v1/developer.py`, `backend/app/services/developer_sandbox.py`, `frontend/src/pages/developer/Apps.tsx`, and tests.
- **Next action:** review isolation, rate limits, API/CSRF authorization, migration compatibility and CI; merge only after a separate safe validation.
- **Dependencies:** repo branch access; no production credentials.
- **Acceptance/tests:** app test-store data isolated per developer/app, request quotas enforced, logs scoped, migration and frontend suite pass.

**ADMIN-01 — Finish sensitive admin access and retention audit**

- **Status/root cause:** admin role/audit exists; route-wide sensitive-read/export and retention coverage is not proven.
- **Start:** `backend/app/api/v1/admin.py`, `backend/app/core/audit.py`, CRM tests.
- **Next action:** inventory PII reads/exports and add centralized permission/audit coverage without duplicating CRM records.
- **Dependencies:** privacy policy for retention and role definitions.
- **Acceptance/tests:** unauthorized role denied; sensitive list data masked; profile/export access audit is complete; cross-customer references return 404/denial.

### 9. Infrastructure and performance

**OPS-01 — Make production work durable and recoverable**

- **Status/root cause:** `backend/app/workers/runner.py` uses destructive `BLPOP`; a process crash after pop can lose a job. Production Compose does not run Redis or worker. `/health` is static liveness only. No verified backup/restore rehearsal exists.
- **Start:** `backend/app/services/queue.py`, `backend/app/workers/runner.py`, `backend/app/main.py`, `deploy/docker-compose.prod.yml`, `backend/Dockerfile`.
- **Next action:** adopt an acknowledged/recoverable queue with bounded retries/dead-letter visibility; wire Redis and worker with health checks; retain `/health` as liveness and add dependency-aware readiness; add safe backup/restore scripts/docs and rehearse only against disposable data.
- **Dependencies:** choose RPO/RTO, encryption/retention, network/proxy topology and operational owner before a live deployment.
- **Acceptance/tests:** worker crash/restart does not silently lose accepted work; poison messages are visible; readiness fails on missing required dependencies; backup restores database and media in an isolated test.

**OPS-02 — Production startup/configuration fail-closed policy**

- **Status/root cause:** production Compose requests required secrets/secure cookies, but there is no complete application startup validation for every strong secret, proxy, Redis or origin assumption.
- **Start:** `backend/app/core/config.py`, `backend/app/main.py`, `deploy/docker-compose.prod.yml`, `deploy/README.md`.
- **Next action:** define and validate production-only required settings and trusted network topology; remove ambiguous unsafe deployment paths only after testing.
- **Dependencies:** deployment owner and approved secret manager values (names only in docs).
- **Acceptance/tests:** production startup rejects weak/missing secret, insecure cookie, invalid CORS and missing required Redis/proxy configuration; dev/test remains operable.

### 10. UI/UX and remaining improvements

**UX-01 — Reduce large JS bundle and complete accessibility/browser review**

- **Status/root cause:** frontend build passes but current main JS chunk is 780.70 kB minified; no browser E2E was available.
- **Start:** `frontend/src/App.tsx`, route pages, `frontend/vite.config.ts`.
- **Next action:** use measured bundle analysis/code splitting after first browser workflows; avoid arbitrary chunk-limit increases.
- **Dependencies:** browser/device testing environment.
- **Acceptance/tests:** reduce or formally justify initial payload; test key route loads, mobile view, keyboard/focus, labels and errors.

**PRIV-02 — Gate unified analytics, AdSense and recommendations**

- **Status/root cause:** no privacy-approved analytics lifecycle, complete consent/retention/deletion workflow, active AdSense publisher setup, or evidence-based recommendation data set.
- **Start:** [privacy audit](docs/SECURITY_PRIVACY_AUDIT.md), [AdSense section](docs/PRODUCTION_READINESS_AUDIT.md), existing `SiteVisit`/ad event models.
- **Next action:** obtain legal/product decisions first; do not add fingerprinting or broad analytics or enable AdSense while blocked.
- **Dependencies:** privacy/legal/product approval; AdSense publisher/CMP approval if considered.
- **Acceptance/tests:** purpose limitation, consent, minimization, retention/deletion, audit, page allowlist and exclusion of private CRM/auth/checkout/admin routes.

## E. Previous agent execution context

- The project has older product and CRM/advertising work already present in the working tree. This task did not reset, clean or revert it.
- The reviewed user-request sequence included: native Sponsored Ads audit/technical mapping; a phase/status review; assessment of two pasted reference documents; an audit-only current-state and next-phase report; privacy-conscious User Intelligence/Analytics audit and plan; Customer CRM implementation and Phase 1B; and the instruction to verify and continue production-readiness phases. Their final deliverables and decisions are linked in Section G; the general analytics request was explicitly deferred until consent, retention and deletion are designed.
- The task immediately before this handover asked to verify and continue production-readiness phases. Phase 1 public-data/proof protection had been implemented before this continuation. Phase 2 webhook/limiter work and Phase 3 migration reconciliation were completed locally and tested as described above.
- Phase 2 deployment configuration, Phase 3 PostgreSQL/evidence provenance and Phases 4–5 were not completed. No production database, secrets, DNS, provider, deployment, commit or push occurred before this preservation request.
- An earlier disposable downgrade safety test initially assumed `converted_externally` was 21 characters; a live SQLite insert proved it is 20. No repository/database data was lost. The final schema keeps the migration’s `VARCHAR(20)` and ORM `String(20)`.
- Other transient verification failures were corrected and did not leave uncommitted work: one Alembic command was first run from the wrong working directory; the initial frontend test command was run from the repository root and failed because `package.json` is under `frontend/`; an ORM/index adjustment exposed six redundant existing indexes until `crm003` reconciled them; an initial migration-test fixture inserted related ORM objects without ordered commits and hit a foreign-key error; and `git diff --check` initially flagged Markdown hard-break whitespace/extra EOF blank lines, which were normalized. Final backend/frontend and SQLite schema checks passed after these corrections.
- One oversized parallel read batch was interrupted by the host. No background job remained afterward; relevant migration, code and test facts were rechecked in bounded direct calls.
- The two pasted reference attachments (`Pasted text #1` and `Pasted text #2`) were reviewed in the session. Their substantive implementation-verification, architecture/gap and roadmap content is represented in the committed architecture, feature-gap, audit and release-plan documents. The attachment copies themselves are session-local and were not duplicated into the repository.
- Earlier docs are snapshots and can contain stale test counts/head identifiers; this document and the 2026-12-26 addenda in the database/release reports supersede those statements.
- Before the final preservation commit, `main` pointed at `667ff03585eb0f9a72daad921de9a56d6cbb68eb`, had zero ahead/behind against the refreshed `origin/main`, and contained unstaged CRM/ads/security/docs changes plus untracked CRM/security code and audit documents.
- Final local inventory also found ignored environment/build/cache paths: `.vscode/`, `backend/.venv/`, pytest/Python caches, `backend/test_minuteway.db`, `backend/uploads/orders/`, `frontend/dist/` and `frontend/node_modules/`. They were not staged or modified for handover. Their contents were not inspected because the database/uploads may contain local or private data; reproducible dependencies/build output stay ignored.
- Remote branches `agents/minuteway-brand-creator-platform-complete-functi` and `branding/mworigin-ebay-inspired` have no commits unique to `main`. `fix/registration-500-audit` and `issue-4-app-ecosystem-phase-0-1` have unique commits listed in Section D and remain separate; they were deliberately not merged without review.
- Preserve canonical models, seller tenant boundaries, per-seller enquiries, order/payment policy, append-only trust history, disabled AdSense and no-production-access constraints.

## F. Exact instructions for the next agent

> Read `MWORIGIN_NEXT_AGENT_HANDOVER.md` first. Inspect the branch, HEAD, worktree, current commit history and remote before editing. Read the completion tracker and defect inventory, then review existing source and tests. Do not repeat completed work unnecessarily. Start with `SEC-01` (trust/payment evidence provenance), then follow the priority order in the tracker. Resolve confirmed local defects, preserve canonical MWOrigin identities/commerce records and existing behavior, add focused regression tests, and update the tracker and this handover with verified evidence. Continue until all safely actionable local work is complete. Clearly identify blockers requiring PostgreSQL, browser automation, provider credentials, privacy/legal decisions, network/proxy details or operations approval. Obtain explicit authorization before production access, migration, deployment, DNS or external-provider changes. Never expose or commit credentials/private customer data, and do not force-push or rewrite history.

## G. Required project documents

- [This handover](MWORIGIN_NEXT_AGENT_HANDOVER.md) is the immediate starting point.
- [Completion tracker](MWORIGIN_COMPLETION_TRACKER.md) records status and next actions.
- [Defect inventory](MWORIGIN_COMPLETE_DEFECT_INVENTORY.md) is the prioritized cross-module issue index.
- A new `MWORIGIN_COMPLETE_PLATFORM_AUDIT.md` is intentionally **not** duplicated: the equivalent verified audit sources are [Production Readiness Audit](docs/PRODUCTION_READINESS_AUDIT.md), [Feature Gap Matrix](docs/FEATURE_GAP_MATRIX.md), [Security/Privacy Audit](docs/SECURITY_PRIVACY_AUDIT.md), and [Database Integrity Audit](docs/DATABASE_INTEGRITY_AUDIT.md). Read their 2026-12-26 addenda and this handover because older report bodies preserve historical audit snapshots.
- CRM and advertising scope: [CRM implementation](docs/MINUTEWAY_CUSTOMER_CRM_IMPLEMENTATION.md), [CRM migration verification](docs/MINUTEWAY_CUSTOMER_CRM_MIGRATION_VERIFICATION.md), [sponsored ads audit](docs/MINUTEWAY_SPONSORED_ADS_CURRENT_AUDIT.md).
- Earlier phase/audit deliverables: [current-state audit](docs/MINUTEWAY_CURRENT_STATE_AUDIT.md), [next implementation plan](docs/MINUTEWAY_NEXT_IMPLEMENTATION_PLAN.md), [Customer CRM audit](docs/MINUTEWAY_CUSTOMER_CRM_AUDIT.md), [User Intelligence audit](docs/MINUTEWAY_USER_INTELLIGENCE_AUDIT.md), [User Intelligence implementation boundary](docs/MINUTEWAY_USER_INTELLIGENCE_IMPLEMENTATION.md), and [historical sponsored advertising plan](docs/MINUTEWAY_ADVERTISING_AUDIT_AND_PLAN.md).
- Architecture and release sequence: [Platform Architecture](docs/PLATFORM_ARCHITECTURE.md), [Production Release Plan](docs/PRODUCTION_RELEASE_PLAN.md).

## H. Environment and startup instructions

### Runtime and local development

- Local backend tested with Python **3.14.2** in `backend/.venv`. `backend/Dockerfile` currently uses Python **3.12**; verify supported versions/CI before changing either.
- Frontend package uses React 18, TypeScript and Vite. Build/test ran successfully with installed Node/npm; no explicit `engines` version was established in this handover. The frontend Dockerfile is the container runtime source.
- Backend:

  ```bash
  cd backend
  python -m venv .venv
  source .venv/bin/activate
  pip install -r requirements.txt
  cp .env.example .env
  alembic upgrade head
  uvicorn app.main:app --reload --port 8000
  ```

- Backend tests (avoid creating/changing a repository DB):

  ```bash
  cd backend
  .venv/bin/pytest -q
  ```

  For database/migration commands set `DATABASE_URL` to a newly created disposable SQLite/PostgreSQL database. Do not point test or migration commands at production.

- Frontend:

  ```bash
  cd frontend
  npm ci
  npm test
  npm run build
  npm run dev
  ```

- Docker Compose development stack: `docker compose up --build` after reviewing the compose file and configuring safe local-only settings. Production template is `deploy/docker-compose.prod.yml`; do not deploy it without the production gates above.

### Environment variable names (never values)

Backend/auth: `APP_NAME`, `ENVIRONMENT`, `DEBUG`, `API_PREFIX`, `SECRET_KEY`, `ACCESS_TOKEN_MINUTES`, `COOKIE_NAME`, `CSRF_COOKIE_NAME`, `COOKIE_SECURE`, `COOKIE_SAMESITE`, `CORS_ORIGINS`.

Database/operations: `DATABASE_URL`, `REDIS_URL`, `TRUSTED_PROXY_CIDRS`, `RATE_LIMIT_ENABLED`, `RATE_LIMIT_AUTH_PER_MINUTE`, `RATE_LIMIT_ENQUIRY_PER_HOUR`, `REQUIRE_EXTERNAL_ORDER_SIGNATURE`, `SEED_ON_STARTUP`.

Uploads/storage: `UPLOAD_DIR`, `MAX_UPLOAD_BYTES`, `CREATOR_MEDIA_DIR`, `CREATOR_MEDIA_MAX_BYTES`, `CREATOR_MEDIA_BUCKET`, `S3_BUCKET`, `S3_ENDPOINT`, `S3_REGION`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`.

External services: `META_APP_ID`, `META_APP_SECRET`, `META_REDIRECT_URI`, `META_GRAPH_VERSION`, `META_OAUTH_SCOPES`, `META_TOKEN_KMS_KEY_ID`, `META_WEBHOOK_VERIFY_TOKEN`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, `PUBLIC_BASE_URL`, `CREATOR_FRONTEND_URL`.

Deployment: `DOMAIN`, `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `SECRET_KEY`. Frontend build variables are `VITE_API_URL`, `VITE_SITE_URL`, `VITE_PUBLIC_CONTACT_EMAIL`, `VITE_ADSENSE_ENABLED`, `VITE_ADSENSE_CONSENT_READY`, `VITE_ADSENSE_CLIENT_ID`, `VITE_ADSENSE_SLOT_GUIDE_MIDDLE`, `VITE_ADSENSE_SLOT_GUIDE_END`. `VITE_*` values are public browser values and must never be secrets.

### External integrations

Meta requires an authorized app/account, approved scopes, verified callback/webhook URLs and a production KMS key. AdSense requires publisher/slot approval, consent/CMP and policy review. SMTP requires provider credentials. S3 requires a private bucket policy and tested backup/retrieval. Payment, carrier, CRM and messaging integrations require provider approval and end-to-end sandbox evidence. None of these may be claimed live based only on config or mocks.
