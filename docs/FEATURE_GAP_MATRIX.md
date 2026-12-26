# MWOrigin Feature Gap Matrix

> **2026-12-26 status note:** This matrix is the prior feature audit snapshot. Public-data/proof
> protections and webhook/rate-limit hardening are implemented and locally tested; the schema is
> reconciled at `crm003` with a clean fresh-SQLite `alembic check`. Deployment configuration,
> PostgreSQL, evidence provenance, production operations and browser journeys remain open. Use
> [MWORIGIN_NEXT_AGENT_HANDOVER.md](../MWORIGIN_NEXT_AGENT_HANDOVER.md) and the
> [completion tracker](../MWORIGIN_COMPLETION_TRACKER.md) as the current starting point.

**Evidence baseline:** current working tree on `main`, HEAD `667ff03585eb0f9a72daad921de9a56d6cbb68eb`, including uncommitted advertising and CRM work. Status is about repository evidence, not production deployment.

Status definitions: `IMPLEMENTED_AND_TESTED`, `IMPLEMENTED_NOT_FULLY_VERIFIED`, `PARTIALLY_IMPLEMENTED`, `UI_ONLY`, `CONFIGURATION_ONLY`, `NOT_IMPLEMENTED`, `NOT_VERIFIED`.

## Platform and commerce

| Area / capability | Status | Verified implementation | Remaining gap / priority |
|---|---|---|---|
| Canonical User and account registration | `IMPLEMENTED_AND_TESTED` | One User model, seller profiles, Brand memberships, Creator profiles, developer/admin role checks. Auth routes in `backend/app/api/v1/auth.py`; model in `entities.py:28`. | General multi-capability/business membership and audited capability grant/revocation are incomplete. |
| Customer marketplace discovery | `IMPLEMENTED_AND_TESTED` | Public seller/product/catalogue discovery, buyer routes and seller-account redirects (`frontend/src/App.tsx:95`, `Layout.tsx:483`). | Public seller response schema currently exposes fields requiring a release-blocking allowlist. |
| Buyer enquiry and seller response | `IMPLEMENTED_AND_TESTED` for tested core paths | Per-seller canonical enquiries, lifecycle events and quotations (`entities.py:723`, `:797`). | End-to-end off-platform conversion is not a platform order/payment; keep it labelled accordingly. |
| Seller website publishing | `IMPLEMENTED_AND_TESTED` for core local paths | One seller website, draft/publish separation, active catalogue/product output, site visits. | Custom domains/builder are absent; website owner/change-history intelligence is partial. |
| Seller website checkout/orders | `PARTIALLY_IMPLEMENTED` | Guest/customer checkout policy, inventory locking, canonical website orders, tracking, CSV export and analytics. | Live gateway, payouts and carrier integrations are not implemented/verified; root deployment is not release-safe. |
| External supplier checkout | `IMPLEMENTED_NOT_FULLY_VERIFIED` | Referral records, redirect attribution fields, signed-event option, idempotent supplier events and canonical Order mapping. | No live supplier/provider verified; public/reporting evidence provenance needs clarification. |
| Seller CRM | `IMPLEMENTED_AND_TESTED` for repository tests | Seller-scoped customer/follow-up records and enquiry pipeline. | Provider messaging delivery is not established by manual logs/click-to-chat. |
| Admin Customer 360 CRM | `IMPLEMENTED_AND_TESTED` for repository tests | Canonical User/Enquiry/Quotation/Order, lead metadata, activities, assignments, masking, audit-logged export and UI (`admin.py:801`, `:955`, `:1050`; `Customers.tsx`). | Full retention/deletion/consent lifecycle and exhaustive sensitive-read auditing are not established. |

## Brand, Creator, developers, and marketplace monetization

| Area / capability | Status | Verified implementation | Remaining gap / priority |
|---|---|---|---|
| Brand workspace and account | `PARTIALLY_IMPLEMENTED` | BrandAccount, memberships, campaigns, product catalog, promotion/collaboration routes. | Verification and multi-member administration require fuller acceptance; Brand marketing campaign is not a paid marketplace ad campaign. |
| Creator profile/discovery | `PARTIALLY_IMPLEMENTED` | Creator registration/profile, portfolio, discovery, collaboration and social data. | Self-reported audience differs from provider-verified metrics; provider approval/OAuth is not production-verified. |
| Creator collaboration lifecycle | `PARTIALLY_IMPLEMENTED` | Collaboration requests, deliverable and moderation records exist. | Compensation, payout and complete verified delivery/settlement workflow are not established. |
| Developer/App marketplace | `PARTIALLY_IMPLEMENTED` | App records, seller installations/extensions, API keys, events and generic integration hooks. | No provider-specific Shopify/Zoho/WATI/Zoko/Shiprocket/Unicommerce integration was verified. |
| Offers/promotions | `PARTIALLY_IMPLEMENTED` | Approved promotion links and selected storefront rendering. | Full offer eligibility, redemption, expiry, abuse, attribution and settlement lifecycle is not complete. |
| MWOrigin-owned sponsored ads | `PARTIALLY_IMPLEMENTED` | `AdCampaign`, `AdCreative`, `AdPlacement`, budget entries, labels, impression/click events, conversion attribution, advertiser/admin APIs (`backend/app/models/advertising.py`, `backend/app/api/v1/ads.py:385`). | Three supported placement keys; moderation/targeting and organic separation need end-to-end acceptance; billing/reconciliation, fraud resistance and reliable order revenue attribution remain incomplete. |
| Ad metrics and attribution | `PARTIALLY_IMPLEMENTED` | Impressions, client-reported viewable events, clicks, identified-session unique metrics, CTR/CPC/CPM calculations and enquiry/referral/order conversion records. ROAS is explicitly unavailable in `backend/app/api/v1/ads.py:814`. | Browser-session uniqueness is not person-level uniqueness; viewability is client-reported; no distinct qualified-lead/CPL metric is surfaced; referral/click is not sale; ROAS is unavailable absent verified revenue. |
| AdSense | `CONFIGURATION_ONLY` | Slot code is gated to selected editorial paths, flags, slot IDs and a consent event (`frontend/src/lib/ads.ts:40`). | No active publisher approval or verified CMP; keep disabled until policy, consent, content, density, responsive layout and accidental-click review. |
| Billing/payments/payouts | `NOT_IMPLEMENTED` for platform advertising payment and payouts | Seller-site COD/manual payment and manual ad funding records exist. | No platform escrow/payout or reliable ad invoice/payment reconciliation; requires separate commercial approval. |

## Analytics, admin, security, and operations

| Area / capability | Status | Verified implementation | Remaining gap / priority |
|---|---|---|---|
| First-party user/acquisition intelligence | `PARTIALLY_IMPLEMENTED` | Website `SiteVisit`, ad events, referral references, CRM activity and commerce events. | No unified AnalyticsEvent, complete UTM/first/last-touch model, consent-aware visitor lifecycle, retention/deletion, or daily aggregate pipeline. |
| Website ownership intelligence | `PARTIALLY_IMPLEMENTED` | SellerWebsite links to canonical seller; seller maps to owner User. | No complete developer/agency ownership, custom domain, template/app history, or owner/change history. |
| Admin control centre | `PARTIALLY_IMPLEMENTED` | User/customer, seller, moderation, audit, trust, ad and operational pages exist. | Requested intelligence sections and evidence-based recommendations are not uniformly implemented; no basis for autonomous AI claims. |
| Admin authorization/audit | `IMPLEMENTED_NOT_FULLY_VERIFIED` | CurrentAdmin dependencies and audit helper are used in inspected admin workflows. | Need route-by-route sensitive read/export audit inventory and broader role/isolation tests. |
| Trust and verification | `PARTIALLY_IMPLEMENTED` | Seller verification, product identity, trust records, handover code and warranty structures. | Seller-entered order/payment states can be labelled verified; evidence provenance is a P1 integrity issue. |
| Data privacy lifecycle | `PARTIALLY_IMPLEMENTED` | Privacy notice/contact path and selected consent gates. | No complete self-service export/deletion/retention workflow or general consent records; legal review is required. |
| Security boundaries | `PARTIALLY_IMPLEMENTED` | Authentication, CSRF, seller isolation, hashed API keys and upload size/type checks. | Public PII, public proofs, SSRF, proxy-trust/rate-limit and secret-at-rest gaps remain. |
| Migration integrity | `IMPLEMENTED_NOT_FULLY_VERIFIED` | Single head `crm002`; fresh SQLite upgrade and CRM downgrade/re-upgrade pass. | `alembic check` fails on 20 columns, status type, index differences; PostgreSQL not verified. |
| Production infrastructure | `CONFIGURATION_ONLY` / `PARTIALLY_IMPLEMENTED` | Production-oriented Compose/Caddy config and PostgreSQL settings exist; a Redis worker runner is present. | No verified deployed environment, restore drills, worker wired into production Compose, dependency-aware readiness, full monitoring, CI workflow or rollback evidence. |
| Browser E2E | `NOT_VERIFIED` | No browser automation result in this audit. | Add journey tests for customer, seller, brand, creator, developer and admin, including access boundaries. |

## Recommended sequencing

1. P0 public seller/site response allowlists and P1 private proof storage.
2. P1 SSRF containment, trusted proxy configuration, and shared rate limits.
3. P1 schema reconciliation and evidence provenance; test supported PostgreSQL.
4. P1 durable operations, backup/restore, readiness, monitoring and release runbooks.
5. Only then expand privacy-approved analytics, native ad billing, provider integrations, or generalized capabilities.

See [PRODUCTION_READINESS_AUDIT.md](./PRODUCTION_READINESS_AUDIT.md), [SECURITY_PRIVACY_AUDIT.md](./SECURITY_PRIVACY_AUDIT.md), and [PRODUCTION_RELEASE_PLAN.md](./PRODUCTION_RELEASE_PLAN.md) for severity, acceptance tests and implementation gates.
