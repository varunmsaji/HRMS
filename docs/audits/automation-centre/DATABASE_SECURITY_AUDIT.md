# Database and security audit

Source: `apps/api/alembic/versions/20261126090000_automation_centre.py` (and the two earlier revisions in the PR), `automation/router.py`, `permissions.py`, `core/rbac/service.py`, and the security tests. Database facts were established earlier on throwaway databases (this audit did not touch any database) and in CI.

## 1. Migration chain and where it has been exercised

| Revision | Table or change | Down revision |
|---|---|---|
| `20261124090000` | `device_token` (push) | `20261122090000` |
| `20261125090000` | `attendance_digest_setting` | `20261124090000` |
| `20261126090000` | `automation_rule`, `automation_execution`, `automation_action_execution`, two permissions, role grants | `20261125090000` |

Single head `20261126090000` (checked by scanning every `revision` and `down_revision`).

| Exercised | Evidence | Status |
|---|---|---|
| Disposable database, upgrade, downgrade `-1`, upgrade, re-upgrade over pre-existing roles | run by hand twice in earlier sessions (scratch Postgres containers and a scratch database on the local Docker server); not repeated here | yes, not automated |
| CI | the API job runs `alembic upgrade head` on a fresh database every run, and the integration and security suites run on it; the separate migration job runs `test_attendance_r2_migrations.py` and a guard test (32 passed), **not** this revision | upgrade only |
| Staging | no | **no** |
| Production | no | **no** |
| Merged | no, PR #81 open | **no** |

Do not read CI success as applied-in-staging: none of the three has run on any shared or production database.

## 2. Tables

### `automation_rule`
Columns: `id` uuid PK default `gen_random_uuid()`, `company_id` uuid not null, `template_code` varchar(64) not null, `template_version` int default 1, `enabled` bool default false, `params` jsonb default `{}`, `version` int default 1, `created_by_user_id`, `updated_by_user_id` (FK to `user`, SET NULL), `created_at`, `updated_at`. Constraints: `UNIQUE (company_id, id)`, `UNIQUE (company_id, template_code)`, `params` at most 4096 bytes, `version >= 1`, FK `company_id` to `company` (RESTRICT). Index `(company_id, enabled)`.

### `automation_execution`
Columns: `id`, `company_id`, `rule_id`, `idempotency_key` varchar(200), `subject_type` varchar(32), `subject_id` uuid (no FK, by design), `business_date` date, `status` varchar(16) default `PENDING`, `attempt`, `lease_token`, `locked_until`, `skip_reason`, `failure_code`, `trace` jsonb, `started_at`, `finished_at`, timestamps. Constraints: `UNIQUE (company_id, id)`; `UNIQUE (company_id, idempotency_key)` (unique per company so a collision cannot reveal another company's key); status CHECK (`PENDING, RUNNING, SUCCEEDED, PARTIAL, FAILED, SKIPPED, DEAD`); `attempt >= 0`; a RUNNING row must carry a lease token and expiry; `trace` at most 2048 bytes; **composite FK** `(company_id, rule_id)` to `automation_rule (company_id, id)` RESTRICT. Indexes: `(company_id, created_at DESC)`, `(rule_id, status)`, partial `(locked_until) WHERE status = 'RUNNING'`.

### `automation_action_execution`
Columns: `id`, `company_id`, `execution_id`, `action_code` varchar(32), `status` (`PENDING, SUCCEEDED, FAILED, SKIPPED`), `failure_code`, `notification_id` (no FK), timestamps. Constraints: `UNIQUE (execution_id, action_code)`; **CHECK `action_code IN ('notify_in_app')`**; composite FK `(company_id, execution_id)` to the execution, ON DELETE CASCADE. Index on `execution_id`.

## 3. RLS, grants, downgrade, retention

| Property | Finding | Evidence |
|---|---|---|
| RLS enabled and forced on all three | yes (`relrowsecurity` and `relforcerowsecurity` both true) | scratch database; `test_all_three_tables_force_rls_with_a_company_policy` in CI |
| Policy | `tenant_isolation USING (company_id = current_setting('app.company_id', true)::uuid)`, no separate WITH CHECK, so the USING expression also constrains INSERT and UPDATE | `test_cross_company_insert_is_denied`, `..._update_and_delete_touch_nothing`, `test_a_row_cannot_be_moved_to_another_company` |
| No tenant context | no rows | `test_no_tenant_context_means_no_rows` |
| Composite tenant keys | children cannot point at another company's parent even for a role that bypasses RLS | `test_children_cannot_point_at_another_companys_parent_even_without_rls` |
| Grants to `hrms_app` | rule: SELECT, INSERT, UPDATE (never DELETE); execution and action: also DELETE (retention only); no TRUNCATE | scratch database; `test_runtime_role_cannot_delete_rules_or_truncate`, `test_runtime_role_can_delete_executions_for_retention` |
| Existing policies and grants weakened | no: the migration is additive; the earlier revisions are additive too | diff |
| Downgrade | drops the three tables, deletes the two permissions **and every role grant of them (including a custom role's)**; rule configuration and history are lost | scratch database, by hand |
| Retention | `DELETE ... created_at < now() - 180 days` per company, daily 03:45, ACTIVE and TRIAL companies only; cascades to actions | `test_retention_deletes_only_this_companys_old_history` |
| Business data duplicated? | no. Rows hold ids, short status and reason codes, counts in `trace`, a lease token, a notification id. Notification text is built at send time and lives only in `notification` | schema |

Residual notes: `subject_id` and `notification_id` have no foreign keys, so ids can outlive their targets (intentional: history must survive deletion); `device_token.user_id` is a single-column FK to the global `user` table (no tenant column exists there; the table has its own RLS).

## 4. Permissions and seeding

| Path | AUTOMATION.VIEW | AUTOMATION.MANAGE | Evidence |
|---|---|---|---|
| Existing tenants (migration backfill) | `COMPANY_ADMIN`, `HR_ADMIN` (system, non-deleted roles only) | `COMPANY_ADMIN` | scratch database run with deleted, custom and branch-manager roles that correctly received nothing |
| New tenants (`register_company`) | same | same | `test_new_companies_get_the_agreed_default_grants`, registration flow test |
| Dev seed (`seed/bootstrap.py`) | demo admin | demo admin | `test_seed_automation_permissions.py` (idempotent, no other role) |
| `BRANCH_MANAGER` | none | none | grants test |

## 5. Role visibility (D3), verified at the API

| Caller | `visibility` | Can see |
|---|---|---|
| Company administrator, or a custom role holding the permission | `full` | everything |
| System `HR_ADMIN` with no branch assignment ("company-wide HR") | `status` | rule settings and each rule's last-run status only |
| `HR_ADMIN` with an assigned branch, and every `BRANCH_MANAGER` | `none` | rule settings only |

Enforcement is in the API (`router.visibility_of`, `person_detail_access`): history, previews and retry return one identical 403 `AUTOMATION_DETAILS_RESTRICTED` before any lookup or validation, whatever the page, filter, template code or execution id; stats are returned with empty counts; templates omit or trim `last_run`. The web screen hides what the API withholds, but is not what enforces it. Tests: `test_branch_privacy.py`, 8 functions and 18 cases covering a branch-limited HR, a branch manager and a company-wide HR, 12 history query shapes, 5 preview shapes, retry for a real and an unknown id even when `AUTOMATION.MANAGE` is held, error-body leakage, cross-company isolation, and the timezone visibility. Deliberate breaks of the guard failed the tests.

**Interpretation to confirm.** "Company-wide HR" is defined as "no `user_branch_access` row", because the system HR role is always branch-restricted elsewhere. An HR administrator whose branch assignments were removed therefore moves from `none` to `status`.

**Small-group disclosure.** Restricted callers get no count of any size, zero included, and no branch-scoped figure exists because runs are not attributed to a branch. Company administrators get exact figures. No suppression floor is applied anywhere because no count reaches a restricted caller.

## 6. Security findings

| ID | Severity | Finding |
|---|---|---|
| F-01 | P1 | Probation reminders go to every `HR_ADMIN` regardless of branch (employee name and date in the body); contradicts the branch restriction elsewhere |
| S-02 | P2 | Existing `_company_wide` guard (`BRANCH_RESTRICTED_AUTOMATION`) is effectively unreachable today because branch narrowing is not applied to `AUTOMATION.*` codes; it is a safety net, not a control |
| S-03 | P2 | Visibility for "company-wide HR" depends on the absence of a table row; a data change moves a user between tiers |
| S-04 | P3 | Rule `params` are free JSON up to 4 KB validated in application code only; the CHECK limits size, not shape |

Nothing in the audit suggests a cross-tenant read or write path; the evidence is the RLS and engine tests running as the real `hrms_app` role.
