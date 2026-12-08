# Phase 1.2 execution log

Local work only. No VPS, staging, production, real FCM or real notification. Nothing staged or committed. Work proceeds gate by gate; each gate stops for approval.

## Gate 0: baseline (done, 1 Dec 2026)

Repository `/media/varun/varun29/work/staff-spectrum/HRMS` (the session folder `varun28` is a stale empty mount). Branch `test`, HEAD `dfb84c5` (Phase 1.1), equal to `origin/test`; 0 staged, 26 modified and 24 untracked entries that are unrelated shift, attendance, organisation and mobile work. PR status could not be queried (`gh` fails inside the sandbox); the last recorded state is PR #81 open as of `601b239`. `IMPLEMENTATION_STATUS.md` and `REMAINING_WORK_AND_ROADMAP.md` are stale (they describe `601b239`); Phase 1.1 closed most of their findings. All historical P0 and P1 findings were re-confirmed against source before any change.

## Gate 1: scale and batching (implemented locally, awaiting review)

Design: `SCALE_AND_BATCHING_DESIGN.md`. Files changed: `engine.py`, `templates.py`, `catalogue.py` (automation module); `test_batching.py` (new), `test_engine.py` (one superseded test removed); web `labels.ts`, `run-status-badge.tsx`, `template-card.tsx`, `history-panel.tsx`, `labels.test.ts` (new); `OPERATOR_RUNBOOK.md`, `RELEASE_CHECKLIST.md` wording. No migration, no change to `service.py`, `tasks.py`, metrics or alert rules (Gate 2).

**Incident, disclosed.** While preparing the disposable database I ran `alembic upgrade head` once with `DATABASE_URL` pointing at the scratch database, but the repository's `.env` sets `MIGRATIONS_DATABASE_URL`, which `alembic/env.py` prefers, and it points at `hrms_dev`. That one run applied the already-committed revision `20261126090000` (the Automation Centre tables and the two permissions) to the **shared `hrms_dev` database**, which was at `20261125090000`. It was additive and is the same revision CI applies; nothing was dropped or altered and no data was touched. It was not reverted (a downgrade would itself be a change to that database and drops the permission grants); the decision is left to the owner. The scratch database was then migrated correctly with `MIGRATIONS_DATABASE_URL` set explicitly, and every later command exports it. No Python test ran against `hrms_dev`.

**Environment.** Scratch database `hrms_p12_scratch` (owner `hrms`, extensions and the `hrms_app` default privileges applied) on the local Postgres container, and a throwaway Redis `p12-redis` on 127.0.0.1:6391. Provider secrets from `.env` were overridden to empty and face providers disabled for every run. Environment file: scratchpad `env.sh` (not in the repository).

## Gate 1 remediation (done, awaiting review)

Plan approved; decisions taken as proposed (24 h expiry window, "people notified" per subject, provisional dry-run bounds, `attendance/patterns.py` touched, throwaway MinIO, synthetic data in a disposable database). Files: `engine.py`, `catalogue.py`, `service.py`, `schemas.py`, `attendance/patterns.py`; web `labels.ts`, `types.ts`, `history-panel.tsx`, `rule-dialog.tsx`, `labels.test.ts`; new tests `test_template_paging.py`, `test_sweep_lifecycle.py`, `test_bounded_lookup.py`, `test_absence_paging.py`; docs `SCALE_AND_BATCHING_DESIGN.md` (corrected), `OPERATOR_RUNBOOK.md`, new `QUERY_PLAN_EVIDENCE.md`, `MIGRATION_TARGET_GUARD_PROPOSAL.md`. **No migration was created or run; `alembic/env.py` is unchanged; `hrms_dev` was not touched by this work** (its earlier additive revision `20261126090000` is as reported before).

Disposable infrastructure: databases `hrms_p12_scratch` and (dropped afterwards) `hrms_p12_plans`; throwaway containers `p12-redis` (127.0.0.1:6391) and `p12-minio` (127.0.0.1:19000). Every migration command exported `MIGRATIONS_DATABASE_URL` and checked the database name first; `hrms_p12_plans` was migrated that way.

Incidents, all local and disposable: concurrent test runs on one scratch database (invalid, see test results); the root disk reaching 100% (own synthetic data; resolved by dropping `hrms_p12_plans`); the session's temporary files and containers were lost once when the session ended and were recreated. The 2.3 GB-class data of the earlier scratch runs remains in `hrms_p12_scratch`.


## Gate 1 remediation, second pass

Preflight re-verified before any change: repository `/media/varun/varun29/work/staff-spectrum/HRMS`, branch `test`, HEAD `dfb84c5` equal to `origin/test`, 0 staged, 0 stashes, 41 modified and 35 untracked entries (the 26 and 24 that predate Gate 1, plus Gate 1's own); scratch database `hrms_p12_scratch` and throwaway Redis (6391) and MinIO (19000) up; effective database target printed before every run; `hrms_dev` still at revision `20261126090000`, not touched.

Added this pass: housekeeping for every company (suspended included), chunked alert reads for very large teams, `matching_dates` / `alert_sort_key` in `attendance/patterns.py` with an equivalence test against the verbatim original loop, "already done earlier" and "waiting" in the History line, query plans at 100k and 1M inside the scratch database (synthetic rows removed afterwards).

Incidents: the throwaway containers and the session's temporary files were lost again when the session ended and were recreated; one verification call was interrupted and re-run. No data outside the scratch database and the throwaway containers was touched.


## Gate 2: rule-level observability (implemented locally, awaiting review)

Authorised after Gate 1 acceptance (local). Decisions carried in: the leave partial index is deferred (no migration), the migration-target guard is a separate future task, and Alembic was not touched. Preflight re-verified: branch `test`, HEAD `dfb84c5` equal to `origin/test`, 0 staged, 0 stashes, `hrms_dev` still at revision `20261126090000` and not touched.

Audit first (details in `RULE_LEVEL_MONITORING.md` section 1): the existing automation metrics, three Redis heartbeat gauges, 13 rules, one dashboard, the host monitor and an Alertmanager block that was commented out were reused; the gaps were rule-level exceptions, sweep errors, creation failures, retries, closed-unfinished checks, run events, stalled continuation, scheduler-versus-worker, and any route to anyone.

Added: six counters and three gauges (`core/observability/metrics.py`, `ops/job_health.py`, `core/observability/scrape.py`, `modules/automation/engine.py`, `heartbeat.py`); eleven alert rules (nine automation, two about alert delivery) with 15 promtool tests; the Alertmanager configuration, an operator example with placeholders only, a local stub receiver, a synthetic metrics target and a loopback end-to-end harness (`infra/monitoring/alertmanager/`); Prometheus wired to Alertmanager and a scrape job for it; Alertmanager in the optional compose file; 14 new panels on the existing operations dashboard (generated); two log checks in `hrms_monitor.sh`; runbook sections 18.5 to 18.10 and 19, the alert catalogue and dashboard catalogue, `ALERT_DELIVERY.md`, `RULE_LEVEL_MONITORING.md`.

**Download, with your approval:** `quay.io/prometheus/alertmanager:v0.27.0` (106 MB on disk) was pulled so the configuration could be validated with `amtool` and routing, grouping and inhibition tested against a real Alertmanager. No other download. No real destination, address or webhook was used; the only receiver is a stub on loopback.

Findings and fixes during the work: two existing policy tests rejected my first alert drafts (a runbook anchor was missing for the delivery alerts; an expression contained the word `company` inside the task name); both were satisfied by changing the alerts (an anchor in the existing runbook, a task regex), not by weakening the tests. The harness needed three fixes of its own (container read permission on the temp directory, a grouping scenario that cleared the receiver too early, and the right Alertmanager series for refused requests).

Incidents: my own `pkill -f` once matched its shell and killed a command (nothing else affected; no destructive effect); the session's temporary files and throwaway containers were lost between turns and recreated. The disk stayed near full (about 5.7 GB free) throughout.
