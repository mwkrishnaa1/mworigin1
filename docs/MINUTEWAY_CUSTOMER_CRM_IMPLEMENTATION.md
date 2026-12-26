# MinuteWay Customer CRM Implementation

**Delivery:** Phase 1 admin Customer CRM
**Baseline:** branch `main`, commit `667ff03585eb0f9a72daad921de9a56d6cbb68eb`
**Current migration head:** `crm002` (new additive migration after `ads002`)

## Delivered

- Admin customer list sourced from canonical customer-role `User` records, with pagination, search by name/ID/email/mobile, engagement/account status, source, city, state, and registration date filters.
- Email and mobile are masked in the list. Exact duplicate phone matches are a review signal only; no automatic merge or account creation occurs.
- Dashboard metrics for total/new today/week/month, 30-day active/inactive, suspended, enquiries, open/converted leads and repeat customers. Customer verification is explicitly reported as unavailable because no verified-contact model exists.
- Audited Customer 360 detail for canonical enquiries, enquiry items, seller identity, seller/customer conversation, quotation items, order items/events and admin activity. Guest orders are not linked by email alone.
- Canonical enquiry lead status, priority and admin assignment; changes create timeline history and admin audit entries. Existing enquiry status transitions and historical statuses map to the CRM stage without creating a second enquiry or lead record.
- Manual notes, call outcomes, customer response records and scheduled follow-up reminders; follow-ups can be completed. These records are labeled manual and do not claim to send a call, SMS or WhatsApp message.
- Customer-level admin assignment history and audited admin edits to name, phone and account enabled state.
- Admin-only CSV export, capped at 10,000 rows, with PII export audit event and spreadsheet formula-injection protection.
- New Customers & CRM route in the admin workspace.

## Reused architecture

`User.id` remains the customer master identifier. Customer detail joins `Enquiry`, `EnquiryItem`, `EnquiryMessage`, `EnquiryEvent`, `Quotation`, `QuotationItem`, `Order`, `OrderItem`, and `OrderEvent`. Seller-specific `CrmCustomer` and `CrmFollowUp` remain seller-tenant records and are not repurposed as a platform-global customer table.

## Database changes

Migration `backend/alembic/versions/crm002_admin_customer_intelligence.py`:

- Adds `admin_lead_status`, `admin_priority`, and nullable admin assignee FK to canonical `enquiries`, plus pipeline index.
- Backfills current enquiry stages based on existing lifecycle status, preserving the distinct original enquiry status.
- Adds `customer_activities` with canonical customer, actor admin, optional assignee, optional enquiry/order IDs, manual activity type/details, due/completed timestamps, and timeline indexes.
- Contains a downgrade for this additive migration. Fresh SQLite upgrade, downgrade to `ads002`, and re-upgrade were exercised on a disposable database.

No event warehouse, customer-account duplicate, order, or enquiry table was added.

## API surface

- `GET /api/v1/admin/customers/metrics`
- `GET /api/v1/admin/customers` and `GET /api/v1/admin/customers/{customer_id}`
- `PATCH /api/v1/admin/customers/{customer_id}`
- `POST /api/v1/admin/customers/{customer_id}/assign`
- `POST /api/v1/admin/customers/{customer_id}/activities`
- `PATCH /api/v1/admin/customer-activities/{activity_id}/complete`
- `PATCH /api/v1/admin/enquiries/{enquiry_id}/lead`
- `GET /api/v1/admin/customers/export.csv`
- `GET /api/v1/admin/staff` (active admin IDs and display names only)

Every endpoint uses `CurrentAdmin`. Cross-customer/enquiry/order references are checked before activity writes. Detail reads, list reads, exports and mutations write audit events.

## Admin dashboard sections delivered

The current admin CRM page contains:

- Customer master/search/filter and metrics.
- Overview/personal details and account status.
- Enquiries, products requested, seller response messages, quotes and lead operations.
- Canonical orders and recorded payment state.
- Admin notes, assignments, follow-ups and chronological activity.
- Verification/consent sections that explicitly explain when those records are unavailable.

Not delivered in this phase: separate visitor, acquisition, seller/brand/creator/developer intelligence, website ownership, funnel, retention, security analytics or recommendation sections. The operational platform dashboard and existing moderation/admin sections remain unchanged.

## Activity and analytics event definitions

### Implemented manual CRM activity types

`note`, `follow_up`, `call_outcome`, `customer_response`, `assignment`, `lead_status_changed`, and `lead_priority_changed`.

They record the acting admin, timestamp, optional canonical entity IDs and due/completion state. Their displayed source is `manual`; no outbound communication is triggered.

### Implemented audit event names

`admin.customer_list_viewed`, `admin.customer_profile_viewed`, `admin.customer_updated`, `admin.customer_exported`, `admin.customer_assigned`, `admin.customer_{activity_type}_created`, `admin.customer_follow_up_completed`, and `admin.enquiry_lead_updated`.

Audit metadata avoids copying customer contact values. The list-view event records page and result count; the profile event records the canonical target ID; export records row count and non-PII filters.

### Not implemented

There is no generalized `AnalyticsEvent` stream for page views, searches, product/seller/catalogue views, API errors, app installs, creator actions or ad events. Existing `SiteVisit`, `AdEvent`, `AdConversion`, `AuditLog`, canonical order/enquiry events and attribution JSON remain separate systems. Do not aggregate them into fabricated first/last-touch attribution.

## Tests and checks

| Check | Result |
|---|---|
| `cd backend && .venv/bin/pytest tests/test_admin_customers.py -q` | 3 focused tests passed. |
| `cd backend && .venv/bin/pytest -o addopts= -q` | **75 passed, 1 warning** (Starlette/httpx `TestClient` deprecation). |
| `cd frontend && npm test` | 10 tests passed in 4 files. |
| `cd frontend && npm run build` | TypeScript and Vite production build passed; Vite reports the existing >500 kB JS chunk advisory. |
| Disposable SQLite `alembic upgrade head` → `downgrade ads002` → `upgrade head` | Passed; temporary database removed. |
| Disposable SQLite `alembic check` | Fails on pre-existing Brand/Creator missing ORM columns, enquiry status type difference, and existing index differences. It reported no `crm002`/customer-activity or admin-lead metadata diffs. |
| PostgreSQL migration/integration checks | Not run; no safe disposable PostgreSQL environment was available. |

The focused CRM test file has **3 passed**. Full backend suite has **75 passed**. Existing Starlette/httpx `TestClient` deprecation warning remains.

## Privacy, security and limitations

- Admin-only access through role guard; unauthorized customer access receives 403.
- Masked list PII; full contact details appear only in audited admin profile/export.
- Customer account merge is not automatic. Same-phone match does not prove same person.
- Manual communications and recorded order payment states are not claimed as provider-confirmed.
- CSV export scope is capped and logged; formula-leading strings are escaped.
- No customer email/phone verification, profile photo, user-owned location/business profile, analytics consent record, retention/deletion workflow or privacy-request interface exists yet.
- Existing general `/admin/users` remains a separate legacy list API; the new CRM UI uses the masked customer-specific API.

## Remaining work and production readiness

The CRM is a useful admin first phase, not a complete enterprise customer-data platform. Complete customer profile fields, verified contact workflows, privacy requests/retention, consent UX, multi-role capabilities, searchable seller/customer relationship policies, larger-scale summary queries, PostgreSQL verification, and operational monitoring remain.

Production readiness is **not established**: schema drift remains; PostgreSQL behavior, data migration against a representative copy, backups/restore, access review, privacy/legal review and production deployment have not been verified. No production database or deployment was accessed or changed.

## Phase 1B continuation (2026-12-25)

- Customer 360 now renders canonical quotation line items and groups lead status, priority and assignment history within each enquiry.
- Lead assignment history shows admin names rather than raw assignee IDs. Customer-level assignment history is kept distinct from lead assignment events so the customer profile's assigned admin is not replaced by a lead's assignee.
- Regression coverage verifies quotation item detail, readable lead assignment history and separation of the two assignment scopes.
- Full backend suite passed (75 tests); frontend tests passed (10 tests); TypeScript and Vite production build passed with the existing large-chunk advisory.
- Fresh disposable SQLite upgrade to `crm002`, downgrade to `ads002`, and re-upgrade passed. `crm002` remains the sole Alembic head.
- `alembic check` still fails on pre-existing Brand/Creator model-column omissions, `Enquiry.status` length mismatch, and legacy index uniqueness/presence differences. It does not report CRM schema drift. The details and safe remediation rationale are in [MINUTEWAY_CUSTOMER_CRM_MIGRATION_VERIFICATION.md](./MINUTEWAY_CUSTOMER_CRM_MIGRATION_VERIFICATION.md).
- Browser/E2E and PostgreSQL checks were unavailable. No production data/configuration was touched; no commit or push was made.
