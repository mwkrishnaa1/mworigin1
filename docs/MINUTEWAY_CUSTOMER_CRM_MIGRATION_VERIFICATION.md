# MinuteWay Customer CRM — Migration Verification

> **2026-12-26 update:** This report’s original `crm002`/drift-failure results are a historical
> snapshot. Current source head is `crm003`. ORM declarations now include the migration-created
> Brand/Creator fields; `Enquiry.status` is `String(20)`, matching the actual migration schema;
> `crm003` removes six redundant non-unique indexes while preserving their existing unique
> constraints. Fresh SQLite `upgrade head`, `alembic check`, `downgrade crm002`, re-upgrade and
> canonical `converted_externally` enquiry preservation passed. The full backend suite passed
> (95 tests; one Starlette/httpx deprecation warning); frontend tests (10) and TypeScript/build
> passed. PostgreSQL/browser/production remain unverified. See
> [current handover](../MWORIGIN_NEXT_AGENT_HANDOVER.md) for exact commands and remaining work.

**Verification date:** 2026-12-25
**Branch:** `main`
**Base commit:** `667ff03585eb0f9a72daad921de9a56d6cbb68eb`
**Verified Alembic head:** `crm002`

## Revision graph and CRM schema

The current migration history has one head. `crm002` directly follows `ads002`; the advertising/CRM revisions form a linear chain and do not need a merge revision:

```text
... -> channel001 -> ads001 -> ads002 -> crm002 (head)
```

`crm002` is additive and reversible. It adds admin lead metadata and a pipeline index to canonical `enquiries`, then creates `customer_activities` with foreign keys to canonical `users`, `enquiries` and `orders`. The new enquiry-assignee foreign key is named (`fk_enquiries_admin_assigned_user_id`), which is required by SQLite batch-table recreation. The downgrade removes only the CRM activity table/indexes and the CRM enquiry columns/index.

No second customer, enquiry or order table is introduced. No migration was added during this Phase 1B continuation.

## Reproduced migration outcome

On a newly created, temporary SQLite database:

1. `alembic upgrade head` — **passed**.
2. `alembic downgrade ads002` — **passed**; Alembic ran `crm002 -> ads002`.
3. `alembic upgrade head` — **passed**; Alembic ran `ads002 -> crm002`.
4. `alembic current` — reports **`crm002 (head)`**.

The disposable database was removed after the check. No application or production database was used.

An earlier SQLite batch migration failure was caused by the unnamed foreign key on the newly added enquiry assignee. The CRM migration now names that constraint; the current fresh upgrade/downgrade/re-upgrade confirms the correction. In the earlier combined verification command, the nonzero process exit was from the final `alembic check`, not from the upgrade or downgrade. The same separation was confirmed in the latest run.

## Why `alembic check` still fails

`alembic check` returns nonzero because existing database revisions and current ORM metadata disagree outside the CRM schema. The check reports:

- **Brand/Creator profile columns:** columns created by `brandcreator006_workspace_profile_expansion.py` are missing from current ORM declarations. These include BrandAccount profile fields (`state`, `country`, `phone`, `category`, `logo_path`, `onboarding_completed`), BrandCampaign targeting/deliverable fields, and CreatorProfile contact/profile/onboarding fields.
- **Enquiry status type:** the migrated database column is `VARCHAR(20)`, while the current `Enquiry.status` ORM declaration is `String(30)`.
- **Index metadata drift:** the check reports a uniqueness mismatch for `ix_enquiry_handoffs_token`; missing expected indexes for external checkout/event fields; and uniqueness mismatches for order numbers/tokens, requirement numbers and seller website seller/slug indexes.

The check also reported missing `crm002` fields on neither `enquiries` nor `customer_activities`: the current CRM migration and ORM declarations agree for the schema added in this phase.

These are real pre-existing metadata/migration discrepancies, not errors that should be hidden by disabling comparison or editing the migration head. In particular, autogenerate proposes removing persisted Brand/Creator columns, which would risk data loss; changing legacy uniqueness constraints without checking existing duplicate data could also fail or alter behavior. This CRM change therefore does not create a speculative repair migration. Resolve those discrepancies in a separately scoped, data-reviewed forward-migration/ORM-alignment task.

## Phase 1B CRM/UI verification

- The existing admin CRM screen is routed under `/admin/customers` and `/admin/customers/:customerId`; this continuation does not add a competing customer or lead system.
- Customer assignment is now independent of lead assignment history: only customer-level assignment activities determine the profile-level assigned admin.
- Lead assignment changes retain the canonical current assignee FK and display readable assignee names in the lead history.
- Customer 360 renders quotation line items already returned by the canonical quotation API and groups lead status, priority and assignment history with its enquiry.
- Admin authorization, masked list contacts, audited full profile access, and canonical User/Enquiry/Order links remain in place.
- No browser executable or browser automation package is available in the frontend environment; browser/E2E testing could not be run.

## Checks run

| Check | Result |
|---|---|
| `cd backend && .venv/bin/pytest -q` | Passed; full backend suite (75 tests), with one Starlette/httpx `TestClient` deprecation warning. |
| `cd frontend && npm test` | Passed; 10 tests in 4 files. |
| `cd frontend && npm run build` | Passed; includes `tsc --noEmit`. Vite reports the existing >500 kB JavaScript chunk advisory. |
| Fresh disposable SQLite `upgrade head -> downgrade ads002 -> upgrade head -> current` | Passed; final revision `crm002 (head)`. |
| `alembic check` on disposable SQLite | Fails on the pre-existing Brand/Creator column, Enquiry status type and index drift described above; CRM metadata was not reported as drift. |
| Browser/E2E | Not available in this environment. |
| PostgreSQL | Not run; no safe disposable PostgreSQL instance was available. |

No production database, secrets, deployment settings or external providers were accessed or modified. No commit or push was made.
