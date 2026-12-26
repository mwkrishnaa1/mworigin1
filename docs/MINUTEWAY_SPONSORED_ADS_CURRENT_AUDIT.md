# MinuteWay Sponsored Ads: Current Audit and Phased Plan

Audit date: 2026-12-25
Scope: source and migrations in this repository. No live account, billing provider, Google
publisher account, domain approval, production database, or production traffic was queried.

## 1. Executive summary

MinuteWay has a real, first-party sponsored marketplace ads foundation. This is materially
different from the 2026-12-23 audit, which described the pre-engine state. The current system
already has advertiser ownership through verified Seller/Brand records, campaign and creative
review, three configurable placements, CPC/CPM caps, a manual funding/spend ledger, separated
sponsored delivery, event tracking, conversion links to canonical Enquiry/referral/Order records,
owner-scoped reporting, and admin controls.

It is not yet a complete advertising business. The verified gaps are advertiser editing of
campaigns/creatives, profile-visit and unique-session measurement, richer placements/targeting,
qualified-lead semantics, fraud operations, invoices/refunds/revenue reporting, and payment
automation. The existing data model is sufficient for this first-party measurement increment:
`AdEvent.visitor_hash` is already present but is currently written as an empty string. No new
advertiser, campaign, creative, placement, event, conversion, customer, enquiry, referral, or order
tables are warranted for the immediate phase.

MinuteWay first-party ads and Google AdSense are separate products. AdSense remains disabled and
unverified. Nothing in the repository establishes Google account approval, publisher eligibility,
site ownership approval, consent compliance, or live serving.

## 2. Repository search and exact paths

The full tracked working tree was searched case-insensitively for the requested terms and related
routes/models. Key advertising paths:

- Backend records: `backend/app/models/advertising.py`; exports in `backend/app/models/__init__.py`.
- Canonical records and legacy flags: `backend/app/models/entities.py`.
- First-party API and authorization: `backend/app/api/v1/ads.py`; registration in
  `backend/app/api/v1/router.py`.
- Conversion hooks: `backend/app/services/advertising.py`,
  `backend/app/api/v1/enquiries.py`, `backend/app/api/v1/commerce_public.py`,
  `backend/app/api/v1/external_orders.py`, `backend/app/services/external_orders.py`.
- Schema history: `backend/alembic/versions/ads001_sponsored_marketplace_ads.py`,
  `backend/alembic/versions/ads002_funding_reference_uniqueness.py`.
- Placement seed data: `backend/app/services/seed.py`.
- Backend coverage: `backend/tests/test_ads.py`.
- Advertiser workspace: `frontend/src/pages/advertising/AdvertiserAds.tsx`, registered for Seller
  and Brand in `frontend/src/App.tsx`; navigation in `frontend/src/components/Layout.tsx`.
- Admin workspace: `frontend/src/pages/admin/Ads.tsx`, registered in `frontend/src/App.tsx`.
- Native delivery and event tracking: `frontend/src/components/SponsoredAdSlot.tsx`,
  mounted on `frontend/src/pages/customer/Home.tsx` and
  `frontend/src/pages/customer/Discover.tsx`.
- AdSense configuration/rendering: `frontend/src/components/AdSlot.tsx`,
  `frontend/src/lib/ads.ts`, `frontend/src/lib/ads.test.ts`, `frontend/.env.example`,
  `frontend/src/pages/customer/PublicInfo.tsx`.
- Previous audit: `docs/MINUTEWAY_ADVERTISING_AUDIT_AND_PLAN.md` (historical; superseded here).
- CRM reuse: `backend/app/models/entities.py`, `backend/app/api/v1/enquiries.py`,
  `backend/app/api/v1/seller_crm.py`, `frontend/src/pages/seller/Crm.tsx`,
  `docs/MINUTEWAY_CRM_CUSTOMER_360_ARCHITECTURE.md`.

Legacy advertising-adjacent code also exists in `backend/app/api/v1/admin.py`,
`backend/app/api/v1/public.py`, `backend/app/services/website.py`,
`frontend/src/components/ProductCard.tsx`, `frontend/src/components/SellerCard.tsx`,
`frontend/src/pages/customer/ProductDetail.tsx`, `frontend/src/pages/customer/SellerProfile.tsx`,
`backend/app/api/v1/collaboration.py`, and
`frontend/src/pages/customer/Discover.tsx`. Search hits in creator social, integration leads,
ordinary website visits, and editorial copy are not themselves ad delivery or ad attribution.

## 3. Capability classification

Statuses describe the implementation that existed at the start of this re-audit. The final row
notes the narrowly scoped measurement increment implemented after recording this baseline.

| Capability | Status | Evidence and boundary |
|---|---|---|
| Advertiser registration/account management | `PARTIALLY_IMPLEMENTED` | Reuses Seller accounts and BrandAccount/BrandMembership permissions; advertising requires a verified Seller or verified Brand linked to an active Seller. No separate ad-account registration, payment profile, or advertiser verification record. |
| Campaign creation and lifecycle | `IMPLEMENTED` | `AdCampaign`; create, submit, review/reject, fund-gated activation, pause, end; dates are enforced during delivery. No advertiser campaign edit endpoint, resume dedicated endpoint, or lifecycle history beyond AuditLog/current status. |
| Campaign editing | `NOT_IMPLEMENTED` | Advertisers cannot edit a campaign after creation; edits need safe re-review semantics. |
| Creative create/edit/moderation | `PARTIALLY_IMPLEMENTED` | Text creatives can be created and admin-reviewed/approved/rejected. No advertiser edit endpoint, asset/media support, creative version history, or separate rights/landing URL workflow. |
| Placement and targeting | `PARTIALLY_IMPLEMENTED` | Admin-managed inventory and city/category matching. Only `marketplace_home`, `discover_products`, and `discover_sellers`; no catalogue/product-detail/profile/storefront/offer inventory, query matching, or audience rules. |
| Budgets and spend limits | `IMPLEMENTED` | Integer paise; CPC and CPM; total/daily caps; reconciled funding and spend ledger; delivery checks balance and pauses at limits. |
| Sponsored delivery and organic ranking | `PARTIALLY_IMPLEMENTED` | Dedicated labeled slots on home and discovery (products and sellers); organic API results/order are not rewritten. Delivery has a bounded recent-campaign scan and basic contextual match; `organic_gap` is configurable but slots are distinct blocks, not injected at that exact gap. |
| Impression/click tracking | `PARTIALLY_IMPLEMENTED` | Token-authenticated, event-key deduped impression, viewable-impression and click events; click redirects preserve an event ID. `visitor_hash` is not populated, so unique metrics are unavailable at baseline. |
| Profile visits / lead / referral / conversion attribution | `PARTIALLY_IMPLEMENTED` | Enquiry, external-referral and canonical-order creation hooks attribute to an eligible recent ad click (7-day window) with seller/product checks. No supplier-profile-visit event or qualified-enquiry definition; click/referral is not represented as a sale. `provider_verified` is recognized by reporting but has no producer in the repository; current flows produce platform-created or supplier-reported evidence. |
| Supplier profile visits | `NOT_IMPLEMENTED` | Clicks are recorded and destination URLs carry a click ID, but landing on a seller profile is not recorded as a separate funnel event. |
| Qualified enquiry attribution | `NOT_IMPLEMENTED` | Submitted enquiries are attributable; no canonical qualified-lead state or ad-specific qualification rule exists. |
| Advertiser analytics/reporting | `PARTIALLY_IMPLEMENTED` | Owner-scoped total/viewable impressions, clicks, CTR, spend, average CPC/CPM, enquiry/referral/order counts and order evidence classes. After Phase 1 it also reports identified browser-session uniques. No profile visits, date/placement breakdown, cost per qualified lead, or trustworthy ROAS. |
| Billing, invoices, reconciliation | `PARTIALLY_IMPLEMENTED` | Admin-only manually reconciled funding with globally unique payment references and an ad budget ledger. No gateway collection, advertiser invoice/tax document, refund workflow, payment reconciliation import, or revenue report. This matches the current manual/pending payment boundary. |
| Admin moderation and campaign controls | `PARTIALLY_IMPLEMENTED` | Admin-only campaign/creative review, placement enable/density controls, suspension, funding reconciliation, and AuditLog writes. Existing Seller/Brand verification is reused. No click-fraud queue/rules, invalid-traffic adjustments, dedicated advertiser verification queue, or revenue analytics. |
| Legacy sponsored/featured flags | `PARTIALLY_IMPLEMENTED` | `Seller.is_sponsored`, `Product.is_sponsored`, and `sponsored_until` are separate legacy/admin fields; `is_featured` is organic merchandising. They do not fund, deliver, track, or bill `AdCampaign`s. Do not treat labels/flags as paid ads. |
| Brand/creator promotion campaigns | `PARTIALLY_IMPLEMENTED` | `BrandCampaign` and `ApprovedPromotion` support collaboration/promotion workflows, not paid CPC/CPM delivery. Creator/affiliate compensation remains distinct from ad spend. |
| Brand ad-groups, experiments, standalone billing workspace | `UI_ONLY` | Registered Brand routes render unavailable-dependency explanations in `frontend/src/pages/brand/Studio.tsx`; they do not implement ad groups, experiments, or invoices. Native Brand sponsored ads use the separate `AdvertiserAds` page. |
| AdSense configuration and page gating | `CONFIG_ONLY` | `AdSlot` is allowlisted to three editorial guide paths and requires real IDs, build flags, and a runtime consent event. `.env.example` disables it; no code dispatches the consent event. Two potential slots are present per guide. |
| AdSense account/page eligibility and consent compliance | `NOT_VERIFIED` | No publisher ID, approval, site/account eligibility, certified CMP, consent/legal assessment, or production behavior can be established from repository code. |
| Unique-session metrics | `NOT_IMPLEMENTED` at audit baseline; **implemented in Phase 1 below** | Reuses `AdEvent.visitor_hash`; browser session IDs are ephemeral and only their HMAC is persisted. These are session estimates, not verified people. |

## 4. Existing architecture and reuse / duplicate analysis

| Existing canonical structure | Reuse for ads | Do not duplicate or conflate |
|---|---|---|
| `Seller`, `BrandAccount`, `BrandMembership`, existing verification | Tenant identity and role/permission checks. A campaign has exactly one Seller or Brand owner; Brand ads resolve to its linked active Seller. | No new Advertiser/User/Business identity table for this scope. |
| `Product`, `Catalogue`, category, seller profile | Canonical advertiser targets and current listing details. Current ad campaign directly targets product or seller profile. | Do not copy catalogue/product data into an ad-only catalogue. Catalogue targeting is not yet supported. |
| `AdCampaign`, `AdCreative`, `AdPlacement` | First-party paid campaign, copy, placement registry and targeting fields. | Do not reuse Brand collaboration `BrandCampaign` as a paid ad campaign. |
| `AdBudgetEntry` | Existing funding/spend/refund-shaped ledger; only funding and spend are currently operational. | Do not count creator/affiliate budgets as ad spend or imply an invoice/payment from a ledger funding row. |
| `AdEvent`, `AdConversion` | Impressions/clicks and links to canonical conversion records. `visitor_hash` exists for privacy-minimized unique-session reporting. | Do not use `SiteVisit`, creator reach snapshots or a click/referral as ad impression, sale or verified revenue. |
| `Enquiry`, `ExternalCheckoutReferral`, `Order`, `ExternalOrderEvent` | Canonical ad-attributed business outcomes; `evidence_status` distinguishes supplier/platform/provider evidence. | No duplicate customer, lead, enquiry, referral or order store. |
| Seller CRM (`CrmCustomer`, `CrmFollowUp`) and enquiry inbox | Existing canonical enquiry flows already feed Seller's CRM/customer records. Advertising should link to these records; do not create ad-only leads or contacts. | No parallel CRM lead/customer system. |
| `AuditLog`, `CurrentAdmin`, Seller and Brand auth helpers | Admin mutation audit, tenant isolation, and role gating. | No separate general-purpose ad auth system. |

No new database table or migration is needed for Phase 1. No billing-provider or Google dependency is
added.

## 5. Page-by-page placement matrix

These placements distinguish MinuteWay-owned advertising from third-party publisher ads. “Now”
means a current code-mounted placement, not a guarantee that any eligible campaign exists.

| Page/surface | Native MinuteWay sponsored ads | AdSense | Decision / gap |
|---|---|---|---|
| `/` home | One distinct `marketplace_home` block; each card/section visibly labeled Sponsored. | No. | Implemented; organic featured/catalogue content remains separate. |
| `/discover` products | `discover_products` sponsored block before organic result cards. | No. | Implemented, separately ranked; category/city matching only. |
| `/discover?view=sellers` | `discover_sellers` sponsored block before organic seller cards. | No. | Implemented, separately ranked; basic city/category matching. |
| `/products/:id` | None today. | No. | Future related-product block only below primary listing and enquiry action. |
| `/sellers/:slug` | None today. | No. | Future relevant block only with explicit policy against implying endorsement. |
| `/catalogues/:id` | None today. | No. | Future block after catalogue content; do not alter seller catalogue ordering. |
| `/site/:slug` seller-owned storefront | None today. | No. | Future only for that seller's own authorized products; no competitor ads. |
| `/offers` | No registered route. | No. | Consider only after a first-party offers product/route exists. |
| `/creators`, `/creators/:id` | No unrelated ads; opt-in collaboration opportunities are a separate product. | No. | Avoid selling profile endorsement or using sensitive creator attributes. |
| `/resources/:slug` editorial guide | Not a marketplace sponsored slot. | Conditional `AdSlot` code on three allowlisted guides only. | Disabled by default; currently up to two candidate slots per guide. Eligibility and consent are unverified; do not enable. |
| `/advertising` | Informational page, not paid inventory. | No. | Keep advertiser terms and onboarding separate from ads. |
| Auth/account, CRM/inbox/messages, enquiries, basket, checkout, order/tracking, private workspaces, admin/developer, trust flows | None. | None. | Exclude third-party scripts and native paid placements from private/transactional pages. |

## 6. Supplier / advertiser workflow

1. Seller signs in with the existing Seller account, or a permitted Brand member uses a BrandAccount
   linked to an active Seller. Existing verification must be approved.
2. Advertiser creates a campaign for an active owned Product or the linked Seller profile, chooses
   one of three available placements, contextual city/category, CPC or CPM bid, daily/total paise
   cap, dates, and text creative.
3. Campaign and creative enter review. Admin separately approves/rejects; no campaign serves
   without approval and an approved creative.
4. Admin manually reconciles received funding against a unique payment reference. The UI explicitly
   says there is no online payment collection. Advertiser activates only after approval/funding.
5. Public ad slot requests eligible campaigns; click/impression tokens record events; spend is
   ledgered against caps.
6. Enquiries/referrals/orders use existing canonical APIs with click attribution. Seller-reported
   supplier orders are explicitly reported as supplier-reported, not verified.
7. Advertiser can pause, activate an approved paused campaign, or end it; workspace displays
   delivery, current spend, outcomes and evidence classes.

Verified gap: no owner edit API/UI for campaign or creative after creation. A future edit must
invalidate relevant approvals and return changed material to moderation rather than silently
changing a serving creative.

## 7. Admin advertising workflow

Admin routes are behind the admin role and mutation actions use the existing audit service:
review/reject campaigns and creatives, enable/disable placements, set per-slot density, suspend
reviewed campaigns with a reason, and manually reconcile funding. Seller/Brand identity verification
is reused from the existing verification/Brand review areas.

Not implemented: dedicated advertiser-verification queue, immutable review history beyond
AuditLog/current fields, click-fraud investigation and invalid-click adjustment, refunds, invoices,
platform revenue reporting, and advertiser complaint/appeal workflow.

## 8. Database and API gap analysis

### Existing schema and endpoints

`AdCampaign`, `AdCreative`, `AdPlacement`, `AdBudgetEntry`, `AdEvent`, and `AdConversion` are in
`backend/app/models/advertising.py`, created by `ads001` and `ads002`. API routes in
`backend/app/api/v1/ads.py` cover public placement listing/serving/events/clicks, advertiser
campaign create/list/submit/activate/pause/end and analytics, and admin campaign/creative review,
suspension, funding and placement updates.

### Gaps; no blind table creation

| Requirement | Current gap / reuse decision |
|---|---|
| Advertiser accounts | Reuse Seller and BrandAccount/Membership plus verification. No new account table. |
| Campaigns | Existing schema covers lifecycle, targets, placements, coarse targeting, schedule, CPC/CPM and caps. Add safe edit API/UI with re-review semantics; no replacement table. |
| Creatives | Existing text creative and moderation. Add version-safe edit flow and later authorized media handling; do not reuse creator deliverables without usage rights. |
| Placement / targeting | Existing three-placement registry. Expand only with route-specific product/UX/privacy acceptance; targeting currently city/category only. |
| Budget/spend | Existing paise fields and ledger. Need invoice/refund/revenue layer only after product, legal, tax and payment policy approval. |
| Events / unique reporting | Existing event table has `visitor_hash` but baseline leaves it empty. Populate only with ephemeral browser-session ID transformed with server HMAC; don't persist raw ID or call it a unique person. Profile visit requires a distinct, validated event and remains a gap. |
| Lead/conversion attribution | Reuse AdConversion -> canonical Enquiry/referral/Order and evidence classifications. Add qualified-lead definition and profile visit; no duplicate CRM. |
| Analytics | Add unique session counts, and later date/placement breakdown, profile visits, conversion rate/CPE with clear denominator and a qualified-lead definition. ROAS stays unavailable until verified revenue attribution. |
| Billing/invoices | Manual funding and spend exist; no invoices, payment gateway, refunds, tax/revenue report. Do not claim them or turn on automatic charging. |

## 9. Event tracking and attribution

Current path: `Campaign → Creative → Placement → impression/viewable impression/click → click ID →
canonical Enquiry, ExternalCheckoutReferral, or Order`. Tokens expire after one hour; conversion
matching accepts a click no older than seven days and verifies advertiser Seller and, for product
campaigns, product membership. Conversion uniqueness is enforced per canonical enquiry/referral/
order. The supplier is the source of truth for external order payment and fulfilment.

Phase 1 now provides ephemeral session-level uniqueness only: client creates a random identifier in
`sessionStorage`; API HMACs it with the application secret and stores only the digest in existing
`AdEvent.visitor_hash`. Analytics counts distinct non-empty digests for impressions/clicks. This is
an approximate browser-session metric (not a person, cross-device user, or fraud-proof identity);
older events without a hash are excluded from unique counts. Raw click/impression counts remain
available.

Still required for a complete funnel: supplier-profile-visit events, unique visitor definition and
retention policy, bot/invalid-click rules, a qualified-enquiry definition, conversion attribution
window policy, and reliable provider-verified paid-order evidence. A click, external referral, or
supplier-reported order must never be rendered as a confirmed sale.

## 10. Monetization and billing design

Current monetization primitive is CPC or CPM in integer paise with campaign daily/total caps.
Funding is manually reconciled before the campaign can be activated; this is a ledger record, not
online payment capture or a tax invoice. Spend is recorded per charged click (CPC) or viewable
impression (CPM). Creator compensation and affiliate commission are separate.

Recommended safe next step: continue manual reconciliation and show spend against caps; define
advertiser terms, pricing/refunds/tax treatment, invoice format and invalid-traffic policy before
adding a gateway. Report cost per submitted enquiry only after labeling its exact denominator; do
not call it cost per qualified lead until qualification is defined. ROAS remains `null` until paid
revenue attribution is independently reliable. AdSense publisher earnings are a separate ledger
and product, never campaign spend.

## 11. Google AdSense: independent eligibility and policy evaluation

Source checks show original editorial guide content at three `/resources/...` routes and a responsive
auto-format `AdSlot`; the code path allowlists those guides and does not insert the script into
private, transactional, workspace, or storefront routes. Two candidate slot positions are mounted
per guide. The frontend config defaults disabled and empty; no publisher/client/slot approval is
evidenced. No CMP or code dispatching `mw:advertising-consent` was found. The React SPA applies
route metadata client-side, so pre-rendered/crawler-visible original content is not verified.

Therefore:

- **Eligibility/content quality:** three authored guides are a better candidate than product,
  search, or application pages, but actual site/account approval and the live rendered content
  remain `NOT_VERIFIED`; source code cannot establish Google acceptance.
- **Placement/UX:** responsive slots are separated and labeled Advertisement, but two per guide
  should be reviewed against content length, density, accidental-click separation, layout shift,
  and actual mobile rendering before any approval/enablement.
- **Privacy/consent:** the runtime gate is not a consent solution. Do not dispatch a grant event
  from static config. A genuine applicable consent-management integration and legal review are
  prerequisites before third-party requests.
- **Scope exclusions:** never add scripts site-wide or to private CRM/messages, inbox, checkout,
  payment, order confirmation/tracking, authentication, account, admin, developer, seller/brand/
  creator workspaces, or seller storefronts.
- **Go/no-go:** leave disabled until the owner confirms account/site/page approval, publisher-supplied
  IDs and `ads.txt`, certified consent configuration, and staging tests for consent denial/grant,
  responsive rendering, density, page exclusions and accidental-click risk.

Policy references supplied for this evaluation:

1. [AdSense ad placement best practices](https://support.google.com/adsense/answer/1282097?hl=en-GB)
2. [AdSense ad placement policies](https://support.google.com/adsense/answer/1346295?hl=en)
3. [AdSense Program policies](https://support.google.com/adsense/answer/48182?hl=en)

## 12. Phased plan, dependencies, and tests

| Phase | Scope and dependency | Exit tests / status |
|---|---|---|
| 0. Re-audit | Reconcile the 2026-12-23 audit with current code; identify reuse and separate AdSense. | This report; complete. |
| 1. Measurement foundation | Populate existing `visitor_hash` with HMAC of ephemeral session ID; report unique impression/click sessions. No migration or new table. | Two tokens from one session count as 2 raw / 1 unique; missing ID stays backward-compatible; ads/backend/frontend tests. Implemented after the audit baseline. |
| 2. Advertiser editing | Campaign and creative patch workflows, strict tenant isolation, any changed reviewed content returns to pending review/draft. | Seller/Brand cross-tenant 404; approved ad never silently changes; API/UI edit and re-review tests. |
| 3. Funnel completion | Validated supplier-profile-visit event; define qualified enquiry; add conversion rates and cost metrics with explicit denominators. | Real click→profile→enquiry path; idempotency, ownership, 7-day window and evidence-class tests. |
| 4. Delivery quality and inventory | Add relevant product/profile/catalogue placements only after UX/policy review; consider actual organic-gap insertion, stable ranking, frequency/invalid traffic protections. | Organic set/order unchanged; labels/density/responsive/accessibility; targeting and traffic-control tests. |
| 5. Billing operations | Product-approved invoice/refund/tax workflow; keep manual reconciliation until payment model approved. | Ledger reconciliation, duplicate/concurrency/cap tests; no payment claims absent provider verification. |
| 6. Admin risk/reporting | Advertiser review queue, fraud investigation/adjustment, appeals, revenue and campaign reports. | Admin-only, audited actions and no cross-tenant data; invalid-traffic scenarios. |
| 7. Optional AdSense | Independent public-editorial test only after publisher/site approval and CMP/legal readiness. | Never blocks native ads; deny/consent/path/density tests and production-like visual review. |
| 8. Production acceptance | Migration/operations, load, privacy, accessibility and staging verification. | Supported DB checks, bounded query/load, event retention policy, provider evidence; no unverified-live claims. |

Current targeted suites are `backend/tests/test_ads.py` and `frontend/src/lib/ads.test.ts`; broader
integration coverage for conversion hooks is also in `backend/tests/test_ads.py` and
`backend/tests/test_enquiries.py`. The implementation phase runs these suites and the frontend
type/build check; unrelated full-suite failures are reported rather than silently fixed.
