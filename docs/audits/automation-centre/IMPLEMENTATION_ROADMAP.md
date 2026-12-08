# Implementation roadmap

Date: 29 Nov 2026. Estimates are for one engineer who knows this repo. They exclude device QA, code review wait, and the owner decisions. No work starts until those decisions and an explicit approval to implement.

The migration lives under `apps/api/alembic/`. `AGENTS.md` says a person merges that pull request. The agent must not merge it.

## Phase 1 — smallest production release (18 to 25 days)

Objective: a company can enable four notify-only templates and see whether they ran.

Scope: the engine in `AUTOMATION_ENGINE_ARCHITECTURE.md`, the four templates in `PREBUILT_AUTOMATION_TEMPLATES.md` marked V1, the web screens in `AUTOMATION_CENTRE_UI_UX_PLAN.md`. No event bus, no AI, no mobile screens, no payroll writes, no approval actions.

Backend:

- Module `hrms.modules.automation` (registry, service, runner task).
- Beat entry `automation.run_due` every 15 minutes, per-company fan-out, `session_scope(company_id=...)`.
- Templates call existing reads: incomplete days, pattern service, pending leave / overtime / regularisation queries, `probation_end_date`.
- Actions call `notify()` and `enqueue_email` with stable keys.
- New permission codes, company scope, branch-restricted callers refused (unless D3 changes).
- Notification type entries in `types.py`. Code change, not a migration.

Database:

- `automation_rule`, `automation_execution`, `automation_action_execution` as in `DATABASE_ARCHITECTURE_PROPOSAL.md`.
- RLS copied from a current tenant table. Test with the RLS harness.

Web:

- Nav item, dashboard, template form from `param_schema`, history, retry, dry-run test.
- Link to the existing digest settings. Do not move that switch.

Mobile: none. Employees receive the existing push when they have a device token.

Dependencies: decisions D1, D3, and D5. D4 (AI) is not required. D2 (retention) can default to 180 days and be changed later if the owner objects before build.

Security: the tests in `TESTING_STRATEGY.md` under integration, including cross-company and the worker role. Read `deliver_due` before copying the email sweep’s session pattern (D6).

Tests: the unit and integration list. A person clicks through on a staging company before any release. CI does not do that (`AGENTS.md`).

Documentation: short operator note on the 15-minute tick and the company timezone, next to the existing scheduler docs. Not a new handbook chapter in phase 1 unless the owner wants one.

Risks: double-send with `attendance.run_incomplete_reminders` (D1). Template version drift. Task duration on a large company, watched in logs, not load-tested here.

Acceptance:

- Each of the four staging scenarios in `TESTING_STRATEGY.md` passes once.
- A second tick does not send again.
- Company B cannot read company A’s rules or executions.
- Turning a rule off stops new sends.
- Probation run does not change employee status.
- Pending-leave run does not change leave status.
- No new dependency in `pyproject` or `package.json`.

## Phase 2 — more notify-only templates (12 to 18 days)

Objective: late arrival, low leave balance, leave return, payroll preparation reminder, missing salary-structure reminder, birthday to HR only. Still no business writes.

Backend: new template classes and any read method that does not already exist. If a read does not exist, add it on the owning module, not inside the runner as a copied formula.

Database: only if the unique `(company_id, template_code)` constraint is dropped so a company can have two instances. That is optional and needs D3’s branch story. Otherwise no migration.

Web: the same form renderer. New cards. A deterministic warning if missing-punch and correction-reminder would both email the employee. No model.

Mobile: still none.

Acceptance: each new template has the same idempotency and RLS tests. Payroll templates’ bodies contain no amounts. Birthday does not default to all employees.

Event outbox is not phase 2 unless a template truly cannot be a sweep. Leave-submitted notices already exist. Do not add a bus to duplicate them.

## Phase 3 — mobile read and optional AI draft (8 to 12 days, plus an AI review)

Objective: a manager or HR admin can see failures on the phone. An optional draft fills the form and cannot enable the rule.

Mobile: `GET` rules, executions, stats. No `PUT`. Settings entry gated by `AUTOMATION.VIEW`.

AI: only after the owner accepts the provider and the data boundary in `AI_ASSISTED_AUTOMATION_ASSESSMENT.md`. Default off. Validation is the same Pydantic model.

Human actions (reassign approver, start onboarding) stay out until a separate design shows the existing service being called from a button a person presses, with that service’s current permission checks. They are not phase 3 by default.

## Explicitly later, not scheduled

- Contract expiry, training, exit checklists: blocked on product data that does not exist.
- Automatic confirm, approve, or pay: not on the roadmap.
- WhatsApp or SMS: no provider.
- One crontab per company or per rule: rejected. The tick plus a local-time predicate stays.

## Suggested order of work inside phase 1

1. Schema, RLS, empty module, permissions, one no-op rule.
2. Execution and idempotency with a fake template that only writes the execution row.
3. Probation template (simplest read) end to end, including the web form.
4. Missing punch, after D1, including the double-send test.
5. Absence pattern.
6. Pending approvals across three modules.
7. History, retry, stats, staging pass.
