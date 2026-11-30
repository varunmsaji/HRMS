# Existing capabilities inventory

Date: 29 Nov 2026. Branch `test` at `2cc4790`. Status labels: fully implemented, partial, duplicated, not implemented, needs verification.

Nothing here was inferred from a screen alone. Paths are the implementation.

## Employee lifecycle

| Capability | Status | Evidence | Can trigger an automation today? |
|---|---|---|---|
| Create employee | Fully implemented | `employee/service.py`, `POST` employees | No event bus. A later rule can subscribe only after a domain event is published. The create path does not call `notify` |
| Status and confirmation | Partial | `employee/models.py` status comment: confirmation is `PROBATION` to `ACTIVE` only. `employee/router.py` confirm endpoint. `service.py` around the confirmation slice: “no reminders, no manager-recommendation routing” | The date is stored (`probation_end_date`). Nothing fires when it approaches. Safe future trigger: read the column, notify. Do not auto-confirm |
| Onboarding case, documents, invite | Fully implemented as a workflow, not as a rule | `onboarding/service.py` `send_invite`, `notify` on submit (`ONBOARDING_SUBMITTED`) | Submit already notifies reviewers. “Start onboarding tasks” is the existing case, not a second task engine. **Needs verification:** whether onboarding has a task checklist beyond sections and documents. This audit did not find a separate task table |
| Contract expiry | Not implemented | No `contract_end` or `contract_expiry` on `employee/models.py` in this search | Cannot be automated until a date exists and is owned by the employee module |
| Exit | Partial | `employee.run_termination_access_sweep` hourly (`celery_app.py`). Ends login after last working day. Idempotent, company timezone via `business` date inside the task comment | The sweep is the automation. A checklist of clearance tasks was not found |
| Department or designation change | Fully implemented as assignment updates | `employee` assignment service | No notification hook found in the `notify(` call list |

## Attendance

| Capability | Status | Evidence | Automation note |
|---|---|---|---|
| Punch, including idempotency | Fully implemented | `attendance/service.py` punch idempotency key | Do not re-fire a rule per retried punch. Key off the attendance day, not the punch request |
| Daily calculation | Fully implemented | `attendance.run_daily_calculation` at 09:30 (`celery_app.py`, `DEC-TZ-07`) | Rules must read calculated days after this run, not reimplement grace, late, or weekly off |
| Stale recalculation | Fully implemented | `attendance.run_recalc_requests` every 5 minutes. Comment: the inline kick is at-most-once; Beat repairs a lost kick | A rule that reads a day can see a stale row for a few minutes. Say so in the template |
| Missing punch reminder | Fully implemented, not configurable per company beyond settings | `attendance/reminders.py` `PAY-006`. Email to the employee and to `ATTENDANCE.LOCK` holders, scoped. Once per period per business date via audit action `ATTENDANCE_INCOMPLETE_REMINDERS_SENT` | Reuse this detector. Do not count punches again |
| Digests | Fully implemented, company opt-out | `attendance/digests.py`, `digest_settings.py`, Beat Mon–Fri 11:00 and Monday 10:30. Master switch `ATTENDANCE_DIGESTS_ENABLED` | Keep. Link from the Centre. Do not duplicate |
| Pattern alerts | Partial | `GET /attendance/pattern-alerts`. Computed when the screen asks. Not a job, not a notification | The detector is the right input for “absent again and again” |
| Regularisation and overtime approval notices | Fully implemented as one-shot notifications | `notification/approvals.py` `notify_approval_change` | No age-based reminder |
| Shift swap notices | Fully implemented | `schedule_service.py` calls `notify` for swap requested and decided | Event already exists inside the service, not on a bus |
| Grace, holiday, weekly off | Fully implemented inside the attendance engine | Calculation and calendars. Not re-audited line by line here | Rules must not restate them |

## Leave

| Capability | Status | Evidence |
|---|---|---|
| Apply, approve, reject, cancel | Fully implemented | Leave service and router |
| Notify reviewer and employee | Fully implemented | `LEAVE_APPROVAL_REQUESTED`, `LEAVE_DECIDED` in `notification/types.py` |
| Accrual, comp-off, year-end | Fully implemented jobs | `leave/tasks.py`. Idempotent by design (module comments) |
| Balance shortfall notice | Fully implemented for calendar-change reconciliation | `leave/reconciliation.py` `notify` `LEAVE_BALANCE_SHORTFALL` |
| Reassign approver | API exists. **Needs verification** of a web screen | `leave/service.py` `reassign_approver`. Earlier parity notes said neither client exposes it. Not re-checked in the UI for this audit |
| Escalation by age | Not implemented | No Celery task mentions leave reminder or escalation |

An automation must not approve, reject, or reassign leave. It may notify. A human uses the existing decide endpoints.

## Overtime

Detection is part of attendance calculation. Approval notify is `OVERTIME_APPROVAL_REQUESTED` / `OVERTIME_DECIDED`. Comp-off credit is `leave.run_comp_off_credit_sweep` (hourly), which posts ledger credit from approved overtime. That job is compensation-adjacent. A configurable rule must not call it. It stays a system job.

## Payroll

| Capability | Status | Evidence |
|---|---|---|
| Pay run lifecycle and calculation | Fully implemented in `payroll/service.py` | Human steps: create, process, approve, finalise, mark paid |
| Payslip notification | Fully implemented | `notify` `PAYSLIP_AVAILABLE` on finalise, dedupe `PAYSLIP_AVAILABLE:{run_id}` |
| Missing input reminder | Not implemented as a job | Incomplete attendance is the nearest reminder (`reminders.py`), and it is about attendance lock, not payroll inputs such as a missing salary structure |
| Statutory filing reminder | Not implemented | Statutory rates exist as setup data. No filing calendar was found in this search |
| Celery payroll task | Not found | No `@celery_app.task` under `modules/payroll` |

Safe: remind a payroll admin that a period is open and inputs are missing, by reading existing payroll and attendance services. Forbidden: a rule that finalises a run, posts an adjustment, or changes a component.

## Notifications

| Channel | Status | Evidence |
|---|---|---|
| In-app | Fully implemented | `notification` table, `NotificationService.create_notification`, `dedupe_key` unique per recipient (`models.py`) |
| Push | Fully implemented, mobile | `notification.send_push`, `device_token`. Web has no device token |
| Email | Duplicated entry points, one outbox | Business mail goes through `email_outbox` (`platform/models.py`, sweep in `onboarding/tasks.py`). Some attendance mail is built in `attendance/email_templates.py` and sent by `EmailSender` inside the digest and reminder jobs. Those jobs use the audit row as the idempotency lock, not the outbox `message_id` |
| WhatsApp, SMS | Not implemented | No matches for WhatsApp, Twilio, or SMS under `apps/` |
| Preferences | Partial | Digest settings are the only company opt-out found (`attendance_digest_setting`). No per-user channel preference table was found in this pass |
| Catalogue | Fully implemented, code-owned | `notification/types.py` `REGISTRY`. A new type is a code change, not a row an admin inserts |

`notify()` rules that matter for a future engine (`producer.py`):

- Recipients are resolved on the server, never taken from the client body.
- The insert is a savepoint. A notification failure does not roll back the business change.
- It commits with the caller’s transaction.
- Metadata keys cannot contain biometric or secret fragments (`FORBIDDEN_METADATA_KEY_PARTS`).

## Background jobs

Infrastructure is Celery, broker configured in `celery_app.py`, Beat schedule in the same file. Redis is the broker assumption in the ops docs. **Needs verification:** this audit did not open the deployment compose file to quote the Redis URL. The code imports Celery and uses `crontab`.

There is no RQ. There is no second scheduler.

Documented job properties already in code:

- Company fan-out: a Beat task lists companies, then one task per company with `COMPANY_TASK_LIMITS` (`attendance/tasks.py` pattern).
- Idempotent sweeps: leave accrual, comp-off, termination, face cleanup, email sweep, digest (audit row per business date).
- Beat has no leader election (`reminders.py` cites `OPS-006`). Idempotency is mandatory because two Beats can fire.
- Heartbeat: `health.scheduler_heartbeat` every 60 seconds, checked by `python -m hrms.ops.job_health`.
- Email: `email_outbox.sweep` every 60 seconds. Claim is leased. Bodies blanked after send (`EmailOutbox` docstring).
- Worker tenant: `session_scope(company_id=...)` calls `set_rls_company_id` (`core/db/session.py`). A task that opens a session without a company id does not set RLS.

`celery_app.py` still says, in a comment above the schedule, that “Outbox sweep/Attendance lock are still unimplemented” relative to an old architecture doc. The email outbox sweep is in the schedule now. Attendance period lock is not a Beat task in the schedule that was read. The comment is stale on the outbox and still true for automatic period lock.

## UI

Web and mobile both have a notification inbox. Mobile also has push and one Approvals inbox that lists existing queues. Neither app has an automation screen. Settings has the digest page only (`apps/web/src/app/app/attendance-digests/page.tsx`).

## Working tree note

Uncommitted mobile files under `apps/mobile/lib/features/attendance/` (filters, export, drill-down) and `company_profile_screen.dart` are in progress and are not part of this design. They were not treated as released behaviour.
