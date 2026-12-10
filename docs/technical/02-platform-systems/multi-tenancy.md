# Multi-Tenancy and Data Isolation

**Purpose:** explain how one deployment keeps many companies' data apart, where that is enforced, and where it is not.
**Scope:** company model, tenant context, row-level security (RLS), background-task context, tables outside RLS, and what to check when adding tenant data.
**Prerequisites:** [Authentication and authorization](authentication-and-authorization.md).
**Last verified:** 2026-12-08. Source read directly. The RLS facts about the live catalogue come from an existing document (handbook 26), **not re-queried**. **No test or SQL was executed.**
**Related:** [ADR-0002](../../adr/0002-postgres-rls-multitenancy.md) · [Handbook 26 RLS catalogue](../../engineering-handbook/26-RLS-CATALOG.md) · `docs/audit/HRMS_TENANT_ISOLATION_MATRIX.md` (not re-verified)

---

## 1. The model

- A **company** is the tenant (`company` table, `core/db/models/identity.py:36`). It has a `status` (default `TRIAL`; see the lifecycle table in the auth page), `timezone` (default `Asia/Kolkata`), `currency`, `country_code`, `fy_start_month` (default 4), a `login_code` used for employee-ID login, and profile fields.
- A **user** is global (`user` table, no `company_id`). Membership is the join table `user_company` (`user_id`, `company_id`, `status`, `is_primary`), so one person can belong to several companies. Roles are attached to the membership (`user_role.user_company_id`), not to the user.
- Almost every business table carries a `company_id`. The ones that do not are listed in §5.
- Isolation is enforced **in three places at once**:

| Layer | Mechanism | Strength |
|---|---|---|
| Token | `company_id` in the signed JWT; `get_current_user` re-verifies membership and company status on each request | Decides *which* company the request is for |
| Application | Repositories filter `WHERE company_id = ...` (as the test docstring in `tests/security/test_rls_runtime_role.py` puts it, "the app's own `WHERE company_id` predicates") | Depends on every query remembering it |
| Database | Postgres RLS policy `tenant_isolation` on tenant tables, keyed on the setting `app.company_id` | Holds even if an application query forgets the filter, **if** the app connects as a non-bypass role |

## 2. Tables, ownership and access

```mermaid
erDiagram
  COMPANY ||--o{ USER_COMPANY : "has members"
  USER ||--o{ USER_COMPANY : "belongs to"
  USER_COMPANY ||--o{ USER_ROLE : "holds"
  ROLE ||--o{ USER_ROLE : "granted via"
  ROLE ||--o{ ROLE_PERMISSION : "has"
  PERMISSION ||--o{ ROLE_PERMISSION : "granted by"
  COMPANY ||--o{ ROLE : "owns (company_id nullable)"
  COMPANY ||--o{ USER_BRANCH_ACCESS : "scopes"
  USER ||--o{ USER_BRANCH_ACCESS : "assigned"
  USER ||--o{ SESSION : "signs in as"
  SESSION ||--o{ REFRESH_TOKEN : "has chain"
  COMPANY ||--o{ REFRESH_TOKEN : "bound to (nullable)"
```

Verified from `core/db/models/identity.py` (foreign keys seen: `user_company.company_id → company.id`, `user_branch_access.company_id → company.id`, `refresh_token.company_id → company.id`; `role.company_id` and `session.company_id` are **nullable** and, per what was read, not declared as foreign keys). Business-module ERDs come in Phase 2.

## 3. How the tenant is established on a request

```mermaid
sequenceDiagram
  participant C as Client
  participant GS as get_session
  participant GU as get_current_user
  participant GT as get_tenant_context
  participant DB as Postgres
  C->>GS: request arrives (no tenant yet, contextvar empty)
  GS->>DB: open transaction
  C->>GU: Authorization: Bearer JWT
  GU->>GU: decode, read company_id claim
  GU->>DB: SELECT set_config('app.company_id', claim, true)
  GU->>DB: load user, session, membership, company (membership is force-RLS)
  GT->>GT: header X-Company-Id (if sent) must equal token company, else 404
  GT->>DB: re-check membership, set_config again
  GT->>GT: set_tenant(TenantContext) in contextvar
  Note over DB: every later query in this transaction is filtered by RLS
```

Steps and files:

1. `TenancyMiddleware` (`core/tenancy/middleware.py`) **does not set** the tenant. It only clears the contextvar in a `finally`. An older design copied `X-Company-Id` into the context before authentication; the docstring records that this was removed as untrusted input.
2. `get_current_user` (`core/auth/dependencies.py:45`) sets `app.company_id` from the **signed token claim** before its first tenant-table read. The claim is then verified against `user_company` and `company.status`.
3. `get_tenant_context` (`core/tenancy/dependencies.py:26`) rejects a mismatching header with `NotFoundError` (not 403, so existence of other companies is not revealed), re-checks membership, calls `set_tenant(TenantContext(company_id, user_id))` and sets the database variable again (the transaction may have committed in between; `set_config(..., true)` is transaction-local).
4. Routes that need `TenantContext` depend on `get_tenant_context`; routes that need only permissions use `require_permission`, which depends on `get_current_user` (so the database variable is already set).

`set_rls_company_id` (`core/db/session.py:53`) is the single place that calls `set_config('app.company_id', :company_id, true)` for requests. The third argument `true` means the value lasts only until the end of the current transaction.

Contextvars (`core/tenancy/context.py`): `_tenant_var` (verified tenant), `_request_id_var`, and `_request_holder_var`, a mutable dict created per request by `RequestContextMiddleware`. The holder exists because Starlette's `BaseHTTPMiddleware` layers run the inner app in a copy of the context, so a `ContextVar.set` made inside a route dependency is invisible to the outer error-logging middleware; the dict is shared by reference. Practical effect: an unhandled-error log line can carry the verified tenant. `set_tenant` only records a context in the holder when `user_id` is set, so an unverified company id is never logged as the tenant.

## 4. Row-level security

### 4.1 The policy

From migration `20260803200000_b1_auth_audit.py:46-50` (verified), repeated in later migrations for each new table:

```sql
ALTER TABLE audit_log ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_log FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation ON audit_log;
CREATE POLICY tenant_isolation ON audit_log
  USING (company_id = current_setting('app.company_id', true)::uuid);
```

- `ENABLE` turns RLS on; `FORCE` makes it apply to the table owner too.
- `current_setting('app.company_id', true)` returns NULL when the variable is unset (the `true` means "missing is not an error"). `company_id = NULL` is never true, so **a request with no tenant set sees zero rows** (this "fail closed" behaviour is what the RLS test harness is described as checking; the harness was not run).
- There is no separate `WITH CHECK`, so Postgres uses `USING` for inserted/updated rows as well: writing a row for another company is rejected.
- Per handbook 26 (live dev database at migration head `20261125090000`): 130 tables, 110 with RLS enabled and forced, all with one policy named `tenant_isolation` and the same expression, 0 enabled without a policy. **Unverified in this pass** (not re-queried), and later migrations may have changed the counts.

### 4.2 Which database role matters

RLS does not apply to superusers or roles with `BYPASSRLS`, whatever `FORCE` says.

| Environment | API connects as | RLS enforced? | Evidence |
|---|---|---|---|
| Production design | `hrms_app` (`NOT SUPERUSER`, `NOT BYPASSRLS`), via `DATABASE_URL`; migrations as owner `hrms` via `MIGRATIONS_DATABASE_URL` | **Yes**, if the real env file follows the template | `.env.prod.example` comments; `infra/docker/postgres/init/002_app_role.sh`; `alembic/env.py:20-27` |
| Default local dev | `hrms` (schema owner, superuser, BYPASSRLS) — `Settings.database_url` default `postgresql://hrms:...@localhost:5433/hrms_dev` | **No** | `core/config/settings.py:122`; test docstring `tests/security/test_rls_runtime_role.py` says `hrms` is `SUPERUSER`+`BYPASSRLS` |
| Most of the test suite | `hrms` | **No**; dozens of fixtures do cross-tenant setup that only works because of the bypass | same docstring |
| RLS tests | Temporarily repoint the engine to `hrms_app` (`_as_runtime_role`) | Yes | same file; CI creates the role ("Apply database init scripts" step) |

**What this means for you as a developer:** a missing `WHERE company_id = ...` will **not** be caught by running the app locally. Cross-tenant bugs only surface under `hrms_app`. If you change tenant-scoped queries, test them under `hrms_app` (the `tests/security/` and `rls_support.py` helpers exist for this). Whether the production `.env.production` really uses `hrms_app` could not be checked.

### 4.3 New tenant tables

The pattern in migrations is: add `company_id uuid NOT NULL` referencing `company`, enable and force RLS, and create `tenant_isolation`. A guard exists: handbook 26 states there are 0 tables with RLS but no policy; no automated check that a *new* table has RLS was found in this pass (**Unverified**: look at `tests/integration/migrations/`).

## 5. Known exceptions and weak spots

Tables without RLS (handbook 26 §2–3, from the live catalogue; the model files and docstrings it quotes were not each re-read):

| Table(s) | Why it has no RLS | What protects it instead |
|---|---|---|
| `company` | Tenant root; has no `company_id`. `FORCE` flag set but RLS not enabled, so it filters nothing. | Application logic: `GET /v1/auth/companies/{company_id}` takes `viewer_company_id` (`identity/service.py:354`) and the fan-out tasks deliberately list every company. |
| `user`, `session`, `refresh_token`, `password_reset_token`, `email_verification_token` | A person and the login chain are global or pre-tenant (public reset/verify links have no tenant yet). | Application WHEREs only. A forgotten filter on these tables is **not** caught by the database. `get_current_user` additionally checks the session and membership. |
| `user_role`, `role_permission` | No `company_id` column; rely on joining to `role` / `user_company`, which are isolated. | A query that reads `user_role` alone is not tenant-filtered. The RBAC queries in `core/rbac/service.py` always join through `UserCompany` filtered by `company_id`. |
| `permission`, `plan`, `plan_feature` | Global catalogues. | n/a |
| `encryption_keys` | Environment-scoped. | n/a |
| `platform_admin`, `platform_session`, `platform_audit_log` | Operator console, not tenant data. | Separate auth (`platform` token); platform routes must use `get_current_platform_admin`. |
| `email_log`, `email_outbox` | The outbox worker has no tenant variable. | The worker uses `tenant_scope(ctx)` (`core/tenancy/context.py:34`) so the e-mail ledger reads the tenant from the contextvar; isolation relies on application code. |
| `onboarding_token`, `account_invite` | Public links are looked up by token hash before any tenant exists. | A SHA-256 token hash lookup, followed by queries on isolated tables (`onboarding_case`). A security test file named `test_account_invite_onboarding_token_isolation.py` exists (not run). |
| `alembic_version` | Bookkeeping | n/a |

Other weak spots found while reading:

1. **Dev and most tests run without RLS** (§4.2).
2. `role.company_id` is nullable, i.e. system-wide roles could exist; whether any do was not checked. RLS on `role` (policy `company_id = ...`) would hide a NULL-company role from tenant queries.
3. `session.company_id` is nullable (the refresh code treats `company_id is None` or `session_id is None` as an invalid token, `service.py:233`).
4. `get_optional_user` (`core/auth/dependencies.py:91`) lets a route work for anonymous and signed-in callers; any route using it must not touch tenant data when it returns `None`. Its callers were not enumerated.
5. Handbook 26 says `scripts/sql/002_row_level_security.sql` is an early, shorter list; the real enforced set is the migrations. Do not use that script as the reference.

## 6. Background tasks and tenant context

A request establishes its tenant through dependencies; a Celery task has no request, so it sets it explicitly.

- Fan-out tasks list companies using `session_scope()` with no tenant (`modules/leave/tasks.py:87-88`; `company` has no RLS, so this works), then call `dispatch_per_company` (`core/celery_app.py:216`) to queue one task per company with the company id as the argument.
- A per-company task opens `session_scope(company_id=str(company_id))` (`leave/tasks.py:97`), which calls `set_rls_company_id` before yielding (`core/db/session.py:64-82`). Under `hrms_app`, forgetting this yields zero rows rather than another company's rows.
- `session_scope()` with no argument falls back to the contextvar tenant (`current_tenant_company_id()`), which is empty in a Celery worker.
- E-mail outbox delivery wraps work in `tenant_scope(TenantContext(...))`.

## 7. Cross-company access prevention: a checklist of what the code does

| Threat | Defence | Where |
|---|---|---|
| Client sends another company's id in a header | Compared with the signed claim; mismatch → 404 + security event `tenant.rejected` | `core/tenancy/dependencies.py:31-42` |
| Token for company A used after the user is removed from A | Membership re-checked per request | `core/auth/dependencies.py:61-64` |
| Company suspended or terminated | Status checked per request; writes blocked or all access blocked | `core/auth/company_access.py` |
| Developer forgets `WHERE company_id` | RLS (production design only) | §4 |
| Task runs without tenant | RLS returns no rows; explicit `company_id` in `session_scope` | §6 |
| Platform operator acts on tenant data | Separate token type and audience; platform routes use their own dependency | `modules/platform/security.py` |

## 8. Known limitations and unverified areas

- Live RLS catalogue not re-queried; RLS runtime tests not run.
- The production `DATABASE_URL` role was not inspected (env file deliberately not opened).
- Per-module tenant enforcement (do all repositories filter by `company_id`?) has not been audited; `docs/audit/HRMS_TENANT_ISOLATION_MATRIX.md` exists and is the starting point for the Phase 7 verification.
- `shared/value_objects`, `core/db/locks.py` and `core/idempotency.py` (whether idempotency keys are tenant-scoped) were not read.
