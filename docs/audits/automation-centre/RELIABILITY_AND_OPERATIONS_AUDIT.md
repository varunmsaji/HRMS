# Reliability and operations audit

Source: `engine.py`, `tasks.py`, `celery_app.py`, `task_policy.py`, the Automation tests, `RELIABILITY_AND_MONITORING.md` (the original design) and `ci.yml`. Code reading plus CI evidence; nothing was run in this audit and no production or staging system was accessed.

## 1. Execution guarantees, verified against the code

| Property | Mechanism | Evidence class |
|---|---|---|
| One sweep per **rule** per company-local business date | key `rule_id : template_version : RULE : - : date`, `UNIQUE (company_id, idempotency_key)`; a `SUCCEEDED` sweep is never claimable. (Per rule, not per company: four rules give up to four sweeps a day) | database-level concurrency tests |
| Database-backed claim | `UPDATE ... WHERE status IN ('PENDING','FAILED','PARTIAL') OR (RUNNING AND locked_until < now())`, `attempt < 3` | database-level |
| Lease and recovery | 20-minute lease; an expired RUNNING sweep is retaken at a later tick; a sweep past 3 attempts becomes DEAD for that date; a worker whose lease was lost logs `automation.sweep_lease_lost` and does not overwrite | database-level (`test_a_live_lease_is_respected_and_an_expired_one_is_taken_over`) |
| Per-subject claim | `FOR UPDATE SKIP LOCKED` on the subject's execution row; a loser returns `busy` and the sweep ends `PARTIAL` | database-level |
| Atomic delivery | notification, action row and execution status in one transaction; a crash rolls all three back | `test_a_crash_mid_delivery_leaves_no_half_state` |
| Duplicate prevention | execution key, action row `SUCCEEDED`, and notification `dedupe_key AUTO:<key>` per recipient | tests above |
| Independent action retry | one action exists; a retry never repeats a succeeded action; manual retry resets attempts to 0 and re-checks the subject still qualifies, else `SKIPPED` | retry tests |
| Terminal failure | `DEAD` after 3 attempts, visible in History; no separate dead-letter queue | tests |
| One rule failing does not block another | per-rule exception capture | two tests |
| History cleanup | 180 days, daily, per company, cascades | test |
| Existing scheduled jobs | Beat dict gains two entries; nothing removed or altered; task policy gains three entries | diff, CI |

## 2. Concurrency evidence (classified, not blended)

| Class | Evidence |
|---|---|
| Unit | `test_tasks.py` (5) |
| Database-level | in-process `asyncio.gather` tests on real Postgres through separate connections (exactly-once delivery by two simulated schedulers; one subject delivered by two callers; live versus expired lease) |
| Real multi-process workers | none |
| Real two-process Celery Beat | none |

## 3. Reliability gaps

| ID | Severity | Gap |
|---|---|---|
| R-01 | P1 | Never run with two real Beat processes and more than one worker against a shared Redis and database |
| R-02 | P1 | Template version bump re-keys the day and can resend (F-03) |
| R-03 | P1 | Invalid or unknown stored rules are silent (F-04) |
| R-04 | P2 | Lease 1200 s versus hard task limit 1800 s: a slow sweep can be retaken while running (safe, duplicated work); the next tick after a lost task is the only recovery because `run_company` is not `acks_late` (F-12) |
| R-05 | P2 | A sweep that fails three times in a day (including `too_many_subjects`, which is retried every tick until DEAD) is lost for that day; the next day starts fresh. Nothing alerts |
| R-06 | P2 | Pending approval does N+1 lookups for up to 2000 rows per sweep; no load figure exists (the original audit also said none was run) |
| R-07 | P2 | A manual retry can run while the same sweep's next tick is processing the subject; the per-subject lock makes one of them `busy`, so the outcome is correct but a retry may report `busy` |
| R-08 | P3 | Retention skips suspended companies |

## 4. Monitoring, alerting and runbooks

| Control | State |
|---|---|
| Prometheus counters | `hrms_automation_executions_total{template,outcome}` and `hrms_automation_sweeps_total{template,status}` are defined and incremented; whether they are scraped, graphed or alerted on is **not established** (no dashboard or alert rule found in the repository) |
| Logs | structured warnings and errors for skipped timezone, invalid params, sweep and delivery errors, lease lost, too many subjects |
| Beat liveness | the existing `health.scheduler_heartbeat` and `ops.job_health` prove Beat and a worker are alive; **nothing specific to `automation.run_due`** |
| In-product visibility | "Needs attention" banner and History for administrators (`full`) and the banner for company-wide HR (`status`) |
| Alerting | **none** for FAILED or DEAD sweeps, a stale `run_due`, or retention failures (F-05) |
| Operator documentation | `RELEASE_CHECKLIST.md` only; no short operator note on the 15-minute tick, company time zone and how to read History |

## 5. Backup, deployment and rollback

| Topic | State |
|---|---|
| Backup and recovery | the migration is additive but the PR carries three revisions; the checklist says to back up before the production upgrade. No automation-specific restore procedure; history is disposable by design (180 days) but rule configuration is not |
| Deployment dependencies | migrations first; then API, worker **and Beat** restarted so the new schedule is registered; web release for `/app/automation`; mobile release independent; push stays disabled unless approved |
| Rollback ladder | disable a rule (preferred); remove the Beat entry and redeploy (no global kill switch by decision); previous image (safe, tables unused by older code); `alembic downgrade 20261125090000` (drops tables and both permissions with all grants; irreversible loss of rule configuration and history) |
| Rehearsal | none in staging; the downgrade was run on scratch databases only |
| User acceptance | none |

## 6. Operational readiness verdict

Not ready for production. The engine's safety properties are strong at database level, but nothing has run under real processes, nothing alerts on failure, there is no operator note, and no rollback or recovery step has been rehearsed outside a scratch database.
