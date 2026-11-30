# Production readiness checklist

Audit date 30 Nov 2026, PR #81 at `601b239`. A green CI pipeline is not production readiness: CI proves the code passes its own tests on a fresh database. It does not prove the migrations, schedules, push delivery, browser behaviour or alerting work on a real environment. This document supersedes the checklist in `RELEASE_CHECKLIST.md` where they differ; that file remains the working checklist for the merge itself.

## 1. Independent readiness assessment

| Dimension | Rating | Basis |
|---|---|---|
| Code completeness | Mostly ready (about 80% of the feature code) | `FEATURE_COMPLETION_MATRIX.md`; open defects F-01, F-03, F-04 |
| Test completeness | Not ready for production | strong API, security and web tests; no Playwright, real-process concurrency, FCM, browser HR tiers or staging runs |
| Database readiness | Ready for staging | additive migrations, RLS forced, composite keys, grants verified on scratch databases and CI; no automated downgrade or backfill test; not applied anywhere shared |
| Security readiness | Ready for staging, with F-01 fixed first | RLS and API visibility tiers proven as `hrms_app`; probation recipients not branch-scoped |
| Operational readiness | Not ready | no alerting, no operator note, no rehearsal |
| Monitoring | Partial | counters exist; no dashboard or alert evidence |
| Alerting | Absent | none for failed or dead sweeps or a stale `run_due` |
| Backup and recovery | Partial | checklist step only; history is disposable, rule configuration is not |
| Deployment readiness | Partial | dependencies known (migrations, API, worker and Beat restart, web); never rehearsed |
| Rollback readiness | Partial | ladder documented; downgrade run only on scratch databases |
| User acceptance | None | no company has enabled a rule; no UAT |

## 2. Verdicts

1. **Ready for merge: yes, with conditions.** CI is green at the final head, the PR is mergeable and clean, the remediation is committed, and no merge blocker was found in this audit. A **person** must merge because the PR changes `apps/api/alembic/versions/` (the auto-merge workflow refuses). Conditions: the reviewer acknowledges that the PR is 40 commits and 453 files of mixed work under an Automation title (F-13); F-01 is recorded as a must-fix before any multi-branch company enables the probation template; no rule is enabled by the merge (rules start disabled and none exist).
2. **Ready for staging: yes**, once the staging environment can run Beat, a worker, Redis and Postgres as in production, and either F-01 is fixed or the probation template stays off. Staging is where the missing evidence must be produced.
3. **Ready for production: no.** Blockers are in section 5.
4. **Not ready, with specific blockers:** section 5 lists them.

## 3. Merge prerequisites

- [x] CI green at the final PR head (`601b239`, run 46396047514).
- [x] One Alembic head; chain `20261124090000` to `20261125090000` to `20261126090000`; scratch-database upgrade, downgrade and backfill run by hand.
- [x] Automation commits touch no shift, schedule or roster file; `organisation/service.py` change is 18 Automation lines.
- [x] No dependency, lockfile or workflow change.
- [ ] A person with merge rights reviews the three migrations and merges (the bot's repeated comment says so).
- [ ] The reviewer acknowledges the 40-commit bundle and the F-01 condition.
- [ ] Optional but recommended before merge: add the migration downgrade and backfill test (F-02).

## 4. Staging requirements (none done)

1. Apply the three migrations to a staging copy of real-shaped data; run `downgrade -1` and upgrade again; confirm RLS forced on the three tables.
2. Two Beat processes, at least two workers, one Redis, one Postgres. Enable one rule for one test company; over several ticks confirm exactly one notification per subject and a single `SUCCEEDED` sweep per rule per day. Kill a worker mid-sweep and confirm recovery after the 20-minute lease.
3. The four end-to-end scenarios from `TESTING_STRATEGY.md`, one fixture employee each, including a second tick that sends nothing and turning the rule off.
4. Real browser sessions for each tier: company administrator, company-wide HR (no branch), branch-limited HR, branch manager. Direct API calls to history, preview and retry return 403 for the last three.
5. FCM with test Firebase credentials: an automation notification reaches a test phone; with push disabled nothing is queued.
6. Android: tap each of the four notification types in foreground, background, killed and signed-out states; probation opens the employee list.
7. A company with a blank or invalid time zone shows "Needs attention", one History row per day, no notifications; fixing the zone resumes normal runs.
8. A multi-branch company: confirm which HR users receive the probation notice (F-01).
9. Existing jobs still fire on schedule: attendance reminders, digests, email outbox, termination sweep, heartbeat.
10. Retention with an aged row.

## 5. Production blockers

| Blocker | Why |
|---|---|
| Staging verification above not done | nothing has run outside CI |
| F-01 probation recipient scoping | privacy across branches |
| F-03 and F-04 | silent resend or silent skip after a template change |
| F-05 no alerting | failures would go unnoticed |
| Operator note and rollback rehearsal | on-call cannot act |
| Product sign-off on D3 tiers and the "company-wide HR" definition | access policy |

## 6. Production deployment dependencies

Migrations applied first; then API, worker and Beat restarted together so `automation.run_due` (every 15 minutes) and `automation.run_retention` (03:45) are registered; web release for `/app/automation`; mobile release independent; `PUSH_PROVIDER` stays `disabled` unless separately approved. Confirm each company's `timezone` is correct before enabling any rule. Take a database backup before upgrading (the PR carries three revisions).

## 7. Rollback

Preferred: disable the rule. Next: remove the `automation-run-due` Beat entry and redeploy (there is no global kill switch by decision). Next: redeploy the previous image (the tables are unused by older code). Last resort: `alembic downgrade 20261125090000`, which drops the three tables and both permissions with every role grant (custom roles included) and loses rule configuration and history. Notifications already sent cannot be recalled.

## 8. Known limitations

In-app notification only; four fixed templates; no custom rules; up to 15 minutes late; one sweep per rule per business date; three crashed attempts lose that day's sweep for that rule; more than 2000 matches sends nothing; push is best-effort and at most once; run visibility is tiered with no branch-scoped figures; invalid time-zone markers are dated with the UTC day noticed; no mobile automation screens; automation notifications deep-link to web paths with mobile fallbacks.
