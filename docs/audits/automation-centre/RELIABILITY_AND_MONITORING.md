# Reliability and monitoring

Date: 29 Nov 2026.

## What already exists to copy

- Unique keys: notification dedupe, email `message_id`, punch idempotency, import `claim_pending`.
- Retry with a lease: email outbox sweep every 60 seconds.
- Failure that does not undo the business row: `notify()` savepoint.
- Overlap warning: `OPS-006` in `reminders.py`. Beat can run two schedulers. Jobs must tolerate that.
- Heartbeat: `health.scheduler_heartbeat` every 60 seconds, checked by `python -m hrms.ops.job_health`.
- Metrics: `prometheus_client` in `core/observability/metrics.py`.

## Execution safety

| Control | Design |
|---|---|
| Idempotency | Unique `automation_execution.idempotency_key` inserted in the same transaction as the notification and the outbox row |
| Duplicate Beat tick | Second insert conflicts, task returns |
| Concurrent workers | Same unique key. No advisory lock required in v1 if the insert is first |
| Concurrency limit | One company task at a time is already how fan-out works. Do not evaluate all companies in one process loop that holds one transaction |
| Retry | Same row, `attempt` 1 to 3, next tick. Backoff is the 15-minute schedule, not a second scheduler |
| Dead letter | `status=DEAD` after 3 failures. Visible on the history screen. No separate queue product |
| Timeout | The company task should use the Celery soft time limit pattern other tasks use. **Needs verification** of the numeric limit on `attendance.run_daily_calculation`. Match that order of magnitude, do not invent a 1-second limit |
| Crash before commit | Transaction rollback, next tick retries |
| Crash after commit | Key present, no second message |

## Failure cases

| Case | Behaviour |
|---|---|
| SMTP down | Outbox stays pending, its own sweep retries. Execution stays `SUCCEEDED` only if enqueue succeeded. Delivery failure is the outbox’s status, shown as a link, not a second retry of the rule |
| In-app insert fails | Execution `FAILED`, retry |
| No user account | `SKIPPED` / `no_user`, no retry |
| No manager | `SKIPPED` / `no_recipient` if the template required one |
| Employee left | Evaluate returns no match |
| Rule params invalid after a template upgrade | Rule forced `enabled=false` when versions mismatch, audit row, no send |
| Database down | Celery retry of the task. Idempotency covers the case where the commit landed and the broker also retried |
| Poison rule that throws | Catch per rule, mark failed, continue the other rules for that company. One bad template must not block probation reminders |

## History fields

Keep: rule id, company id, template code, subject type and id, status, failure code, attempt, start, finish, trigger date, notification id, outbox id.

Do not keep: email HTML, punch payloads, face data, salary, document files, the list of every condition field in the database.

## Metrics

Add counters next to the existing ones, labelled by `template_code` and `status`, not by `company_id`. Company id as a Prometheus label is a cardinality problem and a tenant leak into a shared dashboard.

- `automation_executions_total{template_code,status}`
- `automation_rule_errors_total{template_code}`
- A gauge is unnecessary. The HR screen reads SQL.

Alert: if `health` style checks are extended, a dead execution count above zero for 24 hours is an operator signal. That alert is an ops change, not part of the HR UI. **Recommendation, not implemented.**

The heartbeat task should stay as it is. Optionally the company task logs one line per company with counts, which `job_health` can ignore. Do not add a second heartbeat.

## Load

A company with thousands of employees produces one execution row per match per day, not per employee who is fine. Missing-punch volume is the incomplete set, which the current email job already walks. The new cost is the rows and the in-app inserts. If that is too heavy, the first mitigation is to keep email on the existing job and add in-app only for managers, not a new queue technology.

Indexing `(company_id, started_at desc)` is specified in the database proposal so the history page does not scan the whole table.
