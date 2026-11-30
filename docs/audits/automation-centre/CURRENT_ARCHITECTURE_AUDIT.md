# Current architecture audit

Date: 29 Nov 2026. Question: does an automation framework already exist, and what would a Centre have to sit on?

## Inventory

| Component | Exists? | Where | What it does | Reusable? | Gap |
|---|---|---|---|---|---|
| Queue | Yes | `hrms/core/celery_app.py` | Celery app, Beat, queues | Yes. New tasks follow the same module task file and `run_task` | No generic “run this rule” task yet |
| Scheduler | Yes | `beat_schedule` in the same file | Fixed crontabs in `app_timezone_default`, `enable_utc=True` | Yes, as the clock. Company-local “09:00” is not what Beat fires | A rule’s local time must be evaluated inside the company task, not as a new crontab per company |
| In-app notify | Yes | `notification/producer.py` `notify` | Savepoint insert, dedupe key, server-side recipients | Yes. This is the action adapter | Types are a code registry. A template needs a type code added in code, or a single `AUTOMATION_MESSAGE` type with a constrained title |
| Push | Yes | `notification/tasks.py` `send_push` | After the in-app row | Yes, if `notify` already enqueues it. **Needs verification:** confirm `create_notification` always enqueues push. This audit read the task, not every call path |
| Email outbox | Yes | `platform/models.py` `EmailOutbox`, `onboarding/email_outbox.py`, `onboarding/tasks.py` | Transactional send, lease, retry, sweep | Yes for new mail | Digest and incomplete reminders do not all go through this outbox. Two patterns |
| Audit idempotency | Yes | `attendance/reminders.py`, `digests.py` | One audit row per company per business date, second run no-ops | Pattern to copy for scheduled rules | Not a general execution table |
| Domain events / outbox for business facts | No | Punch idempotency and face-deletion queue are local | No `domain_event` table | Do not pretend there is a bus | Event triggers need a small outbox or in-process publish after commit |
| Rule engine | No | — | — | — | Build |
| Workflow engine (states, human tasks) | No general one | Leave, overtime, regularisation, onboarding each have their own status machine | — | Call those services. Do not model a second approval state | — |
| Condition language | No | — | — | Allowlist only | — |
| Execution history for rules | No | Job logs and audit rows exist | Operators can see logs and some audit actions | Not an HR-facing history | New table |
| Prometheus | Yes | `core/observability/metrics.py` | HTTP, errors, operation duration, security events | Add counters beside these | No automation metrics yet |
| RLS | Yes | `set_rls_company_id` in `core/db/session.py` | `app.company_id` per transaction | Every new table needs a policy in a migration, matching existing tables | A worker that forgets `company_id` is the main risk |
| WhatsApp / SMS | No | Search of `apps/` | — | — | Out of scope until a provider exists |
| AI assistant in product | **Needs verification** | Handbook docs mention an AI module. This audit did not find a production rule-drafting endpoint | — | Do not block v1 on it | See the AI document |

## How a current “automation” is shaped

Take incomplete reminders (`attendance/reminders.py`):

1. Beat fires `attendance.run_incomplete_reminders` at 10:00 in the app timezone.
2. The task fans out one company task.
3. The company task opens a session with that company id (RLS).
4. It reads attendance periods and `INCOMPLETE` days from the attendance tables. It does not recompute the day.
5. It sends email through `EmailSender`.
6. It writes `ATTENDANCE_INCOMPLETE_REMINDERS_SENT` so a second Beat tick the same business date does nothing.

Digests add a company row (`attendance_digest_setting`) that can turn each kind off, plus a deployment flag that overrides them. That is the only admin-facing switch, and it is one page, not a catalogue.

Notifications for leave, overtime, regularisation, swaps, onboarding, payslips, and face enrollment are the other shape: the service method calls `notify()` before commit. There is no subscriber list. Adding a recipient means editing that service.

## What should be consolidated later, not in v1

- Attendance reminder and digest emails should eventually enqueue `EmailOutbox` so retries match the rest of mail. That is a behaviour change to working jobs. Do not do it inside the first Centre release. The Centre should call the outbox for its own messages.
- The stale comment in `celery_app.py` about an unimplemented outbox sweep should be corrected when someone next edits that file. Not part of this audit’s deliverable, and not a code change now.

## What must not be redesigned

- Attendance calculation, leave ledger, payroll calculation, and approval transitions stay in their modules.
- `notify()` recipient rules (company scope versus assigned branches, `scoped_permission_holder_user_ids`) stay the way recipients are chosen. A rule that says “HR” must call that helper, not store a list of user ids that goes stale.
- Beat stays one process with idempotent company tasks. Do not add a crontab row per company rule. Thousands of companies would make Beat’s schedule the database.

## Recommendation

Add a thin evaluator that Beat runs on a fixed tick (for example every 15 minutes, same style as the termination sweep). Each company task loads enabled rules whose schedule is due in that company’s timezone, evaluates allowlisted conditions by calling existing services, and performs allowlisted actions. Event-driven rules, in a later phase, write a row to an outbox in the same transaction as the business change and let a sweeper drain it. V1 can ship with the scheduler only, because the four proposed templates are all time-based reads of data that already exists.

This recommendation is a design. It has not been prototyped.
