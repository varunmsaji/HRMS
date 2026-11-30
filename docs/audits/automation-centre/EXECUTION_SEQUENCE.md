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

## Release-readiness audit (2026-11-30)

Read-only audit of PR #81 at head `ec340fd` (`test` → `main`, 38 commits, 100 files; `MERGEABLE`, merge state `CLEAN`). Method and boundaries: nothing was staged, committed, merged or deployed; no VPS or production access; the 50-odd uncommitted shift, mobile and docs files were not touched. The only thing executed was the migration chain against a **throwaway Postgres 16 container** (removed afterwards), never the shared dev database. "Evidence" below is one of: **CI** (GitHub Actions run 46347302614, head SHA confirmed `ec340fd`), **local** (run by me this session), **code** (read, not executed).

### 1. PR and migrations

| Check | Result | Evidence |
|---|---|---|
| Three migrations in the PR and order | `20261124090000` device_token → `20261125090000` attendance_digest_setting → `20261126090000` automation_centre, each `down_revision` = previous | code |
| One Alembic head | `20261126090000` only | local (`alembic heads`, and a scan of every `revision`/`down_revision`) |
| Fresh upgrade base → head | Passes, full chain, with the `hrms_app` role and extensions created first (as CI does) | local; CI "Alembic upgrade head" |
| Downgrade `-1` | Drops the three tables, removes both permissions and their grants | local |
| Re-upgrade over pre-existing roles | Backfill gave `COMPANY_ADMIN` view+manage, `HR_ADMIN` view only; soft-deleted, non-system and `BRANCH_MANAGER` roles got nothing | local |
| Down → up again | Clean, idempotent | local |
| RLS enabled **and forced** on all three tables | `relrowsecurity = t`, `relforcerowsecurity = t`, one `tenant_isolation` policy each | local; CI security tests |
| Composite tenant FKs | `(company_id, rule_id)` → rule and `(company_id, execution_id)` → execution, both on `(company_id, id)` unique keys | local |
| Runtime-role grants | rule: SELECT/INSERT/UPDATE; execution and action: + DELETE (retention only); no TRUNCATE | local |
| Two permissions | `AUTOMATION.VIEW`, `AUTOMATION.MANAGE` exist once each | local |
| Nothing weakened | The automation commit touches one migration file and no existing policy, grant or permission; the other two migrations are additive | code (`git show --stat`) |
| `organisation/service.py` | The PR commit changes 18 lines, all Automation (`register_company` grants + one import). The uncommitted diff in the working tree is shift-only (`ShiftVersion` import, SL-01 draft locking). **No shift work is in PR #81.** | code (`git show ec340fd` vs `git diff HEAD`) |

Notes: `device_token.user_id` is a single-column FK to `"user"`, which is a global table with no `company_id`, so a composite FK does not apply there; the table's own RLS covers isolation. The `.github/workflows/auto-merge.yml` guard treats `apps/api/alembic/` as sensitive, so PR #81 will **not** auto-merge and needs a person.

### 2. Permissions and seeding

- **Company administrator:** both permissions, COMPANY scope. Registration path (`register_company`) and migration backfill both verified (CI `test_new_companies_get_the_agreed_default_grants`; local backfill).
- **System HR:** `AUTOMATION.VIEW` only. Read endpoints 200, `PUT/enable/disable/retry` 403 (CI `test_view_only_user_can_read_but_never_change`).
- **API enforcement, not UI hiding:** every route depends on `require_permission` (`router.py`); manage routes use `manage_access`. A user with no permission is refused everywhere (CI test). Web hides buttons for view-only users, but that is only cosmetic.
- **Branch-limited HR:** `person_level_access` withholds names and ids from `HR_ADMIN` / `BRANCH_MANAGER` (unless also `COMPANY_ADMIN`); `details_withheld: true`. CI test `test_a_real_hr_administrator_sees_counts_and_settings_but_not_people`. Server-side, not UI.
- **Demo seeding:**
  - Companies created through registration (the way demo tenants are made): correct.
  - Existing tenants: correct via migration backfill.
  - **Defect D2:** the dev seed `apps/api/src/hrms/seed/bootstrap.py` builds its permission list from `B1`, organisation, employee, attendance, leave, onboarding and payroll only, and grants that list to the demo admin role. Automation is missing, so seeded demo company A/B admins get **no** Automation access on a fresh database. Minimal fix: add `*AUTOMATION_PERMISSIONS` to that list (the admin role then receives both; add a view-only grant for a demo HR role if one exists). Dev/demo only; not a production risk.
- **Small-group disclosure (finding D3, real):** redaction hides names and ids but not cardinality. A branch-limited HR administrator still sees (a) the exact company-wide `total` from a dry run, (b) one history row per affected person (template, business date, status, attempt), and (c) per-status counts in `/stats`. There is no minimum group size. A `total` of 1 for "Probation ending" or "Repeated absence" says that exactly one person in the company qualifies today; combined with what that HR already knows about their own branch it can identify the person or prove that someone in another branch is affected. Recommended minimal correction: for redacted callers, return only sweep (`RULE`) rows in history and replace dry-run `total` with "fewer than 5" below a floor of 5. This needs a product decision (below).

### 3. Test evidence and gaps

CI at `ec340fd`, all six jobs green: API lint/type/boundaries/unit/integration (unit 3332 passed, 23 skipped; integration + security 2854 passed, 81 skipped, 1 xfailed), migration job (32 passed), mobile analyze+test, web (177 files, 1309 tests; `/app/automation` builds), dependency scan, secret scan. The API run includes the automation test files (engine, API, templates, RLS, task unit), 72 test functions by my count. CI logs report totals only, so I cannot show per-test results, but the automation tests contain no skip or xfail markers.

**Not run, and no execution evidence exists for:**

| Gap | Status |
|---|---|
| Playwright end-to-end of the Automation workflows | No automation e2e spec exists; CI has no Playwright step at all (the two existing specs, policy-followers and work-calendar, are local-only). The earlier "real-browser walkthrough" was manual and local. |
| View-only HR in a real browser | Only vitest/jsdom (21 tests in `page.test.tsx`) plus API tests. Not run in a browser. |
| Push delivery of an automation notification | Wiring is sound by code (`notify` → `_queue_push` → `defer_until_commit`, fired by `session_scope` after commit) but no automation→push test exists, and real FCM was never exercised. Push is best-effort, at-most-once; `PUSH_PROVIDER` defaults to `disabled`. |
| Mobile notification regression | CI's existing mobile tests pass. Nothing exercises the four new types or their `action_url`. See defect D1. |
| Retry after partial action success | Covered by the engine's tests (`test_an_action_that_already_succeeded_is_not_sent_again`, `..._without_repeating_the_one_that_succeeded`) as part of the aggregate CI pass; not re-run by me. |
| Concurrent Celery Beat execution | Tests use in-process `asyncio.gather` against one database (`test_concurrent_schedulers_deliver_exactly_once`, `..._one_subject_sends_once`). Two real Beat/worker processes against Redis were never run. |
| Dry-run non-destructive behaviour | Covered by tests (`test_dry_run_sends_and_writes_nothing`, read-only transaction); not re-run by me. |
| Migration tests for the new revision | The CI migration job runs only `test_attendance_r2_migrations.py` plus a guard test. Downgrade and role backfill for `20261126090000` have **no automated test**; I verified them once by hand (section 1). |

### 4. Runtime and reliability review (code)

- **One run per rule per business date.** The sweep key is `rule_id:template_version:RULE:-:date` under `UNIQUE (company_id, idempotency_key)`. It is per **rule** per date, not per company per date; a company with four enabled rules has four sweeps a day. A `SUCCEEDED` sweep is never claimed again.
- **Database-backed locking.** Sweep claim by unique key plus `UPDATE ... WHERE status IN (...)`; each subject by `FOR UPDATE SKIP LOCKED`; the action row by `FOR UPDATE`. No Redis lock.
- **Lease expiry and recovery.** 20-minute lease. An expired `RUNNING` sweep is re-claimed at the next 15-minute tick; attempts cap at 3, then `DEAD` for that date. A worker that lost its lease logs `automation.sweep_lease_lost` and does not overwrite. Three consecutive crashes lose that day's run (known limitation).
- **Duplicate prevention.** Three layers: execution key, action-row status, and the notification `dedupe_key` (`AUTO:<key>`). Success is read back from `notification` rows because `notify` swallows failures.
- **Independent action retry.** One action exists (`notify_in_app`); a retry never re-sends a succeeded action. Manual retry grants a fresh 3 attempts, re-checks the person still qualifies, else closes as `SKIPPED`.
- **Retention.** `DELETE ... created_at < now() - 180 days`, daily at 03:45, cascade to actions, tested for tenant isolation. It runs for `TRIAL`/`ACTIVE` companies only, so suspended companies keep history until reactivated (low).
- **Timezone.** `local_time` is evaluated in the company zone; before the time nothing runs; `business_date` is the company-local date. A missing or unresolvable zone skips the company (never falls back to UTC): `company.timezone` is `NOT NULL` default `Asia/Kolkata`, so this only happens for an invalid string. **D4 (low):** the skip is logged only; no history row, so the administrator sees nothing. The dry run does return `COMPANY_TIMEZONE_UNAVAILABLE`.
- **Existing jobs unaffected.** The commit adds two Beat entries (`automation-run-due` every 15 min, `automation-run-retention` daily), one import in `entrypoints/worker.py`, and three `NO_RETRY_TASKS` entries; no existing entry is changed. Task-policy tests pass in CI.
- **Notify-only, no email.** Action CHECK allows `notify_in_app` only; the four templates are untouched by this audit.

### 5. Defects found

> **Status: D1 to D4 and D6 remediated, D5 documented; see "Remediation of the audit findings" below.** The table records what the audit found. The G3 decision above that gave branch-limited HR "counts but not people" is **superseded**: they now get no counts at all.

| ID | Severity | Finding | Minimal correction |
|---|---|---|---|
| D1 | Medium (blocks enabling `PROBATION_ENDING` for mobile users, not merge) | `PROBATION_ENDING` notifications carry `action_url = /app/employees/<id>`. `safeNotificationPath` accepts any `/app/` path, but `app_router.dart` defines only `/app/employees` (no `:id` route) and no `errorBuilder`. Tapping that notification or its push on mobile lands on the router's error page. Found by reading, not executed. | Add an `/app/employees/:id` route, or have the mobile mapping (`mobileRouteFor`) send unknown employee-detail paths to `/app/employees`. Add a test. |
| D2 | Low (dev/demo) | `seed/bootstrap.py` does not grant Automation permissions. | Add `AUTOMATION_PERMISSIONS` to the seeded list. |
| D3 | Medium (decision needed for HR rollout) | Small-group counts and per-person rows reveal individuals to branch-limited HR (section 2). | Suppress totals below a floor; hide per-person rows from redacted callers. |
| D4 | Low | Missing/invalid company timezone skips silently (log only). | Record a `SKIPPED` sweep row with `skip_reason = no_valid_company_timezone`. |
| D5 | Process | No migration test for downgrade or backfill; no automation e2e; CI has no Playwright. | Add `test_automation_migration.py` to the strict migration job. |
| D6 | Process | PR #81's title ("push notifications ... parity audit") does not mention Automation Centre; the PR bundles 38 commits and three migrations. | Retitle or note in the PR body. |

### 6. Final decisions recorded by this audit

1. Verdict: **ready after specific fixes** (see `RELEASE_CHECKLIST.md`). No merge-blocking defect was found; the Automation code path is gated off by default (rules start disabled, no company has any).
2. D1 and the D3 decision must be settled before any company enables the affected templates or HR is given the screen in production, not before merge.
3. Staging must prove, with real processes, the items in section 3 marked not run.
4. Phase 2 and email remain out of scope.

## Remediation of the audit findings (2026-11-30)

Approved by the owner and later committed to the PR branch (see "Final approval and commit" at the end). Starting state recorded before editing: branch `test`, HEAD `ec340fd`, 51 uncommitted entries (the shift, mobile and docs work), none staged. After the work, none of those files was modified (checked by file timestamps; `organisation/service.py` is still the same 30-line shift diff). Evidence labels as before; "local" runs used a disposable database `hrms_automation_fix` on the local Docker Postgres (not `hrms_dev`, not production), created with the CI init scripts and migrated to head.

### D1: mobile deep link (done)
- Cause confirmed: `/app/employees/<id>` has no mobile route and the router has no error fallback.
- Fix: `mobileRouteFor` maps any path under `/app/employees/` to the existing list `/app/employees`. No employee-detail screen was added. The web path is unchanged (the server still sends the same `action_url`).
- Invalid or unusable values (`null`, blank, `https://…`, `//…`, `javascript:`) still resolve to `null`, and the caller falls back to the notifications list.
- Files: `apps/mobile/lib/features/notifications/domain/app_notification.dart`, `apps/mobile/test/notifications_test.dart`.
- Tests (local): `flutter test test/notifications_test.dart test/push_registration_test.dart`, 24 passed; `flutter analyze` clean. The new tests build the tap exactly as an Android FCM tap arrives (`PushTap.fromData`), push the resolved path on a real `GoRouter`, and assert the employee list (or, for bad values, the notifications list) is shown. **Not run: a physical Android device or emulator**; the tray-tap plumbing itself is unchanged and was not re-exercised.

### D2: demo seeding (done)
- `apps/api/src/hrms/seed/bootstrap.py` now includes `AUTOMATION_PERMISSIONS` in the permission list; the demo company administrator receives both through the existing loop. The seed creates **no** HR or branch-manager role, so nothing was granted to any other role and no role was invented. Companies created through registration (HR view only, branch manager nothing) and existing tenants (migration) are unchanged.
- Idempotent: `_ensure_role_permission` checks before inserting.
- Tests (local): `tests/integration/auth/test_seed_automation_permissions.py`, 2 passed: admin holds exactly VIEW and MANAGE, no other role holds either, and seeding three times changes no row count.

### D3: run visibility by role (done; revised after owner approval)
The first remediation gave every HR and branch-manager user no counts and no history but kept run status visible. The owner then approved three tiers, enforced on the server for every request (`router.visibility_of`) and mirrored by the screen:

| Who | `visibility` | Sees |
|---|---|---|
| Company administrator, and a custom role holding the permission (as granted) | `full` | everything: history, previews, counts, people, retry (retry also needs `AUTOMATION.MANAGE`) |
| Company-wide HR administrator: system `HR_ADMIN` with **no** branch assignment | `status` | rule settings and each rule's **last-run status** only (status, date, skip reason). No counts, history, previews, names, ids, message text or retry |
| Branch-limited HR administrator (`HR_ADMIN` with one or more `user_branch_access` branches) and every `BRANCH_MANAGER` | `none` | rule settings only. **No** run status, last check, "needs attention" list, counts, history, previews or execution details |

Interpretation to confirm: "company-wide HR" is decided by the absence of `user_branch_access` rows, because the system `HR_ADMIN` role is otherwise always branch-restricted (RBAC narrows it to assigned branches; with none assigned it sees no employees elsewhere). For Automation, which carries no employee data in `status`, that fails towards the lower-risk tier only; if it should instead fail closed, treat HR with no assignment as `none` (one line in `visibility_of`).

| Surface | `full` | `status` | `none` |
|---|---|---|---|
| Templates and rule settings, enabled state | yes | yes | yes |
| Last run: status, date, skip reason | yes | yes | **omitted** (`last_run: null`) |
| Last run: counts (`summary`) | yes | emptied | omitted |
| `GET /stats`: `by_status` | yes | empty | empty |
| `GET /stats`: `rules_needing_attention` | yes | yes (template codes) | **empty** |
| `GET /executions` (any page, filter, kind, template) | yes | **403** `AUTOMATION_DETAILS_RESTRICTED` | **403**, same body |
| `POST …/dry-run` (any template, params, unknown code) | yes | **403**, same body | **403**, same body |
| `POST …/executions/{id}/retry` (real or unknown id), even with `AUTOMATION.MANAGE` | yes | **403**, same body | **403**, same body |

Mechanics: `person_detail_access` is a dependency that runs after the permission check and before query validation, lookups and body parsing, so a refusal is identical whatever was sent: no empty page that reveals zero, no 422 versus 403 difference for a bad filter, no 404 versus 409 that reveals which execution ids exist. Names, ids, notification text and execution ids are never in any response a restricted caller can reach. `GET /stats` carries `visibility` (`full`, `status`, `none`) so the screen can hide what the API withholds: History and Preview unless `full`; every run status and the attention banner when `none`; counts are never shown to `status`.

**Suppression policy (final).**
1. `status` and `none` receive no counts of any size, so nothing is suppressed because nothing is sent. A "below five" floor applied to a company-wide number would still disclose company-wide information.
2. **Zero is not safe to disclose.** "0" says nobody in the company qualifies; the difference between zero and non-zero is itself the leak. Zero is withheld exactly like every other count, and an empty list is never returned in place of a refusal.
3. Company administrators: exact figures, unchanged.
4. If branch-attributed aggregates are ever built: show 0 to 4 as "fewer than 5" (one bucket), never show a total beside its parts, and apply the same bucket to every filter combination.
5. Residual for `status`: a company-wide HR administrator learns that a rule's last run needed attention (for example `PARTIAL`), never how many people or who. This is the approved behaviour.

- Files: `modules/automation/router.py`, `service.py`, `schemas.py`; web `lib/automation/types.ts`, `labels.ts`, `app/app/automation/page.tsx`, `components/automation/{rule-dialog,history-panel,template-card}.tsx`, `page.test.tsx`; tests `tests/integration/modules/automation/test_branch_privacy.py` (new), `test_api.py`, `support.py`.
- Tests (local, as `hrms_app` through HTTP): 18 in `test_branch_privacy.py`, each run for a branch-limited HR administrator, a branch manager and a company-wide HR administrator: 12 history query shapes (page 9999, invalid filter, negative page included) refused identically; five preview shapes identical; stats and library carry no counts or names and the right status visibility per tier; retry refused identically for a real and an unknown id even with `AUTOMATION.MANAGE`; error bodies leak nothing; the company administrator keeps full access; one company's HR gets nothing of another's. Deliberate breaks (guard disabled, counts always shown, branch tier collapsed into status) each made tests fail.
- Web (local): vitest tests for both restricted screens (status-only: status badge, no counts, no History tab, no Preview, no totals; none: no last check, no badge, no banner even if the server sent a code).

### D4: invalid or missing timezone (done)
- When a company's timezone is blank or unresolvable, `engine.run_company` now records one `SKIPPED` marker per enabled rule (`skip_reason = no_valid_company_timezone`), under its own key kind (`TZSKIP`) so it can never occupy a real sweep's key. It is never a success, never falls back to UTC for deciding whether or when to run, and sends nothing.
- No warning storm: one row per rule per UTC day however many 15-minute ticks find the problem; the log line is written only when the row is first inserted. A company's problem never affects another company.
- Visible: the rule's card shows the reason and "Needs attention"; `/stats` lists the rule in `rules_needing_attention`; History shows the skipped daily check with the reason in plain words. Company administrators and company-wide HR see that the rule cannot run (status only); branch-limited HR and branch managers see nothing about runs.
- **Approved by the owner:** a history row needs a date (`business_date` is `NOT NULL`) and the company's date is by definition unknown. The marker is dated with the **UTC day it was noticed**, used for nothing but display and de-duplication. The API flags it (`date_is_utc_detection: true` on the last run and on the history row) and the screen shows "Noticed <date> (UTC)" instead of "Last check <date>", so it is never presented as the company's business date. Its status stays `SKIPPED`. No real sweep or business date is affected; when the zone is fixed the rule runs normally for the company-local date (tested, same day).
- Side change: "latest run" for the library and attention list is now ordered by creation time instead of business date, so a marker cannot outlive the fix by up to a day. For genuine sweeps the order is the same.
- Files: `modules/automation/engine.py`, `service.py`, `schemas.py`; web `labels.ts`, `types.ts`, `template-card.tsx`, `history-panel.tsx`; tests in `test_engine.py` and `test_branch_privacy.py`.
- Tests (local): invalid and blank zone record a skip and send nothing; three ticks plus a next-day tick give one row per rule per day; fixing the zone lets the rule run that same day with the local business date and leaves the marker visible; a broken company does not stop a healthy one; admin and HR API views; the preview still answers `COMPANY_TIMEZONE_UNAVAILABLE`.

### D5: execution granularity (documented, design unchanged)
One execution (sweep) exists per **rule** per **company-local business date**, keyed `rule_id : template_version : RULE : - : date` under `UNIQUE (company_id, idempotency_key)`. A company therefore has up to four sweeps a day (one per template), each with its own `local_time`, key, lease, attempts and status. A `SUCCEEDED` sweep is not claimed again that date; a `FAILED` or `PARTIAL` one is retried at later ticks up to three attempts. Verified (local) by new engine tests: a 09:00 rule and a 15:00 rule in one company run at their own times without re-running each other, and a rule whose discovery fails does not stop a healthy rule in the same company. Earlier tests already covered an unknown template and bad parameters not stopping other rules.

### D6: PR title (done)
PR #81 title is now `feat(hrms): introduce configurable Automation Centre` (checked with `gh pr view`). The PR body was not changed.

### Final checks
- API (local): ruff check and format clean on `src` and `tests`; mypy clean (312 files); import-linter 1 contract kept; automation, security, auth and registration suites 239 passed; route-authorization matrix and contract tests 14 passed; unit suite 3333 passed, 18 skipped, **4 failed** (`test_face_feature_gates`, `test_settings` origins, two `test_face_comparison` cases). Those four read the local `apps/api/.env` face and CORS settings, are in files and areas this work does not touch, and I did not isolate them against a clean checkout, so treat that as likely-environmental, not proven.
- Web (local): 180 files, 1320 tests passed; typecheck clean.
- Mobile (local): notification and push tests passed (24), analyzer clean. The full mobile suite was not run.
- Complete PR diff: **corrected** (see "Result of the remediation commit"). An earlier version of this line said the PR was 100 files with no shift, schedule or roster file; that came from a list capped at 100 files and was wrong.
- Not run: Playwright, real two-process Beat, real FCM, a physical Android device, staging.

## Final approval and commit (2026-11-30)

The owner approved the remediation, the three-tier D3 visibility above, the UTC-day marker with its UTC label, and keeping once-per-rule-per-business-date (D5). The approved files were staged by name (never `git add .` or `-A`), the staged diff was inspected, and one commit was made on `test` and pushed to the existing PR branch. The 51 unrelated uncommitted entries (shift hours, schedule, roster, mobile attendance, other docs) were not staged, stashed, reset, cleaned or modified. Commit hash, new PR head and CI results are recorded in the last section.

### The four failing API unit tests: classified with evidence
They are `test_face_features_default_to_disabled`, `test_development_has_no_explicit_origins_but_a_valid_fallback`, and two cases of `test_invalid_combinations_fail_clearly` (`overrides3`, `overrides4`).
- **At clean baseline `ec340fd`**, in a separate detached `git worktree` (no remediation code, no uncommitted work), with the same local environment loaded from `apps/api/.env`: **the same four fail**, so they are not caused by this remediation or by the Automation Centre.
- **With a clean process environment** (`env -i`, only database, Redis and JWT variables, same worktree): **all 65 tests in those three files pass.**
- Cause, from the assertion messages: the local `.env` sets `FACE_VERIFICATION_PROVIDER=facepp`, `FACE_OS_ENABLED=true`, `FACE_PROVIDER_COMPARISON_ENABLED=true`, `FACE_VERIFICATION_SHADOW_PROVIDER=opensource`, a liveness engine other than the default (`minifasnet` instead of `disabled`) and `CORS_ALLOWED_ORIGINS=http://localhost:3000,http://localhost:3001`. The tests assert the code defaults, so developer-machine settings flip them. CI has no `.env` and passed these at `ec340fd`.
- On the remediated tree with a clean environment (local `.env` set aside, restored afterwards) the **whole unit suite passes: 3337 passed, 18 skipped, 0 failed.**
- Classification: **pre-existing, caused by the local developer environment, not a code defect.** Running the unit suite with a clean environment is the correct way to check.

## Result of the remediation commit

- **Commit** `d01a9ef` on `test`, pushed to `origin/test` (fast-forward from `ec340fd`); PR #81 head became `d01a9ef`. Title: `feat(hrms): introduce configurable Automation Centre`. Not merged.
- **CI on `d01a9ef`** (run 46386660215): all six checks passed. API lint, typecheck, boundaries, unit and integration 51m58s (harness guard 13 passed; unit 3332 passed, 23 skipped; integration and security 2879 passed, 81 skipped, 1 xfailed); API migration tests 1m14s (pass); mobile analyze and test 4m12s; web lint, typecheck, vitest and build 4m47s; dependency scan 1m39s; secret scan 23s. Merge state `CLEAN`, mergeable.
- **Complete PR diff (corrected):** the full PR against `main` is **453 files**, from the API file listing. The earlier "100 files" came from a listing capped at 100. It includes shift, roster and attendance files already committed in earlier commits on `test` (the PR bundles about 38 commits); `d01a9ef` added none of them. `d01a9ef` added six paths to the PR: `seed/bootstrap.py`, `test_seed_automation_permissions.py`, `test_branch_privacy.py`, `app_notification.dart`, `notifications_test.dart` and `RELEASE_CHECKLIST.md` (it also changed already-listed files). The uncommitted shift-hours files (`schedule_service.py`, `organisation/repository.py`, `organisation/schemas.py`, the shift form and types) are not in the PR, and its change to `organisation/service.py` is still the 18 Automation lines. The 49 unrelated uncommitted entries were not touched.
- **Auto-merge:** the workflow commented that it did not merge because the PR changes the three migration files under `apps/api/alembic/versions/` (`20261124090000`, `20261125090000`, `20261126090000`); a person must review and merge. No code change was needed.
- **Still not run:** Playwright, two real Beat processes, real FCM, a physical Android device, staging, and an automated test for the migration's downgrade and backfill.
- This section was added in a docs-only commit after the CI above, which starts a further CI run on the docs-only head.
