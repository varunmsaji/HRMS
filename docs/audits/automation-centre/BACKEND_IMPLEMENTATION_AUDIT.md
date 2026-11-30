# Backend implementation audit

Source: `apps/api/src/hrms/modules/automation/` (`templates.py`, `catalogue.py`, `engine.py`, `service.py`, `router.py`, `tasks.py`, `lookups.py`, `schemas.py`, `models.py`, `permissions.py`) at `601b239`. Evidence is code reading plus the CI run on that commit; nothing was executed against a database during this audit.

## A. Template registry

| Question | Finding |
|---|---|
| Where defined | Four classes in `catalogue.py`, registered at import through `register_template` into `TEMPLATES` (`templates.py`); `tasks.py` and `service.py` import the catalogue so they are always registered |
| Code-owned, versioned, stable id | Yes: `code` (`MISSING_PUNCH`, `ABSENCE_PATTERN`, `PENDING_APPROVAL`, `PROBATION_ENDING`), integer `version` ClassVar. A duplicate code with a different class is refused |
| Parameter schema validated | Yes: Pydantic models with `extra="forbid"`, ranges, and cross-field validators ("choose someone to notify", "choose a kind of request"). The JSON schema is served to the form |
| Invalid parameters rejected | On save, on dry run (same function), and with `INVALID_PARAMETERS` and per-field details |
| Old rule configs after a template change | **Not handled (F-03).** `automation_rule.template_version` is written at creation and never read. The idempotency key includes the template's current version, so a version bump re-keys the day's sweep and every subject key, and the same notifications can go out again that day. The original design said the rule would be disabled and audited on a mismatch; that is not implemented |
| Unknown or retired template | Engine counts `unknown_template` and skips; the API 404s on a code that is not registered. The stored rule stays enabled and nothing is shown to the administrator (F-04) |

## B. Rule management

Create (disabled), update, enable, disable exist. One rule per template per company (`UNIQUE (company_id, template_code)`). Updates need `If-Match`; a stale version returns 409 `VERSION_CONFLICT`; a concurrent create loses on the unique key and returns the same code. `_lock_rule` takes `FOR UPDATE`. Every create, update, enable, disable and retry is written to the audit log with the parameters, never the people. There are no configuration snapshots beyond the audit rows (`before`/`after`) and the `version` counter. Permission checks: `AUTOMATION.MANAGE` for writes, `AUTOMATION.VIEW` for reads, plus the visibility tier. Tests: `test_rule_lifecycle_is_versioned_validated_and_audited`, `test_view_only_user_can_read_but_never_change`, `test_a_user_without_the_permission_is_refused_everywhere`, `test_companies_cannot_see_or_touch_each_others_rules_and_history`.

## C. Trigger and evaluation engine

| Behaviour | Finding | Test |
|---|---|---|
| Scheduled execution | Beat `automation-run-due`, crontab `*/15`, fan-out `dispatch_per_company` to `automation.run_company` per ACTIVE or TRIAL company | `test_tasks.py` (5; no real Beat) |
| Per-company execution | Yes; each database step runs in `session_scope(company_id)` as the runtime role, no bypass role | engine tests as `hrms_app` |
| Company timezone, business date | `local_now = now.astimezone(zone)`, `business_date = local_now.date()`, due when local time has passed the rule's `local_time` | two tests |
| Several rules independently | Per rule sweep keys, each with its own `local_time`; one rule's exception is caught and counted (`rule_error`) and the loop continues | `test_independent_rules_run_on_their_own_schedules...`, `test_a_failing_rule_does_not_block_a_healthy_one...` |
| Missed tick recovery | A rule is considered at every tick after its time, so a missed tick is recovered at the next one the same business date. A sweep abandoned mid-run is retaken after the 20-minute lease (max 3 attempts) | lease test |
| Disabled rules | Not selected (`WHERE enabled`) | `test_a_disabled_rule_does_nothing` |
| Invalid company timezone | Skipped with a visible `SKIPPED` marker per rule per UTC day (D4); no UTC fallback in the run path | five engine tests, one API test |
| Fan-out and limits | Per-company task limits 1500 s soft and 1800 s hard; at most 2000 subjects per sweep (a rule matching more fails closed and sends nothing); dry run capped at 50 | tests for cap |

Gap F-12: the lease (1200 s) is shorter than the hard limit (1800 s), so a sweep that is merely slow can be taken over by the next tick; delivery is claimed per subject so no duplicate message results, but work is duplicated. `automation.run_company` is not `acks_late`: a worker killed mid-task loses the task until the next 15-minute tick.

## D. Condition evaluation and reuse of business logic

| Template | What it reads | New business logic? |
|---|---|---|
| Missing punch | the stored `attendance_day.attendance_status = 'INCOMPLETE'` (written by the attendance engine) for unlocked days in the lookback window, active employees | none (no recomputation of punches, grace or lateness) |
| Absence | `PatternAlertService.alerts` (the same service behind the attendance pattern alerts); kinds `frequent_absence`, optionally `repeat_absent_weekday` | none; thresholds are product-wide settings |
| Pending approval | the three request tables' stored `status`, `approval_stage`, age column; reviewers from `notification.approvals._stage_reviewers` | one new rule: age in whole company-local days against `min_age_days` |
| Probation | `employee.status = 'PROBATION'`, `employment.probation_end_date` | a date-window predicate only |

Nothing duplicates lateness, grace, leave-approval or overtime-approval formulas. Coupling risk: the pending template imports a private helper.

## E. Action execution

Only `notify_in_app` exists (CHECK constraint on `automation_action_execution.action_code`; test `test_email_is_not_an_accepted_action`). The notification type is one per template (`AUTOMATION_*`). Recipients are resolved on the server from business data (employee login, reporting manager, stage reviewers, permission holders); rule parameters cannot carry user ids (`extra="forbid"`; the published API shape has no recipient field: `test_the_published_api_shape_has_no_email_or_channel_field`). `notify` is called inside the subject's transaction with a per-recipient dedupe key `AUTO:<execution key>`; because `notify` swallows its own failures, success is read back from the `notification` rows. The existing push follow-on is reused (`_queue_push` after commit when `PUSH_PROVIDER` is not `disabled`); there is **no automation-specific push test** and push has never been run against FCM. No template writes: templates run in a read-only transaction (Postgres enforces it) and `test_a_template_cannot_write_during_dry_run_or_a_real_run` proves it. No approval, rejection, confirmation, reassignment or payroll change is reachable. **Email is not implemented or exposed.**

## Template behaviour matrices

### 1. Missing punch (`MISSING_PUNCH`)

| Behaviour | Result | Evidence |
|---|---|---|
| Reuses the incomplete-day detector | Reads the stored `INCOMPLETE` status; does not recompute | code |
| Existing 10:00 reminder job unchanged | Yes; no diff to the attendance reminder code | `git diff` of the automation commits |
| No duplicate e-mail | Adds none; the existing e-mail and the new in-app note can both reach an employee (documented in the card text) | `test_missing_punch_tells_the_employee_and_manager_and_queues_no_email` |
| Recipients | Employee (own login) and/or reporting manager at the business date; at least one must be chosen | tests |
| Duplicates | One note per employee per day; one per manager per day; the same missing day is repeated daily while inside `lookback_days` (F-11) | idempotency tests |
| Company timezone and date | Window is business date minus N days to yesterday (today excluded) | code |
| Edge cases not tested | inactive or terminated employee (excluded by SQL, untested), locked day, employee without login | gap |

### 2. Repeated absence (`ABSENCE_PATTERN`)

| Behaviour | Result |
|---|---|
| Reuses `PatternAlertService` read-only | Yes |
| "Consecutive" absence | Not implemented; the service counts absences in a window (recorded decision, "repeated absence") |
| Working days, holidays, weekly off, approved leave | Inherited from `AttendanceSummaryService` rules; never tested through this template |
| Employee status | Inherited from the dashboard population; not tested here |
| Duplicates | One note per manager per ISO week (`period = _week`) |
| Recipients | Reporting manager only; employees with no manager are dropped silently (F-07) |
| Tests | `test_absence_pattern_goes_to_the_manager_once_a_week`, `..._can_include_the_same_weekday_habit` |

### 3. Pending approval (`PENDING_APPROVAL`)

| Behaviour | Leave | Overtime | Regularisation |
|---|---|---|---|
| Pending status used | `SUBMITTED` | `PENDING` | `SUBMITTED` |
| Age column | `submitted_at` | `created_at` | `submitted_at` |
| Reviewer resolution | current stage via `_stage_reviewers` | same | same |
| Decided requests excluded | yes (status filter) | yes | yes |
| Reminder changes the request | no (verified by comparing statuses) | no | no |
| Retry duplicates | none (execution key plus notification dedupe) | none | none |
| Link | `/app/leave-applications/<id>` | `/app/overtime/<id>` | `/app/regularizations/<id>` |

Reassigned approver: the reviewer is resolved at run time, so a reassignment is honoured at the next sweep, but the key is request plus ISO week, so the new approver is not told in the same week (F-06). The requester is excluded as a reviewer. The reminder is marked read when the request is decided (`settle`). Tests: `test_pending_approvals_remind_the_current_reviewer_and_change_nothing`, `test_kinds_can_be_switched_off`, `test_the_reminder_is_marked_read_when_the_request_is_decided`.

### 4. Probation ending (`PROBATION_ENDING`)

| Behaviour | Result | Evidence |
|---|---|---|
| Uses `probation_end_date` | Yes, from `employment` | code |
| Lead time | `lead_days` 1 to 90; plus a 30-day "has passed" window; older dates ignored | `test_probation_reminders_go_to_the_manager_and_confirmers_once` |
| Missing date | `IS NOT NULL` excludes it silently | untested |
| Inactive employees | `is_active`, not deleted, joined, not past `last_working_day` | untested |
| Changed date | New period string, so a fresh reminder | `test_a_changed_probation_date_gets_a_fresh_reminder` |
| Recipients | reporting manager plus all `EMPLOYEE.CONFIRM` holders, minus the employee | tests |
| **Recipient scoping** | **Defect F-01**: confirm holders include branch-limited HR for other branches | code |
| Confirms the employee | never | code and tests |
| Deep link | web: `/app/employees/<id>` exists; mobile: falls back to `/app/employees` | CI mobile test |

## Reuse and compatibility of shared code

The two automation commits touch these non-automation source files only: `entrypoints/worker.py` (one import), `core/celery_app.py` (two Beat entries), `core/task_policy.py` (three classified tasks), `app.py` (router mount), `notification/types.py` (four types), `notification/approvals.py` (the reminder type added to an existing `settle()` call), `organisation/service.py` (`register_company` grants), `seed/bootstrap.py`, `nav-items.ts`, `app_notification.dart`. Attendance, leave, payroll, employee, email outbox, digest and termination-sweep modules are not modified by these commits. Their existing tests pass in the same CI run.
