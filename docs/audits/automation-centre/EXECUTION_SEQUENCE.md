# Automation Centre — Phase 1 execution sequence

Date: 29 Nov 2026. Status: plan approved; G0 and G1 complete (results in the "Gate results" section). Templates and UI have not been started.
Approved decisions: **no email action in Phase 1** (not built, not disabled, not exposed in UI or API), D1 (no duplicate missing-punch email), D2 (180 days), D3 (company-wide admins only), D4 (no AI), D5 (one notification type per template).

## Ground rules (from the approval and `AGENTS.md`)

- Work only in `/media/varun/varun29/work/staff-spectrum/HRMS` on branch `test`. The session folder `varun28` is a stale mount.
- 50 files are already modified and uncommitted (attendance schedule, organisation, mobile). They are not mine. I will not touch, stage, revert or format them. I will list my own files by name at every gate so they can be told apart.
- No `git add`, no commit, no push, no VPS, no production migration, no new dependency.
- The Alembic revision is a person-merge path (`apps/api/alembic/`). I write it and run it only against a local/throwaway database.
- Existing hardcoded jobs, the digest settings page, and the `email_outbox` code are not edited. The only existing files I expect to touch are listed under "Existing files touched".

## Facts checked in the code that shape the plan

1. **RLS pattern** to copy: `20261125090000_attendance_digest_setting.py`: `ENABLE` + `FORCE ROW LEVEL SECURITY`, policy `tenant_isolation USING (company_id = current_setting('app.company_id', true)::uuid)`, `GRANT … TO hrms_app`. Latest revision is `20261125090000`, so mine chains from it.
2. **`email_outbox` has no row-level security.** The migration defines no policy, and `_claim_batch` / `deliver_due` open a plain session with no company set. Delivery therefore works without a tenant context, but the tenant boundary is only whatever the enqueuer wrote into `company_id`. This is the mandatory item 5 check. It is Gate 0 below, and the email action stays off until it passes.
3. **`notify()`** runs in the caller's transaction inside a SAVEPOINT and swallows failures. It returns a count, not ids. The `notification` row's unique `dedupe_key` gives a second idempotency layer. The notification id for `automation_action_execution` must be looked up by `dedupe_key`.
4. **Beat has no leader election**, and the task policy test (`tests/unit/core/test_task_retry_policy.py`) fails for any task not classified in `IDEMPOTENT_TASK_OPTIONS` or `NO_RETRY_TASKS`. My tasks send messages, so they go in `NO_RETRY_TASKS` with a reason. Retry is handled by my own state machine, not Celery.
5. Digest settings page is `apps/web/src/app/app/attendance-digests/page.tsx`, with its client in `src/lib/attendance/digest-settings.ts` and nav in `components/layout/nav-items.ts`. These are the templates for the web work.

## Migration plan

One revision `20261126090000_automation_centre.py`, `down_revision = "20261125090000"`. Additive only.

| Table | Key points |
|---|---|
| `automation_rule` | PK `id`; `company_id` FK; `template_code`; `template_version`; `enabled` default **false**; `params` JSONB with a size CHECK (≤ 4 KB); `version` int for `If-Match`; `created_by`/`updated_by` FK `user` ON DELETE SET NULL; `UNIQUE (company_id, template_code)`; index `(company_id, enabled)` |
| `automation_execution` | PK `id`; `company_id`; `rule_id` FK (RESTRICT); `idempotency_key` **UNIQUE**; `subject_type`, `subject_id`; `status` CHECK in `PENDING, RUNNING, SUCCEEDED, PARTIAL, FAILED, SKIPPED, DEAD`; `attempt` int CHECK ≥ 0; `lease_token`, `locked_until` (concurrency lease); `skip_reason`/`failure_code` (short codes, no free text); `trace` JSONB size-capped; `business_date`; timestamps; index `(company_id, started_at DESC)`, `(rule_id, status)`, partial `(locked_until) WHERE status='RUNNING'` |
| `automation_action_execution` | PK `id`; `company_id`; `execution_id` FK ON DELETE CASCADE; `action_code` CHECK = `notify_in_app` only; `status` CHECK `PENDING, SUCCEEDED, FAILED, SKIPPED`; `UNIQUE (execution_id, action_code)`; `notification_id` nullable (no `email_outbox_id` column); `failure_code` |

- RLS identical to the digest migration on all three. `SET LOCAL lock_timeout = '5s'`, `IF NOT EXISTS`.
- Permission seed: `AUTOMATION.VIEW` and `AUTOMATION.MANAGE`, granted by a data step in the same revision to the company-admin default role only, following how `20261029090000_hr_admin_calendar_grants.py` seeds grants. **Not** granted to HR branch roles. I will copy the exact seeding style from that file at implementation time. If permissions are code-registered rather than seeded, the revision only inserts grants.
- Retention: a daily task deletes `automation_execution` rows older than 180 days per company, inside that company's RLS session. Cascade removes action rows.
- **Downgrade:** `DROP TABLE` the three tables in reverse order and delete the two permission rows and their grants. Data in them is lost, which is acceptable because they hold only history and rule config.
- Verification: apply on a throwaway Postgres (compose DB or a fresh container), run `upgrade`, `downgrade`, `upgrade` again, confirm RLS blocks a cross-company select as `hrms_app`. Production is never touched.

## Backend order (module `hrms.modules.automation`)

Each step has its own tests and ends in a green gate.

**B1. Schema and models.** Migration, SQLAlchemy models, repository. No behaviour.
**B2. Template registry.** Code-only `AutomationTemplate` base: `code`, `version`, `param_schema` (Pydantic), `list_subjects(session, company, params, business_date)`, `build_message(subject)`, `default_recipients`. Message copy lives in code. Params schema forbids extras and any user-id list.
**B3. Engine with a fake template (no real messages).** Runner that:
  - `automation.run_due` (fan-out, Beat every 15 min) → `dispatch_per_company`. `automation.run_company(company_id)` opens `session_scope(company_id=…)`. No bypass role.
  - Skips a company with no timezone (logged, counted). A rule runs when company-local time ≥ `params.local_time` and no execution exists for that business date.
  - **Concurrency:** claims an execution row with `INSERT … ON CONFLICT (idempotency_key) DO NOTHING`, then takes a lease with `UPDATE … WHERE status IN (PENDING, FAILED) AND (locked_until IS NULL OR locked_until < now()) RETURNING`. A second Beat or worker gets zero rows and exits. A crashed worker's lease expires and the next tick takes over. Key shape: `rule_id:template_version:subject_type:subject_id:period`.
  - **Retries never repeat finished actions:** each action has its own row with `UNIQUE (execution_id, action_code)`. A retry skips any action already `SUCCEEDED` and only performs `PENDING`/`FAILED` ones. Max 3 attempts, then `DEAD`.
  - **Dry-run:** a separate code path that calls only `list_subjects` and `build_message`. It never receives a session able to write, never calls `notify` or the outbox, writes no execution rows, is capped at 50 subjects. A test patches `notify` and the outbox enqueue to raise, then runs dry-run.
  - Registered in `NO_RETRY_TASKS`; Beat entry added to `celery_app.py`.
**B4. Actions.** One action only: `notify_in_app`, over the existing `notify()` with the execution key folded into `dedupe_key`; the notification id is read back by dedupe key. The existing push follow-on is reused as is. Recipients are resolved by the existing helpers (`employee_user_id`, reporting manager, `reviewer_user_ids_for_employee`). There is no email action: the action table's CHECK constraint accepts only `notify_in_app`, the API has no action list, and the UI has no channel choice. The outbox, its worker, the digests and the incomplete-day job are not modified.
**B5. Templates, one at a time** (notification type added to `types.py` per D5):
  1. Probation lead time — reads `probation_end_date`; never calls `confirm_employee`.
  2. Missing punch — reads the existing incomplete-day detector; **in-app/manager only**, no employee email (D1); test asserts no `email_outbox` row is created.
  3. Consecutive absence — reads `PatternAlertService`; no attendance formula recomputed.
  4. Pending approval age — leave, overtime, regularisation; reminder only; test asserts the status column is unchanged. Status strings read from each module.
**B6. API.** Router with `AUTOMATION.VIEW`/`MANAGE`: list templates, get/upsert rule (`If-Match`), enable/disable, dry-run, list executions, retry, stats. Company-scoped; a branch-restricted caller is refused. Cross-company ids return 404. Every create/edit/enable/disable/retry writes `AuditService` with before/after of params only.
**B7. Retention task** and Prometheus counters (executions by status, skipped, dead, run duration).

## Frontend order (`apps/web`)

Starts only after Gate 3 so it builds against a real API.

**F1.** Typed client in `src/lib/automation/` (mirrors `digest-settings.ts`).
**F2.** Nav item and route `app/app/automation/`, hidden without `AUTOMATION.VIEW`; link to the digest page.
**F3.** Template library cards with status.
**F4.** Rule form generated from `param_schema` (number, time, recipient token). Time field states company timezone and "up to 15 minutes late". Enable is a separate confirm step.
**F5.** Dry-run panel, clearly labelled "nothing is sent".
**F6.** History table with filters, status chips, retry (only on `FAILED`).
**F7.** Tests (vitest, plus the existing Playwright style where the digest page has one).

## Testing gates (I stop and report at each)

| Gate | After | Must pass before continuing |
|---|---|---|
| **G0** | Pre-flight, no code | Read `enqueue_email` and the outbox insert; confirm what `company_id` it records and whether anything can send to an address outside the company. Decide whether the email action stays off. Run the existing API unit tests for notification, task policy, and RLS to record the baseline. Report the baseline failures so they aren't blamed on me. **Done; see Gate results** |
| **G1** | B1 migration | Up/down/up on a throwaway DB; RLS cross-tenant test as `hrms_app`; FORCE RLS confirmed; existing suites unchanged |
| **G2** | B2–B4 engine | Idempotency (second tick sends nothing), concurrent-claim test (two workers, one winner), crash/lease takeover, retry skips succeeded actions, dry-run sends nothing, worker sets `app.company_id`, no-timezone company skipped, task policy test green |
| **G3** | B5–B7 templates, API | Each template: correct subjects, no status change, no email for missing-punch, pending-approval leaves leave/overtime/regularisation statuses untouched, probation leaves employee status untouched; API permission, branch-refusal, cross-company 404, audit rows present, `If-Match` conflict |
| **G4** | F1–F7 web | vitest, lint, typecheck, `next build`; browser walkthrough in the built-in browser against a local API |
| **G5** | Final | Full API and web checks per `.github/workflows/ci.yml`; regression run of attendance, leave, payroll, notification, digest suites; `git status` diff showing only my files added and the 50 pre-existing changes untouched; no new entry in `pyproject.toml` or `package.json` |

## Existing files touched (small, additive)

`core/celery_app.py` (one Beat entry), `core/task_policy.py` (classify the new tasks), `notification/types.py` (four types), `core/rbac` registration for the two permissions, API router mount, `components/layout/nav-items.ts`. I will check each is not already among the 50 modified files before editing, and tell you if one is.

## Rollback

- **Fast, no deploy:** every rule is created `enabled = false`, and an admin can disable any rule from the screen; the runner only reads enabled rules, so a disabled rule stops sending at the next tick. There is no global kill switch (owner decision). An emergency stop for all companies is removing the `automation.run_due` Beat entry and restarting Beat.
- **Code:** Beat entry and router mount are two small removals; the module is self-contained.
- **Schema:** downgrade drops the three tables. Safe because nothing else references them. Notifications and outbox rows already created stay (they are normal rows).
- **No effect on existing behaviour** when no rule is enabled or the tables are empty.

## Stop-and-report triggers

I will stop and ask rather than work around: the email outbox cannot be confirmed tenant-safe (email action stays off, in-app continues); permissions cannot be seeded without changing existing role logic; a needed existing file is among the 50 uncommitted ones; a required read (incomplete-day, pattern, approval age) cannot be called without duplicating a formula; or the baseline test suite is red in areas I depend on.

## Decisions recorded

1. **No global kill switch.** Rollback is per-rule disable, or removing the Beat entry.
2. **Permissions:** Admin gets `AUTOMATION.VIEW` and `AUTOMATION.MANAGE`. HR gets `AUTOMATION.VIEW` only: library, history, stats and dry-run, with company-wide scope (a branch-restricted HR is refused, as before). HR cannot create, edit, enable, disable or retry. If HR should be able to do more, that is a third permission added later, not a change to this phase.
3. **Run time:** `params.local_time` is a time of day in the company timezone, checked every 15 minutes, so a run can start up to 15 minutes late. This is shown on the form. A shorter tick costs more scheduler load for no real benefit on morning reminders.

## Email: deferred to a separate phase

Gate 0 found `email_outbox` has no row-level security, a nullable `company_id`, and no recipient-ownership check, so tenant safety for an automation email would rest on application code alone. Email is therefore excluded from Phase 1 entirely. Before it is reconsidered it needs: (1) recipient resolution inside the correct company's RLS session; (2) a mandatory non-null `company_id` on automation-generated records; (3) a deterministic `message_id` derived from the execution/action key; (4) recipient-company ownership validation; (5) tests run as `hrms_app`, not the BYPASSRLS owner. Adding it also needs a new migration to widen the `action_code` CHECK.

## G1 design record

**Migration** `apps/api/alembic/versions/20261126090000_automation_centre.py`, chained from `20261125090000`, additive.

- `automation_rule`: `UNIQUE (company_id, template_code)`, `UNIQUE (company_id, id)`, `enabled` defaults false, `params` JSONB capped at 4 KB, `version` for `If-Match`.
- `automation_execution`: `UNIQUE (company_id, idempotency_key)` (per company, so a duplicate error cannot probe another company's keys), status CHECK, a CHECK that RUNNING rows carry a lease token and expiry, `trace` capped at 2 KB, composite FK `(company_id, rule_id)`.
- `automation_action_execution`: composite FK `(company_id, execution_id)` ON DELETE CASCADE, action CHECK = `notify_in_app`, `UNIQUE (execution_id, action_code)`.

**Tenant isolation, three layers.** (1) `company_id NOT NULL`, ENABLE and FORCE RLS, `tenant_isolation` policy identical to the digest-settings table. (2) Composite foreign keys, so a child cannot reference another company's parent even for a role that bypasses RLS. (3) Least-privilege grants: the default privileges would give `hrms_app` DELETE everywhere, so the migration revokes and re-grants. `hrms_app` gets SELECT, INSERT, UPDATE on rules (no DELETE, rules are disabled, not deleted) and SELECT, INSERT, UPDATE, DELETE on executions and actions (retention only). Nothing for TRUNCATE.

**Permissions.** `AUTOMATION.VIEW` and `AUTOMATION.MANAGE` inserted into `permission`. Backfill to existing tenants, COMPANY scope, system non-deleted roles only, additive: `COMPANY_ADMIN` gets both, `HR_ADMIN` gets `AUTOMATION.VIEW`. **Open item:** tenants registered after this revision get no automation grants until `OrganisationService.register_company` (`organisation/service.py`) lists them. That file currently has someone else's uncommitted edits, so I have not touched it. I will make that small, separate edit only on your instruction, before G3.

**Rollback.** Downgrade deletes the two permissions and their grants, then drops the three tables in dependency order. Verified with tenants present. Loses rule configuration and history only.

**Runner tenant context.** Workers use `session_scope(company_id=...)`, which sets `app.company_id` for the transaction. The runner itself arrives in G2, which re-tests it under `hrms_app` end to end; G1 proves the mechanism and the database side.

## Gate results

**G0 (done).** Unit suite 3332 passed, 18 skipped. Integration/security subset 96 passed, 15 skipped. Disposable database `hrms_automation_p1` on the local Docker Postgres, Redis index 3. Local `apps/api/.env` needs `FACE_PROVIDER_COMPARISON_ENABLED=false` and `FACE_VERIFICATION_SHADOW_PROVIDER=disabled` set in the process environment for tests to load; CI has no `.env`.

**G1 (done, see report).** 18 new RLS and grant tests under `hrms_app` pass; regression subset 580 passed, 15 skipped; up, down and up again verified; existing policies and grants unchanged.

**G2 (done, see report).** Engine, task wiring, retention and a fake template. 29 new tests as `hrms_app` (24 engine integration, 5 task unit) pass; three deliberate breaks of the safeguards (dry run not read-only, no "already finished" check, no "action already succeeded" check) each made tests fail. Full regression: 3475 passed, 33 skipped. Existing files touched, additively: `entrypoints/worker.py` (one import), `core/celery_app.py` (two Beat entries), `core/task_policy.py` (three classified tasks).

Engine design notes: a subject's notification, action row and status commit in one transaction, so a crash leaves no half state; success is read back from the `notification` rows because `notify()` swallows failures and returns 0 for both "failed" and "already there"; the idempotency key uses the template's code version, not the rule's edit counter, so editing a rule does not re-send; a rule matching more than 2000 subjects sends nothing and is marked FAILED; the sweep lease is 20 minutes and a takeover after that is safe because delivery is claimed per subject.

**G3 (done, see report).** Four templates (`MISSING_PUNCH`, `ABSENCE_PATTERN`, `PENDING_APPROVAL`, `PROBATION_ENDING`), one notification type each, the API (`/v1/automation/...`), audit logging of every rule change and retry, and the `register_company` grants for new tenants. 78 automation tests pass (49 integration + 18 security + 5 unit + 6 earlier); regression 3516 passed, 33 skipped. Deliberate breaks of the redaction, the age filter and the self-exclusion each made a test fail.

Decisions taken during G3 that you should confirm:
- **Branch-limited HR sees counts, not people.** `AUTOMATION.*` is not in RBAC's branch-scoped prefixes, so a real HR_ADMIN would otherwise see every branch's names. HR_ADMIN and branch managers (who are not also company administrators) now get settings, run counts and statistics, but history rows and dry-run results carry no names or ids (`details_withheld: true`). A custom role holding `AUTOMATION.VIEW` is honoured as granted.
- **"Consecutive absence" is "repeated absence".** `PatternAlertService` counts absences in a window (default 30 days) against product-wide thresholds; it does not compute consecutive days and the template does not add a per-company threshold.
- **Pending-approval reminders are marked read when the request is decided**, by adding the reminder type to the existing `settle()` call in `notification/approvals.py` (one line).
- Files with other people's uncommitted edits that I touched: `organisation/service.py` (register_company grants only, as instructed).

**G4 (done, see report).** Web: `/app/automation` (Automation Centre) with a library of the four templates, a settings form generated from each template's parameter schema, preview (dry run), a separate confirmed "Turn on", immediate "Turn off", and a History tab with filters, pagination and retry. Nav item "Automation" under Administration, plus a link to the (unchanged) Attendance emails page. Web: 28 new tests; whole suite 1317 passed; typecheck clean; `next build` passes; the new files are lint-clean (the repo has 106 existing lint errors elsewhere, none in these files). A real-browser walkthrough was done against a local API running as `hrms_app` on the disposable database: set up, preview, save, turn on, a scheduler tick with one forced failure, History, Retry.

Two backend changes made because of G4: `company_timezone` is returned with each template (view-only HR cannot read `/companies/current`), and a manual retry that clears the last failing person now closes that day's "partly done" check (the walkthrough showed the "Needs attention" banner lingering until the next tick).

**G5 (done).** Full API suite on the disposable database: 6202 passed, 99 skipped, 1 xfailed, 1 failed (29m54s). The one failure was `test_registration_success_full_row_graph`, which pins the exact permission set of a new company administrator; it now lists `AUTOMATION.VIEW` and `AUTOMATION.MANAGE` (an intended consequence of the `register_company` change), and the whole `tests/integration/modules/organisation` directory passes (456). Ruff lint and format on the whole API, mypy on `src/hrms` (312 files) and import boundaries are clean. Web: 1317 tests, typecheck and `next build` pass. No dependency, lockfile or `.github` change. Alembic has a single head, `20261126090000`; up, down and up again verified. Not run: the Playwright end-to-end suites, the mobile app, and anything against staging or production.

Left for a person: the four `apps/mobile/test/fixtures/contract/organisation.Shift*.json` files were regenerated by the CI fixture-export check and now differ because of the uncommitted shift work, not automation; decide whether they belong with that work.
