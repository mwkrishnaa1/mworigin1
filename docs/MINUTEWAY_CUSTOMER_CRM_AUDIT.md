# MinuteWay Customer CRM Audit

**Repository:** `mwkrishnaa1/mworigin1`
**Branch / baseline commit:** `main` / `667ff03585eb0f9a72daad921de9a56d6cbb68eb`
**Scope:** Pre-implementation inspection; preserve canonical identity and seller-side CRM.

## Existing functionality

| Requirement | Existing evidence | Status before this phase |
|---|---|---|
| Canonical account | `User` has unique email, role/account_type, name, phone, active and timestamps. | `IMPLEMENTED` as account identity. Verification/photo/location/business buyer profile fields are absent. |
| Seller customer records | `CrmCustomer` aggregates a seller's customer user ID, contact snapshots, channel and seller lead status; merge pointer exists. | `PARTIALLY_IMPLEMENTED`; intentionally tenant-scoped and not a platform customer master. |
| Seller follow-ups | `CrmFollowUp` supports due date, note, seller assignment, enquiry/order links and completion. | `PARTIALLY_IMPLEMENTED`; no admin-wide customer activity/history. |
| Enquiries and quotes | Canonical `Enquiry`, `EnquiryItem`, `EnquiryEvent`, `EnquiryMessage`, `Quotation`, and `QuotationItem`. | `IMPLEMENTED` for marketplace workflow; seller ownership and buyer privacy boundaries exist. |
| Orders | Canonical `Order`, `OrderItem`, `OrderEvent`, website and external referral mapping. | `IMPLEMENTED` for existing seller-site/external flows; no payment gateway guarantee. |
| Admin customer database | `/admin/users` lists users with search and pagination, but list data includes full email and phone; no customer 360, customer filter set, or CRM assignment. | `PARTIALLY_IMPLEMENTED`. |
| Admin audit | `AuditLog` and `/admin/audit-logs`; admin actions use `CurrentAdmin`. | `IMPLEMENTED` for existing recorded actions; customer profile/export audits need explicit events. |
| Admin UI | Existing admin dashboard, sellers, enquiry and audit sections; no customer route. | `NOT_IMPLEMENTED` for customer CRM UI. |
| Identity verification/consent | No customer email/mobile verification or consent record fields found. | `NOT_IMPLEMENTED`; UI must not claim verified. |
| Calls/messages | Instagram conversation integration exists; WhatsApp click-to-chat is not delivery confirmation. | `PARTIALLY_IMPLEMENTED`; manual records must be clearly labelled and not described as sent/delivered. |

## Reuse map

- Use `User.id` as the customer master key; never create a second customer account table.
- Aggregate enquiries and associated sellers/products/quotes through `Enquiry`, `EnquiryItem`, `EnquiryMessage`, `EnquiryEvent`, and `Quotation`.
- Aggregate orders/payment statuses through canonical `Order`, `OrderItem`, and `OrderEvent`; label payment state according to its actual source.
- Keep existing `CrmCustomer` and `CrmFollowUp` seller-scoped. Do not expose their merged contact snapshots across sellers as global identity.
- Extend `Enquiry` only with admin lead-management metadata, and add an append-only `CustomerActivity` timeline referencing canonical user/enquiry/order IDs for admin notes and follow-ups.
- Use `CurrentAdmin` on every endpoint; mask contact details in lists, log detailed profile reads and exports with actor and timestamp, and expose full contact only to an authorized admin detail/export.

## Planned phased delivery

1. Admin-only customer list/search/filter/pagination and metrics, using `User` as source; no contact data in list responses.
2. Audited Customer 360 read API linking enquiries, seller responses, quotes, orders and existing activity; show missing verification/payment integrations as unavailable, not successful.
3. Lead assignment/status/priority on canonical enquiries, with status changes recorded on the customer activity timeline.
4. Manual follow-ups/notes/call outcome/customer response timeline; do not claim a provider call/message occurred.
5. Permission-checked CSV export with explicit PII audit event and safe field set.
6. Admin customer screen, detail sections and regression tests.

Any fields not represented by current models (profile photo, verified contact state, location on User, user consent, and payment provider receipts) remain unavailable pending separately scoped decisions and integrations.

## Implementation result

The first admin Customer CRM phase was delivered with migration `crm002`, canonical enquiry lead metadata, admin activity history, Customer 360, metrics, masking, audit-logged export, and regression tests. See [MINUTEWAY_CUSTOMER_CRM_IMPLEMENTATION.md](MINUTEWAY_CUSTOMER_CRM_IMPLEMENTATION.md) for the exact scope, APIs, results and remaining work.
