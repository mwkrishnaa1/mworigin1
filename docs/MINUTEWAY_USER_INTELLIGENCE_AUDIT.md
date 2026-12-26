# MinuteWay User Intelligence Audit

**Repository:** `mwkrishnaa1/mworigin1`
**Branch / baseline commit:** `main` / `667ff03585eb0f9a72daad921de9a56d6cbb68eb`
**Audit scope:** Repository inspection before implementation. No production data, provider, deployment, secret, or DNS was accessed.

## Summary

MinuteWay has canonical `User`, `Seller`, `BrandAccount`, `CreatorProfile`, `App`, enquiry, order, referral, and audit records. It has seller-storefront visit events and ad events, but these are separate product-specific records. It does not have a unified, consent-aware visitor identity, acquisition attribution, or platform analytics event pipeline. The admin dashboard is currently an operational/moderation view, not a customer/user intelligence suite.

The separately requested admin Customer CRM is being implemented first using canonical users, enquiries, quotations, orders, and seller-scoped CRM as sources. No generalized behavioral tracking is being activated in this phase: MinuteWay has no first-party analytics consent store or consent UI. Tracking must not silently begin before those controls and retention/deletion policy are designed and tested.

## Existing functionality and reuse

| Capability | Current implementation | Status |
|---|---|---|
| Canonical account | `User` in `backend/app/models/entities.py` has unique email, name, phone, role, account type, active flag, registration timestamp and last login. | `IMPLEMENTED` for one role/account type; multi-capability membership is incomplete. |
| Business/workspace identities | `Seller`, `BrandAccount`/`BrandMembership`, `CreatorProfile`, developer-owned apps/installations. | `PARTIALLY_IMPLEMENTED`; preserve these identities, do not create a second user table. |
| Seller customer CRM | Seller-scoped `CrmCustomer`, `CrmFollowUp`, channel identity and conversation records; `/seller/crm/*` APIs; seller CRM/leads pages. | `PARTIALLY_IMPLEMENTED`; appropriate for seller-specific relationship work, not platform-admin customer master. |
| Marketplace activity | `Enquiry`, `EnquiryItem`, `EnquiryMessage`, `EnquiryEvent`, `Quotation`, and existing customer access checks. | `IMPLEMENTED` for enquiry and quote lifecycle; not a unified analytics event stream. |
| Commerce activity | `Order`, `OrderItem`, `OrderEvent`, `ExternalCheckoutReferral`, `ExternalOrderEvent`, attribution JSON. | `IMPLEMENTED` for current website and external supplier flows; external supplier reports are not independent payment verification. |
| Website traffic | `SiteVisit` at `backend/app/models/entities.py`, recorded by `POST /public/sites/{slug}/visits`; seller website analytics aggregate visits and unique visitor IDs. | `PARTIALLY_IMPLEMENTED`; seller-site only, visitor ID is supplied by the client, no unified first/last-touch acquisition record or first-party consent state. |
| Sponsored ad events | `AdEvent` and `AdConversion` in `backend/app/models/advertising.py`; ad tracking uses a privacy-safe visitor hash when supplied. | `PARTIALLY_IMPLEMENTED`; separate from general browsing analytics and not a complete conversion attribution system. |
| Platform/admin activity | `AuditLog` and admin audit endpoints. | `IMPLEMENTED` for auditable admin actions; not equivalent to product behavior analytics. |
| Admin analytics | `/admin/stats` in `backend/app/api/v1/admin.py`; `frontend/src/pages/admin/Dashboard.tsx` shows marketplace/commerce operational totals. | `PARTIALLY_IMPLEMENTED`; no visitor, acquisition, retention, funnel, regional-demand, or user-segment dashboard. |
| Customer identity verification | No `User.email_verified`/`phone_verified`, customer verification, or customer consent model was found. | `NOT_IMPLEMENTED`; report unavailable rather than infer verification. |
| Unified visitor, event and attribution store | No general `Visitor`, `AnalyticsEvent`, or `AcquisitionAttribution` model/API was found. | `NOT_IMPLEMENTED`. |
| Website ownership history | `SellerWebsite` has canonical seller ID and timestamps; no separate creator/developer/last-editor ownership history. | `PARTIALLY_IMPLEMENTED`. |
| Admin intelligence sections | Existing users, sellers, verifications, enquiries, brands, ads, apps and audit pages. | `PARTIALLY_IMPLEMENTED`; requested specialized intelligence sections are absent. |
| Evidence-based recommendations | Existing deterministic operational counts only. | `NOT_IMPLEMENTED` as a recommendation system; no AI or unsupported inference should be claimed. |

## Repository files inspected

- Identity and canonical entities: `backend/app/models/entities.py`, `backend/app/models/advertising.py`, `backend/app/models/__init__.py`.
- CRM and platform APIs: `backend/app/api/v1/seller_crm.py`, `backend/app/api/v1/admin.py`, `backend/app/api/v1/public.py`, `backend/app/api/v1/seller_website.py`, `backend/app/api/v1/ads.py`, `backend/app/api/v1/router.py`.
- Authorization and audit: `backend/app/core/deps.py`, `backend/app/services/audit.py`.
- Schema and analytics: `backend/app/schemas/models.py`, `backend/alembic/versions/crm001_customer_followups.py`, `backend/alembic/versions/site003_website_orders_analytics.py`, `backend/alembic/versions/ads001_sponsored_marketplace_ads.py`, current ads migration head `ads002`.
- Frontend: `frontend/src/pages/admin/Dashboard.tsx`, admin route/nav in `frontend/src/App.tsx` and `frontend/src/components/Layout.tsx`, `frontend/src/pages/seller/Crm.tsx`, `frontend/src/lib/types.ts`, `frontend/src/lib/api.ts`.
- Product policy: `frontend/src/pages/customer/PublicInfo.tsx` privacy notice. It describes essential session/security mechanisms and keeps publisher advertising disabled pending consent, but does not establish consent for generalized behavioral analytics.

## Event and attribution inventory

No new event taxonomy is enabled in this audit. Candidate names for a future consented first-party event contract are:

`page_view`, `product_search`, `product_view`, `seller_profile_view`, `catalogue_view`, `enquiry_submitted`, `quotation_sent`, `order_status_changed`, `ad_impression`, `ad_click`, `creator_collaboration_changed`, `app_installed`, `api_request_completed`, and `api_request_failed`.

Events should use UTC timestamp, stable event name, optional canonical entity IDs, pseudonymous visitor ID only after applicable consent, and an allowlisted metadata shape. Never store raw search text, message content, full URL query strings, IP-derived identity, or contact details as analytics metadata. Commerce facts should be joined from canonical tables, not copied into a second event-sourced order/enquiry system. Error events must exclude tokens, credentials, request bodies, and personal data.

Available sources today:

- Acquisition/referrer evidence: `SiteVisit.referrer`, `Order.attribution`, `Enquiry.source`, external referral code, and ad conversion records. These are inconsistent in coverage; missing source must remain `unknown`/null, never be fabricated as “direct.”
- Creator/ad/app linkage: existing campaign, ad conversion, collaboration/promotion, app installation, and external referral IDs where present.
- Website ownership: `SellerWebsite.seller_id`, seller's owning `User`, and timestamps. The model does not record creator/agency identity or edit history.
- API usage: API key last-used timestamp and integration/webhook events; no privacy-minimized general API request/error analytics.

## Privacy and security constraints

- Admin routes use `CurrentAdmin`; new customer profile reads, edits, and exports must use the same permission and audit trail.
- List views should mask email/mobile; full PII should be exposed only on an authorized, audited detail/export action.
- Do not join seller-scoped CRM contacts across sellers as if they were a single verified person. Canonical `User.id` is the cross-platform identity; unregistered enquiry contact details remain per-enquiry snapshots.
- No fingerprinting, raw IP tracking, or private customer data repurposing for ads.
- No verified email/phone or analytics consent fields currently exist; adding them needs explicit UX, policy, retention and deletion behavior.
- Existing migration chain currently has one head, `ads002`. Prior audit found ORM/schema drift on fresh SQLite; reconcile before any broad analytics migration. PostgreSQL compatibility was not verified.

## Phased implementation decision

1. **Phase 1 (current implementation):** admin Customer CRM on canonical `User`/`Enquiry`/`Order` entities; masked paginated list; audited Customer 360; admin follow-up, notes and lead assignments/status history; CSV export with access audit. This adds only management metadata and customer activity records.
2. **Phase 2:** consent UX and privacy/retention/deletion rules, including customer verification and preference records. No generalized browser tracking until the policy and consent contract are approved.
3. **Phase 3:** privacy-minimized acquisition/visitor model and first/last-touch attribution; backfill only source facts that are actually present. Keep raw event retention bounded and aggregation asynchronous.
4. **Phase 4:** admin intelligence views for acquisition, funnel, regional demand, retention and engagement, sourcing metrics from canonical enquiries/orders/ads/creator/app records. Add only required event types, with indexing, retention, aggregation and deletion workflows.
5. **Phase 5:** deterministic recommendations with metric, denominator, date range and evidence links. No unsupported AI claims; automated actions remain out of scope without human approval.
6. **Phase 6:** website creator/developer ownership history and richer workspace capability relations, after defining current role and membership semantics.

## Implementation update

The separately requested admin CRM Phase 1 has since been implemented on this branch worktree. The additive migration moves the current single head from `ads002` to `crm002`; the feature details, APIs, test results, schema drift and production-readiness caveats are recorded in [MINUTEWAY_USER_INTELLIGENCE_IMPLEMENTATION.md](MINUTEWAY_USER_INTELLIGENCE_IMPLEMENTATION.md). The pre-implementation evidence and status classifications above remain the audit baseline.

## External prerequisites and non-claims

No live Meta, WhatsApp, Shopify, Zoho, Shiprocket, WATI/Zoko or Unicommerce integration was tested. No provider API call was made. Production deployment, consent compliance, legal review under applicable Indian data protection requirements, and PostgreSQL migration behavior remain unverified. This audit is not legal advice or production acceptance.
