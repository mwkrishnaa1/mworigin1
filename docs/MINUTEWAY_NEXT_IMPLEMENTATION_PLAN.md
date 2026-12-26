# MinuteWay Next Implementation Plan

**Based on:** [Current-state audit](MINUTEWAY_CURRENT_STATE_AUDIT.md)
**Decision:** Security and data-integrity hardening precedes new advertising, provider integration, or creator/offer expansion.
**First task:** Mitigate SSRF in seller-configured webhook delivery.

## Priority decision

| Rank | Work area | Why it ranks here | Dependencies / risk |
|---|---|---|---|
| 1 | Outbound webhook SSRF containment | Authenticated sellers can configure arbitrary `http(s)` destinations, and background delivery sends requests from the application network. This is a direct server-side request boundary and should be contained before increasing webhook/provider use. | No schema change should be necessary. Must account for DNS rebinding, redirects, IPv4/IPv6 special ranges, retries, and local development behavior. |
| 2 | Private verification evidence and public seller data minimization | Identity documents and business contact/tax/location fields are reachable through public serving/serialization paths. This is a privacy and access-control issue. | Storage migration/backward compatibility and an explicit consent/public-field policy are needed; do not orphan existing uploads. |
| 3 | Trust evidence provenance and schema reconciliation | Seller-entered states are presented as verified; migration metadata also disagrees with ORM declarations. These undermine buyer trust and make future schema changes risky. | Separate seller reports from provider verification. Resolve ORM/migration intent before any schema-dependent feature or migration. |

Rate-limit proxy trust should be addressed with the first security release if it shares the same deployment boundary; otherwise make it a follow-up security gate. Offers/redemption, fuller creator collaboration, ad billing, and external vendor integrations come later.

## Phase 0 — Confirm decisions and safe environment

Before implementation:

1. Confirm the supported production webhook contract: public HTTPS destinations only, or explicitly documented exceptions. Default recommendation: HTTPS and globally routable destinations in production; local HTTP endpoints only in isolated development/test.
2. Inventory every outbound URL sink, not only seller webhooks: seller webhooks, app webhooks, provider callbacks, and any URL-fetching utilities. Reuse one hardened validation/delivery boundary.
3. Identify the supported reverse proxies and configure their trusted source ranges. Do not infer trust from a request header alone.
4. Establish disposable SQLite and PostgreSQL environments. Do not point migration checks at production or user data.
5. Record the current dirty-tree baseline; preserve all existing advertising edits and the untracked audit.

## Phase 1 — Contain outbound webhook SSRF (first implementation)

### Reference and existing architecture

- Relevant references: [docs/ARCHITECTURE.md](ARCHITECTURE.md), [docs/MINUTEWAY_IMPLEMENTATION_PROGRESS.md](MINUTEWAY_IMPLEMENTATION_PROGRESS.md), [docs/MINUTEWAY_DUPLICATE_ARCHITECTURE_AUDIT.md](MINUTEWAY_DUPLICATE_ARCHITECTURE_AUDIT.md), and the integration sections in the historical verification/gap reports.
- Existing source: `backend/app/schemas/models.py` (`WebhookCreateIn`), `backend/app/api/v1/seller_trust.py` (webhook management routes), `backend/app/services/webhooks.py` (event enqueue), `backend/app/services/tasks.py` (`deliver_webhook`, `deliver_app_webhook`), `backend/app/core/queue.py`, `backend/app/models.py` (`WebhookEndpoint`, `WebhookDelivery`), and `backend/tests/test_integrations.py`.
- Existing DB relationship: webhook endpoint/delivery are seller-owned and delivery references its endpoint. No new endpoint, delivery, seller, or integration model is needed.
- API workflow: authenticated seller creates/deactivates endpoint; event dispatch queues delivery; delivery signature is derived from endpoint secret. Keep the existing API contract unless safety requires a clear validation error.
- Competitor pattern: Shopify-style webhooks are useful only as a pattern for authenticated, bounded, retryable delivery. No Shopify API or account access was verified and no vendor-specific integration is part of this phase.

### Architecture decision

Centralize destination safety so registration-time and delivery-time checks cannot diverge. Validate the parsed URL and the resolved destination; block non-global IP ranges and unsafe host forms. Prevent redirect-based re-entry into a private destination, and defend against DNS rebinding by pinning/validating the actual connected address or using a restrictive outbound proxy/egress policy. Apply equivalent protection to app webhooks. Do not rely on checking the hostname once at campaign/endpoint creation.

Avoid exposing response bodies, internal addresses, credentials, or exception details in seller-readable delivery errors. Keep delivery signatures and existing event idempotency/retry behavior.

### Proposed changes and migration plan

- Backend URL-validation/delivery helper, endpoint schemas/routes, webhook/app-webhook task paths, and focused integration tests.
- No database migration is expected. If implementation requires new delivery metadata, first resolve current schema drift and design a backward-compatible additive migration; do not add a duplicate webhook subsystem.
- In production, pair application validation with outbound network policy that blocks metadata, loopback, private, link-local, multicast, and reserved networks. Application checks alone are insufficient if deployment egress remains unrestricted.

### Security/tenant isolation

- Preserve seller ownership checks for endpoint CRUD, retry, and delivery reads.
- Never allow one seller to probe another tenant's configured endpoint or delivery result.
- Do not log webhook secrets, full response bodies, or sensitive payloads.
- Validate the actual network destination at send time and on every retry; do not follow redirects to unchecked destinations.

### Acceptance tests

1. Reject `localhost`, loopback IPv4/IPv6, private RFC1918, link-local/metadata, multicast, reserved, IPv4-mapped IPv6, malformed ports, and URLs containing userinfo.
2. Reject public hostnames whose resolved A/AAAA records include blocked destinations; cover DNS rebinding/changed resolution at dispatch.
3. Prevent redirects to blocked/private destinations (prefer no automatic redirects unless each hop is revalidated).
4. A safe public HTTPS test endpoint still receives the signed payload and successful delivery is recorded.
5. Error handling does not surface internal response bodies, secrets, or network exception details through seller delivery APIs.
6. Repeat delivery tests for `deliver_app_webhook`; ownership boundaries remain intact.
7. Run focused integration tests, the full backend suite, and `git diff --check`. No live network target is needed; use local test doubles and resolver/transport injection.

## Phase 2 — Private proof storage and public seller response allowlists

### Architecture and changes

- Reuse the existing seller verification records and upload paths; do not add a duplicate verification identity system.
- Move or copy proof assets into private storage (or a private storage namespace) with an authenticated owner/admin retrieval endpoint. Existing proofs need a migration/backfill plan and temporary compatibility that does not keep them publicly accessible.
- Replace public serialization of `SellerOut` with explicit public response schemas for seller detail and published websites. Keep tax identifiers, private address fields, and exact coordinates out unless an approved business requirement and explicit disclosure policy permit them.
- Review `PublicTrustRecordOut` and trust seller summaries for data minimization, including GSTIN and any verification evidence.
- Update frontend consumers to request only the public fields they display; preserve seller/admin views through authorized APIs.

### Migration/backward compatibility

- Do not delete existing proof objects or columns. Plan a reversible copy/reference migration if storage layout changes.
- Existing public proof URLs should stop serving confidential files immediately; provide authorized retrieval, not a long-lived public redirect.
- No database schema change is required for response allowlists. Storage migration may require additive metadata only after schema drift is resolved.

### Acceptance tests

- Anonymous proof-file request is denied; the owning seller and admin can retrieve; another seller receives `404`/denial.
- Public seller detail and published website responses omit PAN, private address, pincode, direct phone/WhatsApp, exact coordinates, and proof paths by default.
- Explicitly approved public contact fields continue to render.
- Public trust responses disclose no tax identifiers or verification documents.
- Run targeted upload/public API tests, full backend tests, frontend tests/build, and a compatibility test for existing proof records.

## Phase 3 — Evidence provenance and migration integrity

### Trust/evidence correction

- Keep `Order`, `OrderEvent`, `TrustRecord`, and supplier event records canonical.
- Represent manual seller actions as `seller_reported`/`manual`, retaining actor and timestamp. Reserve `verified` for the exact verification mechanism represented (for example, authenticated supplier callback versus independently verified payment provider); do not call a supplier report independently payment-provider-verified.
- Stop creating `payment.captured` from a seller's manual “paid” action. Use an event type and source that explicitly say seller-reported/manual.
- Update `seller_trust_summary`, public trust pages, seller UI, buyer order tracking, and analytics so “verified orders” cannot be inferred solely from status names.
- Preserve historical trust records. Do not rewrite ledger history silently; add corrected display/interpretation or an append-only correction record with audit trail.

### Schema reconciliation

- Compare ORM declarations, every migration in the current chain, and a fresh disposable SQLite schema. Explain each of the 20 missing ORM columns, the enquiry status length mismatch, and each index/uniqueness mismatch before changing metadata.
- Determine whether each difference is intentional legacy state, ORM omission, or migration defect. Add only forward-compatible migrations where required; do not drop columns/indexes/data based on autogenerate output.
- Validate `upgrade head` and `alembic check` on disposable SQLite and supported PostgreSQL. Test upgrade from representative prior revisions and rollback only where migrations explicitly support safe downgrade.
- No feature requiring new tables/columns should start until this gate is complete.

### Acceptance tests

- Seller-manual status/payment changes are visibly seller-reported and never emit `payment.captured` or a provider-verified trust record.
- Authenticated supplier events remain attributed to the supplier and idempotent; they are not described as independent payment verification.
- Public trust summary and conversion analytics distinguish unverified, seller-reported, supplier-reported, and provider-verified events.
- Migration tests pass on disposable SQLite and PostgreSQL, with no destructive schema operations and no unexplained Alembic drift.

## Phase 4 — Product roadmap after safety gates

1. **Offers/promotions:** complete offer eligibility, redemption, expiry, abuse controls, and analytics using existing Product/Seller/CRM/Order relationships; do not create a second coupon/order ledger.
2. **Creator collaborations:** complete lifecycle and acceptance tests while keeping Brand campaign spend, creator compensation, and affiliate commission separate.
3. **Sponsored ads:** build on existing `AdCampaign`/`AdCreative`/`AdPlacement`/budget/event/conversion tables. Add only verified gaps: clear paid labels, organic-ranking isolation, eligible placement/targeting, budget enforcement, qualified lead/referral attribution, admin moderation, fraud controls, billing/reconciliation. Do not report a click or referral as a sale; ROAS requires reliable verified revenue.
4. **External integrations:** add provider-specific integrations only after authorization, credential handling, webhook verification, retry/idempotency, and commercial/approval prerequisites are met.

## Required phase traceability

| Requirement | Reference | Existing code | Planned code/API/DB | Tests | Production acceptance |
|---|---|---|---|---|---|
| Block SSRF through seller webhooks | Architecture and integration references; current-state audit | `WebhookCreateIn`, webhook routes, `deliver_webhook` | Shared URL/destination policy; existing endpoints and tables retained; no migration expected | Private/public IP, DNS rebinding, redirect, safe delivery, data leakage, tenant isolation | Egress policy verified in deployment; monitored failures without leaking payloads |
| Protect verification proofs | Trust/privacy requirements in architecture and current-state audit | Upload route/storage, static `/uploads`, verification response paths | Private storage and authorized retrieval; additive metadata only if required | Anonymous/owner/admin/cross-seller retrieval | Existing proof paths no longer public; backup/restore behavior verified |
| Minimize public seller data | Public marketplace/storefront contract | `SellerOut`, public seller/site routes, trust payload | Explicit public schemas; no new identity model | Response field allowlist and frontend regression | Privacy/consent policy signed off |
| Preserve evidence source | Trust and external checkout architecture | `OrderEvent`, `TrustRecord`, external order events, seller order route | Manual/supplier/provider source semantics; append-only historical correction | Manual status cannot create verified payment; source-specific reporting | Public UI and admin reporting clearly identify evidence source |
| Reconcile database state | Migration history and architecture docs | Alembic chain, ORM declarations, current head `ads002` | Forward-only fix only after intent review | Fresh SQLite and supported PostgreSQL upgrade/check | Staging backup/restore and migration runbook approved |

## Dependency graph and stop conditions

```text
Webhook URL policy + outbound egress boundary
  └─ prerequisite for safely expanding webhook/provider integrations

Private proof storage + public response allowlists
  └─ prerequisite for broader identity verification and trust promotion

Evidence provenance correction
  └─ prerequisite for trustworthy conversion, payment, ROAS, and trust reporting

ORM/migration reconciliation + disposable PostgreSQL validation
  └─ prerequisite for any schema-dependent feature or new migration

All safety gates
  └─ Offers / Creator lifecycle / Sponsored Ads billing & expanded placement / vendor integrations
```

Stop a phase if it needs a new table or column before the schema gate; if it would expose private proof or seller data; if it treats a click/referral/supplier statement as a verified sale; or if it depends on provider credentials/approval not yet obtained. Record any required product decisions (public seller contacts, allowed webhook destinations, evidence labels, billing rules) before implementation rather than silently choosing policy.
