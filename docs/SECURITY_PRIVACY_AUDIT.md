# MWOrigin Security and Privacy Audit

**Scope:** Static review of the current repository and configuration at HEAD `667ff03585eb0f9a72daad921de9a56d6cbb68eb` plus uncommitted CRM/ads changes. No penetration testing, production access, provider calls, or secret inspection was performed.

## Executive summary

Useful controls already exist: password hashing, signed sessions, role dependencies, CSRF checks for cookie-authenticated mutations, seller-scoped APIs, hashed API keys, owner-or-admin customer enquiry access, and audit calls in admin operations. They do not offset the release blockers below. The highest risk is public data disclosure through seller response schemas; other material risks are public proof-file hosting, configurable webhook SSRF, misleading trust evidence, and an untrusted rate-limit proxy boundary.

Severity meaning: **P0** blocks a public release; **P1** must be fixed before public launch; **P2** should be completed before broad scale/feature expansion; **P3** is a future capability.

## Findings

| Severity | Finding / evidence | Impact | Required remediation and verification |
|---|---|---|---|
| **P0** | Baseline public seller detail reused `SellerOut` with street address, pincode, tax identifiers and exact coordinates; published website payloads reused the same schema. | Anonymous access to sensitive tax and business-location information without a deliberate field-by-field public policy. | **Working-tree remediation:** `SellerOut` is now the public allowlist and `SellerPrivateOut` retains those fields for the authenticated seller workspace. Public site contact fields remain only where the seller explicitly configured them for publication. Contract tests cover seller, site, product and catalogue outputs. No production deployment has been performed. |
| **P1** | Baseline upload route accepted `proofs` and mounted the upload directory as public static content; verification responses returned storage paths. | A proof path was a bearer URL, permitting unauthorized document retrieval. General image validation trusts the declared MIME type and size, not decoded file content. | **Working-tree remediation:** new proof uploads are seller-scoped local files, static `/uploads/proofs/*` reads are denied, and protected seller/admin endpoints return documents with private/no-store headers. Seller ownership and admin access are audited and tested. Existing local/S3 files are preserved; legacy S3 retrieval depends on the current private credentials/endpoint. Decoded image inspection remains outstanding. |
| **P1** | `WebhookCreateIn` validates only HTTP(S) (`backend/app/schemas/models.py:2125`). Seller and app tasks send to stored/configured URLs (`backend/app/services/tasks.py:51`, `:94`) without a public-IP/DNS boundary. | SSRF can target internal services, link-local endpoints or cloud metadata from the backend network. | Centralize URL parsing and send-time resolution checks; reject non-global/reserved/loopback/link-local destinations and mixed DNS answers; prevent unchecked redirects and DNS rebinding; enforce network egress policy. Cover both webhook paths with resolver/transport tests. |
| **P1** | Seller order update maps manual statuses to `verified`; seller marking `paid` can write `payment.captured` (`backend/app/api/v1/seller_commerce.py:260`, `:274`). Trust summary counts status names as `verified_orders` (`backend/app/services/trust_engine.py:318`), while external tracking exposes status without evidence provenance (`backend/app/schemas/models.py:2458`). | Buyers and analytics can mistake a seller assertion or supplier report for independent payment/fulfilment verification. | Preserve source and actor; distinguish manual/seller-reported, supplier-reported, handover-code-verified, and payment-provider-verified records. Keep historical ledger append-only; correct interpretation/display without silently rewriting history. |
| **P1** | Rate limiting uses local process memory and the first `X-Forwarded-For` value (`backend/app/core/rate_limit.py:14`, `:31`). | A client can influence its limiter key where proxy trust is not enforced; multiple processes/restarts have independent counters. | Configure trusted proxy hops/ranges; ignore untrusted forwarding headers; use shared production state. Test direct requests, spoofed headers and trusted-proxy cases. |
| **P1** | Root Compose supplies fixed DB credentials, a weak fallback secret and insecure cookies; it publishes backend ports (`docker-compose.yml:1`). Production Compose requires secrets and secure cookies (`deploy/docker-compose.prod.yml:1`) but does not show a tested recovery path. | Accidental use of the root stack publicly would be unsafe; production operation/recovery is unproven. | Declare and enforce the single production deployment path, fail startup on missing/weak production secrets, isolate database/backend ports, and rehearse restore/rollback. |
| **P1** | Redis is optional; queue falls back after Redis errors to an in-process daemon (`backend/app/services/queue.py:29`). Health returns static success (`backend/app/main.py:86`). | Webhook/notification jobs may be lost on process exit or queue outage, while health checks remain green. | Make critical work durable; expose dependency-aware readiness, queue lag/failure metrics and operational alerts. Test restart and dependency outages. |
| **P2** | `WebhookEndpoint.secret` is stored as a normal string field (`backend/app/models/entities.py:1407`); no at-rest encryption/rotation mechanism was identified in that model. | A database disclosure may expose signing material and enable forged webhook messages. | Store secrets encrypted or derive per-endpoint signing material from a protected key; support rotation/revocation; test that list/detail APIs never reveal existing secrets and logs redact them. |
| **P2** | Privacy page directs users to email privacy requests (`frontend/src/pages/customer/PublicInfo.tsx:144`); no account export/deletion/retention workflow was found in the reviewed API. Admin CRM `consent_records` is a placeholder (`backend/app/api/v1/admin.py:1258`). | Data-subject requests, consent history, and retention execution are manual and not demonstrably auditable. | Obtain a documented privacy/retention decision and legal review for applicable Indian requirements; implement authorized request intake, identity verification, audit, export/deletion/retention execution and exceptions before broad analytics. |
| **P2** | AdSense uses a custom `mw:advertising-consent` event and three editorial paths, not a verified CMP (`frontend/src/components/AdSlot.tsx:13`, `frontend/src/lib/ads.ts:40`). | A configuration flag alone cannot establish valid consent, publisher eligibility, content quality or policy compliance. | Keep disabled until consent UX/platform, privacy notice, eligible content, placement density, responsive behavior and accidental-click review are approved. Never inject it into private/workflow pages. |
| **P2** | Admin CRM includes masking/audit paths, but the audit did not establish comprehensive sensitive-record access logging, retention/deletion enforcement, or export review across every admin endpoint. | Privileged access and data lifecycle controls may be uneven outside the specific CRM paths. | Inventory all PII read/export/update routes; centralize permission checks and auditable access; test role denial, masking, exports and retention. |
| **P3** | No general, consent-aware event taxonomy or privacy-preserving analytics retention pipeline was found. | Adding visitor intelligence now would risk collecting more than necessary and creating high-volume data without lifecycle controls. | Defer until purpose, legal basis/consent, minimization, retention, deletion, access, and aggregation boundaries are approved. No fingerprinting. |

## Existing controls to retain and test

- Password hashing and signed token handling: `backend/app/core/security.py`.
- User, seller, developer and admin dependency checks: `backend/app/core/deps.py:46`.
- Cookie CSRF middleware and API-key exception: `backend/app/core/csrf.py`.
- Seller ownership and buyer enquiry owner-or-admin checks: seller/enquiry API routes.
- API keys are stored as hashes and seller-scoped: `backend/app/core/deps.py:60`.
- Admin Customer CRM uses masking, role checks, audit records, and canonical User/Enquiry/Order records; see `backend/tests/test_admin_customers.py`.
- Meta token encryption is configured through a KMS key and `token_ciphertext` in `backend/app/api/v1/instagram_inbox.py:56`; actual KMS production configuration and provider operation were not tested.

## Privacy design constraints

1. Do not expose private contact, tax, proof, or exact-location data in public responses by reusing internal schemas.
2. Do not use private customer/CRM data for unrelated advertising without appropriate consent and policy approval.
3. Do not add covert fingerprinting; an anonymous visitor identifier must be purpose-limited, consent-aware where required, rotatable and deletable.
4. Separate event data from canonical commerce state; a click/referral is not a confirmed order/payment.
5. Make admin access, exports, retention, deletion and exceptions auditable.
6. Have qualified counsel review applicable Indian data-protection obligations before launch; this audit is not legal advice.

## Phase 1 implementation update

The current working tree now excludes seller owner name, PAN/GSTIN, street address, pincode and exact coordinates from public seller/site payloads; product tax-rate, HSN and exact inventory fields are omitted from public product/catalogue/site responses. Public trust payloads no longer include GSTIN or seller report counts, and public creator post payloads omit internal moderation notes. Business phone/WhatsApp and seller-configured published website contact fields remain public by design.

Verification documents now use seller-scoped local paths, are blocked by the public static mount, and are returned only through owner/admin endpoints. Admin document reads and seller document reads create audit events. Contract/access tests cover anonymous, owner, admin and cross-seller behavior. The full backend suite passed (77 tests); frontend tests passed (10 tests); TypeScript and production build passed with the existing large-bundle warning. No schema migration was needed. This is a code-level remediation only: legacy object-storage permissions, deployed storage configuration, malformed image decoding, browser E2E, PostgreSQL, and production behavior have not been verified.

## Release verification

- Anonymous API response allowlists and proof-file access tests.
- SSRF tests for private IPv4/IPv6, link-local/metadata, mixed DNS, changed DNS, URL userinfo and redirects; no live target needed.
- Seller/admin/customer/brand/creator/developer role and tenant-isolation tests.
- Manual payment status cannot create provider-verified evidence; public tracking states the actual evidence source.
- Proxy spoofing and shared limiter tests; secrets do not appear in API responses, logs, or error bodies.
- Documented consent, access, export, retention, deletion and incident-response procedures.
