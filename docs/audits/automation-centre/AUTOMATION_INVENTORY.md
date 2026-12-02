# Automation Inventory

**Date:** 2 Dec 2026  
**Branch:** `test` @ `dfb84c56b171b6df91d4ec3607406bb8f30ea95b`  
**Scope:** Read-only source inspection (committed HEAD + on-disk working tree). No runtime mutation.  
**Companion:** [`COMPLETE_AUTOMATION_ECOSYSTEM_AUDIT.md`](./COMPLETE_AUTOMATION_ECOSYSTEM_AUDIT.md)

Status values: **Implemented** | **Partial** | **Missing** | **Unverified** | **Planned (not coded)**

---

## A. Automation Centre templates (notify-only)

| ID | Code | Purpose | Trigger | Schedule | Config surface | Channel | Status |
|---|---|---|---|---|---|---|---|
| AC-01 | `MISSING_PUNCH` | Incomplete-day reminder to employee and/or manager | Beat → `automation.run_due` → company local_time | Due once/day after rule `local_time` (default 10:30) | `local_time`, `lookback_days`, `notify_employee`, `notify_manager`; enable/disable | In-app (push only if `PUSH_PROVIDER` ≠ `disabled`; default disabled) | **Implemented** |
| AC-02 | `ABSENCE_PATTERN` | Manager alert for frequent / optional weekday absence | Same | Default 10:30 | `local_time`, `include_same_weekday`; thresholds = product settings | In-app (+ push) | **Implemented** |
| AC-03 | `PENDING_APPROVAL` | Remind current reviewer of aged leave/OT/regularisation | Same | Default 09:30 | `local_time`, `min_age_days`, include_* flags | In-app (+ push) | **Implemented** |
| AC-04 | `PROBATION_ENDING` | Remind confirmers + manager when probation ends / overdue | Same | Default 09:00 | `local_time`, `lead_days` | In-app (+ push) | **Implemented** |

Shared infrastructure: `automation.run_due` (*/15), `automation.run_company`, `automation.run_retention` (03:45), leases/idempotency in `engine.py`. UI: `/app/automation`. Perms: `AUTOMATION.VIEW` / `AUTOMATION.MANAGE`.

---

## B. Celery Beat scheduled jobs

Timezone: `settings.app_timezone_default` (default Asia/Kolkata), `enable_utc=True`. **Every cron time below fires at IST clock time for all companies**; only the business date computed inside a task is company-local (the AC tick follows each rule's `local_time`). Source: `apps/api/src/hrms/core/celery_app.py` `beat_schedule`.

| ID | Beat key / task | Module | Purpose | Cron (app TZ) | Notifies? | UI config? | Status |
|---|---|---|---|---|---|---|---|
| BEAT-01 | `leave.run_monthly_accrual` | Leave | Monthly accrual + catch-up | `0 1 * * *` | No | Policy DB + env window | **Implemented** |
| BEAT-02 | `leave.run_comp_off_credit_sweep` | Leave | Credit OT → comp-off | `0 * * * *` | No | Policy DB | **Implemented** |
| BEAT-03 | `leave.run_comp_off_expiry_sweep` | Leave | Expire lapsed comp-off | `30 1 * * *` | No | Policy DB | **Implemented** |
| BEAT-04 | `leave.run_year_end_sweep` | Leave | Year-end / carry-forward | `0 2 * * *` | No | Policy + env catch-up | **Implemented** |
| BEAT-05 | `attendance.run_daily_calculation` | Attendance | Trailing 3-day calc | `30 9 * * *` | No | Hardcoded schedule / window | **Implemented** |
| BEAT-06 | `attendance.run_recalc_requests` | Attendance | Drain stale recalc queue | `*/5 * * * *` | No | Event + Beat safety net | **Implemented** |
| BEAT-07 | `attendance.run_incomplete_reminders` | Attendance | Pre-cutoff incomplete **email** | `0 10 * * *` | Email | Env lead days (no AC UI) | **Implemented** |
| BEAT-08 | `attendance.run_manager_daily_digest` | Attendance | Manager daily digest | `0 11 * * mon-fri` | Email | Env master + UI toggles | **Implemented** (off until env) |
| BEAT-09 | `attendance.run_hr_weekly_digest` | Attendance | HR weekly digest | `30 10 * * mon` | Email | Env master + UI toggles | **Implemented** (off until env) |
| BEAT-10 | `attendance.run_face_cleanup` | Attendance | Face retention purge | `15 3 * * *` | No | Retention env; dry-run default | **Partial** |
| BEAT-11 | `attendance.run_face_deletions` | Attendance | Provider FaceSet deletion outbox | `*/2 * * * *` | No | Hardcoded cadence | **Implemented** |
| BEAT-12 | `employee.run_termination_access_sweep` | Employee | Revoke login after LWD | `:15` hourly | No | Hardcoded schedule | **Implemented** |
| BEAT-13 | `email_outbox.sweep` | Onboarding/email | Durable email delivery net | every 60s | Delivers queued email | Outbox settings | **Implemented** |
| BEAT-14 | `automation.run_due` | Automation | Fan-out AC company runs | `*/15 * * * *` | Via templates | Rule params in UI | **Implemented** |
| BEAT-15 | `automation.run_retention` | Automation | History housekeeping | `45 3 * * *` | No | `RETENTION_DAYS=180` hardcoded | **Implemented** |
| BEAT-16 | `health.scheduler_heartbeat` | Ops | Beat→broker→worker liveness | every 60s | No | Probe thresholds env | **Implemented** |

There is **no** task named `notification.dispatch_due_emails`; email durability is `email_outbox.sweep`.

**Email path split:** incomplete reminders and attendance digests use direct `EmailSender.send` (not the outbox). Transactional mail that goes through `queue_email_after_commit` uses `email_outbox.*`.

**No Beat jobs:** payroll module; probation as a background job (AC `PROBATION_ENDING` only). Dev `docker-compose.yml` has no `worker`/`beat` — those live in `docker-compose.prod.yml` / `docker-compose.vps.yml`.

---

## C. Event-driven / API-triggered background work

| ID | Task / path | Trigger | Purpose | Status |
|---|---|---|---|---|
| EVT-01 | `attendance.process_recalc_requests_company` | Post-commit after shift/assignment/roster/policy change + Beat safety | Recalc stale attendance days | **Implemented** |
| EVT-02 | `attendance.calculate_range` (and related) | API / service `.delay` | On-demand range calculation | **Implemented** |
| EVT-03 | `email_outbox.deliver_message` | Commit of outbox row | Low-latency single email send | **Implemented** |
| EVT-04 | `notification.send_push` | In-app notification create, only when `PUSH_PROVIDER` ≠ `disabled` | FCM/push fan-out | **Implemented, dormant by default** |
| EVT-05 | `employee_import.process_batch` | Import batch create | Bulk employee create (`reports_exports` queue) | **Implemented** |
| EVT-06 | `notification.producer.notify` (14 non-AC types) | Approvals, swaps, face decisions, payslip, onboarding, balance reconcile | In-request in-app notifications, de-duplicated by `dedupe_key`; hardcoded, no per-user preference | **Implemented** |
| EVT-07 | Overtime `AUTO_APPROVED` / comp-off minute rules | Attendance calculation | Status set by the attendance engine | **Unverified** (not traced) |

---

## D. Planned Automation Centre templates (docs only — not registered)

From `PREBUILT_AUTOMATION_TEMPLATES.md` (not in `catalogue.py` register loop):

| Planned | Notes |
|---|---|
| Late arrival notification | Not V1 |
| Attendance correction reminder | Overlaps MISSING_PUNCH |
| Low leave balance | Not V1 |
| Leave return reminder | Not V1 |
| Contract / document expiry | Missing data prerequisites |
| Incomplete profile | Not V1 |
| Payroll preparation / missing input / pending payroll | Not V1 |
| Exit checklist | No workflow yet |

---

## E. Quick counts (taxonomy)

| Bucket | Count | Notes |
|---|---|---|
| Registered AC templates | **4** | All Implemented (notify-only) |
| Beat schedule entries | **16** | 1 Partial (face cleanup) |
| Distinct event/API background paths inventoried | **7** | EVT-01–05 tasks, EVT-06 in-request notifications, EVT-07 unverified; not exhaustive of every `.delay` call site |
| Operational gaps (see audit G-17, G-18) | 2 | F-1…F-4 fixes uncommitted; no real alert receiver |
| AC templates configurable in UI | **4** | Params subset + enable/disable; not full behaviour |
| Platform jobs with company UI toggles | **2** | Manager + HR digests (also need `ATTENDANCE_DIGESTS_ENABLED`) |
| Schedules hardcoded in Beat | **16/16** | Frequency/time not company-editable |
| Unverified in multi-worker ops | Several AC recovery paths | See Phase 3 CONDITIONAL PASS |

Exact single “total automations” number depends on whether platform jobs, AC templates, and event paths are counted together. Prefer the buckets above.
