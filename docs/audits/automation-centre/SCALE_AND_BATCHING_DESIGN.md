# Scale and batching design (Phase 1.2, Gate 1)

Status: **implemented locally, not yet reviewed by a person, not run in staging.** This describes what the code does, not a plan. The approved design (Option A, revised: keyset-paged discovery, stateless rescan, no cursor, no migration) is what was built.

## The problem it replaces

A sweep loaded every subject into memory and, above `MAX_SUBJECTS_PER_SWEEP` (2000), failed the whole rule, sent nothing, retried every tick and went `DEAD` after three attempts. Pending approval makes one subject per request per reviewer, so 300 requests with 7 reviewers (2,100 subjects) lost the rule for the day. `MISSING_PUNCH` could cross the cap in a company of about 2,500 employees on a bad day.

## What it does now

| Concern | Behaviour | Where |
|---|---|---|
| Discovery | A template returns a *page* of subjects in a stable keyset order. A template is `paged = True` or unpaged (one page). | `templates.py` (`SubjectPage`, `find_subject_page`), `catalogue.py` |
| Resuming | **No stored cursor.** Each claim scans from the first page, skips finished subjects with one batched lookup per page, and delivers the rest. | `engine._run_rule`, `engine._finished_keys` |
| Per-run limits | Time budget (`TASK_BUDGET_SECONDS` 600) shared fairly across a company's rules; no new page within `PAGE_MARGIN_SECONDS` (60) of the end; optional `MAX_SUBJECTS_PER_RUN` (off). | `engine.run_company`, `_run_rule` |
| Memory | At most `PAGE_SIZE` (500) source rows and their subjects at a time. | `templates.PAGE_SIZE` |
| Whole-sweep limit | **None** for any of the four templates (all are paged). `SINGLE_PAGE_LIMIT` (10,000) still guards a future *unpaged* template: above it the sweep ends `DEAD` with `discovery_limit`, never truncated silently. | `engine._run_rule` |
| Unfinished sweep | Stored as `PENDING` with `trace.phase = "continuing"` (and `trace.stopped` = `budget`, `cap` or `date`). Nothing reads `PENDING` as a problem. The next tick claims it again. | `engine._finish_sweep` |
| Success | `SUCCEEDED` only after the last page and with no failed or busy subject. | `engine._run_rule` |
| Attempts | `attempt` = consecutive claims that made no progress. A claim is productive when more subjects are finished than when the previous claim began (`trace.done_at_last_claim`), read from committed rows, so a worker that dies after delivering some people is not penalised. Three unproductive claims: `DEAD`. A row with no recorded baseline keeps the old "every claim counts" behaviour. | `engine._claim_sweep` |
| Day boundary | The run stops between pages if the company's date changes. The next day's first tick marks yesterday's unfinished sweep `PARTIAL` / `expired_unfinished` (visible, unhealthy). | `engine._expire_unfinished` |
| No budget left | A rule is not claimed at all (no attempt spent) when the run has no time left. | `engine._run_rule` |

## Paged templates

| Template | Order and cursor | Notes |
|---|---|---|
| `PENDING_APPROVAL` | per request kind, `(waiting since, id)`; cursor `kind|timestamp|id` | `limit` counts requests; each becomes one subject per reviewer. Reviewers are resolved per page with the existing batched helper. |
| `MISSING_PUNCH` | employees by `employee_id`, then managers by manager id (summed in SQL); cursor `E:<id>` / `M:<id>` | A team's days are summed in SQL, so a page never needs a whole team. **Correction:** an earlier version of this note said two overlapping assignments would now count for both managers. That cannot happen: `employee_assignment_no_overlap` (an `EXCLUDE USING gist` on employee and date range, with no `WHERE`) allows at most one assignment per employee on any date, so the old "last row wins" and the new `DISTINCT` aggregation agree. |
| `PROBATION_ENDING` | `(probation end date, employee id)`; cursor `date|id` | Recipient and openability resolution runs per page. |
| `ABSENCE_PATTERN` | managers by employee id; cursor is the last manager's id | Paged in the Gate 1 remediation. A page is a set of managers with a login and their whole teams (a team is never split, so a manager gets one complete note); the alerts are computed for that team only through `SummaryFilters.visible_employee_ids`. A page stops adding managers at `ABSENCE_TEAM_CAP` (2000 people, provisional); one manager is always taken. |

## Guarantees and how they hold

* **No silent truncation.** Paged templates have no ceiling; the unpaged one fails visibly (`DEAD`, `discovery_limit`, log `automation.discovery_limit`).
* **Idempotency is unchanged.** Same keys (`rule:type:id:period`), same per-subject transaction (notification, action row and status together), same `notify` dedupe key. Continuation, retry and crash recovery all go through that one path.
* **Concurrency.** The sweep lease and renewal are unchanged; the claim is one atomic `UPDATE`. Two workers on one sweep cannot both hold it; if one loses the lease it stops, and per-subject `SKIP LOCKED` covers the overlap.
* **Live data.** Eligibility is evaluated live, page by page. A subject that appears behind the scan is picked up on the next claim while the sweep is unfinished; once a sweep is `SUCCEEDED` for the date, later qualifiers wait for the next day (product Decision D, unchanged). A subject that stops qualifying before its page is reached is never told.
* **No migration.** `PENDING` is an allowed status, the lease check only constrains `RUNNING`, `failure_code` and `trace` are free-form within the 2048-byte limit (the run's figures are a few hundred bytes).

## What is *not* done

* Provisional values (page 500, budget 600 s, margin 60 s, single-pass limit 10,000) are **unvalidated**; they are constants in the code, not yet environment settings.
* Rescanning cost grows with already-finished subjects; whether a resume hint is needed is a benchmark question.
* Push: one Celery task per notification on the shared `default` queue is unchanged. `MAX_SUBJECTS_PER_RUN` exists to pace it but is off.
* The pending-approval and attendance queries have not been `EXPLAIN`ed at realistic volume; any index would be a separate, approved migration in another module.
* Undelivered subjects have no rows of their own; remaining work is recorded as a continuing sweep and a count of what is finished, not as per-subject pending rows.
* Nothing here has run on a real Celery worker or two Beat processes.

## Gate 1 remediation (what changed after the review)

| Finding | Change |
|---|---|
| A manual retry could close an expired, unfinished sweep | `_close_sweep_if_clear` closes only a sweep with no `failure_code` and `trace.complete` not false. A run writes `trace.complete` (and `trace.discovered` when complete). `SUCCEEDED` is written only by a run that read the last page, or by that guarded close. |
| `ABSENCE_PATTERN` | Paged by manager (above). The quadratic loop in `attendance/patterns.py` (every alert scanned every flagged person's days) is now a lookup by person: measured **old** 0.86 / 3.4 / 12.9 / 50.4 s versus **fixed** 0.09 / 0.20 / 0.26 / 0.38 s for 1,000 / 2,000 / 4,000 / 8,000 flagged people (same machine, same data, statistics analysed, warm-up run first). Alert output is unchanged: the attendance endpoint and digest tests pass, and a randomised check against an independent reference passes. |
| Real-template paging untested | `test_template_paging.py` (13) walks the real templates at small page sizes; three mutations (drop the id tie-break, skip a phase, skip a kind) are each caught. |
| Dry-run and retry unbounded | A preview reads at most `DRY_RUN_MAX_PAGES` (20) or `DRY_RUN_MAX_SECONDS` (8 s), and every statement is cut off after `SCAN_STATEMENT_TIMEOUT_MS` (5 s); if it stops early the API says `total_exact: false` and the screen says "at least". A manual retry looks the person up first (200 pages / 30 s) and, if it cannot finish, refuses with `NOT_RETRYABLE_LOOKUP_INCOMPLETE` and changes nothing (a `DEAD` subject is not resurrected, and "ran out of room" is never reported as "no longer applicable"). All values provisional. |
| Expiry edges | Expiry runs even when no rule is enabled. Switching a rule off closes its continuing sweep as `PARTIAL / rule_disabled`; switching it back on the same day lets it carry on. The budget and the date are checked only before a real, undelivered subject; tails of finished subjects and an empty last page are read to their end (scan grace 60 s), so a sweep with nothing left ends `SUCCEEDED`, not "continuing". A rule whose sweep expired unfinished stays under Needs attention for 24 hours. |
| History reported the last run | `GET /automation/executions` adds `totals` to a daily check, counted from the per-person rows (succeeded, skipped, dead, failed, pending, finished). The screen says "N found: ..." for a complete check, "In progress: X done so far (this run: Y)" for a continuing one, and never shows a remaining count it cannot know. "People notified" is per subject (one subject can notify several people); a notification count is not tracked. |

**Still not done:** nothing here has run on a real Celery worker or two Beat processes; the provisional values are unvalidated; a partial index on `leave_application` is recommended by the plan evidence but is a migration and is **not** made (see `QUERY_PLAN_EVIDENCE.md`); the alerts for expired and continuing-stalled sweeps belong to Gate 2.

### Second remediation pass (this review round)

| Item | What changed and why | Evidence |
|---|---|---|
| Suspended or closed companies | The scheduler only runs active companies, so their unfinished sweep would read "in progress" until reactivation. The daily `automation.run_retention` now fans out to **every** company (`_list_all_company_ids`; the `company` table is not tenant-scoped) and each runs `housekeep_company`: expire stale sweeps, then purge history. Side effect, intended: suspended companies' history now ages out too. A company with no usable time zone is left alone (no date is guessed). | 5 integration tests + 1 unit test; mutation (housekeeping not expiring) caught |
| Very large teams | `ABSENCE_PATTERN` reads the pattern service in chunks of `ABSENCE_ALERT_CHUNK` (5,000, provisional) people, merged and re-ordered with the service's own `alert_sort_key`. One unchunked call for a team above about 32,767 people would exceed asyncpg's query-parameter limit (asyncpg's documented maximum; an unchunked control run was **not** executed). | spy test: no call sees more than a chunk, every person read once, lines in the same order as one company-wide call; mutation caught; **40,000 reports under one manager completed in one page, one complete note, 62 s** (local, 8 bounded calls) |
| `patterns.py` kept narrow | The per-alert date logic became a pure function `matching_dates` and the order a function `alert_sort_key`; the service's behaviour is unchanged. The original loop is kept verbatim in a unit test as the oracle. | 28 unit tests (25 random histories, every kind and weekday) equal the original scan, same order; attendance API and digest suites pass |
| History: "found" versus today's rows | Weekly reminders found again the next day are already done and have no rows of their own. A finished scan reports the difference as "N already done earlier"; a continuing one reports no remaining count. People waiting for a retry are shown as "waiting". | web tests; a real-template test (Monday then Tuesday) |

**Not attempted:** 10 million rows (needs several GB; the machine's root disk has about 6 GB free). **Not done:** the partial index migration, anything on a real worker or two Beat processes, any device or real push.
