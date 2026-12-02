# Alert delivery (Gate 2)

What is configured, what was proven, and how to point it at a real operator destination.
**Nothing in this repository notifies a person.** The only receiver is a local test stub, and no
real e-mail address, chat workspace, pager or webhook has been chosen or tested.

## What exists

| Piece | File | State |
|---|---|---|
| Alert rules (60, of which 22 automation and 2 about alert delivery) | `infra/monitoring/prometheus/alerts.yml`, behaviour-tested with `promtool` in `alerts.test.yml` | done |
| Prometheus sends alerts to Alertmanager | `infra/monitoring/prometheus/prometheus.yml` (`alerting:`), plus a scrape job for Alertmanager's own metrics | done |
| Alertmanager routing, grouping, inhibition | `infra/monitoring/alertmanager/alertmanager.yml`, validated with `amtool check-config` | done |
| Alertmanager service | `docker-compose.monitoring.yml` (optional, not started by default) | done, not run as a compose stack |
| Receiver | a **local test stub**: `infra/monitoring/alertmanager/test/alert_stub.py` (loopback, records what it receives) | test only |
| Real operator destination | `alertmanager.operator.example.yml` shows the shape (placeholders only) | **not chosen** |

## Routing, grouping, inhibition

* **Grouping:** by `alertname` and `template`. Five rules failing for one template arrive in one
  notification; two templates arrive separately. A company or person is never a label.
* **Timing:** first notification after 30 s (10 s for `critical`), further members every 5 minutes,
  repeats every 4 h (`high` every 2 h, `critical` every 1 h) while still firing; `send_resolved` is on.
* **Inhibition** (one cause pages once): a stale scheduler tick suppresses the worker, completion and
  continuation alerts; workers not completing suppress continuation and slow-run alerts; a DEAD check
  suppresses its template's repeated-failure alerts; the API or database being down suppresses every
  automation alert. Healthy continuation and normal retries fire nothing at all.

## What was proven, and what was not

`infra/monitoring/alertmanager/test/local_e2e.py` runs **real Prometheus and real Alertmanager**
(containers on loopback ports 19090 / 19093), a synthetic metrics target and the stub receiver.
Ten scenarios passed (the harness lists them in this order):

1. Prometheus loads every automation rule (22) and each is healthy.
2. Prometheus is connected to Alertmanager.
3. A healthy system sends nothing.
4. A firing alert reaches the receiver with only bounded labels (no identifier in the payload).
5. Alerts are grouped per template, not merged into one notification.
6. A cause suppresses its symptoms (`suppressed` state, never delivered): a stale tick suppresses the worker, completion and continuation alerts.
7. A worker failure is not blamed on the scheduler.
8. Recovery is told as `resolved`.
9. A receiver that refuses requests is counted (`alertmanager_notification_requests_failed_total`), and the notification is delivered when it recovers.
10. The configuration validates (`amtool`) and routes every severity.

Scenario 1 inspects the automation group only; that Prometheus loads every automation rule, each healthy,
was confirmed in the independent review and re-checked in the F-1…F-4 verification e2e harness.
Scheduler-cause inhibition is exercised end to end; **F-2 remediation** removed the
`AutomationSweepDead` → `AutomationRuleErrors` / `AutomationSweepsFailing` inhibition (metrics are
per template across companies). The e2e harness now also covers F-1 CompletionMissing lifecycle
(T1–T8) and F-2 cross-company non-inhibition (I1–I5). See
`docs/audits/automation-centre/BETA_HARDENING_F1_F4_REPORT.md`.

Honest limits: the harness rewrites every rule's `for:` to `0m` and shortens the scrape and group
timers so it takes seconds (the real `for:` values are checked by promtool); the series are
synthetic; the receiver is a local stub. **This proves the path from a rule to a webhook, not that
any person received anything.** Real operator receipt remains a staging or production step.

```bash
# needs docker and the two images; sends nothing off the machine
apps/api/.venv/bin/python infra/monitoring/alertmanager/test/local_e2e.py
docker run --rm --entrypoint amtool -v "$PWD/infra/monitoring/alertmanager":/c quay.io/prometheus/alertmanager:v0.27.0 check-config /c/alertmanager.yml
docker run --rm --entrypoint promtool -v "$PWD/infra/monitoring/prometheus":/p quay.io/prometheus/prometheus:latest test rules /p/alerts.test.yml
```

## Setting a real destination (when the operator decides)

1. Choose the destination (a chat or paging webhook, or a mail relay the operator controls).
2. Put the secret in a file, never in a tracked file:
   `mkdir -p infra/monitoring/alertmanager/secrets && printf '%s' "$URL" > infra/monitoring/alertmanager/secrets/operator_webhook_url && chmod 0400 infra/monitoring/alertmanager/secrets/*`
   (the directory is git-ignored and mounted read-only into the container).
3. In `alertmanager.yml` replace the stub `url:` with `url_file: /etc/alertmanager/secrets/operator_webhook_url`
   (or add an `email_configs` entry with `auth_password_file`; see `alertmanager.operator.example.yml`).
4. `amtool check-config`, then `docker compose -f docker-compose.prod.yml -f docker-compose.monitoring.yml up -d alertmanager`.
5. Prove it deliberately (a test alert to a test channel the operator owns) and have the recipient
   confirm receipt with a timestamp. Until then this is **not** verified.
6. Name an owner and an escalation per severity (`OBSERVABILITY_ALERT_CATALOG.md`, section 1).

## While no real destination exists

Deliveries to the stub fail inside the compose network (nothing listens at 127.0.0.1:19099 in the
Alertmanager container). That is visible, not silent: `AlertDeliveryFailing`, the
`Alert delivery failures (1h)` dashboard panel, `alertmanager_notification_requests_failed_total`.
Alerts also remain on the Prometheus UI's Alerts page, and `infra/monitoring/hrms_monitor.sh` (cron,
log-based) is an independent second signal.
