# 07 — Database Deep Dive

Companion: [07b-DATA-DICTIONARY](07b-DATA-DICTIONARY.md) (every ORM table/column, 🧮). This chapter explains the *design* and how to work with it.

## 1. Facts at a glance ✅

| Item | Value | Evidence |
|---|---|---|
| Engine | PostgreSQL 16 (`postgres:16-alpine`) | compose files, CI |
| Extensions | `pgcrypto` (`gen_random_uuid()`), `btree_gist` (exclusion constraints) | `infra/docker/postgres/init/*.sql` |
| ORM | SQLAlchemy 2.x async + asyncpg | doc 06 §3 |
| ORM-declared tables | 129 (1,743 columns) | 🧮 `07b` |
| Migrations | 150 Alembic revisions, ids are timestamps `YYYYMMDDHHMMSS` (first `20260803124757_init_schema`, latest `20261125090000_attendance_digest_setting`) | `alembic/versions` |
| Migration count with raw-SQL `CREATE INDEX` | ≈241 occurrences; `CHECK (` ≈245; `EXCLUDE USING` 17; `USING gin` 2 | grep over migrations (approximate) |
| Tenant-isolation policies | `tenant_isolation` appears in **68** migration files | grep |
| Primary keys | UUID (`gen_random_uuid()` default, or generated in Python with `uuid4()`) | models |
| Timestamps | `timestamptz`; `TimestampMixin` adds `created_at`/`updated_at` | `core/db/base.py` |
| Money | integer minor units (paise) in `*_minor` columns; `Decimal` for rates | ADR-0006, payroll engine |
| Soft delete | `deleted_at` column + `WHERE deleted_at IS NULL` (often a partial index) | e.g. `employee_company_status_idx` |

## 2. Core relational shape ✅ (FKs read from the models)

```mermaid
erDiagram
  company ||--o{ user_company : has
  user ||--o{ user_company : "belongs to"
  user_company ||--o{ user_role : grants
  role ||--o{ user_role : "assigned via"
  role ||--o{ role_permission : has
  permission ||--o{ role_permission : "granted by"
  user ||--o{ session : opens
  session ||--o{ refresh_token : rotates
  company ||--o{ employee : employs
  user ||--o| employee : "login for"
  employee ||--o{ employee_assignment : "history of placement"
  employee ||--o{ employment : "stints per legal entity"
  employee_assignment }o--|| shift : "default shift"
  employee_assignment }o--o| branch : at
  employee_assignment }o--o| department : in
  employee ||--o{ punch : records
  employee ||--o{ attendance_day : "calculated per date"
  attendance_day }o--o| shift_version : "rule used"
  attendance_day }o--o| attendance_policy_version : "rule used"
  employee ||--o{ leave_ledger : "balance rows"
  employee ||--o{ leave_application : requests
  company ||--o{ pay_run : runs
  pay_run ||--o{ pay_run_employee : includes
  pay_run_employee ||--o{ pay_run_line : "payslip lines"
  pay_run }o--|| attendance_period : "from closed period"
  company ||--o{ audit_log : audited
```
All edges above were confirmed from `ForeignKey(...)` declarations in the models (script output); cardinality symbols are my reading of nullability. Per-module ER diagrams are in 07b.

Why this shape:
* **`user` is global, `user_company` is the tenant membership.** One human, many companies; roles attach to the membership (`user_role.user_company_id`), not to the user.
* **`employee_assignment` is effective-dated history** (reporting manager, branch, department, designation, grade, shift). Never updated in place for a transfer; a new row supersedes (ADR-0003).
* **`attendance_day` stores the *versions* of the rules used** (`shift_version_id`, `attendance_policy_version_id`, `overtime_policy_version_id`, `regularization_policy_version_id`) so a day can be explained and recomputed with the rules in force then, plus `engine_version` and a JSON `computation_snapshot`.
* **`pay_run` is a state machine** with actor columns per transition (`created_by_user_id`, `inputs_locked_by_user_id`, `computed_by_user_id`, `approved_by_user_id`, `finalised_by_user_id`, `paid_by_user_id`) — the data behind maker≠checker.

## 3. Multi-tenancy and row-level security ✅

### 3.1 The mechanism
1. Every tenant-owned table has `company_id UUID NOT NULL REFERENCES company(id)`.
2. A migration enables and **forces** RLS and creates one policy. Verbatim from `20260813180000_employee_foundation.py`:
```sql
ALTER TABLE employee ENABLE ROW LEVEL SECURITY;
ALTER TABLE employee FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation ON employee;
CREATE POLICY tenant_isolation ON employee
  USING (company_id = current_setting('app.company_id', true)::uuid);
```
   * `ENABLE` turns RLS on; **`FORCE` applies it to the table *owner* too** (without it the owner bypasses).
   * `current_setting('app.company_id', true)` — the second argument `true` ("missing_ok") returns NULL instead of erroring when the GUC is unset, so with no tenant set the predicate is `company_id = NULL` → **zero rows** (fail closed).
   * With `USING` only (no `WITH CHECK`), PostgreSQL applies the same expression to newly written rows, so inserting a row for another company fails.
3. The API sets the GUC per transaction: `SELECT set_config('app.company_id', :company_id, true)` (`core/db/session.py:53`), after the company is derived from the **signed token** (not a header).
4. The dynamic migration pattern: some migrations build the same SQL from a helper (`_rls(table)` in `20261004106000_payroll_pay_run.py`, a loop in `…payroll_arrears.py`) — so a plain-text grep for `ALTER TABLE x ENABLE ROW LEVEL SECURITY` **undercounts** (my first static pass reported 97 tables and wrongly implied payroll tables had none; the migrations prove they do).

### 3.2 The two database roles (critical)
`infra/docker/postgres/init/002_app_role.sh`:

| Role | Attributes | Used for |
|---|---|---|
| `hrms` | `POSTGRES_USER` of the image ⇒ **superuser with BYPASSRLS** | schema owner; **only for migrations** (`MIGRATIONS_DATABASE_URL`, `alembic/env.py:26`) |
| `hrms_app` | `LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS`; DML-only grants; `ALTER DEFAULT PRIVILEGES … GRANT SELECT,INSERT,UPDATE,DELETE` so future tables are usable | the **runtime** `DATABASE_URL` |

If the app ever ran as `hrms`, **every RLS policy would silently do nothing** (the audit finding "F1" quoted in the script). CI therefore (a) provisions `hrms_app` before migrating, (b) asserts it is NOSUPERUSER/NOBYPASSRLS, (c) runs an RLS harness (`tests/rls_support.py`, `tests/security/test_rls_harness.py`) before the big suite. The password comes from `HRMS_APP_PASSWORD`; production compose requires it (no default). **Dev caveat:** `Settings.database_url` default and `docker-compose.yml`'s documented dev URL use `hrms` (owner), so *local development does not exercise RLS unless you point `DATABASE_URL` at `hrms_app`* — the RLS tests use explicit two-role URLs for this reason ❓ (confirm your `.env`).

### 3.3 Tables intentionally outside RLS ✅/❓
* **By design tenant-free (documented in code):** `platform_admin`, `platform_session`, `platform_audit_log` (`platform/models.py` docstring: "none of these tables has a company_id that RLS keys on, and none is reachable from a tenant token"); `email_log`, `email_outbox` (the outbox migration: "Tenant-free … the worker has no tenant context, so no RLS"); `encryption_keys` ("environment-scoped … never subject to RLS").
* **Global reference data (no tenant column):** `permission`, `plan`, `plan_feature`.
* **Identity tables**, confirmed on local `hrms_dev` at Alembic `20261125090000` (see [26-RLS-CATALOG](26-RLS-CATALOG.md)): `user_company` and `role` are enable+force with `tenant_isolation`. `user`, `session`, `refresh_token`, `user_role`, `role_permission`, `email_verification_token` and `password_reset_token` have RLS off. `company` has the force flag set and RLS **not** enabled, which does nothing; the init script says the tenant root has no policy. A `SELECT` from `user_role` alone is not tenant-filtered.
* The two catalog queries, for the next database you migrate:
```sql
SELECT c.relname, c.relrowsecurity AS rls, c.relforcerowsecurity AS forced
FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
WHERE n.nspname='public' AND c.relkind='r' ORDER BY 1;
SELECT tablename, policyname, qual FROM pg_policies WHERE schemaname='public' ORDER BY 1;
```

### 3.4 Defence in depth, in order
`get_current_user` (token → membership → company status) → `get_tenant_context` (header must equal token; 404 on mismatch) → `require_permission` (+ data scope) → repository predicates `WHERE company_id = …` (always written explicitly) → RLS.

## 4. Effective dating, versioning and immutability ✅

| Concept | Tables | Rule |
|---|---|---|
| Versioned policy | `attendance_policy` → `attendance_policy_version`; `overtime_policy[_version]`; `regularization_policy[_version]`; `leave_policy[_version]`; `shift[_version]`; `salary_structure[_version]` | a parent row + immutable published versions; consumers store the *version id* they used |
| Effective-dated assignment | `employee_assignment`, `policy_assignment`, `employment` | new row supersedes; no overlap enforced by **GiST exclusion constraints** (e.g. `employment_no_overlap`, per migration comments; 17 `EXCLUDE USING` occurrences) |
| Append-only ledger | `leave_ledger` (ADR-0004) | balance = SUM(rows); corrections are new rows |
| Frozen snapshots | `attendance_period_summary` (frozen at period close), pay-run inputs locked at "lock inputs" step | recompute from snapshot gives the same answer (payroll `engine.py` docstring) |
| Immutability trigger | migration `20261013090000_payroll_finalised_immutable.py` | finalised pay runs are protected at DB level (name evidence; ⚠️ trigger body not read) |
| Audit | `audit_log`, `*_action` tables (`leave_application_action`, `attendance_regularization_action`, `overtime_action`, `attendance_period_action`) | who/when/before/after |

## 5. Indexing and constraint patterns you will see ✅
* **Partial indexes on live rows:** `CREATE INDEX employee_company_status_idx ON employee (company_id, status) WHERE deleted_at IS NULL;`
* **GIN on JSONB:** `employee_custom_fields_idx ... USING gin (custom_fields)`.
* **Unique with business meaning:** `UniqueConstraint('company_id','operation','idempotency_key')`; `shift` name unique (migration `20261117090000_shift_name_unique`); `company_login_code_key` unique index plus a **BEFORE INSERT trigger** `company_assign_login_code` that generates the code (`20261114090000_company_login_code.py`).
* **CHECK constraints for enums** instead of PG enum types: e.g. `CHECK (approval_stage IN ('MANAGER','HOD','HR'))` (leave HOD stage migration). Adding a value = a migration that drops/recreates the check.
* **Idempotent DDL:** migrations use `ADD COLUMN IF NOT EXISTS`, `DROP POLICY IF EXISTS`, `ON CONFLICT DO NOTHING` so they can be re-run safely.

## 6. How a repository call becomes SQL (worked example) ✅

`RbacRepository.get_permission_codes_for_user` (`core/rbac/service.py`):
```python
stmt = (select(Permission.code)
        .join(RolePermission, RolePermission.permission_id == Permission.id)
        .join(Role, Role.id == RolePermission.role_id)
        .join(UserRole, UserRole.role_id == Role.id)
        .join(UserCompany, UserCompany.id == UserRole.user_company_id)
        .where(UserCompany.user_id == user_id, UserCompany.company_id == company_id,
               UserCompany.status == "ACTIVE"))
result = await session.execute(stmt); return set(result.scalars().all())
```
Equivalent SQL:
```sql
SELECT permission.code
FROM permission
JOIN role_permission ON role_permission.permission_id = permission.id
JOIN role           ON role.id = role_permission.role_id
JOIN user_role      ON user_role.role_id = role.id
JOIN user_company   ON user_company.id = user_role.user_company_id
WHERE user_company.user_id = $1 AND user_company.company_id = $2 AND user_company.status = 'ACTIVE';
```
Concepts: 4-way join over the RBAC graph; `scalars()` unwraps single-column rows; asyncpg binds `$1,$2` (never string-concatenated ⇒ SQL-injection safe). **Debug:** set `LOG_LEVEL=DEBUG` in development → `create_async_engine(echo=…)` prints SQL (`session.py:32`; bound values are hidden by `hide_parameters=True` in errors).

**How to write/debug a similar query yourself:** (1) find the model in `modules/<m>/models.py`; (2) always filter `company_id` first; (3) filter `deleted_at IS NULL` where the column exists; (4) test the SQL in `psql` with `SELECT set_config('app.company_id','<uuid>',false);` first when connected as `hrms_app`, otherwise RLS returns nothing and it looks like "empty data"; (5) `EXPLAIN (ANALYZE, BUFFERS)` for slow ones.

## 7. Transactions, concurrency and locks ✅
* **Unit of work = request** (doc 06 §3). `session.begin_nested()` creates SAVEPOINTs for "try insert, fall back on unique violation" (punch idempotency).
* **Advisory locks** (`core/db/locks.py`) serialise cross-row invariants that row locks cannot express (per-employee punch/day entry, period close vs leave changes, pay-run finalisation per legal entity). Lock **ordering** is documented to avoid deadlock.
* **Optimistic concurrency:** `If-Match` header on selected PATCH/PUT (`shared/if_match.py`).
* **DB wait bounds:** `core/db/timeouts.py` (`bounded_lock_wait`), test `tests/integration/test_db_wait_timeouts.py`.
* **ACID in practice here:** the audit row, domain row and stored idempotent response commit together; external side effects are deferred until after commit (`post_commit`) or go through the durable `email_outbox`.

## 8. Migrations ✅
* Tool: Alembic; config `apps/api/alembic.ini`, env `alembic/env.py` (uses `MIGRATIONS_DATABASE_URL` if set, else `settings.database_url`).
* Convention: filename = revision id + slug; `revision`/`down_revision` strings; heavy use of `op.execute("""…raw SQL…""")`; backfills documented in docstrings (e.g. `20260920090000_default_roles_backfill`: "Purely additive and idempotent … `ON CONFLICT … DO NOTHING`").
* **Applied migrations are never rewritten** (ruff config comment) → fix mistakes with a new forward revision.
* CI runs `alembic upgrade head` and a separate **migration test job** against a disposable Postgres.
* Production: the one-shot `migrate` compose service (profile `tools`) — doc 15.
* PRs touching `apps/api/alembic/` are **never auto-merged**.

**Add a migration (checklist):** create file `YYYYMMDDHHMMSS_slug.py` with `down_revision` = current head (`alembic heads`); write idempotent SQL; for a tenant table include `company_id`, `ENABLE`+`FORCE` RLS, the `tenant_isolation` policy, indexes, `deleted_at` if soft-deleted; add/adjust the ORM model; add a test under `tests/integration/migrations/`; confirm `hrms_app` can use it (default privileges cover new tables created by the owner role).

## 9. Encrypted and sensitive columns ✅
`employee.pan_number_enc`, `employee.aadhaar_number_enc`, bank account numbers (`employee_bank`), onboarding bank JSON key. Format `v1:<keyver>:<nonce>:<ct>` (doc 06 §11). Search a ciphertext with `is_ciphertext_shaped`. **You cannot query by plaintext PAN** — there is no blind index found in the models I read ❓.

## 10. JSON fields ✅
`employee.custom_fields` (JSONB + GIN), `attendance_day.computation_snapshot`, `audit_log.before_json/after_json`, onboarding section payloads. JSONB trades schema enforcement for flexibility; the calculation snapshot is deliberately JSON because it is a forensic record, not a query target.

## 11. Vector databases / embeddings
Not applicable as a vector DB. Face embeddings (open-source engine) are rows in `face_embedding` (encrypted store, `opensource_face/store.py`) compared in application code (doc 11).

## 12. Practice
1. Run the two catalog queries in §3.3 and list tables lacking RLS.
2. Write the SQL for "days an employee was LATE in March" using `attendance_day` (find the column names in 07b).
3. Write a migration that adds a nullable `notes` column to `branch`; predict what Alembic and ruff require.
