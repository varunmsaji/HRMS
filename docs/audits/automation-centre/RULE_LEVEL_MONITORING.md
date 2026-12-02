# Rule-level monitoring (Gate 2)

Status: **implemented locally, not deployed, not verified in staging.** This describes what the code
does. A "rule" in the Automation Centre is one template for one company, so in Prometheus a rule is
identified by its `template` label; the company and rule id are only in the worker log events named
below (they carry ids and counts, never a person). No metric label is ever a company, rule, person,
e-mail or notification id: a test reads the exposition after a run and fails if one appears.

## 1. What existed before (audit)

| Signal | State |
|---|---|
| `hrms_automation_sweeps_total{template,status}` | existed: final status of each daily check (SUCCEEDED, PARTIAL, FAILED, DEAD, CONTINUING). Expiry was hidden inside `PARTIAL`. |
| `hrms_automation_executions_total{template,outcome}` | existed: per-person outcomes. No failure reason. |
| `hrms_automation_rule_skips_total{reason}`, `..._sweep_duration_seconds{template}` | existed |
| `hrms_automation_tick_age_seconds`, `..._completion_age_seconds`, `..._last_tick_companies_queued` | existed (Redis heartbeat stages read by `job_health`) |
| Generic Celery series (`hrms_celery_task_*`) | existed; reused (run duration, last success, failures) |
| 13 automation alert rules, promtool-tested | existed |
| Operations dashboard with 7 automation panels | existed; extended, not replaced |
| Host monitor `hrms_monitor.sh` (log-based) | existed |
| Alertmanager | **absent**: the `alerting:` block was commented out |

**Missing (the gaps this gate closes):** a rule that raised inside its own run was only logged and
counted in a Python dict (the tick and heartbeat stayed green); sweep-level errors, notification
creation failures, retries, closed-unfinished checks and run events had no metric; a stalled
continuing check could not be seen; a scheduler fault could not be told from a worker fault; and no
alert had any route to anyone.

## 2. New metrics (all in `core/observability/metrics.py`, registered in `ALL_METRICS`)

| Series | Labels | Meaning | Incremented by |
|---|---|---|---|
| `hrms_automation_rule_errors_total` | `template`, `category` | An exception escaped one rule's run inside a company's tick (log `automation.rule_failed`). Other rules carry on, so the tick and heartbeat stay healthy: this series is how it is seen. `template` is `unknown` for a stored code this build does not register. | `engine.run_company` |
| `hrms_automation_sweep_errors_total` | `template`, `category` | An exception ended a daily check early (reading who to tell, renewing the lease, the loop; log `automation.sweep_error`), or `category="discovery_limit"` for a non-paged template over its single-pass limit. | `engine._run_rule` |
| `hrms_automation_delivery_failures_total` | `template`, `reason` | One person's notification could not be created: `delivery_incomplete` (not stored) or `delivery_error` (exception). Each is retried. | `engine._deliver_once`, `deliver_subject` |
| `hrms_automation_retries_total` | `template`, `kind` | `sweep_reclaim` (a check claimed again after a failed, partial or abandoned run), `person_attempt` (a person tried again), `manual` (an administrator's retry). **Continuing a large check is not a retry.** | `engine._claim_sweep`, `_deliver_once`, `retry_execution` |
| `hrms_automation_sweeps_unfinished_total` | `template`, `reason` | A check closed before everyone was told: `expired_unfinished` (the business day ended first) or `rule_disabled`. Once per check. | `engine._expire_unfinished`, `close_continuing_sweeps` |
| `hrms_automation_run_events_total` | `template`, `event` | `lease_lost` (another worker took the check over) and `deferred_no_budget` (the run had no time left for the rule). | `engine._run_rule` |
| `hrms_automation_continuing_sweeps` | `template` | Gauge at scrape time: checks currently continuing over several ticks. Absent when none. | `ops/job_health` via Redis markers |
| `hrms_automation_continuing_oldest_seconds` | `template` | Gauge: seconds since the oldest continuing check first continued. | same |
| `hrms_automation_continuing_idle_seconds` | `template` | Gauge: the longest since any continuing check of the template last moved. A healthy one moves every tick (15 minutes). | same |

`kind` was added to `ALLOWED_LABELS` deliberately (a closed set); `template`, `category`, `reason`,
`event` already were. Reused, not duplicated: `hrms_automation_sweeps_total` (including `DEAD` and
`CONTINUING`), `hrms_automation_executions_total` (failed/dead outcomes), `hrms_automation_sweep_duration_seconds`,
`hrms_celery_task_duration_seconds`, `hrms_celery_task_last_success_timestamp_seconds`, and the three heartbeat gauges.

### Continuing-sweep markers

A large check is worked through over several ticks (stored `PENDING`, "continuing"). The database
cannot answer "which checks are continuing across companies, and when did one last move?" without a
bypass role, so each run that ends with a check still continuing refreshes one small marker in the
application Redis (`hrms:automation:continuing:<rule id>` = template, first and last time); it is
removed when the check finishes, expires or its rule is switched off, and lapses by itself after two
days. `job_health` reads them (read-only `SCAN` and `GET`). **Limitation:** if Redis is lost the
markers are lost and stalled-continuation detection is blind until the next continuing run; it fails
open and never raises, and the database remains the record.

## 3. Failure modes and the signal for each

| Situation | Signal | Alert |
|---|---|---|
| Scheduler (Beat/broker) stopped | `hrms_automation_tick_age_seconds`, generic scheduler heartbeat | `AutomationTickStale`, `AutomationTickMissing`, `HrmsSchedulerHeartbeatStale` |
| Workers not finishing company runs while the scheduler ticks | completion age stale, tick fresh | `AutomationWorkersNotCompleting` (and `AutomationCompletionStale`) |
| One rule raising inside a run (rest of the company fine) | `rule_errors_total` | `AutomationRuleErrors` |
| A daily check FAILED / DEAD | `sweeps_total{status}`, `sweep_errors_total` | `AutomationSweepsFailing`, `AutomationSweepDead` |
| Notifications failing for people | `delivery_failures_total`, `executions_total{outcome}` | `AutomationDeliveryFailing` |
| Check ran out of day | `sweeps_unfinished_total{reason="expired_unfinished"}` | `AutomationSweepExpiredUnfinished` |
| Continuation stalled (nobody carries it forward) | `continuing_idle_seconds` | `AutomationContinuationStalled` |
| Continuation very slow but moving | `continuing_oldest_seconds` | `AutomationContinuationLong` (warning) |
| Excessive retries | `retries_total{kind}` | `AutomationExcessiveRetries` |
| Runs too long / workers stalling / one rule starving others | run duration, `run_events_total` | `AutomationRunTooLong`, `AutomationLeaseLost`, `AutomationRunsDeferred` |
| **Healthy continuation** | `continuing_sweeps`, `sweeps_total{status="CONTINUING"}` | **none**; verified by a promtool test that evaluates a steadily continuing check against every automation alert |
| Alerts cannot be delivered | `alertmanager_notification_requests_failed_total`, `up{job="alertmanager"}` | `AlertDeliveryFailing`, `AlertmanagerDown` |

## 4. Verification (all executed locally)

* Unit: markers, per-template aggregation, thresholds, healthy-continuation-never-fails, Redis errors swallowed, gauges in the exposition and no identifiers (`test_rule_observability.py`, 12 tests).
* Integration against the real engine, scratch database and a throwaway Redis (`test_rule_observability.py`, 16 tests): success counts, one rule raising while another succeeds, an unknown stored code never a label, discovery errors by category, the single-pass limit as its own category, creation failures by reason, retries (continuation is not one; person and sweep retries; manual), expired and rule-disabled counted once, lease lost and deferred, markers appearing, moving and going, and `job_health` telling healthy from stalled. Mutations (rule errors not counted; continuation counted as a retry; marker never cleared) are each caught.
* Alert rules: 15 new promtool cases (13 for the automation alerts and 2 for alert delivery; the file now has 38, 23 before), including the healthy continuation firing nothing and the scheduler-versus-worker distinction; two controls (a loosened threshold, a removed condition) make them fail.
* Alert path: `local_e2e.py`, real Prometheus and Alertmanager on loopback, 10 scenarios passed (see `docs/operations/ALERT_DELIVERY.md`).

## 5. Limitations

* Thresholds are provisional and unmeasured on real data (stalled 1 h, long 6 h, retries 6 and 30 per hour, lease lost 3, deferred 8, run p95 15 min).
* Per-template, not per-company: one company's healthy check cannot mask another's stalled one in the *idle* gauge (it is a maximum), but the counters aggregate companies; find the company in the log event.
* Nothing ran on a real worker, a real Beat, or against production-shaped traffic; the end-to-end alert test uses synthetic series and a stub receiver. Real operator receipt is unverified.
* The continuing-sweep signal depends on the application Redis (above).

### Gaps found in the independent closure review

Recorded in `docs/operations/GATE_2_INDEPENDENT_CLOSURE_REVIEW.md` (findings F-1 to F-6). **At Gate 2 close**, none of these was fixed in that gate.

**Remediation (local verification, 2 Dec 2026)** — details and evidence in `docs/audits/automation-centre/BETA_HARDENING_F1_F4_REPORT.md`:

| ID | Original gap | Status |
|---|---|---|
| F-1 | Completion heartbeat TTL + no `absent()` companion | **Closed** — `AutomationCompletionMissing`; TTL extended to 7 days (companion still required) |
| F-2 | `AutomationSweepDead` inhibited RuleErrors/SweepsFailing by template | **Closed** — that inhibition removed |
| F-3 | Template-version switch-off / suspended / no-zone left continuing markers | **Closed** — close+clear / expire paths |
| F-4 | Raw stored `template_code` on one sweep counter | **Closed** — `_template_label` → `unknown` |
| F-5 | Re-enable counted as `sweep_reclaim` | **Open** (P3 post-beta) |
| F-6 | Single rule error below Prometheus threshold | **Open** (accepted design; host monitor covers singles) |

