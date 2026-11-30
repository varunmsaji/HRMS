# Automation engine architecture

Date: 29 Nov 2026. This is a proposal. It is not implemented. It is constrained by the code audited in `CURRENT_ARCHITECTURE_AUDIT.md`.

## Goal

Company administrators enable versioned templates. The worker evaluates them. Actions go through `notify()` and the email outbox. The worker never recalculates attendance, never posts payroll, and never decides an approval.

## Pieces

### Templates (code, shipped with the API)

A template is a Python object, not a row an admin inserts. Same idea as `NotificationType` in `notification/types.py`: the catalogue is reviewed in code, the company only turns a copy on and sets parameters.

Each template declares:

- `code` (stable, for example `attendance.missing_punch`).
- Trigger kind: `schedule` or, later, `domain_event`.
- Parameter schema (Pydantic): integers with min and max, recipient role, time of day. No free text that is evaluated.
- `evaluate(session, company_id, params, now) -> list[Match]`.
- `act(session, match) -> ActionResult`.

`evaluate` may only call existing read services: attendance days, `PatternAlertService`, leave and overtime queries, `probation_end_date`. It must not copy their formulas.

### Company rules (data)

One row per company per enabled template instance. Parameters are JSON validated against that template’s schema on write. A rule stores the template code and the template version it was saved with. A code change that breaks parameters leaves the old rule disabled until an admin reviews it.

### Runner (Celery)

New task `automation.run_due`, Beat every 15 minutes, same fan-out as `attendance.run_incomplete_reminders`:

1. List active company ids (the helper those tasks already use).
2. One task per company, `session_scope(company_id=...)`.
3. Load enabled rules. Skip if this company’s local time is outside the rule’s window. Local time comes from the company profile timezone, the same source as `business_today` in the attendance tasks. Beat’s clock stays `app_timezone_default`.
4. For each rule, compute an idempotency key (below) and insert an execution row in the same transaction as the actions. If the key exists, skip.
5. Call `evaluate`, then `act`.

Do not register one crontab per rule.

### Event triggers (phase 2, not v1)

There is no domain-event table. Adding one is the reliable option:

- The business service inserts an outbox row in its own transaction (`company_id`, event code, entity id, payload of ids only).
- After commit, a sweeper (or the existing post-commit hook in `core/db/post_commit.py`) enqueues `automation.dispatch_event`.
- The handler loads rules for that event code and runs them.

Until that exists, “when leave is submitted” is already handled by `notify_approval_change`. Do not reimplement it. V1 templates are sweeps over state, which tolerate a missed tick the way accrual does.

A transactional outbox is justified for events because `notify()` today is in-process and a new subscriber cannot be added without editing the service. It is not required for the first four templates.

### Idempotency

Key shape: `{company_id}:{rule_id}:{template_code}:{subject_id}:{period}`.

Examples:

- Missing punch: employee id plus attendance date. One reminder per day, even if Beat fires twice and two workers overlap.
- Pending approval: application id plus the day bucket (day 3, day 7), so a reminder can repeat on a schedule without sending twice the same day.
- Probation: employee id plus `probation_end_date`. One campaign per date. If HR changes the date, the key changes and a new reminder is allowed.

Unique constraint on the key. Insert first, then act. Same pattern as `EmailOutbox.message_id` and `notification.dedupe_key`.

Beat has no leader election (`OPS-006`, cited in `reminders.py`). The unique key is the lock. A second insert gets a conflict and returns.

### Actions

| Action code | Implementation | Class |
|---|---|---|
| `notify_in_app` | `notify()` with a fixed `NotificationType` or one `AUTOMATION_NOTICE` type whose title is the template’s title, not admin HTML | Safe |
| `send_email` | `enqueue_email` / `EmailOutbox` with a code-owned template | Safe |
| `push` | Already follows the in-app row when a device token exists | Safe, mobile only |
| `notify_manager` | Resolve `reporting_manager_id` on the server, then `employee_user_id` | Safe |
| `notify_permission` | `scoped_permission_holder_user_ids` | Safe |
| `create_onboarding_case` | Call existing onboarding create. **Not in v1** | Needs authorisation. Can create a real case |
| `reassign_approver` | `LeaveService.reassign_approver` exists | Human approval only, and not in v1 |
| `confirm_employee` | `confirm_employee` | Never automatic |
| `finalise_pay_run` or any payroll write | Payroll service | Never automatic |
| `post_leave_ledger` | Leave ledger | Never automatic |

WhatsApp and SMS: no provider. Do not add an action code.

### Conditions

Not a general expression language. Each template exposes a few typed parameters:

- `consecutive_working_days` integer 2–10.
- `pending_days` integer 1–30.
- `lead_days` integer 1–90.
- `departments` optional list of ids, checked to belong to the company.
- Recipient: `employee`, `reporting_manager`, `permission:ATTENDANCE.LOCK`, and similar allowlisted roles.

AND of those parameters is enough. Nested OR and a field picker are phase 2, still on an allowlist, still parsed as JSON schema, never `eval` and never raw SQL from the client.

Empty manager: the match is recorded as skipped with reason `no_recipient`, not retried forever.

### Company isolation

The company task sets RLS before any read. Rule rows include `company_id`. Evaluate functions take `company_id` and pass it into existing services that already filter by tenant. A match for an employee outside the company’s scope cannot be produced if those services are used. Tests must try.

Branch-restricted HR: v1 rules are company-wide configuration, like bulk import (`employee_import/router.py` refuses branch-restricted callers). Evaluation still limits who is emailed by the same scope helpers notifications use. A branch HR does not author a rule in v1. Owner decision if that is too strict. See `RISKS_DEPENDENCIES_AND_DECISIONS.md`.

### Failure

- Action failure marks the execution `FAILED` and stores a short code, not a stack trace and not the email body.
- Retry: the next Beat tick may retry while `attempt < 3` and the idempotency key is the same row updated, not a second row. After 3, status `DEAD` and an in-app notice to users with `AUTOMATION.MANAGE` (new permission).
- Worker crash after insert and before commit: the transaction rolls back, the next tick tries again. Crash after commit: the key exists, no second send.
- Deleted employee: evaluate skips. Execution not created.

### What this does not do

- It does not replace `attendance.run_daily_calculation`, leave accrual, or the termination sweep.
- It does not let an admin write the subject line as a format string with arbitrary fields. Titles come from the template. Parameters may only fill numbers and names the server looked up.
- It does not run at “exactly 09:00” per company in v1. It runs on the 15-minute tick and treats a rule as due when the company’s local time has passed the configured time and today’s key is absent. That can be up to 15 minutes late. Say that in the UI.
