# MinuteWay User Intelligence Implementation

**Delivery status:** Customer CRM foundation implemented; unified User Intelligence and Platform Analytics remain phased work.
**Audit:** [User Intelligence audit](MINUTEWAY_USER_INTELLIGENCE_AUDIT.md)
**Related CRM delivery:** [Customer CRM implementation](MINUTEWAY_CUSTOMER_CRM_IMPLEMENTATION.md)

## Implemented in this phase

This phase delivers admin customer intelligence on canonical `User` IDs, existing enquiry/order history, seller responses/quotes, and manual CRM activities. It does **not** start collecting new general browsing events. The only new user-level records are audited administrator access/actions and admin-entered CRM activities; they are access-controlled, not advertising signals.

The implemented event vocabulary is documented in the CRM implementation report:

- Manual timeline types: `note`, `follow_up`, `call_outcome`, `customer_response`, `assignment`, `lead_status_changed`, `lead_priority_changed`.
- Auditable admin actions: customer list/profile viewed, profile updated, customer assigned, activity created/completed, lead updated, and CSV exported.

These are administrative CRM records and should not be counted as visitor behavior analytics.

## Data relationships

```text
User (canonical account)
 ├─ Enquiry ─ EnquiryItem / EnquiryMessage / EnquiryEvent / Quotation / QuotationItem
 ├─ Order ─ OrderItem / OrderEvent
 ├─ CustomerActivity ─ optional Enquiry / Order and acting/assigned admin User
 ├─ Seller (existing owner relationship)
 ├─ BrandAccount / BrandMembership (existing workspace identity)
 ├─ CreatorProfile (existing creator identity)
 └─ App ownership / AppInstallation (existing developer and seller integration records)
```

`Enquiry` receives additive CRM-stage/priority/admin-assignee columns; the business enquiry itself remains canonical. `customer_activities` is a manual admin timeline, not a duplicated message/order/enquiry store.

## Implemented admin views

- Customer master and 30-day activity metrics.
- Search, status, source, city/state, registration date filters and pagination.
- Customer detail with personal/account data, marketplace enquiries, requested products, seller messages, quotes, canonical orders, recorded payment state, follow-ups and admin activity.
- CSV export with role gate, limit and audit trail.

Not yet implemented: full platform overview by audience type, visitor analytics, acquisition attribution, seller/brand/creator/developer analytics, website-owner history, funnel, retention, security-data dashboard, and recommendations. Existing admin dashboard remains operational/moderation-focused.

## Acquisition and behavior tracking decision

Available evidence remains in current sources: `SiteVisit.referrer`, `Enquiry.source`, `Order.source` and `Order.attribution`, `ExternalCheckoutReferral`, `AdConversion`, creator campaign/promotion records, app installs and API/webhook records. These do not constitute complete first/last touch. The admin CRM returns only a source explicitly present on an associated enquiry or order; otherwise it returns `unknown`. It does not infer “direct,” UTM campaign, creator, seller or brand referral.

Candidate future event contract:

| Name | Canonical source or planned origin | Consent / data rule |
|---|---|---|
| `page_view` | Future public-page event collector | Requires analytics consent; path allowlist; strip query strings. |
| `product_search` | Future discovery search submit | Store normalized category/query class, not raw free-text search by default. |
| `product_view` | Future public product view | Product ID only; no buyer identity in analytics payload. |
| `seller_profile_view` | Future public seller profile view | Seller ID only; apply bot filtering and retention. |
| `catalogue_view` | Future public catalogue view | Catalogue ID only. |
| `enquiry_submitted` | Canonical Enquiry creation event | Aggregate from canonical record; never duplicate content/contact fields. |
| `quotation_sent` | Canonical seller quotation event | Aggregate event and seller/enquiry IDs; no quote message content. |
| `order_status_changed` | Canonical OrderEvent | Label by source; manual/supplier/provider evidence are distinct. |
| `ad_impression`, `ad_click` | Existing AdEvent | Continue separate ads consent/measurement policy; do not report as sale. |
| `creator_collaboration_changed` | Existing Collaboration/Deliverable records | Tenant-scoped; no private creator/customer messages in event metadata. |
| `app_installed` | Existing AppInstallation | Seller and app IDs, restricted admin reporting. |
| `api_request_completed`, `api_request_failed` | Future integration/API aggregate | No tokens, request/response bodies, IP fingerprinting or personal data. |

No `AnalyticsEvent`, `Visitor`, `AcquisitionAttribution`, or `AnalyticsDailySummary` table was introduced. A unified event store should wait for consent, retention/deletion, data minimization, event allowlists, index/partitioning, async aggregation and PostgreSQL compatibility decisions. High-volume browser events must not run synchronous aggregate scans against commerce tables.

## Privacy safeguards applied now

- `CurrentAdmin` protects all new customer routes.
- List responses mask email and mobile; detail and export access are audit logged.
- Customer contact information is not copied into the new event/timeline metadata except when an admin intentionally enters a note; operators should avoid placing unnecessary sensitive information in notes.
- Export is bounded to 10,000 rows and audit logged; formula-leading user content is neutralized for spreadsheet applications.
- Unknown source/verification/consent stays unknown/unavailable.
- No covert fingerprinting, third-party ad scripts, analytics cookie, or new browser event tracking is activated.
- No private customer data is repurposed for ads.

## Phased next steps

1. **Consent and profile foundation:** decide required notices, opt-in/out semantics, verified email/phone flows, data retention and privacy request handling; add self-service controls and auditable consent records.
2. **Privacy-safe visitor/acquisition records:** introduce a consent-gated pseudonymous visitor and first/last-touch record, with clear expiry and deletion; preserve missing attribution as null/unknown.
3. **Event ingestion:** validate an allowlisted, versioned event schema, rate-limit and bot controls, bounded metadata and async queue; do not accept arbitrary client-supplied user/entity attribution.
4. **Aggregation:** build daily summaries from canonical commerce and consented event sources; define dedupe, unique visitor, conversion and time-zone semantics before charting.
5. **Admin intelligence sections:** add audience, acquisition, funnel, regional demand, retention, website, creator/developer and security views with date/user/source/campaign/status filters and minimum cohort/privacy controls.
6. **Evidence-based recommendations:** deterministic rule definitions with metric, denominator, interval and links to supporting records. Human approval for any action; no AI claim without a validated model and evaluation.
7. **Website ownership and capabilities:** distinguish seller/owner, creator, editor and developer through authorized membership/history records without duplicating `User`, `Seller`, or `BrandAccount`.

## Tests and readiness

Customer CRM test results, SQLite migration smoke tests, schema drift, frontend build warnings and the absence of PostgreSQL/provider/production verification are recorded in [Customer CRM implementation](MINUTEWAY_CUSTOMER_CRM_IMPLEMENTATION.md). No external API calls or production access occurred.

The platform is **not production-ready as a unified User Intelligence system**. Consent, retention/deletion, attribution coverage, event storage/aggregation, PostgreSQL validation, role/capability semantics and privacy/legal review remain prerequisites.
