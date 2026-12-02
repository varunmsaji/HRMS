# Automation Centre operator runbook

For the people who run the HRMS (on-call, support, a company administrator). It describes what the code does as built in Phase 1.1, not what was intended. Where something has never been run outside the test suite it says so. Commands are examples for the production compose layout used by the existing runbook (`docs/operations/OBSERVABILITY_RUNBOOK.md`); nothing here has been run against production.

## 1. How it works in one page

- Four fixed automations (Missing punch reminder, Repeated absence alert, Pending approval reminder, Probation ending reminder). Each only sends in-app notifications. None approves, rejects, confirms, reassigns or changes any record, and there is no e-mail action. A company turns each on, or leaves it off. Nothing runs for a company until an administrator turns a rule on.
- **The tick.** Celery Beat runs `automation.run_due` every 15 minutes (crontab `*/15`). It lists every ACTIVE or TRIAL company and queues one `automation.run_company` task each. A rule runs when the company's local time has passed the rule's "Run after" time and that rule has not yet been claimed for the company's business date, so a rule starts up to 15 minutes late and runs **once per rule per business date**. Rules in one company run independently; one failing does not stop another. Two copies of Beat, or a repeated tick, are harmless: the claim is a database row.
- **Company timezone.** "Run after" is a time of day in the company's timezone (Company settings), and the business date is the company-local date. If the timezone is blank or invalid the company's rules do not run, UTC is never substituted, and each enabled rule gets one visible "could not run" marker per day (below).
- **Per person.** A sweep finds the people a rule applies to (read only), then delivers one notification per person in its own transaction. A crash leaves no half-finished person. Success is recorded only when the notification really exists. A person already notified for the same period is never notified again, even on retry.
- **Retries.** A sweep or person that fails is retried on the next tick, three attempts in all, then it is DEAD for that day. A sweep that is running renews its lease every 30 seconds, so a live worker is never taken over however long it runs (the task's hard limit is 30 minutes); a worker that dies stops renewing, and its sweep is retaken at the first tick 20 minutes after its last renewal. A worker that finds it has lost its lease stops at once. The next day starts fresh.
- **History.** Executions older than 180 days are deleted daily at 03:45 (`automation.run_retention`).
- **Who sees what.** The company administrator sees everything. A company-wide HR administrator (no branch assignment) sees rule settings and each rule's last status only. A branch-limited HR administrator and a branch manager see rule settings only. Nobody below the administrator sees History, previews, counts or people, and the API refuses those directly with HTTP 403 `AUTOMATION_DETAILS_RESTRICTED`.

## 2. Reading the screen (`/app/automation`)

**Navigation.** The Automation link is shown only to people who hold `AUTOMATION.VIEW` (the API enforces access regardless).

**Needs attention / Needs review.** A card badge and a banner list rules that need a person:

| What you see | Cause | What to do |
|---|---|---|
| "Needs attention", last check Failed, Partly done or Gave up | a sweep failed, some people failed, or all attempts were used | open History, see section 4 |
| "Needs attention", "time zone is missing or not valid" | the company timezone is blank or invalid; the date shown is the UTC day it was noticed, labelled "(UTC)" | fix the timezone in Company settings; the rule runs normally at its next due tick |
| "Needs attention", "no longer exists in this version of the product" (`unknown_template`) | a rule exists for a template this build does not have, usually after a rollback or a retired template | an engineer decides: restore the build, or ask for the rule to be removed (a database action, section 9) |
| "Needs attention", "saved settings are no longer valid" (`invalid_params`) or "damaged" (`invalid_configuration`) | the stored settings fail validation | open the rule, correct, Save |
| "Needs review" and the rule is Off (`unsupported_template_version`) | the automation was updated after the rule was saved; the scheduler switched it off and audited it (`AUTOMATION_RULE_DISABLED_TEMPLATE_VERSION`) | review the settings, Save, Turn on; this re-validates and re-stamps the version |

A marker is written once per rule, reason and day, so it does not repeat every 15 minutes. After a correction the attention list clears as soon as the rule is saved or turned on; the rule then runs at its next due tick, for the same business date, without resending anything already sent.

**History tab** (administrator only). Filters: Automation, Outcome, "people" or "daily checks", and a From and To date (the company business date, inclusive). A "daily check" row is one rule for one day; people rows are one notification each. Statuses: Waiting (PENDING), Running, Done (SUCCEEDED), Partly done (PARTIAL: some people failed or were busy, retried next tick), Failed, Skipped, Gave up (DEAD). A Skipped person usually means no active login or no reporting manager (`no_recipient`); a Skipped daily check carries a reason (the table above). The Details column gives the reason in words.

## 3. FAILED and DEAD

- **A daily check FAILED** means discovery or delivery raised, (there is no longer a limit on how many people a check may match; see `SCALE_AND_BATCHING_DESIGN.md`). It is retried automatically; a try that delivered nobody new counts toward three, one that made progress does not. **DEAD** means three tries in a row made no progress; nothing more happens for that rule that day.
- **A daily check "In progress"** (stored as `PENDING`, `trace.phase = continuing`) is a large company being worked through over several 15-minute ticks. It is healthy; it carries on by itself and is never alerted on. It becomes `PARTIAL` with `expired_unfinished` only if the company's day ends first, and that is listed under needs attention. `DEAD` with `discovery_limit` means a fixed-size template (repeated absence) returned more than its single-pass limit; it is not retried.
- **A person FAILED** means the notification could not be created (`delivery_incomplete`) or an unexpected error occurred (`delivery_error`); it retries on later ticks until three attempts, then DEAD.
- Logs: `automation.sweep_unhealthy` (company, rule, template, status), `automation.sweep_error` (the cause), `automation.delivery_error`. They contain ids and counts, never people.

## 3a. Stopped checks (Gate 1 remediation)

- **`PARTIAL` with `expired_unfinished`:** the company's day ended before everyone was told. Those already told are not told again; the next day's check starts afresh (date-based reminders such as missing punch are sent again under the new day's identity, week-based ones continue). The rule stays under Needs attention for 24 hours. It cannot be retried as a whole; retrying one failed person still works and never closes it.
- **`PARTIAL` with `rule_disabled`:** the rule was switched off while its check was unfinished. Switching it back on the same day continues the check.
- **A suspended or closed company:** the scheduler does not run it, but the daily housekeeping (03:45) still marks its unfinished checks `expired_unfinished` once their day has passed (and ages out its old history). A company with no valid time zone is skipped.
- **A preview that says "at least N":** it stopped early to stay quick; the real check is not limited that way.
- **A retry refused with `NOT_RETRYABLE_LOOKUP_INCOMPLETE`:** the person could not be looked up in time; nothing was changed. Try again later.

## 4. Retrying safely

Only a company administrator (with `AUTOMATION.MANAGE`) can retry, from History (the button asks "Try this notification again?" first; nothing is sent until it is confirmed), only a **person** row that is Failed or Gave up, and only while the rule is on. Retry grants a fresh three attempts, re-checks that the person still qualifies (otherwise the row is closed as Skipped, "no longer applies"), and then delivers once: an action that already succeeded, or a notification that already exists, is never sent again. Daily checks cannot be retried by hand; they retry on their own. The API refuses a retry with 409 `NOT_RETRYABLE_*` and says why. Never edit execution rows to force a resend.

## 5. Disabling a rule

Turn off on the rule's card (immediate, no confirmation needed, nothing is lost), or `POST /v1/automation/rules/{code}/disable` with the rule's `If-Match` version. It stops at the next tick. History is kept. There is no global kill switch by decision. To stop all automation for every company, an engineer removes the `automation-run-due` Beat entry and redeploys (section 9).

## 6. A stalled scheduler

```bash
docker compose -f docker-compose.prod.yml exec -T worker python -m hrms.ops.job_health
```

Read these checks (all `ok: true` is healthy):

| Check | Meaning | If failing |
|---|---|---|
| `scheduler_heartbeat` | Beat, the broker and a worker are alive | the general worker or Beat problem in `OBSERVABILITY_RUNBOOK.md` section 7 |
| `automation_tick` | `automation.run_due` last ran this many seconds ago (limit 1800) | Beat is alive but is not scheduling automation: restart `beat` so it loads the new entry; check `docker compose ... logs beat` |
| `automation_dispatched` | companies the last tick queued; 0 fails | no ACTIVE or TRIAL company found, or listing failed |
| `automation_completion` | last time any company's run finished without raising (limit 1800) | workers are not consuming, the queue is backed up, or every run is raising |

Expect `automation_tick` and `automation_completion` to read as never written for up to 15 minutes after the first deploy of this version. Restarting `beat` and `worker` is safe at any time (all automation tasks are idempotent). Run exactly one `beat`. Do not purge the queues.

## 7. A worker failure

1. `docker compose -f docker-compose.prod.yml logs --since 30m worker | grep -E 'automation\.|celery_task_failed'`.
2. A crash mid-sweep: the sweep is retaken at the first tick 20 minutes after the worker's last lease renewal, and unfinished people are delivered once; finished people are not repeated. If the worker is killed three times for the same rule in one day, that day's check for the rule goes DEAD; it runs again tomorrow.
3. A very slow sweep (p95 over 15 minutes, alert `AutomationSweepSlow`) is not taken over while it is alive, because it renews its lease. Find the rule from the `template` label and the company from `automation.sweep_unhealthy` or the task duration, and escalate; the task's 30-minute hard limit still ends a sweep that long, and the next tick resumes it.
4. `automation.heartbeat_failed` means Redis refused a heartbeat write; the task itself is not affected, but the monitor will go red.

## 8. Metrics, alerts and what to do

Scraped through the private authenticated `/metrics` (Prometheus is an optional component in this repository; nobody is notified unless Alertmanager or `HRMS_ALERT_COMMAND` is configured, which is an open decision). Series: `hrms_automation_sweeps_total{template,status}`, `hrms_automation_executions_total{template,outcome}`, `hrms_automation_rule_skips_total{reason}`, `hrms_automation_sweep_duration_seconds{template}`, and the gauges `hrms_automation_tick_age_seconds`, `hrms_automation_completion_age_seconds`, `hrms_automation_last_tick_companies_queued`. None carries a company or person.

| Alert | First action |
|---|---|
| `AutomationTickStale`, `AutomationTickMissing`, `AutomationCompletionStale`, `AutomationNothingQueued`, `AutomationTaskFailing` | section 6, then 7; runbook anchor `automation-scheduler` |
| `AutomationSweepDead`, `AutomationSweepsFailing`, `AutomationDeliveryFailing`, `AutomationSweepSlow` | the `template` label names the automation; find the company in `automation.sweep_unhealthy`; read the cause in `automation.sweep_error`; the administrator sees it under Needs attention; anchor `automation-failed-sweeps` |
| `AutomationRuleCannotRun`, `AutomationExcessiveSkips` | the `reason` label; section 2's table; anchor `automation-rules-skipped` |
| `AutomationRetentionStale`, `AutomationRetentionFailing` | history older than 180 days is not being purged; nothing else is affected; fix the worker or database problem; the purge is idempotent; anchor `automation-retention` |

Without Prometheus, `infra/monitoring/hrms_monitor.sh` (cron, every 5 minutes) reports the heartbeat stages through `job_health`, and the signals `automation_sweep_failures` (FAILED or DEAD) and `automation_rules_skipped`. It is stateless: it alerts on every failing run and sends no "recovered" message. Alerts resolve by themselves once their expression is false; there is no built-in acknowledgement, which would be an Alertmanager silence once one is configured.

## 8a. Rule-level alerts (Gate 2)

The alert meanings, likely causes, PromQL and recovery for rule errors, expired or stalled checks, retries, lease loss and delivery are in `docs/operations/OBSERVABILITY_RUNBOOK.md` sections 18.5 to 18.10 and 19; the metrics are listed in `RULE_LEVEL_MONITORING.md`. Healthy continuation ("In progress") fires nothing.

## 9. Recovery and rollback

Recovery order for any automation incident: (1) confirm `job_health` is green or understand which stage is not; (2) fix the cause (timezone, settings, worker, Redis, database); (3) let the next tick run, or retry failed people from History; (4) confirm the sweep is Done and the alert has resolved; (5) write down the first-seen time, the template and the company.

Rollback, mildest first: **disable the rule** (card, any time); **remove the `automation-run-due` Beat entry and redeploy** (stops all new runs, data stays, the screen still works read-only); **redeploy the previous image** (builds from before the Automation Centre do not use the new tables; a rollback to the Phase 1 build, before Phase 1.1, uses the old idempotency key format that included the template version, so a rule that already ran that day can send once more); **`alembic downgrade 20261125090000`** (last resort: drops the three Automation tables and removes both permissions and every role grant of them, including custom roles; rule configuration and history are lost; it does not recall notifications already sent). The migration downgrade, backfill and re-upgrade are tested on a disposable database (`test_automation_migration.py`).

**Needs database or infrastructure approval, never an operator improvisation:** any manual change to `automation_*` rows (including deleting a rule whose template no longer exists), `alembic upgrade` or `downgrade`, removing or editing a Beat entry, restarting production containers, changing `PUSH_PROVIDER`, configuring Alertmanager or `HRMS_ALERT_COMMAND`, and changing a company's timezone value in the database instead of through Company settings.

## 10. Known limitations

In-app notifications only; four fixed automations; up to 15 minutes late; once per rule per business date; three attempts in a row that deliver nobody lose that rule's check for the day; a very large company is worked through over several ticks (not all at once), and the time budget, page size and per-pass limit are provisional and unmeasured on real hardware; push is best-effort and off by default; missing-punch reminders repeat daily for the same missing days while they are in the look-back window (by design); repeated absence is "repeated", not "consecutive"; a reviewer reassigned after today's check is reminded at the next business day's check, not the same day (the daily check runs once per rule per business date), and the previous reviewer's earlier reminder is left as it was; there are no branch-scoped figures; "company-wide HR" means an HR administrator with no branch assignment; alerts are defined and tested but delivery is not configured; none of this has run in staging or production.
