# Staging verification

**Staging was not performed.** Nothing in Phase 1.1 touched a staging, shared, or production system: no deployment, no migration against a shared database, no live push, no real notification, no VPS access. Everything in `TEST_RESULTS.md` ran on a developer machine against throwaway containers and a disposable database, or in the test suites. A green local run is not staging evidence, and neither is a green CI run.

## What staging must prove (none of it has been done)

| # | Check | Why local evidence is not enough |
|---|---|---|
| 1 | Apply the three PR #81 migrations in order to a staging copy; run `downgrade -1` and upgrade again; confirm row-level security is forced on the three tables | tested on empty and synthetic databases only |
| 2 | Real Celery: two Beat processes, two or more workers, one Redis, one Postgres; enable one rule for one test company; over several ticks exactly one notification per person and one `SUCCEEDED` check per rule per day | all concurrency evidence is in one process or one database; no real worker or Beat ran |
| 3 | The three heartbeat stages: `hrms:automation:tick` and `:completion` change every 15 minutes in the real Redis; `job_health` is green; `/metrics` shows the new gauges and counters | exercised against a local Redis and in unit tests, never by a real Beat |
| 4 | Alerting delivery: the 13 `Automation*` rules loaded in Prometheus; kill the worker and see `AutomationTickStale` and `AutomationCompletionStale` fire and resolve; the destination (Alertmanager or `HRMS_ALERT_COMMAND`) configured | the rules are valid and unit-tested with promtool; no Prometheus ran and no alert was delivered |
| 5 | Four logins in a real browser: company administrator, company-wide HR, branch-limited HR, branch manager; the screen matches the tier and direct API calls to history, preview and retry return 403 for the last three | no browser test ran (Playwright was skipped by decision); only the API integration tests and component tests prove it |
| 6 | The four end-to-end scenarios (missing punch, repeated absence, pending approval incl. a reassigned approver, probation ending) with one fixture employee each; a second tick sends nothing; turning the rule off stops it | simulated by the engine tests |
| 7 | A multi-branch company: who receives the probation notice | covered by integration tests with synthetic branches |
| 8 | Android: tap each of the four notification types in foreground, background, killed and signed-out states; probation opens the employee list | the tap flow is tested in the widget-test harness, not on a device |
| 9 | FCM with test Firebase credentials: an automation notification reaches a test phone; with push disabled nothing is queued | no live push was sent |
| 10 | A company with a blank or invalid time zone: "Needs attention", one History row per day, nothing sent; fixing it resumes normal runs | tested in the engine and API tests |
| 11 | Existing jobs still fire: attendance reminders, digests, e-mail outbox, termination sweep, heartbeat | unchanged code, covered by their existing tests |
| 12 | Retention with an aged row; the rollback ladder in `OPERATOR_RUNBOOK.md` rehearsed once | tested on synthetic rows; never rehearsed |
| 13 | The real-data upgrade of the migration (existing roles and companies) | synthetic fixtures only |

## Also not performed

Playwright browser tests for these screens: no spec was written or run. The repository's browser harness (`docs/testing/qa_harness/browser_stack.sh`) hard-codes a QA root under `/media/varun/varun13/...` and refuses to start anywhere else, so it cannot run on this machine without changing the harness. Building a separate local stack was started and abandoned by decision; the scaffolding was removed. Mobile device or emulator runs: none.
