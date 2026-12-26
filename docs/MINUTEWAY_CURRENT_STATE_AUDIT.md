# MinuteWay Current-State Audit

**Audit date:** 2026-12-25
**Repository:** `mwkrishnaa1/mworigin1`
**Branch / audited commit:** `main` / `667ff03585eb0f9a72daad921de9a56d6cbb68eb` (`Hide seller entry points from customer accounts`)
**Scope:** Read-only Phase 0 audit. No application source, models, migrations, environment, deployment, or production data were changed or accessed.

## Executive summary

MinuteWay has a substantial working marketplace, seller storefront/commerce, enquiry, CRM, trust, integration, creator-social, and first-party sponsored-ads foundation. It is not accurate to describe every UI, configuration flag, provider connection, or status field as a production-complete feature.

The most urgent verified risks are:

1. Seller-configured webhook URLs can cause server-side HTTP requests to arbitrary hosts, including private or link-local addresses (SSRF).
2. Verification proof files are written below a directory mounted as unauthenticated static content; public seller/trust payloads also expose more business data than a deliberate public-field allowlist should.
3. Seller-entered order/payment states are recorded and summarized as verified trust evidence, including a seller-marked payment creating a `payment.captured` record.
4. The current migration head upgrades a fresh SQLite database, but `alembic check` reports ORM/schema drift. PostgreSQL compatibility was not verified.

**Recommended next task:** contain SSRF in configurable webhook delivery, with URL checks at both registration and dispatch, redirect handling, and regression tests. This is a narrow security fix that does not require a schema migration. Then address proof-file/public-profile exposure and trust evidence provenance before adding further monetization or integration scope.

## Audit baseline and existing work

- `HEAD` was `667ff03585eb0f9a72daad921de9a56d6cbb68eb`; branch was `main`.
- The cached `origin/main` reference matched `HEAD`; no fetch, push, or other remote operation was performed.
- Remote configured as `https://github.com/mwkrishnaa1/mworigin1`.
- The working tree was already dirty. These changes predated this audit and were preserved:
  - `backend/app/api/v1/ads.py`
  - `backend/tests/test_ads.py`
  - `docs/MINUTEWAY_ADVERTISING_AUDIT_AND_PLAN.md`
  - `frontend/src/components/SponsoredAdSlot.tsx`
  - `frontend/src/lib/ads.test.ts`
  - `frontend/src/lib/ads.ts`
  - `frontend/src/lib/types.ts`
  - `frontend/src/pages/advertising/AdvertiserAds.tsx`
  - untracked `docs/MINUTEWAY_SPONSORED_ADS_CURRENT_AUDIT.md`
- Validation ran against that working tree, including its pre-existing advertising changes, not against a pristine checkout.
- `git diff --check` passed before these audit reports were added.

## Reference documents and technical mapping

The requested reports were located and read. They are useful design inputs, not authoritative evidence of the current implementation; source, migrations, and tests were used to check claims.

| Reference | Repository connection / audit result |
|---|---|
| [README.md](../README.md) | Product overview and local commands; checked against current routes, models, and test runs. |
| [PROJECT_HANDOVER.md](../PROJECT_HANDOVER.md) | Operational handover; its stated migration head is stale (`brandcreator005`, while the current head is `ads002`). |
| [docs/ARCHITECTURE.md](ARCHITECTURE.md) | Canonical marketplace, seller-site, referral, and order boundaries; those boundaries remain visible in the code. |
| [docs/MINUTEWAY_IMPLEMENTATION_PROGRESS.md](MINUTEWAY_IMPLEMENTATION_PROGRESS.md) | Progress claims checked against source. It contains stale migration claims and conflicting completion statements. |
| [docs/UNIFIED_COMMERCE_BRAND_CREATOR_GAP_ANALYSIS.md](UNIFIED_COMMERCE_BRAND_CREATOR_GAP_ANALYSIS.md) | Gap list used to locate Brand/Creator/Commerce code; some older “missing” claims have since been implemented. |
| [docs/MINUTEWAY_NEXT_PHASE_ROADMAP.md](MINUTEWAY_NEXT_PHASE_ROADMAP.md) | Roadmap input only; not used as proof that a feature works. |
| [docs/MINUTEWAY_SPONSORED_ADS_CURRENT_AUDIT.md](MINUTEWAY_SPONSORED_ADS_CURRENT_AUDIT.md) | Existing untracked sponsored-ads audit; examined as pre-existing work and not overwritten. |
| [docs/MINUTEWAY_ADVERTISING_AUDIT_AND_PLAN.md](MINUTEWAY_ADVERTISING_AUDIT_AND_PLAN.md) | Existing modified ads audit/plan; its changes were preserved. |
| `docs/MINUTEWAY_IMPLEMENTATION_VERIFICATION_REPORT.md` | Located/read; historical verification, not a current migration or test result. |
| `docs/MINUTEWAY_COMPETITOR_COMPARISON_REPORT.md` | Located/read; competitor patterns are documented secondary references, not private competitor architecture. |
| `docs/MINUTEWAY_IMPLEMENTATION_GAP_ANALYSIS.md` | Located/read; gaps rechecked against current implementation. |
| `docs/MINUTEWAY_DUPLICATE_ARCHITECTURE_AUDIT.md` | Located/read; reuse guidance aligns with canonical models listed below. |
| [deploy/README.md](../deploy/README.md), [deploy/docker-compose.prod.yml](../deploy/docker-compose.prod.yml), and `backend/docker-entrypoint.sh` | Deployment configuration and startup migration behavior inspected; no deployment was run. |

### Competitor patterns and decisions

The repository's competitor comparison was used as the available benchmark. No external competitor API, account, or service was contacted during this audit, so claims below are limited to documented public patterns and local code evidence.

| Benchmark | Useful pattern | MinuteWay state / decision |
|---|---|---|
| IndiaMART | Supplier discovery and enquiry/RFQ before an off-platform transaction | Reuse `Seller`, `Product`, `Enquiry`, `Quotation`, and per-seller enquiry isolation. Marketplace remains enquiry-first. |
| Shopify | Storefront/Admin separation, product sync, and signed webhooks | Seller website checkout and push integration exist; vendor-specific Shopify OAuth/sync is not implemented. Webhook SSRF must be addressed before expanding this integration surface. |
| Meta | Explicit provider authorization and scoped API access | Creator Social OAuth is a configuration/code foundation, not verified live production integration; WhatsApp click-to-chat is not Cloud API delivery. |
| Zoho CRM | Canonical customer identity and relationship/activity timeline | MinuteWay has `CrmCustomer`, enquiries, quotations, and activities. Direct Zoho synchronization is absent. |
| WATI / Zoko | Provider-backed business messaging | No verified provider integration; click-to-chat should not be reported as delivered messaging. |
| Shiprocket | Shipment creation, tracking, and webhook lifecycle | Seller fulfilment status exists, but no live carrier integration was verified. |
| Unicommerce | Inventory/order synchronization | MinuteWay has inventory and order APIs; no Unicommerce integration was found or verified. |

These are patterns, not authorization to duplicate existing entities or claim an external integration is live. External approval, credentials, scopes, and commercial arrangements remain prerequisites where applicable.

## Implementation status

Statuses use the requested vocabulary. `IMPLEMENTED_AND_TESTED` means relevant local test coverage passed; it does not mean production acceptance or live external verification.

| Area | Status | Evidence-based finding |
|---|---|---|
| Customer marketplace discovery | `IMPLEMENTED_AND_TESTED` | Public seller/product/catalogue discovery and enquiry entry points exist; backend tests pass. Seller accounts are redirected away from buyer marketplace routes. |
| Seller commerce and seller website | `PARTIALLY_IMPLEMENTED` | Seller-owned websites, publishing, website orders, inventory, order history, tracking, exports, and analytics are present. Live payment gateway and carrier fulfillment are not wired/verified. |
| Buyer enquiries, quotations, and orders | `IMPLEMENTED_AND_TESTED` for core paths; `PARTIALLY_IMPLEMENTED` end-to-end | Enquiries are split per seller and use lifecycle events; quotations and seller-site orders exist. RFQ-to-order and off-platform completion are not a verified unified order workflow. |
| Brand platform and Brand/Seller relationship | `PARTIALLY_IMPLEMENTED` | Brand accounts/campaigns and workspace expansion exist in code/migrations. Do not equate a campaign record with a completed ad purchase or creator compensation system. |
| Creator Social and collaborations | `PARTIALLY_IMPLEMENTED` | Creator profile, collaboration and social connection foundations exist. OAuth/provider credentials and real provider acceptance were not verified; external API calls were not made. |
| Offers, promotions, discovery | `PARTIALLY_IMPLEMENTED` | Approved promotion links and storefront promotion rendering exist. A complete offer, eligibility, redemption, and settlement lifecycle was not found. |
| Attribution and analytics | `PARTIALLY_IMPLEMENTED` | Website visit analytics, referral records, and ad events exist. Referral/click must not be reported as confirmed sale; reliable cross-system revenue attribution is incomplete. |
| Sponsored Marketplace Ads | `PARTIALLY_IMPLEMENTED` | Native `AdCampaign`, `AdCreative`, `AdPlacement`, `AdBudgetEntry`, `AdEvent`, and `AdConversion` structures and delivery/tracking exist. Coverage is limited; not every requested placement, billing, reconciliation, fraud, or attribution capability is complete. Pre-existing dirty changes add unique-session counting/UI/test work and were not independently separated from this audit. |
| Admin, trust, moderation, security | `PARTIALLY_IMPLEMENTED` | Admin/moderation/audit and trust foundations exist. Public exposure, webhook SSRF, and trust-evidence provenance findings below block treating the security posture as production-complete. |
| External integrations and production deployment | `CONFIGURATION_ONLY` / `PARTIALLY_IMPLEMENTED` | API keys, webhooks, push ingestion, and provider configuration exist. No live Meta/Shopify/Zoho/WATI/Zoko/Shiprocket/Unicommerce or production deployment was verified. |

### Sponsored ads capability check

| Capability | Status | Current evidence / limitation |
|---|---|---|
| Advertiser account management | `PARTIALLY_IMPLEMENTED` | Seller-owned campaign workspace exists; no separate, generally verified advertiser onboarding/verification lifecycle was established. |
| Campaign creation/lifecycle | `PARTIALLY_IMPLEMENTED` | Campaign records and delivery controls exist; full campaign editing, pause/resume/end and audited lifecycle behavior need acceptance verification. |
| Creative creation/moderation | `PARTIALLY_IMPLEMENTED` | Creative model and admin concepts exist; end-to-end approval/moderation coverage is incomplete. |
| Placements and targeting | `PARTIALLY_IMPLEMENTED` | Placement model and limited enabled placements exist; not all requested pages/targeting rules are supported. |
| Budgets/spend limits | `PARTIALLY_IMPLEMENTED` | Budget ledger structures exist; production billing and spend reconciliation are not verified. |
| Sponsored delivery and organic separation | `PARTIALLY_IMPLEMENTED` | Sponsored slot/delivery foundation exists; every paid surface still requires explicit label and ranking-isolation acceptance tests. |
| Impression/click tracking | `IMPLEMENTED_AND_TESTED` for current paths | Ad events and focused tests exist; viewability/fraud-resistant identity and full event quality remain limited. |
| Enquiry/referral/conversion attribution | `PARTIALLY_IMPLEMENTED` | Conversion records exist; verified order/revenue linkage is not generally reliable. |
| Advertiser reporting | `PARTIALLY_IMPLEMENTED` | Workspace metrics exist; metric definitions and reconciliation need validation. |
| Billing/invoices/payment reconciliation | `NOT_IMPLEMENTED` | No production ad billing/invoice/payment reconciliation engine verified. |
| Admin campaign controls | `PARTIALLY_IMPLEMENTED` | Moderation/admin foundations exist; full policy, fraud, suspension, and revenue controls remain to be accepted. |

### Reuse map: canonical database, API, and UI

Do not create parallel identity, catalogue, enquiry, CRM, referral, or order systems.

| Domain | Existing reusable structures | API/UI connection |
|---|---|---|
| Identity and business | `User`, `Seller`, `BrandAccount`, role and seller ownership fields | Existing auth dependencies and seller/brand pages; tenant filters remain mandatory. |
| Catalogue | `Product`, variants/images, `Catalogue`, catalogue items | Public discovery, seller catalogue, product pages, website flows. |
| Buyer relationship | `Enquiry`, `EnquiryItem`, events, `Quotation`, `CrmCustomer`, CRM activities | Buyer requirements/enquiry APIs; seller inbox/CRM; buyer access is owner-or-admin. |
| Seller commerce | `SellerWebsite`, `Order`, `OrderItem`, `OrderEvent`, inventory movements | `/site/:slug`, checkout, seller order operations, customer order history. |
| External supplier checkout | `ExternalCheckoutReferral`, external event model, canonical `Order` | Public product/site redirect, `/api/v1/external-orders/events`, public referral tracking. Referral is not payment proof. |
| Brand/Creator | `BrandCampaign`, creator profile/collaboration/social models | Brand and creator workspace pages; separate from paid native ad budget and creator compensation. |
| Trust | `TrustRecord`, product identity, warranty records | Public trust endpoints and seller/admin trust pages; evidence provenance issue below. |
| First-party ads | `AdCampaign`, `AdCreative`, `AdPlacement`, `AdBudgetEntry`, `AdEvent`, `AdConversion` | Advertiser workspace, sponsored slots, ad event/report APIs. |
| Integrations | `ApiKey`, `WebhookEndpoint`, `WebhookDelivery`, integration products/leads | Seller integration API and webhooks; configured URL SSRF boundary is insufficient. |

### External supplier checkout sequence and current limits

```mermaid
sequenceDiagram
  participant Buyer
  participant MinuteWay
  participant Supplier
  participant Order as Canonical Order
  Buyer->>MinuteWay: Request external checkout
  MinuteWay->>MinuteWay: Create ExternalCheckoutReferral
  MinuteWay-->>Buyer: Redirect URL with mw_ref and attribution fields
  Buyer->>Supplier: Supplier-owned checkout
  Supplier->>MinuteWay: POST external order event (API key; signature required in production config)
  MinuteWay->>MinuteWay: Idempotency check and referral mapping
  MinuteWay->>Order: Create/update source=external order
  MinuteWay-->>Buyer: Public referral/order status
```

| Flow | Current-state mapping |
|---|---|
| A. Supplier with website | Existing website checkout or external checkout redirect is supplier-owned. External referrals and supplier event synchronization exist. A signed supplier event authenticates the supplier report; it is not independent payment-provider verification. |
| B. Supplier without website | Buyer enquiry is created through canonical per-seller `Enquiry`; seller can quote and negotiate. `converted_externally` records an off-platform outcome; a complete MinuteWay order/fulfillment lifecycle is not implied. |
| C. API-integrated supplier | Existing referral parameters and supplier external-order event endpoint provide a mapping path into canonical `Order`; idempotency and ownership checks exist. Provider authorization and live integration remain supplier prerequisites. |
| D. No supplier integration | No verified manual external-order synchronization workflow was found. Seller-entered MinuteWay order status is available for seller-owned orders, but it is not an external supplier event and is currently mislabeled in trust evidence. A future manual record must remain explicitly `manual`/`seller_reported`, never provider-verified. |

## Database and migration verification

- Alembic reports **one current head: `ads002`**.
- This differs from older handover/progress snapshots naming `brandcreator005` or `channel001`. Current migration graph/code is the source of truth.
- A fresh disposable SQLite database upgraded successfully through `ads002`.
- `alembic check` on that fresh database failed (exit 255). It reported:
  - 20 columns present in migrations but absent from ORM declarations: 6 on `brand_accounts`, 5 on `brand_campaigns`, and 9 on `creator_profiles`.
  - `enquiries.status` type difference (`VARCHAR(20)` in migration versus `String(30)` in ORM).
  - Index/uniqueness differences involving enquiry handoff tokens, external referral/event keys, order number/public token, requirement number, and seller website seller/slug keys.
- This is schema drift, not permission to drop data or objects. Do not generate a destructive “fix” migration from autogenerate output. Reconcile model intent and migration history, then use a forward-only compatibility migration if required.
- No safe disposable PostgreSQL instance was available for this audit. PostgreSQL upgrade/check behavior remains `NOT_VERIFIED`; production PostgreSQL was not accessed.
- Production Compose uses PostgreSQL and persistent storage, and the backend entrypoint runs `alembic upgrade head` at startup. Startup migration behavior has not been tested against production or a disposable PostgreSQL instance.

## Verification run

| Command / check | Result |
|---|---|
| `cd backend && .venv/bin/pytest` | **72 passed, 1 warning**. Warning: Starlette/httpx `TestClient` deprecation. |
| `cd frontend && npm test` | **10 passed**, 4 test files. |
| `cd frontend && npm run build` | TypeScript and Vite production build passed. Vite warned that a generated JavaScript chunk is 760.51 kB, above its 500 kB advisory threshold. |
| Fresh disposable SQLite `alembic upgrade head` | Passed through `ads002`; temporary database was removed. |
| `alembic check` against the fresh SQLite database | Failed with the ORM/migration differences summarized above; no schema was altered to silence it. |
| `git diff --check` before report creation | Passed. |
| PostgreSQL migration/integration checks | Not run; no safe disposable PostgreSQL environment was available. |
| Production deployment, live providers, penetration testing | Not run. No external provider calls or production access were made. |

The frontend build/test commands were run using the repository's existing installed dependencies; no dependency files were changed.

## Security and integrity findings

### Strengths verified in code

- Password hashing uses Argon2; session authentication uses signed tokens and HttpOnly/SameSite cookies. Mutating cookie-authenticated requests require the CSRF token; API-key requests are exempt.
- Seller ownership is checked on seller-scoped operations; mismatches generally return `404`. Buyer enquiry reads are owner-or-admin and seller accounts are rejected from buyer APIs.
- API keys are stored as SHA-256 hashes, are seller-scoped, and can be revoked.
- Admin actions have audit-log calls in the inspected admin paths.
- External order events are idempotent and seller-authenticated by API key. `deploy/docker-compose.prod.yml` requires external-order signatures; application defaults alone do not.
- Order tracking uses public tokens; customer-facing order responses blank seller-only internal notes.
- Upload size/content-type checks exist; creator-media helpers additionally inspect signatures and constrain paths.

### Findings requiring remediation

| Severity | Finding and evidence | Required acceptance |
|---|---|---|
| **High** | **SSRF via seller-configured webhooks.** `WebhookCreateIn` only checks that a URL starts with `http://` or `https://` (`backend/app/schemas/models.py`); `deliver_webhook` sends `httpx.post(endpoint.url, ...)` (`backend/app/services/tasks.py`) without public-address/DNS validation or an egress allowlist. A seller can configure and trigger delivery to private/link-local services. App webhook delivery is a related outbound-URL surface. Static review only; no exploit request was sent. | Reject non-public destinations at registration and dispatch; handle DNS rebinding and redirects; use egress controls; add tests for loopback/private/link-local/IPv6, private DNS results, redirects, and safe public endpoints. |
| **High** | **Verification proof files are publicly retrievable by path.** `/uploads` is mounted as unauthenticated `StaticFiles` in `backend/app/main.py`; the authenticated upload path accepts `proofs` and writes files below the same public root (`backend/app/api/v1/uploads.py`, `backend/app/services/storage.py`). Verification responses expose proof paths. Random names reduce guessability but do not provide access control after a path is disclosed. | Move proof objects to private storage or a separate non-static root; authorize owner/admin retrieval; ensure existing proof URLs do not remain public; test anonymous, owner, admin, and cross-seller access. |
| **High** | **Public seller payloads exceed a deliberate disclosure allowlist.** Public seller detail/site paths serialize `SellerOut` (`backend/app/schemas/models.py`, `backend/app/api/v1/public.py`, `backend/app/services/website.py`), which includes address, pincode, phone/WhatsApp, GSTIN, PAN, and coordinates. The trust engine's public seller payload also includes GSTIN (`backend/app/services/trust_engine.py`). | Define explicit public response schemas; expose contact/location/tax fields only where intended and consented; add API contract tests that forbid private fields by default. |
| **High** | **Manual order/payment state is represented as verified evidence.** Seller order status handling (`backend/app/api/v1/seller_commerce.py`) records seller-entered fulfilment states as `verified`; a seller-marked paid/refunded state can create `payment.captured`/`payment.refunded` trust events. `seller_trust_summary` counts confirmed/packed/shipped/delivered orders as `verified_orders` without provider evidence (`backend/app/services/trust_engine.py`). This can mislead buyers; it does not establish a provider-confirmed payment. | Preserve actor/source and distinguish `seller_reported`/`manual` from provider-verified evidence in ledger, public status, and analytics. Never label a manually marked payment as captured/verified. |
| **Medium** | **Rate-limit trust boundary.** `backend/app/core/rate_limit.py` uses process-local state and reads the first `X-Forwarded-For` value without a trusted-proxy boundary. Spoofed headers can change the key; multiple workers/restarts do not share limits. | Honor forwarding headers only from configured trusted proxies; use shared storage for production multi-worker enforcement; test spoofed and trusted proxy cases. |
| **Medium** | **Configuration fail-closed boundary.** `SECRET_KEY` has a development default in application configuration. Production Compose requires an injected secret and enables secure cookies, rate limiting, and external-order signature enforcement, but a different deployment path could omit those safeguards. | Enforce production startup validation of secrets and security-critical flags across every supported deployment route. |

These findings are static code-review findings, not claims of successful exploitation. They should be addressed before broadening provider/webhook use or advertising trust claims.

## Documentation inconsistencies and external prerequisites

- Migration-head statements in handover/progress/older verification documents are stale relative to the actual single Alembic head `ads002`.
- Progress and roadmap reports contain mixed “complete” and “remaining” statements for Brand/collaboration and ads. Current source and tests should supersede those statements.
- Historical verification reports do not establish current production readiness, PostgreSQL compatibility, live OAuth, payment, or carrier integrations.
- External prerequisites remain: valid provider app credentials/approval and scopes for Meta; supplier credentials/approval for vendor integrations; a disposable supported PostgreSQL environment; production storage/egress configuration; and an approved privacy/consent and tax-data disclosure policy.
- The repository's competitor report was reviewed, but competitor private internals and current external API behavior were not independently verified during this no-provider-call audit.
