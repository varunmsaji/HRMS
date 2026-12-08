# Gate 2 independent closure review (read-only)

Reviewed 2 Dec 2026 on branch `test`, HEAD `dfb84c5` (equal to `origin/test`). Gate 1 (scale, batching and its remediation) and Gate 2 (rule-level observability) are both **uncommitted work in the working tree**, so there is no commit boundary between them; this review separates them by file and by test. Scope of the review: verify the reports against the repository, review the Gate 2 implementation critically, confirm Gate 1 still holds, and classify operational readiness honestly.

Method and limits: application code, tests, configuration, migrations and infrastructure were **not modified** by this review. Only documents were corrected (section 3). Temporary containers (a Prometheus and an Alertmanager on loopback ports, removed afterwards) were used for checks; the scratch database, throwaway Redis and MinIO were left running. `hrms_dev` was **not** connected to or queried in this review: my first command included a read-only query against it, the tool layer blocked it before it ran, and I removed it. The last observed `hrms_dev` revision was `20261126090000` in an earlier session; it was not re-verified here.

## 1. Executive verdict

**Gate 1 and Gate 2 can be accepted for local verification, with six recorded findings (none P0, one P1-leaning P2, five P2/P3) that are not fixed.** Every report discrepancy you listed was resolved from the files: the final rule count is **60**, all loaded by a running Prometheus; the end-to-end harness has **10** scenarios; the 15 new promtool cases are inside the 38 that pass; the dashboard has 32 panels. What the reports got wrong was wording, not substance (section 3).

Nothing here is production-ready, and several things the Gate 2 report called "proven" are proven only against synthetic series, a local stub receiver and in-process simulation (section 7). The most important new finding is that a healthy-looking heartbeat can, in one specific way, stop alerting by itself after 24 hours (F-1), and one inhibition rule can hide another company's failure (F-2).

## 2. Exact scope reviewed

**Gate 1 (all uncommitted):** `automation/engine.py`, `catalogue.py`, `templates.py`, `schemas.py`, `service.py`, `tasks.py`; `attendance/patterns.py`; web `labels.ts`, `types.ts`, `history-panel.tsx`, `rule-dialog.tsx`, `run-status-badge.tsx`, `template-card.tsx`, `labels.test.ts`; tests `test_batching.py`, `test_template_paging.py`, `test_sweep_lifecycle.py`, `test_bounded_lookup.py`, `test_absence_paging.py`, `test_pattern_matching_equivalence.py`; docs.

**Gate 2 (all uncommitted):** `core/observability/metrics.py`, `scrape.py`, `ops/job_health.py`, `automation/heartbeat.py`, engine and service instrumentation; `infra/monitoring/prometheus/alerts.yml`, `alerts.test.yml`, `prometheus.yml`; `infra/monitoring/alertmanager/*` (config, operator example, stub receiver, synthetic target, end-to-end harness); `docker-compose.monitoring.yml`; `hrms_monitor.sh`; the generated operations dashboard; tests `test_rule_observability.py` (unit and integration), `test_alert_pipeline.py`, host-monitor additions; runbook, catalogues, `ALERT_DELIVERY.md`, `RULE_LEVEL_MONITORING.md`.

## 3. Report consistency: the six discrepancies, resolved

| # | Question | Evidence | Resolution |
|---|---|---|---|
| 1 | 60 or 62 rules? | Computed from `alerts.yml`: HEAD 49, working tree **60** (13 + 15 + 8 + 22 + 2 across five groups). A running Prometheus reported 60 loaded. | **60.** No "62" remains in any file; it was a typo in an earlier draft of `ALERT_DELIVERY.md` that was corrected to 60 within the same session. |
| 2 | Is every rule loaded and validated? | `promtool check rules`: 60. `promtool check config --syntax-only`: valid. A real Prometheus loaded the **unmodified** `alerts.yml`: `hrms-alerting` 2, `hrms-automation` 22, `hrms-critical` 13, `hrms-high` 15, `hrms-warning` 8 = **60, none with a health or evaluation error.** | Confirmed. (The e2e harness only inspected the automation group; this check closes the gap.) |
| 3 | Ten end-to-end scenarios, nine described? | `local_e2e.py` lists exactly **10**, and the pytest run passed once with the same report. My prose merged "rules load" and "Prometheus is connected to Alertmanager" into one clause. | **10 is correct;** `ALERT_DELIVERY.md` now enumerates all ten. |
| 4 | Are the 15 new promtool cases inside the 38? | HEAD file: 23 cases; working tree: **38**; a diff names exactly 15 new ones (13 `automation gate 2 - ...`, 2 `alerting - ...`). `promtool test rules` passes all 38. | Confirmed. `RULE_LEVEL_MONITORING.md` said "13 new"; corrected to "15 (13 automation + 2 alert delivery)". |
| 5 | How many new alerts, and which? | Exactly **11**: `AutomationRuleErrors`, `AutomationSweepExpiredUnfinished`, `AutomationContinuationStalled`, `AutomationContinuationLong`, `AutomationWorkersNotCompleting`, `AutomationRunTooLong`, `AutomationExcessiveRetries`, `AutomationLeaseLost`, `AutomationRunsDeferred`, `AlertDeliveryFailing`, `AlertmanagerDown`. None removed. | Confirmed (9 automation, 2 delivery; automation group 13 to 22). |
| 6 | 32 panels, and do the new ones use exported metrics? | HEAD 18, working tree **32**, **14 new**. All `hrms_*` series used by the whole dashboard (25) are exported by the code (0 missing). The two non-`hrms` series are `ALERTS` (a Prometheus built-in) and `alertmanager_notification_requests_failed_total` (seen on a real Alertmanager's `/metrics` during the e2e run). The generator output is reproducible. | Confirmed. |

Other counts re-verified: new test files collect 12 (unit rule observability), 16 (integration rule observability), 10 (alert pipeline: 9 plus 1 gated), 28 (patterns equivalence); 3 host-monitor cases were added.

## 4. Findings and severity

No P0. Severities follow your scale. **At the time of this Gate 2 review, none of these was fixed.** Later remediation status is recorded below and in `docs/audits/automation-centre/BETA_HARDENING_F1_F4_REPORT.md` (do not erase the original finding text).

| ID | Severity | Finding (as of Gate 2 review) | Later status |
|---|---|---|---|
| **F-1** | **P2 (leaning P1 for a long outage)** | **The completion heartbeat can silently stop alerting.** The Redis key lives 24 h (`heartbeat.py:37`), and `AutomationCompletionStale` and `AutomationWorkersNotCompleting` are plain `> 1800` comparisons with no `absent()` companion (unlike `AutomationTickMissing`). After a day without any completion the series disappears and both alerts clear while the fault continues. `job_health` and `hrms_monitor.sh` keep failing (absent reads as failing), and other alerts (queue backlog, task failures, `AutomationNothingQueued`, `AutomationTickMissing`) cover most causes, but a state where ticks stay fresh and no run ever completes without raising can be missed by Prometheus after 24 h. | **CLOSED** (local verification 2 Dec 2026): `AutomationCompletionMissing` + TTL 7d |
| **F-2** | **P2** | **Cross-company masking by inhibition.** Metrics are per template, not per company, and `AutomationSweepDead` inhibits `AutomationSweepsFailing` and `AutomationRuleErrors` with `equal: [template]` (`alertmanager.yml:54-56`). A dead check in company A therefore hides company B's rule exceptions for the same template. A rule exception is not explained by a dead check anyway. Demonstrated on a real Alertmanager: `AutomationRuleErrors` for `MISSING_PUNCH` showed `suppressed` while `AutomationSweepDead` for `MISSING_PUNCH` was active; the `PENDING_APPROVAL` one stayed `active`. | **CLOSED** (local verification 2 Dec 2026): DEAD inhibition removed |
| **F-3** | **P2** | **Stale "continuing" markers read as a stalled check in three cases.** `_switch_off_outdated_rule` (switch-off for a template-version change) does not close the continuing sweep or clear its marker; a suspended company's marker is cleared only by the 03:45 housekeeping and only once its local day has passed; a company with no usable time zone cannot be expired and its marker stays. In each, `AutomationContinuationStalled` can fire for up to about a day. (An administrator's switch-off is handled correctly: it closes the sweep and clears the marker.) | **CLOSED** (local verification 2 Dec 2026) |
| **F-4** | **P3** | `_expire_unfinished` labels `hrms_automation_sweeps_total` with the raw stored `template_code` (`engine.py:395`) while the new metrics use `_template_label`. The value is not user-supplied, but a removed or renamed template would surface an old code as a label. | **CLOSED** (local verification 2 Dec 2026) |
| **F-5** | **P3** | A rule switched off and on again the same day is counted as a `sweep_reclaim` retry (its sweep is `PARTIAL`, which counts as a retry on claim). A small over-count; healthy continuation is correctly not counted. | **OPEN** (post-beta) |
| **F-6** | **P3** | The `AutomationRuleErrors` threshold (two in an hour) means a rule that raises only once is not alerted by Prometheus. It is still counted, charted, and caught by the host monitor (`automation_rule_failures` fails on any single `automation.rule_failed` event). Recorded as a design choice, not a defect. | **OPEN** (accepted design) |

Also noted, not findings: with Redis unreachable each marker write or clear is bounded by the 5 s socket timeout (off the event loop), so a blackholed Redis can add a few seconds per rule per tick; the engine's correctness does not depend on Redis.

## 5. Independent monitoring review: what was checked

| Area | Result | How |
|---|---|---|
| Metric definitions and cardinality | **Sound.** The six new counters use only `template`, `category`, `reason`, `kind`, `event`, all on the allow-list; `category` has exactly 11 values (`error_category`); no identifying label name (`company_id`, `employee_id`, `user_id`, `rule_id`, `notification_id`, `request_id`, `email`, `subject_id`) is allowed anywhere; a test reads the exposition after a run and finds no identifier. | introspection of `ALL_METRICS`, `classification.py`, `test_rule_observability.py` |
| Rule-level exception instrumentation | **Sound.** `rule_errors_total` increments in `run_company`'s per-rule handler, an unknown stored code becomes `unknown`; one failing rule and one succeeding rule in the same company both behave correctly while the heartbeat stays green. | 3 integration tests, 1 mutation |
| Sweep-level failures | **Sound.** `sweep_errors_total` by category, `discovery_limit` as its own category. | integration tests |
| Notification creation failures | **Sound.** `delivery_incomplete` and `delivery_error` counted separately. | integration test |
| Retry accounting and healthy continuation | **Sound.** Three runs of one large check count zero retries; a failed person tried again and a partial check claimed again count; a manual retry is its own kind. Minor over-count in F-5. | integration tests, mutation |
| Unfinished, expiry, lease loss, deferral | **Sound.** Expired and rule-disabled counted once; budget deferral and lease loss are run events, not failures. | integration tests |
| Redis marker lifecycle | **Sound against a real throwaway Redis:** written on a continuing run, `first` preserved and `last` refreshed, removed on finish, expiry and an administrator's switch-off. Gaps in F-3. | integration tests, mutation |
| Behaviour when Redis is unavailable | **Fails open in code** (never raises; gauges absent; `hrms_jobs_probe_up` 0 so `HrmsProbeBlind` fires). Verified only with a simulated failing client. | unit tests |
| Scheduler versus worker | **Sound** while the completion key exists (F-1): `AutomationWorkersNotCompleting` needs a fresh tick and a stale completion; a stale tick is `AutomationTickStale`. | 2 promtool cases, e2e scenario 7 |
| Grouping, resolved notifications | **Verified** on a real Alertmanager (e2e 5 and 8). | e2e harness |
| Inhibition | Scheduler-cause suppression verified end to end (scenario 6); the other four rules only statically (names and labels exist). One has F-2. | e2e, static tests, live check |
| Dashboard accuracy | All 37 PromQL expressions (runbook examples plus new panels) **parse** on a real Prometheus. Whether the numbers mean what the text says was reviewed by reading, not run; Grafana was not started. | parse check |
| `hrms_monitor.sh` | The two new checks match the exact event names and fields the engine logs (`automation.rule_failed`; `automation.sweep_unhealthy` with `failure == expired_unfinished`); verified with fixture logs only. A healthy continuation and an ordinary partial check do not trip them. | unit tests |
| Runbook accuracy | Sections 18.5 to 18.10 and 19 match the implemented behaviour. One inaccuracy found and fixed: 18.7 pointed to 18.1 for inhibition but 18.1 did not explain it (now added). | read against code |

**Can a healthy heartbeat conceal a failed rule or stalled sweep?** After Gate 2: a rule raising in one company is visible (`rule_errors_total`, two in an hour); a sweep that stalls mid-continuation is visible (`continuing_idle`); a rule starved of budget is visible (`deferred_no_budget`). The remaining ways are F-1 (the completion stage after 24 h), F-2 (masking), F-6 (single errors), and any case where the Redis markers or the whole scrape path are down (then `HrmsProbeBlind` is the signal).

## 6. Gate 1 and Gate 2 compatibility

Independently re-run on the scratch database after all Gate 2 edits (target printed first; `hrms_p12_scratch`, Redis 6391): **2090 passed, 25 skipped** across the automation integration suites, the RLS suite, the automation unit tests, the attendance pattern API tests and the whole attendance unit directory. The whole unit suite: **3405 passed, 19 skipped**. `tests/security`: 88 passed. `ruff` and `mypy` clean. The 25 skips are the gated scale and timing runs plus skips that pre-date this work; I did not enumerate them one by one.

| Gate 1 guarantee | Still holds | Evidence |
|---|---|---|
| `SUCCEEDED` only after a complete scan; no false success after expiry | Yes | `engine.py:1341` close guard, `:683` `complete`; `test_sweep_lifecycle.py` (incl. expiry then retry) |
| Manager-keyset paging of `ABSENCE_PATTERN`; one complete note per manager | Yes | `catalogue.py:260` (`paged`), `test_absence_paging.py` (equivalence at every page size) |
| Large-team chunking (parameter limit) | Yes | `catalogue.py:69,332`; spy test; the 40,000-report run was executed in the previous session and **not** repeated here (disk checked: 5.4 GB free, not needed) |
| No duplicates across continuation ticks | Yes | `test_batching.py`, `test_template_paging.py` |
| Dry-run limits and "at least N" labelling; retry refuses and changes nothing | Yes | `engine.py:101-106,1248,1297`; `test_bounded_lookup.py`; web `labels.test.ts` |
| History whole-day totals | Yes | `test_sweep_lifecycle.py`, `test_template_paging.py` |
| Attendance pattern output unchanged | Yes | 28 equivalence tests against the verbatim original loop; attendance API and digest tests pass |

The Gate 2 changes to the engine are additive (counter increments, marker calls after the existing state changes, one added `SELECT status` before the claim); none alters a state transition, and every Gate 1 test file passes unchanged.

## 7. Operational readiness (explicit)

| Area | Status |
|---|---|
| Metric increments, label policy, marker lifecycle (real engine, scratch DB, real throwaway Redis) | **Verified locally** |
| Alert rule logic (promtool, 38 cases) | **Verified by automated tests only** (synthetic series) |
| All 60 rules load in a running Prometheus | **Verified locally** |
| Alertmanager routing, grouping, resolved, receiver-failure counting | **Verified locally** (real Alertmanager, synthetic series, stub receiver) |
| Inhibition rules other than the scheduler-cause one | **Verified by automated tests only** (static); F-2 shown by a manual live check |
| Dashboard rendering in Grafana | **Not verified** (expressions parse only); requires staging |
| `hrms_monitor.sh` checks | **Verified by automated tests only** (fixture logs) |
| Runbook procedures | **Not verified** by execution; PromQL parse-checked |
| Real Celery workers | **Not verified; requires staging** |
| Real Celery Beat scheduling | **Not verified; requires staging** |
| Multiple workers and multiple scheduler processes | **Not verified; requires staging** (concurrency evidence is in-process only) |
| Queue saturation and backlog | **Not verified; requires staging** (the worker-slot capacity concern from the Gate 1 review is unmeasured) |
| Representative production-like traffic | **Not verified; requires production verification** |
| Real operator alert receipt | **Not verified; requires staging and then production** (only a loopback stub received anything) |
| Alert threshold calibration | **Not verified; requires production-like data** (every threshold is provisional) |
| Redis outage and recovery | **Verified by automated tests only** (simulated failing client); a real outage is **not verified; requires staging** |
| Monitoring-stack deployment (compose, secret mounts, networking, the receiver URL) | **Not verified; requires staging** |
| Multi-process metrics directory across API, worker and Beat containers (Gate 2 metrics rely on it) | **Verified by automated tests only** for the existing mechanism; real containers **not verified; requires staging** |

## 8. Remaining limitations

Every Gate 1 and Gate 2 limitation in `RULE_LEVEL_MONITORING.md`, `SCALE_AND_BATCHING_DESIGN.md` and `ALERT_DELIVERY.md` still stands, plus findings F-1 to F-6. The partial index on `leave_application` remains deferred, no migration was added, and `alembic` has no changes. Disk is at 99% (5.4 GB free); no scale test was repeated.

## 9. Recommended next phase (not implemented)

1. **A short hardening pass first (a few P2 items, no new architecture):** an `absent()` alert for the completion stage (or a longer key lifetime); remove `AutomationRuleErrors` from the `AutomationSweepDead` inhibition target (and consider whether `AutomationSweepsFailing` should stay); clear markers and close continuing sweeps on a template-version switch-off; use `_template_label` at `engine.py:395`; decide whether `rule_disabled` re-enable should count as a retry.
2. **Then staging verification** per `STAGING_VERIFICATION.md`: real Celery workers and Beat, two Beat and two worker processes, queue backlog, Redis outage and recovery, the compose monitoring stack, and a deliberate test alert to a destination the operator owns, with the recipient confirming receipt. Threshold calibration needs production-like traffic after that.

## 10. Git state at the end of this review

See the final message for the exact status. This review created `docs/operations/GATE_2_INDEPENDENT_CLOSURE_REVIEW.md` and corrected `docs/operations/ALERT_DELIVERY.md`, `docs/operations/OBSERVABILITY_RUNBOOK.md` and `docs/audits/automation-centre/RULE_LEVEL_MONITORING.md`; it changed no code, test, configuration or database.
