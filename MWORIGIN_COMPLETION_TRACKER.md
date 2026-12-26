# MWOrigin Completion Tracker

**Updated:** 2026-12-26
**Branch:** `main`
**Use with:** [Next Agent Handover](MWORIGIN_NEXT_AGENT_HANDOVER.md), [Defect Inventory](MWORIGIN_COMPLETE_DEFECT_INVENTORY.md), and [Production Release Plan](docs/PRODUCTION_RELEASE_PLAN.md).

Statuses describe repository evidence, not live production deployment.

| ID | Priority | Workstream | Status | Exact next action / completion evidence |
|---|---|---|---|---|
| BASE-01 | Done | Protect and preserve working tree | Complete | Branch `main`; no unpushed commits before preservation; all existing changes retained and included in final reviewed commit. |
| PH1-01 | Done with external checks pending | Public data and verification files | Implemented/tested locally | Keep public response/proof protections; separately validate legacy S3, malformed image handling, browser paths and deployed storage access. |
| PH2-01 | Done locally; deployment pending | Webhook SSRF and trusted proxy/rate limit | Implemented/tested locally | Configure real proxy CIDRs, shared Redis and outbound egress only after deployment topology is approved. |
| PH3-01 | Done for SQLite | ORM/Alembic drift | Fresh SQLite clean at `crm003` | Run disposable PostgreSQL and supported prior-schema tests; preserve data and report exact output. |
| SEC-01 | **Next** | Trust/payment evidence provenance | Pending | Trace seller payment/delivery updates through trust and public reporting; stop treating manual “paid” as provider verified; add regression tests. |
| PRIV-01 | High | Privacy/proof lifecycle | Partial | Validate image contents, legacy private storage, PII access/export audit, retention/deletion and consent with legal/product decisions. |
| AUTH-01 | High | Registration fixes | Unmerged remote branch | Review `origin/fix/registration-500-audit` commits `867cac8`, `e239a09`; selectively integrate after tests/schema review. |
| APP-01 | High | Developer test stores | Unmerged remote branch | Review `origin/issue-4-app-ecosystem-phase-0-1` commits `daf0095`, `4ed9dbb` for isolation, migration, rate limits and CI. |
| OPS-01 | High | Durable queue and production worker | Pending | Replace destructive `BLPOP` with acknowledged/recoverable job handling; add Redis/worker service and retry/dead-letter tests. |
| OPS-02 | High | Readiness/config validation | Pending | Add production-only fail-closed startup validation and dependency-aware readiness; preserve liveness endpoint. |
| OPS-03 | High | Backups and restore | Pending | Define RPO/RTO and add isolated PostgreSQL/media backup/restore rehearsal; no production mutation. |
| SEC-02 | High | Deployment network boundary | Pending | Confirm actual Caddy/Nginx hops; configure trusted proxy CIDRs and egress policy; add Compose validation. |
| ADMIN-01 | Medium-high | Admin PII access controls | Partial | Complete route-by-route read/export audit and retention inventory; test admin role, masking and tenant isolation. |
| FLOW-01 | Medium | Browser acceptance | Not verified | Run customer/seller/Brand/Creator/Admin key journeys in an available browser runner; no browser suite was available this session. |
| ADS-01 | Medium | Sponsored Ads completeness | Partial | Finish policy-approved budget/fraud/moderation/billing gaps; no organic rank influence; do not report click/referral as sale. |
| BRAND-01 | Medium | Brand/Creator lifecycle | Partial | Scope and test remaining memberships, campaign/collaboration lifecycle, creator compensation boundaries and reports. |
| META-01 | Blocked | Instagram/Meta | External access required | Obtain authorized app/account/scopes/KMS/callback; verify a real test connection and revocation before claiming integration. |
| PRIV-02 | Blocked | Unified analytics/AdSense | Legal/product/external approval required | Do not add visitor tracking or enable AdSense until purpose, consent, retention/deletion, publisher and policy requirements are approved. |
| UX-01 | Medium | Bundle/accessibility | Partial | Investigate 780.70 kB JS chunk using measured code splitting; test responsive, keyboard and accessibility paths. |

## Latest local verification

- Backend: full test suite passed; 95 test cases were exercised; one Starlette/httpx `TestClient` deprecation warning.
- Frontend: 10 tests passed; TypeScript and Vite production build passed.
- Fresh SQLite migration to `crm003`, `alembic check`, downgrade/re-upgrade and canonical enquiry preservation passed.
- Vite advisory: 780.70 kB minified main JavaScript chunk.
- PostgreSQL, browser E2E, production deployment, live providers, backups/restores and egress topology are not verified.

Update this table when a task actually changes status, with test names/results and any still-blocked acceptance conditions. Do not mark a task done from code presence alone.
