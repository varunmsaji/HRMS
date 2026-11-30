# Security and tenant isolation

Date: 29 Nov 2026.

## How isolation works today

HTTP requests set the tenant, and services take `company_id` from `TenantContext`. Postgres RLS uses `app.company_id`, set by `set_rls_company_id` (`core/db/session.py`) for the transaction. Background tasks that handle one company pass `company_id` into `session_scope`. Tasks that fan out start from a list of company ids and then do that per company (`attendance/tasks.py` pattern).

`notify()` inserts with the caller’s `company_id` and only user ids it looked up in that company (`employee_user_id` SQL includes `company_id`).

The email outbox stores `company_id` on the row. The sweep delivers by message id. **Needs verification:** whether `deliver_message` re-sets RLS before reading the row. If the sweep uses a role that bypasses RLS, a bug in the message id lookup is the only isolation. The implementer must read `deliver_due` before the automation worker copies that pattern. Do not assume. This is the main unresolved security question.

## Rules for the new module

1. Every table has `company_id` and an RLS policy copied from a current tenant table, including the worker role.
2. The runner never opens a session with `company_id=None` for rule evaluation.
3. Handlers never accept `company_id` from the body. It comes from the tenant.
4. Cross-company ids in params are 422, not silently dropped.
5. Execution reads that join employee or leave must go through services that already apply scope, or through SQL that includes `company_id` and relies on RLS. Both. Defence in depth is how the rest of the API is written.
6. Test and list endpoints cap rows so they are not an export of the directory.
7. Audit enable, disable, param change, and retry with actor user id.
8. Notification metadata follows `FORBIDDEN_METADATA_KEY_PARTS`.
9. No superuser session in the Beat task.

## Who may configure

Proposed: company-wide `AUTOMATION.MANAGE` only. Same stance as bulk import, which refuses branch-restricted access because the action is not limited to one branch (`employee_import/router.py`). A rule that emails every incomplete employee is company-wide even if a branch filter is later added.

Employees and reporting managers do not see the Centre. They only see the resulting notification, which is already how payslip and leave notices work.

Platform operators do not get a screen to edit a tenant’s rules. The platform console stays separate (`apps/web/src/app/platform/`).

## Recipient scope

Even a company-wide rule must not email a branch-restricted HR user about an employee outside their branches. `scoped_permission_holder_user_ids` is the existing function. Use it. A raw “all users with LEAVE.APPROVE” query would repeat a bug that function was written to avoid.

## What a bad rule can do

In v1, the worst case is a message storm. Caps:

- One rule instance per template per company.
- One execution per subject per period.
- Test returns at most 50 names.
- Three attempts, then dead.
- Body text is not admin-authored. That removes stored HTML injection into email.

A later builder that lets HR type the message body must escape it and forbid links other than the server-built `action_url`. That is a phase 2 threat, not a v1 threat, if v1 keeps template copy.

## Worker crash and retries

Retrying `act` is safe only because the idempotency key and `notification.dedupe_key` and `email_outbox.message_id` are stable. If a new code path sends mail without those keys, a retry double-sends. Code review checklist item, and an integration test.

## Logging

Do not log the full recipient list at info level for every employee every day. Log counts and the rule id. The execution table is the place HR looks. Application logs already have a redaction path (`safe_log`). Use it.

## Unresolved

- Email sweep RLS, as above.
- Whether the application database role is `NOBYPASSRLS`. This audit did not open the role definition. The migration must set the policy for the role the worker uses, and a test must connect as that role and prove company A cannot see company B’s rules. Existing RLS tests (`apps/api/tests/security/test_rls_harness.py`) are the harness to copy.
