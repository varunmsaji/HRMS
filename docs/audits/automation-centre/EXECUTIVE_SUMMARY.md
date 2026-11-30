# HRMS Automation Centre — executive summary

Date: 29 Nov 2026. Repository root: `/media/varun/varun29/work/staff-spectrum/HRMS`. Branch: `test` at `2cc4790`. This is a planning audit. No application code, migration, job, or dependency was changed.

The working tree already contains unrelated uncommitted work (shift labels and concurrency, mobile attendance filters and company profile, seed SQL, and other audit docs). That work was not edited.

## What already exists

The product already automates several HR jobs, each as its own Celery task with its own rules:

- Daily attendance calculation, stale-day recalculation, incomplete-day email reminders, manager daily digest, HR weekly digest (`apps/api/src/hrms/core/celery_app.py` `beat_schedule`, `apps/api/src/hrms/modules/attendance/tasks.py`).
- Leave accrual, comp-off credit and expiry, year-end carry (`leave/tasks.py`).
- Termination access sweep (`employee/tasks.py`).
- In-app notifications with a dedupe key, written in the same transaction as the business change (`notification/producer.py` `notify`). Push is a follow-on Celery task (`notification/tasks.py`).
- A transactional email outbox with an immediate send and a one-minute sweep (`platform/models.py` `EmailOutbox`, `onboarding/tasks.py` `email_outbox.sweep`).
- On-demand attendance pattern alerts (repeat late, frequent absence, missing punches, same weekday). They are a read API, not a scheduled message (`attendance/router.py` `get_attendance_pattern_alerts`).

There is no table, service, or screen where a company turns on “when X, if Y, do Z”. Each behaviour is hardcoded and deployed with the API.

## What is missing

A company cannot add, edit, schedule, or watch an automation. There is no execution history for a configurable rule. Pending approvals notify once, when they are submitted, and are not reminded or escalated by age. Probation end is stored and explicitly is not a reminder (`employee/models.py` comment on `probation_end_date`). No contract-expiry column was found on the employee module. There is no WhatsApp or SMS provider.

## What to reuse

Celery Beat and the per-company fan-out, `notify()` (in-app and the push it already triggers), the email outbox, the attendance engine and pattern-alert service as read-only inputs, the existing approval services (do not approve from the engine), RLS via `set_rls_company_id`, the audit log, and Prometheus counters in `core/observability/metrics.py`.

## Recommended shape

One company-owned rule points at a versioned system template. A template declares an allowlisted trigger, allowlisted condition fields, and allowlisted actions. A Beat sweep evaluates due rules inside that company’s RLS context. Actions call `notify()` or the email outbox. They do not recalculate attendance, post leave ledger rows, or change pay.

The first release is not a free-form builder. It is a library of a few templates the company can enable, with thresholds, recipients, and a history of runs.

## First production release

Four templates, web only:

1. Missing-punch reminder, wrapping the detector incomplete days already uses.
2. Consecutive-absence alert, wrapping `PatternAlertService` rather than a new absence counter.
3. Pending approval reminder (leave, overtime, attendance correction) after N days, notify only.
4. Probation completion reminder from `probation_end_date`, notify only. Confirmation stays a human action (`EmployeeService.confirm_employee`).

Digest on/off that already exists stays where it is. The Centre links to it. It does not grow a second switch.

## Effort (one engineer who knows this repo)

| Phase | Days |
|---|---|
| 1. Engine, RLS, four templates, web library and history | 18 to 25 |
| 2. More notify-only templates, still allowlisted. Optional second rule per template | 12 to 18 |
| 3. Mobile history and pending human actions. AI draft, off by default | 8 to 12, plus a separate AI review |

Estimates exclude device QA and review. They assume no payroll mutation and no new notification channel.

## Decisions the owner must make

Listed in `RISKS_DEPENDENCIES_AND_DECISIONS.md`. Phase 1 should wait for three of them: whether the missing-punch template may send a second message on top of the existing 10:00 email (D1), whether only company-wide administrators may author a rule (D3), and whether each template gets its own notification type (D5). Whether AI may draft a rule (D4) blocks only the later AI slice. None of those are assumed here.

## Documents

The other files in this directory are the evidence, the engine design, the template catalogue, the schema and API proposals, security, reliability, UI, AI limits, tests, the roadmap, and the open decisions.
