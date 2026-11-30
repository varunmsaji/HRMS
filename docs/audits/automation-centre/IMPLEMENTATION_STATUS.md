# Automation Centre Phase 1: implementation status

Audit date 30 Nov 2026. Read-only audit: no application file, migration, test, database, environment variable or uncommitted work was changed, and nothing was staged, committed, merged or deployed. Earlier status reports were not trusted; every claim below was re-derived from the source, Git, the PR and CI logs. "Verified" means verified in CI or on a disposable database. **Nothing has been verified in staging or production, and no rule is enabled for any company.**

## 1. Repository and GitHub state (recorded)

| Item | Value |
|---|---|
| Repository root | `/media/varun/varun29/work/staff-spectrum/HRMS` (the session folder `varun28` is an empty stale mount) |
| Branch / HEAD | `test` / `601b2398fa43aeb5af3132700b2e387be624e43b`, equal to `origin/test` |
| Working tree | 49 entries: 26 modified, 23 untracked, **0 staged** (shift hours, schedule, roster, mobile attendance and other documents; untouched by this audit) |
| PR #81 | OPEN, `test` into `main`, mergeable, merge state `CLEAN`, not merged, no review decision, title `feat(hrms): introduce configurable Automation Centre` |
| PR head | `601b239` (docs-only); previous heads `d01a9ef` (remediation), `ec340fd` (implementation) |
| Commits in the PR | 40 (the PR bundles push notifications, digests, error handling, mobile UX and parity work with the Automation Centre) |
| PR size | 453 files against `main` (the API listing; `gh pr view` stops at 100) |
| CI at `601b239` (run 46396047514) | **6 of 6 pass**: API lint, typecheck, boundaries, unit, integration 1h01m (unit 3332 passed, 23 skipped; integration and security 2879 passed, 81 skipped, 1 xfailed); API migration tests 32 passed; web 177 files, 1314 tests; mobile 1599 passed, 2 skipped; dependency scan; secret scan. No failed jobs |
| Remediation committed and pushed? | Yes: `d01a9ef` and `601b239` on `origin/test` |
| Bot comments | The auto-merge workflow has commented repeatedly that it did not merge because the PR changes `apps/api/alembic/versions/20261124090000`, `20261125090000`, `20261126090000`. A person must merge. One Codex review (on an older commit, about FCM token pruning) was addressed |

Commit history for this feature: `ec340fd` (implementation: 57 files, +8592), `d01a9ef` (remediation D1 to D4, 21 files), `601b239` (docs). Between `ec340fd` and `601b239` no dependency, lockfile or `.github` file changed.

**Overlap with uncommitted work.** No uncommitted file is an Automation Centre file. Three overlaps, reported only: (1) `apps/api/src/hrms/modules/organisation/service.py` is dirty (shift draft locking, 30 lines) and also carries the PR's 18 committed Automation lines; the hunks are separate. (2) `apps/mobile/lib/features/employees/domain/employee_directory.dart` is dirty (10 changed lines) and belongs to the employee list that the D1 deep-link fallback opens. (3) `apps/api/scripts/sql/seed_company_mock_notifications.sql` is dirty (`ON CONFLICT` clauses); it is a mock-data seed, not Automation.

**Corrections to earlier reports.** The line "PR #81 is 100 files and has no shift file" was wrong (the list was capped); it is 453 files and includes earlier committed shift, roster and attendance work. It is corrected in `EXECUTION_SEQUENCE.md`. The G3 note that HR "sees counts" is superseded by the three-tier visibility. The roadmap's "actions call `notify()` and `enqueue_email`" was superseded by the no-email decision.

## 2. Completion by component

Method. `FEATURE_COMPLETION_MATRIX.md` lists 60 requirement rows taken from the original documents (roadmap, engine architecture, templates, API proposal, UI plan, security, reliability, testing strategy). Each row gets a status, and each status a credit: COMPLETE 1.0, IMPLEMENTED, UNVERIFIED 0.6, PARTIALLY COMPLETE 0.4, NOT IMPLEMENTED or BLOCKED 0; NOT APPLICABLE rows are excluded. A component score is the average credit of its rows. The overall figure weights the components by what a release depends on (backend 25, web 15, operations 15, database 10, security 10, API 10, testing 10, mobile 5). Rows are requirements, not files or tests, so ten extra tests do not move a score unless they close a requirement. "Complete" requires test evidence; code without it scores 0.6 at most.

| Component | Rows | Score | What holds it back |
|---|---|---|---|
| Backend (engine, templates, scheduling) | 17 | **79%** | no real Beat/worker run; template version drift unhandled; invalid rules invisible; absence is "repeated", not "consecutive"; probation recipients not branch-scoped |
| Database | 4 | **60%** | not merged or applied anywhere but disposable databases and CI; no automated downgrade or backfill test |
| Security and permissions | 3 | **100%** | no staging or real-login check yet |
| Database and security together | 7 | 77% | (row average of the two above) |
| API | 7 (+1 not applicable) | **86%** | no execution-detail endpoint; stats shape adapted |
| Web UI | 9 | **78%** | nav not permission-gated; history has no date filter, drawer or retry confirmation; accessibility and responsive layout unexercised |
| Mobile integration | 3 (+1 not applicable) | **53%** | probation links fall back to the list; tap flow not tested end to end; no device run |
| Testing | 9 | **36%** | no Playwright, real-process concurrency, real push, real-browser HR tiers, staging |
| Operational readiness | 6 | **37%** | no alerting, no staging acceptance, no rehearsed rollback, no operator note |
| **Overall Phase 1** | 60 | **68%** | |

Reading the numbers: the **feature code is roughly four-fifths done and well tested at unit and integration level**; the missing third is almost entirely evidence and operations (nothing has run outside CI), plus a short list of real defects below.

## 3. What is complete (verified in CI)

Tenant-isolated schema with forced RLS and composite tenant keys; permissions and grants on every path; the engine's idempotent, leased, retry-safe execution; company-timezone scheduling with a visible, non-UTC invalid-zone marker; 180-day retention; notify-only with no email path; four templates reading existing business data; rule lifecycle with `If-Match`, validation and audit; dry run that cannot write; role-tiered visibility enforced by the API; web library, form, preview, history, retry and role-tiered rendering; mobile path fallback; existing Beat jobs untouched.

## 4. Defects and gaps found (all new in this audit unless stated)

| ID | Severity | Finding | Evidence |
|---|---|---|---|
| F-01 | P1 | `PROBATION_ENDING` recipients are not branch-scoped. `permission_holder_user_ids` returns every user whose role grants `EMPLOYEE.CONFIRM` at COMPANY scope, which includes every `HR_ADMIN`; branch narrowing happens only at request time. A branch-limited HR administrator is notified (name, end date) about employees outside their branches. `reviewer_user_ids_for_employee` already solves this for approvals | `catalogue.py` probation `find_subjects`; `notification/producer.py` |
| F-02 | P1 | No automated test for the migration's downgrade or backfill; the CI migration job does not include the revision. Done by hand twice on scratch databases | `ci.yml` migration step |
| F-03 | P1 | Template version drift is unhandled. The rule stores `template_version` but nothing compares it; the key embeds the current version, so a bump changes every key and can re-send that day | `engine._key`, `service.save_rule` |
| F-04 | P1 | A rule with unknown template or invalid stored parameters is skipped with a log line and a counter only; the rule stays enabled and the administrator sees nothing | `engine._run_rule` |
| F-05 | P1 | No alerting on failed or dead sweeps or on a stalled `automation.run_due`. Counters exist; no alert, dashboard or automation-specific heartbeat | `engine.py`, `ops/` |
| F-06 | P2 | Pending-approval reminders are keyed per request per ISO week, so an approver reassigned within the week is not reminded until the next week | `catalogue.PendingApprovalTemplate` |
| F-07 | P2 | "Consecutive absence" was delivered as repeated absence (a recorded decision); weekly-off, holiday and approved-leave handling is inherited and untested through this template; employees with no reporting manager are dropped silently | `AbsencePatternTemplate` |
| F-08 | P2 | Web: nav item not permission-gated; no history date filter or detail drawer; retry has no confirmation | `nav-items.ts`, `history-panel.tsx` |
| F-09 | P2 | `lookups.company_tz_name` still returns `"UTC"` for a blank zone (unreachable on the run path, but a trap for future callers) | `lookups.py` |
| F-10 | P2 | Pending approval imports a private helper (`_stage_reviewers`) and does per-row lookups (N+1) up to the 2000-subject cap; a rule matching more than 2000 sends nothing and fails | `catalogue.py` |
| F-11 | P2 | Missing-punch re-notifies the same missing day daily for `lookback_days` (design, but undocumented in the card), in addition to the existing 10:00 e-mail | `MissingPunchTemplate` |
| F-12 | P2 | Task hard limit 1800 s versus sweep lease 1200 s: a very long sweep can be taken over while still running (safe, wasted work); `automation.run_company` is not `acks_late`, so a lost task waits for the next 15-minute tick | `celery_app.py`, `engine.py` |
| F-13 | P2 | PR #81 carries about 40 commits of unrelated features under an Automation title; reviewers and release notes will miss them | PR |
| F-14 | P3 | Suspended companies are not purged by retention; CI skip counts (23 unit, 81 integration) are not explained in the logs | `tasks.py`, CI |

## 5. Verdicts (detail in `FINAL_AUDIT_SUMMARY.md`)

| Decision | Verdict |
|---|---|
| Implementation completeness | Phase 1 about **68%** overall; feature code about four-fifths |
| PR merge readiness | **Ready to merge, with conditions** (a person merges; no unresolved merge blocker; F-01 and the unrelated-bundle risk must be acknowledged) |
| Staging readiness | **Ready for staging**, provided F-01 is fixed or the probation template is left off, and the staging plan in `PRODUCTION_READINESS_CHECKLIST.md` is run |
| Production readiness | **Not ready** (nothing verified outside CI; F-01 to F-05 open; no alerting) |
