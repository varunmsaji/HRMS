# Database architecture proposal

Date: 29 Nov 2026. Not a migration. Names are proposals. A later Alembic revision under `apps/api/alembic/` would be required, and that path is one a person must merge (`AGENTS.md`). This audit does not add that revision.

## What to reuse

| Existing | Use |
|---|---|
| `notification` | The in-app result. Do not copy its rows into an automation table |
| `notification.dedupe_key` | Still set by `notify()`, in addition to the execution key |
| `email_outbox` | The email result. Store its id on the action row |
| `audit_log` | Security-relevant changes to a rule (enable, disable, parameter change), via `AuditService` |
| `attendance_day`, leave, overtime, `employment.probation_end_date` | Read. Never copy the calculated payload into the automation schema |
| `attendance_digest_setting` | Stays the digest switch. Not folded into the rule table in v1 |

No existing table can store a company rule. Nothing in the schema search matched an automation or workflow definition table.

## Proposed tables

All of them have `company_id` except `automation_template`, which is code, not a table. Do not store templates in the database in v1. Shipping a template is a deploy, which is what you want for a thing that can email the whole company.

### `automation_rule`

Purpose: one enabled configuration of a code template for one company.

- `id`, `company_id`, `template_code`, `template_version`.
- `enabled` boolean.
- `params` JSONB, validated in the API, not by a database check beyond size.
- `created_by`, `updated_by`, timestamps, `version` integer for optimistic lock (`If-Match`), matching other modules.
- Unique `(company_id, template_code)` in v1 so a company cannot enable two missing-punch rules and double-send. Phase 2 can drop this if multiple instances are required.

Indexes: `(company_id, enabled)`.

RLS: `company_id = current_setting('app.company_id')::uuid`, same pattern as other tenant tables. The migration must follow the existing RLS style in this repo. This audit did not paste a policy from a specific migration. The implementer must copy a current table’s policy, not invent a weaker one.

Retention: keep while the company exists.

Audit: enable, disable, and param changes through `AuditService`, before and after, without the full employee population.

### `automation_execution`

Purpose: one attempt to apply a rule to one subject in one period.

- `id`, `company_id`, `rule_id`.
- `idempotency_key` unique.
- `subject_type`, `subject_id` (employee, leave application, and so on). No snapshot of the employee’s pay or address.
- `status`: `SUCCEEDED`, `FAILED`, `SKIPPED`, `DEAD`.
- `skip_reason` or `failure_code` short text.
- `attempt` integer.
- `started_at`, `finished_at`.
- `trigger`: `schedule` and the business date in the company zone.

Indexes: unique `idempotency_key`. `(company_id, started_at desc)` for the history screen. `(rule_id, status)`.

RLS: same as the rule.

Retention: 180 days, then delete or detach. The recommendation is 180 days because the rows contain who was absent or on probation. That number is a proposal, not a legal conclusion. Owner decision D2.

Do not store evaluated condition dumps that include salary or documents. A short structured trace is enough: `{ "template": "...", "threshold": 3, "matched": true }`.

### `automation_action_execution`

Purpose: one channel attempt inside an execution.

- `execution_id`, `company_id`, `action_code` (`notify_in_app`, `send_email`).
- `status`, `failure_code`.
- `notification_id` nullable, `email_outbox_id` nullable.
- No recipient email address copied here if the outbox already has it. Storing the address again widens the leak if history is exported.

RLS: same. Cascade delete with the execution when retention runs, inside the company.

### Not in v1

- `automation_schedule` as its own table. The schedule is `params.local_time` on the rule. A table is justified only when one rule has many windows.
- `automation_event_outbox`. Add with phase 2 event triggers. Columns would be `company_id`, `event_code`, `entity_type`, `entity_id`, `created_at`, `processed_at`. Payload is ids only. Unique `(company_id, event_code, entity_id, business_version)` to absorb a retried request.
- `automation_approval`. Not until a human-approval action exists. Reuse the leave and overtime tables for approvals. Do not create a parallel approval queue.
- `automation_rule_version` as a history table. `audit_log` covers v1. A version table is justified if HR must roll back parameters without reading audit JSON.

## Worker access

Company tasks call `set_rls_company_id` through `session_scope`. Policies must allow the application role used by workers, which is the same role the API uses today. A superuser bypass in a one-off script is how cross-tenant bugs happen. The runner must not use a bypass role.

## Migration risk

New tables only. No change to `attendance_day`, `notification`, or `email_outbox` columns in v1. Adding a notification type is a code registry change, not a migration, which `types.py` already documents.
