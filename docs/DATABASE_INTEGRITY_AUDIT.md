# MWOrigin Database Integrity Audit

> **2026-12-26 update:** The historical findings below describe the pre-reconciliation `crm002`
> snapshot and are superseded for the current source tree by the update here and
> [MWORIGIN_NEXT_AGENT_HANDOVER.md](../MWORIGIN_NEXT_AGENT_HANDOVER.md). The current migration head
> is `crm003`. Missing Brand/Creator ORM declarations were added, `Enquiry.status` was aligned to
> the existing `VARCHAR(20)` schema (the longest canonical value `converted_externally` is exactly
> 20 characters), and six redundant ordinary lookup indexes already covered by unique constraints
> were removed in reversible `crm003`. On a fresh disposable SQLite database, `upgrade head`,
> `alembic check` (“No new upgrade operations detected”), `downgrade crm002`, re-upgrade and
> preservation of a canonical converted enquiry all passed. PostgreSQL, representative historical
> snapshots and production data remain **NOT VERIFIED**; no production database was accessed.

- **Audited worktree:** `main`, HEAD `667ff03585eb0f9a72daad921de9a56d6cbb68eb`, with uncommitted additive CRM migration `crm002`.
- **Production data:** not accessed. All migration verification used a new disposable SQLite file.

## Executive result

The migration graph has one current head, `crm002`. A fresh SQLite upgrade and a `crm002 → ads002 → crm002` round trip pass. `alembic check` against the resulting fresh schema fails with pre-existing metadata drift. The CRM additions themselves are aligned and were not among the reported differences. No safe PostgreSQL instance was available; PostgreSQL compatibility and production data readiness are therefore **NOT VERIFIED**.

Do not treat Alembic autogenerate output as an approved migration. In particular, it proposes dropping 20 migrated columns from its metadata view and altering indexes/uniqueness. First determine intended schema and inspect data for duplicate values on a protected staging copy.

## Migration graph

Current linear/merge history ends:

```text
... -> brandcreator006 -> brandcreator007 -> crm001
    -> commerce004 -> channel001 -> ads001 -> ads002 -> crm002 (head)
```

The historical `site004` split is merged by `merge001`; the current full graph has one head. `crm002` is an additive migration after `ads002` (`backend/alembic/versions/crm002_admin_customer_intelligence.py:7`). It adds admin lead metadata/indexing to canonical `enquiries` and `customer_activities` with canonical User, Enquiry and Order foreign keys. Its downgrade removes only its own fields/index/table.

Older docs naming `brandcreator005`, `channel001`, or `ads002` as the current head predate the uncommitted CRM migration. The relevant current-tree migration files are under `backend/alembic/versions/`; use `alembic heads/history` rather than those historical statements.

## Verification evidence

Commands run from `backend` with `DATABASE_URL` pointing to a temporary SQLite file:

1. `.venv/bin/alembic heads` → `crm002 (head)`.
2. `.venv/bin/alembic upgrade head` → passed.
3. `.venv/bin/alembic downgrade ads002` → passed.
4. `.venv/bin/alembic upgrade head` and `current` → passed; `crm002 (head)`.
5. `.venv/bin/alembic check` → failed with exit 255. The temporary database was removed.

The full migration history was enumerated. This verifies a fresh SQLite path and the CRM downgrade/re-upgrade only; it does **not** verify upgrades from every supported historical production snapshot or PostgreSQL behavior.

## Reproducible schema drift

### Migration-present columns absent from ORM metadata

| Table | Columns |
|---|---|
| `brand_accounts` | `category`, `country`, `onboarding_completed`, `phone`, `logo_path`, `state` |
| `brand_campaigns` | `target_age_groups`, `target_country`, `deliverables`, `target_state`, `target_languages` |
| `creator_profiles` | `country`, `onboarding_completed`, `phone`, `website_url`, `availability`, `interests`, `profile_image_path`, `languages`, `state` |

These 20 fields are present in the migration-created database but missing from declared ORM metadata. Inspect `brandcreator006`/`brandcreator007` and `backend/app/models/entities.py` before changing either side. Blind autogeneration can propose data-loss column drops.

### Type mismatch

| Table.column | Migration-created database | ORM |
|---|---|---|
| `enquiries.status` | `VARCHAR(20)` | `String(30)` |

Decide whether the database limit or ORM declaration is intended. Check existing values and application validation before a forward-only type change.

### Index/uniqueness differences

| Index | Migration-created database vs ORM metadata |
|---|---|
| `ix_enquiry_handoffs_token` | Non-unique vs unique |
| `ix_external_checkout_referrals_code` | ORM expects a unique index absent from the migration-created DB |
| `ix_external_order_events_event_key` | ORM expects a unique index absent from the migration-created DB |
| `ix_external_order_events_referral_id` | ORM expects an ordinary index absent from the migration-created DB |
| `ix_orders_number`, `ix_orders_public_token` | Non-unique vs unique |
| `ix_requirements_number` | Non-unique vs unique |
| `ix_seller_websites_seller_id`, `ix_seller_websites_slug` | Non-unique vs unique |

Before adding uniqueness, run duplicate probes on a protected copy of each candidate production/staging dataset and define an explicit remediation policy. Do not drop/recreate indexes or rewrite values without approval and backup.

## Canonical relationships and integrity boundaries

- `User` is canonical; seller, brand membership, creator, and developer/app access relate back to it (`backend/app/models/entities.py:28`, `:54`, `:256`, `:283`, `:318`, `:1236`).
- Products/catalogues belong to sellers; per-seller enquiries and quotations preserve seller separation; orders remain canonical across seller websites and external referrals.
- Admin Customer CRM uses canonical User, Enquiry, Quotation, and Order IDs, with `CustomerActivity` and lead metadata added in `crm002`. Existing seller CRM records remain seller-scoped.
- Native ad conversions reference canonical enquiries, external referrals, and orders (`backend/app/models/advertising.py:195`); conversion attribution does not make an unverified referral a sale.
- This audit did not run production-data orphan, duplicate, or constraint checks. Referential integrity of a real deployment remains **NOT VERIFIED**.

## Safe reconciliation plan

1. Freeze new schema work until the current schema is baselined.
2. On a protected, production-like copy, capture actual Alembic revision, database version, constraints/indexes, duplicate candidates and row counts. Do not use production for experiments.
3. For each drift item, classify as (a) ORM omission, (b) migration defect, or (c) intentional legacy state. Record the decision and update model/schema documentation.
4. Write only forward-compatible migrations after data checks. Do not rewrite released migration history; do not accept generated `drop_column` operations without explicit approval.
5. Test fresh SQLite and PostgreSQL upgrades, supported prior-version upgrades, downgrade/re-upgrade where safe, and app reads/writes for affected fields.
6. Validate backup restore before staging deployment; compare schema and row counts before/after migration.

## Required migration test matrix before release

| Environment/path | Required result |
|---|---|
| Fresh SQLite → `crm002` | Pass; no unexpected metadata diff after reconciliation |
| Disposable supported SQLite snapshot → `crm002` | Pass; data and constraints retained |
| Fresh supported PostgreSQL → `crm002` | Pass; foreign keys, JSON, partial/unique indexes and types verified |
| Disposable supported PostgreSQL snapshot → `crm002` | Pass; duplicate probes, data counts and app smoke tests pass |
| Downgrade/re-upgrade of `crm002` | Pass on disposable DB; no unrelated objects altered |
| Production-like backup restore rehearsal | Pass before any production migration; no production access was part of this audit |
