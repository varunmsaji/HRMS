# 27 — Employee, import, and account invite

Interview depth for the people record. Attendance and leave ask this module "were they employed on this date, and where were they placed?" They do not invent their own answer.

## 1. Three different facts

| Fact | Table | What a change does |
|---|---|---|
| The person | `employee` | Identity, contact, status, `is_active`. Created as `PRE_JOINING`. Soft-deactivate sets `is_active=False`. That is an account lock, not an exit. |
| A spell at a legal entity | `employment` | Effective-dated. Status `ACTIVE` or `TERMINATED`. A rehire is a **new** row pointing at `previous_employment_id`. A terminated row is never reopened. Overlap is refused by the GiST exclusion `employment_no_overlap`. |
| Placement | `employee_assignment` | Branch, department, designation, grade, shift, reporting manager. Also effective-dated. Compensation, statutory profile, and bank account are the same shape: close the open row, insert the next one. |

`evaluate_employment_coverage` (`employee/coverage.py`, read in full) is the one function leave, attendance projection, and termination share. A date range is valid only when **every** day sits inside **one** spell. The joining day and the last working day count. A gap is `REHIRE_GAP` or `AFTER_LAST_WORKING_DAY` or `PRE_JOINING`. Back-to-back spells (last day D, next join D+1) cover every calendar date and are still `CROSS_EMPLOYMENT_SPELL`, because the range is not one employment.

## 2. Lifecycle you should be able to draw

1. `create_employee` checks the plan seat limit, then inserts `status=PRE_JOINING`. `POST /employees` takes an optional `employee_code`; left out, `number_series` allocates the next one not already in use. A chosen code is used once, leaving the sequence alone, unless `continue_from_employee_code` is set, which numbers later employees on from it. `PUT /employees/id-sequence` (`ORG.COMPANY.MANAGE`) sets the company's prefix and next number, and `GET .../id-sequence`, `/preview` and `/check` say what would be given out without using anything up (`id_sequence.py`). Each move of the sequence is audited as `EMPLOYEE_ID_SEQUENCE_CHANGED`. Onboarding and the mobile app never send a code, so they follow the sequence; an import with its own codes does not move it. An admin can change a code later with `PATCH /employees/{id}` (`EMPLOYEE.UPDATE`), which does not move it either. A code must be unique in the company ignoring case, because employees can sign in with it. Pay runs keep the code they were calculated with. Bulk import may pass `employee_code_override`. A collision is `DuplicateEmployeeCodeError`. Seat check: if the subscription cannot be resolved, creation is allowed (fail open on missing plan data). If a limit exists, `lock_company_seats` is held and active employees are counted inside the lock.
2. `create_employment` inserts an `ACTIVE` spell. If the person is still `PRE_JOINING`, their status becomes `PROBATION` (`EMPLOYEE_PROBATION_STARTED`). A rehire does **not** push an already-`ACTIVE` person back into probation. A past joining date queues an attendance recalc from that date (`EMPLOYMENT_CREATED`). A rehire of someone whose login was ended, and who is still `is_active`, restores company membership (`EMPLOYEE_ACCESS_RESTORED`). Roles were not deleted at termination, so they come back.
3. `confirm_employee` is the only `PROBATION` → `ACTIVE` path. `status` is not a field on the generic update. It takes `lock_employee_leave_dates` first so it cannot commit `ACTIVE` over a termination that is still in flight. Refused when status is not `PROBATION`, or when every employment has already ended. There is no auto-confirm, no letter, no manager recommendation.
4. `terminate_employment` is one-way. Last working day cannot precede joining. Leave after that day blocks the change (`EmploymentChangeConflictsWithLeaveError`), under the same leave-dates lock submit and approval take. It closes the open assignment, compensation, and statutory rows at the last working day **when** `effective_from` is on or before that day. A row that starts after the last working day is left open: closing it would make `effective_to < effective_from`, and the code refuses to invent a rule. It does **not** set `employee.status` to `EXITED`. The comment says that belongs to a future exit module. It queues a recalc from the day after the last working day.
5. Login ends the day **after** the last working day, in the company timezone. If that day is already in the past, `_end_access` runs now (membership inactive, this company's sessions and refresh tokens revoked). If the last day is today or later, the hourly `employee.run_termination_access_sweep` calls `enforce_elapsed_terminations`. Repeating it is a no-op. Deactivate (`is_active=False`) is separate: a rehire will not restore a deliberately deactivated person.

## 3. Why assignment versions jump by two

`_chained_version`: the closed row is bumped to `expected_version + 1`, and the new row is `+ 2`, not `1`. Restarting at 1 would let a stale `If-Match: 1` match the next row (an ABA problem). The first row in a chain starts at 1.

`create_assignment` rules an interviewer will poke:

* The date must fall inside an employment spell (`NoActiveEmploymentError` otherwise).
* The first assignment must send branch, department, and designation. Later ones carry forward any field you omit.
* `If-Match` is required once a current row exists. A stale version is 409, and that check wins over a date error so the loser is told to reload.
* You cannot name yourself as reporting manager. That id is what `REPORTEES` scope is built from, so it would widen your own visibility.
* A manager change takes `lock_reporting_hierarchy` before the cycle walk, so two concurrent writes cannot close a loop against a stale tree.
* `SHIFT_CHANGE` without a shift id (and without `clear_shift`) is rejected. A chosen shift must have a published version on the start date, or every later day would calculate as `CONFIG_ERROR`.
* The start date must be in an open attendance period. A start inside a closed period would rewrite finalized attendance.
* A manager change with pending leave, regularization, or overtime does not silently reassign those requests. The snapshotted approver stays. The API can require confirmation and returns the counts (`ManagerChangeRequiresConfirmationError`).

Data scope is resolved here, not in `core/rbac`. `core` may not import modules. `resolve_visible_employee_ids` returns `None` for `COMPANY` (no filter) and a set otherwise. `SELF` and `REPORTEES` are a union: a manager's own id is not inside their reportee set. `COMPANY` short-circuits.

## 4. Pay facts on the person

Compensation, statutory profile, and bank account use the same close-and-insert chain. Compensation currency must be the company's currency. Statutory: tax regime may change only once per India April–March financial year (`_fiscal_year`). The service does **not** check that a PF flag matches a PF number, or that the legal entity is registered. That is an open product question, stated in the class docstring. Bank account numbers and PAN/Aadhaar go through `PiiCryptoService`; list/read models return decrypted or masked values according to the schema helpers, and audit dicts mask them. Documents are sniffed by magic bytes, stored under a server-chosen object key, and downloaded by a presigned URL. The API does not stream the bytes back.

## 5. CSV import

`EmployeeImportService.create_batch` runs in the upload request. Limits: 5 MiB and `MAX_IMPORT_ROWS = 1000`. The header must match. The object key is `employee-imports/{company}/{batch}/import.csv`, never the client's filename. Storage is written before the batch row. The request then **commits** and restores the RLS setting, because the Celery task uses its own session and would otherwise miss an uncommitted row. If the broker is down, the batch is marked failed and the caller gets `ImportQueueUnavailableError`.

`process_batch` does not reimplement hiring. Each row calls `EmployeeService`, `EmploymentService`, `EmployeeAssignmentService`, and `EmployeeCompensationService`, so an imported person is validated the same way as a screen-created one. Org references resolve code-first, then case-insensitive name. Progress counters flush every 25 rows. The per-column mapping inside the worker was not read line by line ⚠️.

## 6. How they get a login

Creating an employee does not create a `user`. `AccountInviteService` does, in two funnels:

* `POST /employees/{id}/invite` — the person must be in scope, must not already have `user_id`, and must have `personal_email`. Role is the employee role. Onboarding activation can pass `send_email=False` and put the URL in its own welcome mail.
* `POST /users/invite` — a second admin or HR user, no employee row required.

Assignable roles only: `COMPANY_ADMIN`, `HR_ADMIN`, `REPORTING_MANAGER`, `BRANCH_MANAGER`, `EMPLOYEE`. HR and branch manager must name at least one live branch, unless they are also company admin. Any other role rejects a branch list.

The raw token is `secrets.token_urlsafe(32)`. Only the SHA-256 hex is stored. TTL is 7 days. Re-issuing revokes the previous live invite for that employee, or for that email when there is no employee. The link is returned to the admin even if the outbox write fails. The email goes to `email_outbox` in the same transaction (`queue_email_after_commit`). The table has **no RLS** (doc 26): a public caller has no tenant yet and looks the row up by hash, then `set_rls_company_id` from the row.

`accept` row-locks the invite. Every bad token is the same 404. If the email already has a user, the password is **verified** against that account (lockout included). The invite alone must not log someone into an existing account. A wrong password leaves the invite unaccepted. A new user is created with `email_verified_at` set, because receiving the link is the proof, and `is_primary=True`. An existing user gets a non-primary membership and is rejected if they are already in this company. The role is granted, branch access is re-checked at accept time (all named branches gone → the whole accept rolls back), `employee.user_id` is linked when the invite had an employee, and tokens are issued immediately.

Role replace (`PATCH /users/{id}/roles`) is a full replace. An empty list is refused. Changing your own roles is refused. A "last company admin" check is explicitly not built (`SelfRoleChangeNotAllowedError`'s docstring).

## 7. Answers that are easy to get wrong

* Employee status and employment status are different. Terminating an employment does not set `EXITED`.
* Deactivate is not terminate.
* Login survives the last working day and ends the next company-local day.
* Pending approvals stay with the manager who was snapshotted, not the new manager.
* Import and the screen share one write path.
* An invite link is not a password for an account that already exists.
