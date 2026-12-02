# Monitoring and alerting (F-05)

Phase 1.1, local implementation. The repository already had a monitoring architecture (Prometheus rules with promtool tests, generated Grafana dashboards, a host monitor script fed by `job_health` and structured logs, catalogues and a runbook under `docs/operations/`), so this work extends it and adds nothing parallel. "Executed" means a command was run in this session; **no alert has fired or been delivered anywhere, and no Prometheus, Grafana or Alertmanager is running in any environment I could see.**

## 1. What existed and what was missing

Existing and reused: `health.scheduler_heartbeat` (Beat, broker and a worker are alive), the generic Celery series (`hrms_celery_task_last_success_timestamp_seconds`, `hrms_celery_task_failures_total`, duration, queue wait), `infra/monitoring/prometheus/alerts.yml` with `alerts.test.yml`, `hrms_monitor.sh` and `python -m hrms.ops.job_health`, and a static test (`test_observability_config.py`) that every alert references an exported series, has a catalogue entry and a runbook anchor, and never groups by an identifying label.

Missing (audit F-05): the two automation counters were defined in `engine.py` and not registered with the observability module; no alert, dashboard panel, log signal or heartbeat mentioned Automation at all; nothing distinguished "Celery is alive" from "automation ran".

## 2. What was added

### Metrics (all in `core/observability/metrics.py`, registered in `ALL_METRICS`)

| Series | Labels | Meaning |
|---|---|---|
| `hrms_automation_sweeps_total` | `template`, `status` | final status of each rule sweep: SUCCEEDED, PARTIAL, FAILED, and DEAD (counted once, on the transition, when attempts run out) |
| `hrms_automation_executions_total` | `template`, `outcome` | per-person outcomes (succeeded, skipped, failed, dead, done, busy) |
| `hrms_automation_rule_skips_total` | `reason` | rules that could not run, once per rule, reason and day |
| `hrms_automation_sweep_duration_seconds` | `template` | claim to final status; buckets reach the 1200 s lease |
| `hrms_automation_tick_age_seconds`, `hrms_automation_completion_age_seconds`, `hrms_automation_last_tick_companies_queued` | none | gauges derived at scrape time from the heartbeat checks (absent, not 0, until the stage has run once) |

`template`, `status` and `reason` were added to `ALLOWED_LABELS` deliberately: each is a closed, code-defined set (registered template codes, four statuses, the reasons in `engine.MARKER_REASONS`). No company, employee, user or notification identifier is, or can be, a label.

### Heartbeat, one key per stage

| Stage | Written by | Key (application Redis, TTL 1 day) | Check in `job_health` |
|---|---|---|---|
| Scheduler process alive | `health.scheduler_heartbeat` (existing) | `hrms:health:scheduler_heartbeat` | `scheduler_heartbeat` |
| Scheduler tick executed, and what it queued | `automation.run_due`, after queueing | `hrms:automation:tick` = `<iso time>\|<companies queued>` | `automation_tick` (age) and `automation_dispatched` (0 queued fails) |
| Task completed | `automation.run_company`, after a run that did not raise | `hrms:automation:completion` = `<iso time>` | `automation_completion` (age) |

Default threshold `HRMS_AUTOMATION_MAX_AGE_SECONDS=1800` (two missed ticks). A key that was never written, or holds an unreadable value, reads as failing (never as fresh); expect that for up to one tick after the first deploy. A Redis failure while writing a heartbeat is logged (`automation.heartbeat_failed`) and never fails the task. A green `scheduler_heartbeat` with a stale `automation_tick` is the case this exists for: Beat is alive but not scheduling automation.

### Log events (host monitor and on-call)

`automation.sweep_unhealthy` (status FAILED, PARTIAL or DEAD; fields `company_id`, `rule_id`, `template`, `status`, `failure`, `subjects`, `failed`, `busy`: ids, a code and counts only), `automation.rule_skipped` (company, rule, reason), plus the existing `automation.sweep_error`, `automation.rule_failed`, `automation.too_many_subjects`, `automation.delivery_error`, `automation.sweep_lease_lost`. `hrms_monitor.sh` gained two checks: `automation_sweep_failures` (FAILED or DEAD, high) and `automation_rules_skipped` (medium); PARTIAL does not page because it is retried on the next tick.

### Alert rules (`alerts.yml`, group `hrms-automation`, 13 rules, 49 in the file)

| Alert | Severity | Fires when | Window and `for` |
|---|---|---|---|
| `AutomationTickStale` | high | tick heartbeat older than 1800 s | 5 m |
| `AutomationTickMissing` | high | the tick heartbeat was never written while Redis is readable | 30 m |
| `AutomationCompletionStale` | high | no company run finished for over 1800 s (gauge present) | 5 m |
| `AutomationCompletionMissing` | high | completion gauge absent while probe up and tick fresh (F-1) | 30 m |
| `AutomationNothingQueued` | high | the last tick queued 0 companies | 30 m |
| `AutomationSweepDead` | high | any sweep died in the last hour (per template) | 0 m |
| `AutomationSweepsFailing` | high | 2 or more FAILED sweeps in an hour (per template) | 0 m |
| `AutomationTaskFailing` | high | an `automation.*` Celery task failed in 30 m (per task) | 0 m |
| `AutomationDeliveryFailing` | warning | 3 or more failed or dead people in an hour (per template) | 0 m |
| `AutomationRuleCannotRun` | warning | a rule skip was recorded in the last hour (per reason) | 0 m |
| `AutomationExcessiveSkips` | warning | 25 or more skipped people in 6 h (per template) | 0 m |
| `AutomationSweepSlow` | warning | sweep p95 over 900 s | 15 m |
| `AutomationRetentionStale` | warning | `run_retention` has not succeeded for 36 h | 30 m |
| `AutomationRetentionFailing` | warning | a purge task failed in the last day | 0 m |

Every threshold is provisional, as the repository's other alerts are (`docs/operations/OBSERVABILITY_ALERT_CATALOG.md` section 3).

### Dashboard

Seven panels were added to "HRMS - D. HRMS operations" (sweeps by status, people outcomes, rules that could not run, sweep duration p95, heartbeat ages, companies queued by the last tick, automation task failures) through `generate_dashboards.py`; the generated JSON was regenerated and only that file changed.

## 3. How the requirements are met, and what is not

| Requirement | Met by | Limit |
|---|---|---|
| Identify the affected automation and the failure category | `template` and `status`/`reason`/`task`/`outcome` labels in each alert | |
| Company-safe identifiers | the alert text names the log event; `automation.sweep_unhealthy` and `automation.rule_skipped` carry `company_id` and `rule_id` | a company id is deliberately **not** a metric label (cardinality and privacy), so an alert alone does not name the company |
| No employee data or notification content | labels are closed code sets; the log events carry ids and counts only; asserted by tests | |
| No alert storm | `increase()` windows, `for:` delays, a marker once per rule, reason and day, a DEAD counted once, PARTIAL not paging, grouping by template, reason or task only | tuned from reasoning, not from a production baseline |
| Recovery | automatic: a Prometheus alert resolves when its expression is false; the host monitor is stateless | `increase()` alerts take their window (up to an hour) to resolve |
| Acknowledgement | not implemented here: it needs an Alertmanager silence, and the repository leaves routing and Alertmanager as an open decision (`OBSERVABILITY_ALERT_CATALOG.md` section 1) | **no alert is delivered to anyone until that decision is made** |
| A counter is not an alert | each counter above is referenced by a rule that has a promtool test | |

## 4. Tests (all executed locally)

| What | Evidence |
|---|---|
| Alert rules are valid | `promtool check rules`: 49 rules, SUCCESS |
| Alert behaviour | `promtool test rules alerts.test.yml`: SUCCESS, including 15 new cases (stale and fresh tick, never-written tick, nothing queued, completion stale, dead sweep with exact labels and annotations, one failed sweep quiet and two alerting, rule that cannot run, slow and quick sweeps, task failure by name, retention stale and recent, purge failing, excessive skips, repeated delivery failures). A deliberately wrong series made the run FAIL |
| Failed sweep increments FAILED, is timed and logged with only company-safe fields | `test_a_failed_sweep_moves_the_failed_counter_logs_it_and_times_it` |
| Dead sweep counted once and never again | `test_a_dead_sweep_is_counted_once_when_it_dies_and_never_again` |
| Healthy run counts SUCCEEDED and logs no alert | `test_a_healthy_run_counts_success_and_logs_no_alert` |
| Failed deliveries by outcome; PARTIAL | `test_failed_deliveries_are_counted_by_outcome` |
| Rule skip counted once a day | `test_a_rule_that_cannot_run_is_counted_once_a_day_by_reason` |
| Metrics leak nothing | `test_automation_metrics_carry_no_company_person_or_message_data` (label names, and the live exposition contains no UUID, no `@`, no company or user id) |
| Stale scheduler is detectable, each stage fails on its own, recovery clears it, unreadable stamps fail | `tests/unit/modules/automation/test_monitoring.py` (job_health against an in-memory Redis) |
| The heartbeat functions and the tasks' use of them; a Redis outage never fails a task; a run that raised records no completion | same file |
| Retention failure is detectable | the purge task raises (not swallowed) so Celery's failure counter moves; `AutomationRetentionFailing` has a promtool case. The end-to-end Celery signal path is existing code |
| Host monitor signals | `tests/unit/ops/test_host_monitor.py` (three new signals, and PARTIAL not alerting) |
| Static consistency | `test_observability_config.py` (every alert references exported series, has a catalogue row and a runbook anchor, no identifying label) |
| Against a real Redis | a local Redis 7 container: before any tick the stages fail, then `run_due` only (tick, dispatched count 3), then a company run (completion), then a tick that queued 0 fails `automation_dispatched`; TTL 86 400 s |

## 5. Not verified

No Prometheus scrape of the new series, no Grafana rendering, no alert delivery, no real Beat or Celery worker writing the heartbeat, and the three heartbeat stages have never run in any shared environment. Staging must show the new gauges on `/metrics` and the heartbeat keys changing every 15 minutes.


---

**Update (Gate 2).** Rule-level metrics, the stalled-continuation signal, eleven further alerts, an Alertmanager configuration with a local test stub, and the extended dashboard are described in `RULE_LEVEL_MONITORING.md` and `docs/operations/ALERT_DELIVERY.md`. The statement above that Alertmanager is an open decision still stands for the *real destination*.
