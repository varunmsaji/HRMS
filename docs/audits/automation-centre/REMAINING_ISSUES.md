# Remaining issues after Phase 1.1

Written at the end of the local implementation. Nothing here has been verified in staging or production.

## Status of every audit finding

| ID | Finding | Status | Where |
|---|---|---|---|
| F-01 | probation notices reached people who could not open the employee | **fixed, tested** | `SECURITY_FIXES.md` |
| F-02 | no automated migration downgrade or backfill test | **fixed, tested locally in the strict sandbox; the workflow change has not run on GitHub** | `MIGRATION_TESTING.md` |
| F-03 | template version in the idempotency key | **fixed, tested** (no negative control) | `IDEMPOTENCY_AND_VERSIONING.md` |
| F-04 | invalid stored rules invisible | **fixed, tested** | same |
| F-05 | no alerting or heartbeat | **built and unit-tested; never delivered or run by a real Beat** | `MONITORING_AND_ALERTING.md` |
| F-06 | reassigned approver not reminded the same week | **improved**: reminded at the next business day's check instead of next week; not same-day, by the once-per-business-date design (D5) | `test_pending_approval_reassignment.py` |
| F-07 | template edge cases | **tested; four product decisions recorded, not taken** | below |
| F-08 | web: nav gating, date filter, retry confirmation, history detail | **done except** the detail view (not justified: the history row already carries every field); no phone-width or keyboard run in a real browser | below |
| F-09 | UTC fallback in `company_tz_name` | **fixed, tested** | `SECURITY_FIXES.md` |
| F-10 | private import and N+1 in pending approval | **fixed, benchmarked**: 680 to 18 queries on the fixture | `TEST_RESULTS.md` |
| F-11 | daily missing-punch repetition | **documented and pinned by a test; rule not changed** | below |
| F-12 | lease versus task limit, `acks_late` | **fixed by lease renewal; `acks_late` rejected with reasons** | `PHASE_1_1_IMPLEMENTATION_PLAN.md` |
| F-13 | PR #81 bundles about 40 commits | **unchanged**; a person must review it | |
| F-14 | purge skips suspended companies; unexplained CI skips | skips now **explained** (88 sandbox-only, 1 destructive test); purge unchanged | `TEST_RESULTS.md` |

## Product decisions needed (nothing was invented)

1. **Missing-punch repetition (F-11).** The same incomplete day is notified again on each following business date while it is inside the look-back window and still incomplete. Neither design document says whether that is wanted. Choose: one note per day (today), or one per incomplete day.
2. **"Consecutive" versus "repeated" absence (F-07).** Four absences over three weeks alert today. The original idea was consecutive days.
3. **No manager fallback (F-07).** An employee with no reporting manager produces no manager notice for missing punches or absence. Who, if anyone, should be told instead (HR, department head)?
4. **Inactive staff in the absence template.** Missing-punch and probation exclude `employee.is_active = false`; the absence template follows the attendance summary population, which does not, so an inactive-flagged employee with an open employment and four absent days is reported.
5. **"Company-wide HR" definition (from the audit).** Defined as an HR administrator with no branch assignment. An HR whose assignments were all removed moves from "no run information" to "status only".
6. **Reassignment latency.** Is "at the next business day's check" acceptable, or must a reassigned approver be reminded on the day (that would need a second daily check, which D5 forbids until changed)?

## Open work by priority

**P0 (blocks merge or release):** none known.

**P1 (before staging or production):**
- Run `STAGING_VERIFICATION.md` in full, including real Beat and workers, alert delivery, real-browser role checks, an Android device and FCM.
- Configure alert delivery (Alertmanager or `HRMS_ALERT_COMMAND`); the repository leaves this an open decision, and no alert reaches anyone today.
- The new CI line and guard have not run on GitHub; confirm the migration job is green after the next push.
- A person reviews PR #81, which is about 40 commits and 453 files of mixed work, and merges it (the auto-merge workflow refuses because the PR changes migrations).
- Product sign-off on the decisions above.

**P2:**
- Playwright coverage of the four roles. The repository's browser harness is hard-wired to an old disk path (`/media/varun/varun13/...`) and cannot run here; either fix the harness for the current mount or write a self-contained spec.
- Phone-width and keyboard checks of the Automation screen in a real browser (class-based and unit-tested only).
- Four migration test files (`test_b13_migrations`, `test_shift_tenant_fk_migrations`, `test_shift_name_unique_migration`, `test_user_branch_access_migration`) are in no CI command and so never run in CI; one of their tests fails locally (`test_m7_role_subject_to_rls_is_refused`). Add them to the strict job once that is understood.
- A negative control for the F-03 key-stability test.
- Purge history for suspended companies.
- The earlier audit documents in this folder (`FINAL_AUDIT_SUMMARY.md`, `IMPLEMENTATION_STATUS.md`, the matrix and the roadmap) describe the state before Phase 1.1 and were not rewritten; read them with this file.

**P3:** an automation-specific inbox icon in mobile; pure unit tests for key format and the due predicate; explain the single pre-existing xfail.

**Staging-only:** items 1 to 13 of `STAGING_VERIFICATION.md`.

**Production-only:** a database backup before the three revisions are applied; a restart of API, worker **and Beat** together so the new schedule registers; confirmation of each company's time zone before any rule is enabled; the rollback ladder rehearsed once. If any environment already holds Automation rows from the pre-Phase-1.1 build, the idempotency key format changed (the template version left it): the day's work would be treated as new once. No environment is known to hold such rows.

## Things that behave differently from Phase 1 (so reviewers are not surprised)

- The idempotency key no longer contains the template version.
- A rule saved under another template version is switched off by the scheduler and audited; an administrator must turn it on again.
- `GET /stats` lists outdated rules and current "could not run" markers under `rules_needing_attention`.
- The pending-approval reminder is one notification per reviewer (so the preview's total counts notes, not requests).
- `company_tz_name` raises for an unusable zone; the template list gains `company_timezone_valid`.
- The run summary counter `timezone_skip_recorded` is now `rule_skip_recorded`.
- History accepts `date_from` and `date_to`; the Automation nav link needs `AUTOMATION.VIEW`; retry asks for confirmation.
- `job_health` reports three more checks, so environments that run it will show failing Automation stages until the first tick after the deploy.
