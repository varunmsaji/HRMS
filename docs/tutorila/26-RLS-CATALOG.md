# 26 — RLS catalog audit

Doc [07 §3.3](07-DATABASE-DEEP-DIVE.md) left the identity tables as ❓ and asked for two read-only catalog queries. They were run against the local dev database.

| Item | Value |
|---|---|
| Database | `hrms_dev` on `127.0.0.1:5433` |
| Role used | `hrms` (superuser). Catalog views do not depend on row policies, so this does not prove runtime isolation. |
| Alembic head in that database | `20261125090000` (same revision doc 07 names as the latest migration file) |
| Tenant data | not queried |

```sql
SELECT c.relname, c.relrowsecurity AS rls, c.relforcerowsecurity AS forced
FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'public' AND c.relkind = 'r'
ORDER BY 1;

SELECT tablename, policyname, qual
FROM pg_policies WHERE schemaname = 'public' ORDER BY 1;
```

## 1. Counts ✅

| | |
|---|---:|
| Public tables | 130 |
| `relrowsecurity` (RLS enabled) | 110 |
| Of those, also `relforcerowsecurity` | 110 |
| Enabled, missing a policy | 0 |
| Policies | 110, all named `tenant_isolation`, command `ALL` |
| Distinct `qual` | one: `company_id = current_setting('app.company_id', true)::uuid` |
| `WITH CHECK` | empty on every policy. PostgreSQL then uses `USING` for new rows too (doc 07 §3.1). |

130 tables is the 129 ORM tables in doc 07b plus `alembic_version`.

`company` is the odd row: `relforcerowsecurity = true`, `relrowsecurity = false`, no policy, and no `company_id` column. `FORCE` without `ENABLE` does not filter anything. The init script says why (`apps/api/scripts/sql/001_init_schema.sql` and `002_row_level_security.sql`): company is the tenant root, so RLS does not apply, and the script still runs `ALTER TABLE company FORCE ROW LEVEL SECURITY`. The flag is inert.

## 2. The 20 tables with RLS disabled ✅

| Table | `company_id` column | Why it is off |
|---|---|---|
| `alembic_version` | no | migration bookkeeping |
| `company` | no | tenant root; see §1 |
| `user` | no | a person is global; membership is `user_company` |
| `permission` | no | global catalog |
| `plan`, `plan_feature` | no | global catalog |
| `role_permission` | no | init SQL: one join away from `role`, which is isolated; no column of its own to policy |
| `user_role` | no | same comment, parent is `user_company` |
| `encryption_keys` | no | environment-scoped (doc 07) |
| `platform_admin`, `platform_session` | no | operator console, not a tenant token |
| `platform_audit_log` | nullable | the module docstring says RLS does not key on it. The column records which company an operator action concerned. It is not a tenant table. |
| `email_log`, `email_outbox` | nullable | worker has no tenant GUC (doc 07) |
| `email_verification_token` | no | model docstring: public verify call, joins only `user` |
| `password_reset_token` | no | model docstring: public reset call; same shape as `refresh_token` |
| `session` | nullable | no RLS. The class itself has no docstring. `company_id` is optional. |
| `refresh_token` | nullable | no RLS. `onboarding_token`'s docstring cites this table as the pre-tenant precedent. |
| `onboarding_token` | yes, not null | model docstring: a public link is looked up by token hash before any GUC exists. Migration `20260906090000_onboarding_o2` removed a policy that should not have been there. Later queries re-check `onboarding_case`, which is isolated. |
| `account_invite` | yes, not null | model docstring: same public-link shape, decided up front instead of as a follow-up fix. Lookup is by token hash. |

## 3. Identity tables, which doc 07 left open ✅

| Table | RLS enabled and forced | Policy |
|---|---|---|
| `user_company` | yes | `tenant_isolation` |
| `role` | yes | `tenant_isolation` |
| `user` | no | — |
| `company` | no (force flag only) | — |
| `session` | no | — |
| `refresh_token` | no | — |
| `user_role` | no | — |
| `role_permission` | no | — |
| `email_verification_token` | no | — |
| `password_reset_token` | no | — |

The comment in `auth/dependencies.py` that `user_company` is force-RLS matches the catalog. `role` is too. The login tables (`user`, `session`, `refresh_token`) are not isolated by RLS. A forgotten `WHERE` on those tables is not saved by the policy. The application has to constrain them itself. `user_role` and `role_permission` are the same: the init script says they rely on the parent policy plus an application join. A `SELECT` from `user_role` alone is not tenant-filtered.

## 4. What this audit does not prove

* It was not repeated as `hrms_app`. The catalog is identical for a superuser; the behavioural question (a missing GUC returns zero rows) is what `tests/security/test_rls_harness.py` is for, and that suite was not run.
* No migration was compared row-by-row with these 110 names. The live head matches the latest migration file, which is the practical check.
* `scripts/sql/002_row_level_security.sql` is an early, shorter list (it names `user_company`, `role`, and a handful of org tables). The enforced set is the migrations plus this catalog, not that script alone.
