# MWOrigin Platform Architecture — Verified State and Target

**Baseline:** `main`, worktree HEAD `667ff03585eb0f9a72daad921de9a56d6cbb68eb`; current uncommitted CRM migration advances the working-tree Alembic head to `crm002`.

## Executive view

MWOrigin is currently a React 18/Vite single-page frontend and FastAPI API using SQLAlchemy/Alembic. It is best described as a **modular monolith** with multiple workspaces over shared canonical commerce entities. The repository supports SQLite in development/tests and PostgreSQL in deployment configuration. The current code does not establish production-grade durable jobs, backup/restore, shared rate limits, or PostgreSQL migration acceptance.

Keep this modular monolith until measured scale requires separation. Do not create separate customer, seller, product, CRM, order, or payment ledgers for each workspace.

## Current topology

```mermaid
flowchart LR
  Browser[React 18 / Vite SPA] -->|HTTPS in target deployment| Proxy[Caddy / reverse proxy]
  Proxy --> Frontend[Frontend container]
  Frontend --> API[FastAPI /api/v1]
  API --> DB[(SQLAlchemy canonical database)]
  API --> Files[Upload storage: local path or configured S3]
  API --> Queue{Redis configured?}
  Queue -->|yes| Redis[Redis list]
  Queue -->|no or enqueue failure| Memory[In-process daemon queue]
  Memory --> Tasks[Webhook, notification and integration tasks]
  Redis --> Worker[Worker runner exists; not wired into production Compose]
```

The code exposes the API router and public static `/uploads` mount in `backend/app/main.py:82`. The production-oriented Compose file uses PostgreSQL and Caddy, but configures no Redis or worker (`deploy/docker-compose.prod.yml`). A Redis worker runner exists at `backend/app/workers/runner.py`; it is not wired into that Compose deployment. The queue’s fallback is an in-process daemon thread (`backend/app/services/queue.py:29`). `/health` is a static response and does not establish database/queue readiness (`backend/app/main.py:86`).

## Canonical data and workflows

```mermaid
erDiagram
  USER ||--o| SELLER : owns
  USER ||--o{ BRAND_MEMBERSHIP : joins
  BRAND_ACCOUNT ||--o{ BRAND_MEMBERSHIP : grants
  USER ||--o| CREATOR_PROFILE : has
  SELLER ||--o{ PRODUCT : lists
  SELLER ||--o{ CATALOGUE : owns
  PRODUCT ||--o{ CATALOGUE_ITEM : appears_in
  USER ||--o{ ENQUIRY : submits
  ENQUIRY ||--o{ ENQUIRY_ITEM : contains
  ENQUIRY ||--o{ QUOTATION : receives
  SELLER ||--o{ ENQUIRY : receives
  SELLER ||--o{ ORDER : fulfils
  USER o|--o{ ORDER : places
  SELLER ||--o| SELLER_WEBSITE : publishes
  SELLER_WEBSITE ||--o{ ORDER : sources
  SELLER ||--o{ AD_CAMPAIGN : advertises
  BRAND_ACCOUNT ||--o{ AD_CAMPAIGN : advertises
  AD_CAMPAIGN ||--o{ AD_CREATIVE : contains
  AD_CAMPAIGN ||--o{ AD_EVENT : records
  AD_CAMPAIGN ||--o{ AD_CONVERSION : attributes
```

| Domain | Current canonical structures | Verified boundary / gap |
|---|---|---|
| Identity | `User` (`entities.py:28`), `Seller` (`:54`), `BrandAccount`/`BrandMembership` (`:256`, `:283`), `CreatorProfile` (`:318`) | One `User` is reused. `role` and `account_type` are scalar fields; Brand/Creator workspace access is partly expressed through account type and memberships. This is not a generalized capability/organization-membership system for every workspace. |
| Marketplace | `Product` (`:628`), `Catalogue` (`:698`), `Enquiry` (`:723`), `Quotation` (`:797`) | Marketplace discovery and per-seller enquiries are canonical; basket is not platform checkout. |
| Seller commerce | `SellerWebsite` (`:1001`), `Order` (`:1074`), order events and inventory movements | Website checkout belongs to the seller site. COD/manual payment exists; no live MWOrigin payment gateway or payout system was verified. |
| External checkout | `ExternalCheckoutReferral`, external event records, canonical `Order` | Referral and supplier callback are not independent payment proof. |
| CRM | `CrmCustomer` (`:96`) for seller CRM; `CustomerActivity` (`:144`) and enquiry lead metadata for Admin CRM | Admin Customer 360 reuses canonical User, enquiry, quotation and order IDs. Preserve both scopes; do not merge seller-owned CRM into a duplicate central order store. |
| Brand/Creator | `BrandCampaign` (`:515`), `CreatorProfile`, collaboration/social records | Social/provider operations and payout/compensation lifecycle are not proven live. Brand campaign spend is distinct from native marketplace ad budget. |
| Apps/developers | `App` (`:1236`), `ApiKey`, installation/events | Generic app/API foundations exist; vendor-specific authorization and integrations need separate verification. |
| Native advertising | `AdCampaign`, `AdCreative`, `AdPlacement`, `AdBudgetEntry`, `AdEvent`, `AdConversion` (`models/advertising.py`) | First-party paid placement is separate from Brand marketing campaigns and third-party AdSense. Billing reconciliation and fraud-resistant attribution are incomplete. |
| Analytics | `SiteVisit`, `AdEvent`, enquiry/order/admin event records | No unified `AnalyticsEvent`, acquisition-attribution or daily-summary pipeline was found. Site visits and ad events are limited-purpose records, not a full platform intelligence system. |

## Workspace and authorization model

The frontend separates customer, seller, brand, creator, admin, and developer routes in `frontend/src/App.tsx:95`; `CustomerOnly` redirects non-customer account types and `RequireAuth` checks role/account type (`frontend/src/components/Layout.tsx:474`). Backend role dependencies are in `backend/app/core/deps.py:46`. Seller endpoints must continue to scope by seller ID; customer enquiry reads are owner-or-admin. UI routing is not a substitute for backend authorization.

Brand and creator registration create a canonical User with `account_type=brand` or `creator` while retaining customer `role` (`backend/app/api/v1/auth.py:115`). Brand memberships provide a starting point for shared Brand access. A future multi-capability design should add explicit, auditable capability/business memberships and object-level policy checks without changing the canonical user or creating parallel identities.

## Target production architecture

1. **Identity and access:** one canonical User; explicit capability and business memberships where multiple authorized workspaces are required; role and resource checks in backend services; audit sensitive admin access.
2. **Commerce:** continue one canonical Seller/Product/Catalogue/Enquiry/Quotation/Order system. Preserve enquiry-first marketplace and seller-owned checkout/payment boundaries.
3. **Advertising:** keep MWOrigin-owned campaigns, creatives, placements, budget ledger, events and conversions in the native ads domain; label every paid result and keep paid ranking outside organic relevance scoring. Separate third-party publisher ads completely.
4. **Analytics:** consent-aware, first-party event contracts with minimal metadata; queue raw event ingestion/aggregation away from core commerce writes; use partitioning/retention and daily aggregates only after privacy and deletion policy approval. Keep CRM and commerce as source-of-truth entities.
5. **Persistence:** PostgreSQL as production source of truth, with tested pool settings, forward migrations, backups and restore drills. SQLite remains for local/test use.
6. **Files:** private identity proofs in private object storage with authorized retrieval; public product/media files separated by policy and cache rules.
7. **Async work:** durable queue and separately managed worker for webhooks/notifications; retry/idempotency/dead-letter visibility; no silent downgrade to in-process work in production.
8. **Network boundary:** TLS reverse proxy, trusted-proxy configuration, shared rate limits, outbound egress restrictions and a central safe-URL delivery boundary.
9. **Operations:** liveness/readiness distinction, structured redacted logs, metrics/alerts, backup/restore, deployment smoke tests and rollback runbook.

This design does not require microservices. Split components only when reliability, throughput, ownership or deployment measurements justify it.

## Advertising and AdSense boundary

- **MWOrigin native ads:** supplier/brand-funded, locally moderated placements and lead/referral attribution. Existing code supports three configured placement keys (`backend/app/api/v1/ads.py:38`), not every potential marketplace surface.
- **Google AdSense:** third-party publisher ads; currently gated to selected editorial routes and a custom consent event (`frontend/src/lib/ads.ts:40`, `frontend/src/components/AdSlot.tsx:13`). No publisher approval or production consent platform was verified.
- Neither system belongs in private CRM, inbox, authentication, checkout, payment, order confirmation, or admin views.

## Explicitly preserve

- No marketplace cart/payment, platform escrow, or payout expansion without a separately approved product and compliance design.
- No duplicate customer, seller, product, enquiry, order, campaign, CRM or payment model.
- No general visitor tracking, fingerprinting, AdSense enablement, or broad behavioral analytics until consent, retention, deletion, and access controls are approved.
- No claim that configured provider credentials, generic webhooks, social profile records, or supplier callbacks establish a live third-party integration.
