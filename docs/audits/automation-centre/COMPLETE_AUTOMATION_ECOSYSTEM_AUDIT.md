# HRMS — Complete Automation Ecosystem Audit

**Date:** 2 Dec 2026  
**Type:** Read-only audit (no code, config, DB, Redis, migration, or documentation-other-than-this-report changes beyond the two requested deliverables)  
**Companion inventory:** [`AUTOMATION_INVENTORY.md`](./AUTOMATION_INVENTORY.md)

---

## 1. Executive summary

HRMS has **two parallel automation layers**:

1. **Platform scheduled jobs** (Celery Beat in `apps/api/src/hrms/core/celery_app.py`) — leave accrual, attendance calculation/reminders/digests/face hygiene, termination access, email outbox, health heartbeat, plus Automation Centre fan-out/retention.
2. **Automation Centre** (`apps/api/src/hrms/modules/automation/`) — four **notify-only** company rules (`MISSING_PUNCH`, `ABSENCE_PATTERN`, `PENDING_APPROVAL`, `PROBATION_ENDING`) with web UI at `/app/automation`.

**What is real today**

- All **16** Beat entries have registered Celery tasks and worker imports (`entrypoints/worker.py`).
- All **four** AC templates are registered, execute through the engine (leases, idempotency keys, continuation), expose API + web UI (setup, enable/disable, dry-run, history, retry).
- Digests and incomplete reminders are **separate** from AC (email vs in-app); digests need `ATTENDANCE_DIGESTS_ENABLED` plus company toggles.
- F-1…F-4 are **formally closed**; F-5/F-6 remain **open** (P3). Phase 3 ops verification: **CONDITIONAL PASS** (isolated local harness — not staging/prod).

**What is not**

- No generic workflow builder; no AC email channel; no admin-editable schedules for Beat jobs; no force-run from UI.
- Face cleanup is scheduled but **Partial** (no-op until retention configured; dry-run default).
- Several planned templates exist only in `PREBUILT_AUTOMATION_TEMPLATES.md`.
- Production multi-worker / lease-takeover / manual-retry acceptance paths remain **Unverified** beyond the conditional local Phase 3 pack.

**Biggest missing capability for operators:** unified operational visibility and control across *all* automations (not only AC History), plus completing recovery verification (lease loss / continuation / manual retry) before relying on AC in a controlled beta.

**Automation Centre usability:** **Yes, for a company admin** — configure params, enable/disable, preview, inspect history, retry failed subject runs. Not a free-form rule builder; not email; not mobile configuration UI.

---

## 2. Repository and scope details

| Item | Value |
|---|---|
| Path | `/media/varun/varun29/work/staff-spectrum/HRMS` |
| Branch | `test` |
| HEAD | `dfb84c56b171b6df91d4ec3607406bb8f30ea95b` |
| Dirty tree | ~112 short-status paths at audit start (automation, monitoring, mobile attendance, shift UX, docs, `.ops-verify/`, etc.) — **preserved, not staged/committed** |
| Method | Source inspection + prior audit reports; **no** DB/Redis writes; **no** VPS/staging/prod; **no** new tests executed in this audit |
| Caveat | Uncommitted automation/monitoring edits exist on disk; conclusions reflect **on-disk sources** as inspected, not a clean commit-only tree |

Relevant components:

| Layer | Location |
|---|---|
| API / engine | `apps/api/src/hrms/modules/automation/`, attendance/leave/employee/notification/onboarding tasks |
| Celery | `apps/api/src/hrms/core/celery_app.py`, `entrypoints/worker.py` |
| Web | `apps/web/src/app/app/automation/`, `components/automation/`, digests at `/app/attendance-digests` |
| Mobile | Notification type routing only (e.g. probation); **no** Automation Centre management app |
| Infra | `docker-compose.prod.yml` (`worker`, `beat`), `docker-compose.monitoring.yml`, `infra/monitoring/` |
| Prior evidence | `BETA_HARDENING_F1_F4_REPORT.md`, `BETA_OPERATIONAL_VERIFICATION_REPORT.md` |

---

## 3. Automation architecture

### 3.1 Platform shape

```mermaid
flowchart TB
  Beat[Celery Beat<br/>single instance in prod] -->|crontab / interval| Broker[Redis broker]
  Broker --> Worker[Celery worker<br/>queues: default, reports_exports]
  Worker --> Fanout[Fan-out task]
  Fanout -->|dispatch_per_company| Broker
  Broker --> CoTask[Per-company task]
  CoTask --> DB[(Postgres + RLS company_id)]
  CoTask --> Notify[Notifications / Email / Writes]
  Beat -->|health.scheduler_heartbeat| RedisHB[(Redis heartbeat keys)]
  JobHealth[job_health / Prometheus scrape] --> RedisHB
  JobHealth --> Prom[Prometheus / Alertmanager]
```

### 3.2 Scheduling authority

- **Only** Celery Beat (`celery_app.py` `beat_schedule`) registers periodic work.
- No APScheduler, no OS cron in-app, no DB-triggered jobs found for these paths.
- Prod: exactly one `beat` service; worker consumes declared queues (`docker-compose.prod.yml`).
- Beat has **no leader election**; duplicate fire must be safe via idempotency (documented throughout).

### 3.3 Tenant identification

- Fan-out lists companies (`TRIAL`/`ACTIVE` for most; automation retention uses **all** statuses).
- Per-company task opens `session_scope(company_id=…)` → RLS.
- Company-local “today” / due time uses `company.timezone` (AC skips invalid/blank timezone).

---

## 4. Complete automation inventory

See [`AUTOMATION_INVENTORY.md`](./AUTOMATION_INVENTORY.md) for the concise table. Full field sheets for AC templates are in §9; Beat jobs in §5; events in §6–7.

**Taxonomy used**

| Class | Meaning |
|---|---|
| AC template | Company-configurable notify rule in Automation Centre |
| Beat job | Entry in `beat_schedule` |
| Event path | `.delay()` from request/commit path |
| Planned | Documented template not registered in code |

---

## 5. Scheduled task inventory (Beat)

| ID | Task | Schedule (app TZ) | Multi-company | TZ handling | Suspended companies | Manual trigger | Admin status UI | Status |
|---|---|---|---|---|---|---|---|---|
| BEAT-01 | `leave.run_monthly_accrual` | Daily 01:00 | Fan-out | Company local | Active list only | No dedicated UI | Celery metrics / logs | Implemented |
| BEAT-02 | `leave.run_comp_off_credit_sweep` | Hourly :00 | Fan-out | Company | Active | No | Logs/metrics | Implemented |
| BEAT-03 | `leave.run_comp_off_expiry_sweep` | Daily 01:30 | Fan-out | Company | Active | No | Logs/metrics | Implemented |
| BEAT-04 | `leave.run_year_end_sweep` | Daily 02:00 | Fan-out | Per-employee year start | Active | Operator `as_of` in code path | Logs/metrics | Implemented |
| BEAT-05 | `attendance.run_daily_calculation` | Daily 09:30 | Fan-out | Company local | Active | API range calc separate | Logs/metrics | Implemented |
| BEAT-06 | `attendance.run_recalc_requests` | */5 | Fan-out + event | Company | Active | Implicit via domain changes | Logs/metrics | Implemented |
| BEAT-07 | `attendance.run_incomplete_reminders` | Daily 10:00 | Fan-out | Company | Active | No | Audit action only | Implemented |
| BEAT-08 | `attendance.run_manager_daily_digest` | Weekdays 11:00 | Fan-out | Company | Active | No | Digest settings UI; audit | Implemented (env-gated) |
| BEAT-09 | `attendance.run_hr_weekly_digest` | Mondays 10:30 | Fan-out | Company | Active | No | Digest settings UI; audit | Implemented (env-gated) |
| BEAT-10 | `attendance.run_face_cleanup` | Daily 03:15 | Fan-out | N/A | Active | No | Ops/env | **Partial** |
| BEAT-11 | `attendance.run_face_deletions` | */2 | Fan-out | N/A | Active | Queued by face actions | Logs | Implemented |
| BEAT-12 | `employee.run_termination_access_sweep` | Hourly :15 | Fan-out | Company local “today” | Active | No | Logs/metrics | Implemented |
| BEAT-13 | `email_outbox.sweep` | 60s | Cross-tenant outbox | Message lease | N/A | Deliver on commit | Outbox internals | Implemented |
| BEAT-14 | `automation.run_due` | */15 | Fan-out | Rule `local_time` + company TZ | `TRIAL`/`ACTIVE` only | No force-run UI | AC History + metrics | Implemented |
| BEAT-15 | `automation.run_retention` | Daily 03:45 | **All** companies | N/A | Yes (included) | No | Logs | Implemented |
| BEAT-16 | `health.scheduler_heartbeat` | 60s | Global | N/A | N/A | No | `job_health` / Prometheus | Implemented |

**Timezone correction:** every Beat time above is fixed in the *app* timezone (`Asia/Kolkata`, `celery_app.py` `timezone=settings.app_timezone_default`), for all companies. Only the **business date** computed inside a task (`business_today(company.timezone)`) is company-local, so a non-IST company gets the 09:30 calculation, 10:00 reminders and 11:00 digests at IST clock times. The hourly termination sweep and the 15-minute AC tick are the only jobs whose effective timing follows company-local time (AC through each rule's `local_time`). Whether fixed-IST firing is acceptable for non-IST tenants is a **product decision** (see G-19). The "TZ handling" column should be read as "date logic", not "firing time".

**Operational note:** Presence in `beat_schedule` is necessary but not sufficient for production health — Beat process, broker, and workers must be running. Production Beat has **no** Celery healthcheck; liveness relies on `health.scheduler_heartbeat` + automation tick ages (`job_health.py`).

---

## 6. Event-triggered automation inventory

| ID | Entry | Trigger condition | Output | Status |
|---|---|---|---|---|
| EVT-01 | `attendance.process_recalc_requests_company` | After commit of schedule-affecting change (`recalc.py`); Beat drains leftovers | Recalculated days | Implemented |
| EVT-02 | Attendance calculate `.delay` from service | User/API range recalculation | Day rows | Implemented |
| EVT-03 | `email_outbox.deliver_message` | Message committed to outbox | Provider send / status | Implemented |
| EVT-04 | `notification.send_push` | In-app notification created | Push delivery | Implemented |
| EVT-05 | `employee_import.process_batch` | Batch created | Employee rows on `reports_exports` | Implemented |

Leave approval / payslip / similar **domain notifications** are produced synchronously or via notification service on business events — they are **not** Automation Centre templates and are not re-listed here as configurable automations. They are still event-driven automation: 14 non-AC notification types are registered in `notification/types.py` (leave, regularization, overtime, shift swap, face, payslip, onboarding, balance reconcile), with call sites in `notification/approvals.py`, `attendance/face_service.py`, `attendance/schedule_service.py`, `leave/reconciliation.py`, `onboarding/service.py`, `payroll/service.py` and `platform/service.py`. All are in-app, de-duplicated by `dedupe_key`, hardcoded, and have no per-user preference setting (the notification router exposes only list/read/dismiss and device registration).

Also event-like and **not traced in this audit (Unverified):** overtime `AUTO_APPROVED` status and comp-off minute rules in the attendance engine (`attendance/repository.py`). No escalation, auto-reassignment or scheduled-report logic was found (keyword search for escalation / auto-approve returned only that overtime status).

---

## 7. Manual automation inventory

| Action | Exists? | Evidence |
|---|---|---|
| AC dry-run / preview | Yes | `POST /automation/templates/{code}/dry-run`; UI Preview |
| AC enable / disable | Yes | `POST .../enable|disable` |
| AC retry failed **subject** execution | Yes | `POST /automation/executions/{id}/retry` (not RULE sweeps) |
| AC force immediate sweep | **No** | Scheduler-only |
| Trigger Beat job from UI | **No** | Ops/Celery only |
| Digest send-now | **No** | Schedule only |
| Incomplete reminder send-now | **No** | Schedule only |
| Attendance range recalculation | Yes | Attendance API/service (domain tool, not AC) |

---

## 8. Automation Centre deep audit

### 8.1 Product scope (still accurate)

Four templates registered in `catalogue.py` (loop ~685–691):

1. `MISSING_PUNCH`
2. `ABSENCE_PATTERN`
3. `PENDING_APPROVAL`
4. `PROBATION_ENDING`

All are **notify-only** (`notify_in_app`). They do not approve, confirm, lock periods, or mutate attendance/leave/employee state.

### 8.2 Execution architecture (actual)

```mermaid
sequenceDiagram
  participant Beat
  participant Due as automation.run_due
  participant Co as automation.run_company
  participant Eng as engine.run_company
  participant DB as Postgres
  participant N as NotificationService
  Beat->>Due: every 15 min
  Due->>Co: delay(company_id) for TRIAL/ACTIVE
  Co->>Eng: run_task
  Eng->>DB: load enabled rules due by local_time
  loop each due rule
    Eng->>DB: claim sweep lease + idempotency key
    Eng->>DB: page subjects
    Eng->>N: deliver once per subject key
    Eng->>DB: renew lease / continue or complete
  end
  Co->>Co: heartbeat.record_completion
```

Key constants (`engine.py`): `MAX_ATTEMPTS=3`, `SWEEP_LEASE_SECONDS=1200`, `LEASE_RENEW_SECONDS=30`, `TASK_BUDGET_SECONDS=600`, `RETENTION_DAYS=180`, `SCHEDULED_COMPANY_STATUSES=("TRIAL","ACTIVE")`.

### 8.3 Rule management

| Capability | Supported? | Notes |
|---|---|---|
| Enable / disable | Yes | Separate from save; new rules start disabled |
| Frequency (cron) | **No** | Global Beat */15; due once/day after `local_time` |
| Thresholds | Partial | Some params; absence numeric thresholds = product settings |
| Conditions | Partial | Template-fixed logic + limited params |
| Recipients | Partial | Flags (employee/manager) or hardcoded resolvers — no arbitrary user pickers |
| Per-company settings | Yes | One rule row per template per company |
| Template versioning | Yes | `template_version` on rule; outdated flagged |
| Custom templates | **No** | Fixed catalogue |

### 8.4 Notifications

| Channel | AC support |
|---|---|
| In-app | Yes (primary) |
| Push | Only when `PUSH_PROVIDER` is not `disabled` (default `disabled`): `notification/service.py:149` queues `notification.send_push` only then. **By default AC is in-app only** |
| Email | **No** for AC (incomplete reminders / digests are separate email jobs) |
| Custom copy | **No** — titles/bodies/URLs hardcoded in templates |
| User prefs for AC types | Standard notification prefs if wired for those types; not AC-specific UI |

### 8.5 Administration

| Role lens | Can manage rules? | History / preview | Retry |
|---|---|---|---|
| Company admin (`AUTOMATION.MANAGE` + FULL visibility) | Yes | Yes | Yes |
| HR admin (`AUTOMATION.VIEW` only; company-wide → STATUS) | View settings; last-run status only | No people/history/preview | No |
| Branch-restricted HR / branch manager | NONE visibility | Settings only if VIEW granted; no run detail | No |
| Employee | No nav | N/A | N/A |
| Super / platform admin | Outside company tenant AC UI (company-scoped API) | — | — |

Branch-restricted callers with the permission still get `BRANCH_RESTRICTED_AUTOMATION` on the API (`router.py`).

---

## 9. Template-by-template analysis

### 9.1 MISSING_PUNCH

| Aspect | Finding |
|---|---|
| Purpose | Remind about unlocked `INCOMPLETE` days in lookback (today excluded) |
| Configurable | `local_time`, `lookback_days` (1–14), `notify_employee`, `notify_manager` |
| Hardcoded | Status filter, unlocked-only, copy, URLs, paging 500, in-app only |
| Overlap | **BEAT-07** emails near period cutoff; AC adds in-app (and optional manager). Description states existing 10:00 email unchanged |
| Idempotency | Per subject/period key in engine |
| Dry-run / history / retry | Yes (subject retry) |
| Status | **Implemented** |

### 9.2 ABSENCE_PATTERN

| Aspect | Finding |
|---|---|
| Purpose | Manager note when team member matches frequent absence (+ optional same-weekday) |
| Configurable | `local_time`, `include_same_weekday` |
| Hardcoded | Pattern kinds; **product-wide** `attendance_pattern_*` thresholds; ≤1/manager/week; caps (`ABSENCE_TEAM_CAP`, chunk sizes marked Provisional); copy |
| Data source | Same pattern rules as attendance insights |
| Status | **Implemented** |

### 9.3 PENDING_APPROVAL

| Aspect | Finding |
|---|---|
| Purpose | Remind current reviewer; never approve/reject/reassign |
| Configurable | `local_time`, `min_age_days`, `include_leave/overtime/regularization` |
| Hardcoded | Pending statuses; weekly cadence per request/reviewer; copy; flow paths |
| Status | **Implemented** |

### 9.4 PROBATION_ENDING

| Aspect | Finding |
|---|---|
| Purpose | Upcoming/overdue probation reminders to confirmers + manager; never confirms |
| Configurable | `local_time`, `lead_days` (1–90) |
| Hardcoded | Status `PROBATION`; overdue window 30 days; recipient resolution via `EMPLOYEE_CONFIRM` + visibility; copy |
| Mobile | Deep-link type covered in tests; device verification still release checklist |
| Status | **Implemented** |

---

## 10. Hardcoded versus configurable matrix

| Capability | Class | Evidence chain |
|---|---|---|
| AC rule params (per template) | **B Partial** | UI `rule-dialog` → `PUT /automation/rules/{code}` → DB rule → engine uses params |
| AC enable/disable | **A Full** | UI → enable/disable API → DB `enabled` → engine |
| AC template set / copy / channel | **C Hardcoded** | `catalogue.py`, `templates.py`, `engine` action `notify_in_app` |
| AC schedule cadence (15 min / once daily) | **C Hardcoded** | Beat + engine due logic |
| Absence numeric thresholds | **C / D** | Product settings, not per-company AC params |
| Digest on/off per company | **B Partial** | UI `/app/attendance-digests` → API; still requires env `ATTENDANCE_DIGESTS_ENABLED` (**D**) |
| Incomplete reminder lead days | **D Env** | `ATTENDANCE_INCOMPLETE_REMINDER_LEAD_DAYS` — no AC UI |
| All Beat crontab times | **C Hardcoded** | `celery_app.py` |
| Leave accrual window / year-end catch-up | **D Env** + policy DB | Settings + leave policies |
| Face retention | **D Env** | Defaults no-op / dry-run |
| Retry policies / leases / retention 180d | **C Hardcoded** | `engine.py`, `task_policy.py` |
| Custom AC templates | **E Not implemented** | — |

Legend: **A** fully UI→DB→engine; **B** partial; **C** code; **D** environment; **E** missing.

---

## 11. Execution flow diagrams

### 11.1 Scheduled (platform fan-out) — actual

```mermaid
flowchart LR
  B[Beat] --> F[Fan-out task]
  F --> Q[Redis queue]
  Q --> W[Worker per-company task]
  W --> S[Business service]
  S --> O[DB writes / email / metrics]
```

### 11.2 Event-triggered — actual

```mermaid
flowchart LR
  API[API request commit] --> Delay[.delay / outbox]
  Delay --> Q[Redis]
  Q --> W[Worker]
  W --> Work[Domain work]
```

### 11.3 Manual AC — actual

```mermaid
flowchart LR
  UI[Web Automation Centre] --> API[REST /v1/automation/*]
  API --> Svc[AutomationService]
  Svc --> Eng[engine dry_run / retry / save]
```

Force-run of a full daily sweep from UI: **not present** (proposed only if product adds it).

### 11.4 Notification delivery — actual

```mermaid
flowchart TB
  AC[AC engine notify_in_app] --> NS[NotificationService]
  NS --> Inbox[In-app row]
  NS -.->|only if PUSH_PROVIDER is not disabled| PushT[notification.send_push]
  Rem[Incomplete reminders / digests] --> EmailDirect[EmailSender direct]
  Other[Transactional emails] --> Outbox[email_outbox]
  Outbox --> Sweep[email_outbox.sweep / deliver_message]
```

### 11.5 Failure / retry — AC actual

```mermaid
stateDiagram-v2
  [*] --> PENDING: claim
  PENDING --> RUNNING: lease held
  RUNNING --> SUCCEEDED: subjects done
  RUNNING --> PARTIAL: budget / continue
  RUNNING --> FAILED: error
  FAILED --> RUNNING: next tick reclaim
  PARTIAL --> RUNNING: continuation tick
  FAILED --> DEAD: MAX_ATTEMPTS
  DEAD --> [*]: manual subject retry may still help individuals
```

Celery `acks_late` is **off** for `automation.run_company` (`NO_RETRY_TASKS`); recovery is next Beat tick + leases.

### 11.6 Automation Centre scheduling — actual

Covered in §8.2. Dual-Beat enqueue no-growth was exercised in Phase 3 isolated harness; production still assumes **one** Beat.

---

## 12. Notification architecture

| Path | Channel | Idempotency | Configurable |
|---|---|---|---|
| AC templates | In-app (push only if `PUSH_PROVIDER` enabled; default off) | Execution idempotency keys | Params / enable |
| Incomplete reminders | Email (direct) | Audit per period/`as_of` | Env lead days |
| Manager/HR digests | Email (direct) | Audit `ATTENDANCE_DIGEST_SENT` | Env + company UI |
| Transactional (invite, etc.) | Email outbox | Lease / status machine | Templates elsewhere |
| Domain events (leave requested, etc.) | In-app / email as coded | Event-specific | Mostly hardcoded |

AC and incomplete-reminder email can both fire for incomplete days — different channels and triggers (documented product overlap, F-11 historically).

---

## 13. Reliability and operational assessment

### 13.1 Strengths (verified in code / prior phases)

- Per-subject delivery locks and unique idempotency keys.
- Sweep leases with renewal; continuation markers; disable closes continuing sweeps (F-3).
- Fan-out isolates company enqueue failures (`dispatch_per_company`).
- Task retry policy catalogue enforced by unit test (`task_policy.py`).
- Automation metrics + Prometheus rules; F-1 companion `absent()` alert; F-2 unsafe inhibition removed.
- Phase 3: 2 workers, dual concurrent `run_due`, dual Beat enqueue scenario, kill/restart blips, tenant isolation, stub Alertmanager e2e — **CONDITIONAL PASS**.

### 13.2 F-1…F-6

| ID | Status | Notes |
|---|---|---|
| F-1 | **CLOSED** | Do not reopen without new evidence |
| F-2 | **CLOSED** | |
| F-3 | **CLOSED** | |
| F-4 | **CLOSED** | |
| F-5 | **OPEN (P3)** | Same-day re-enable counted as `sweep_reclaim` |
| F-6 | **OPEN (P3, accepted design)** | Prometheus needs ≥2 rule errors/hour; host monitor catches singles |

### 13.3 Gaps / unverified ops

- Lease-expiry takeover and multi-tick continuation chaos **not** ops-proven in Phase 3.
- Manual retry acceptance matrix **unverified** in ops harness.
- Live API `/metrics` scrape + real operator paging **not** verified.
- No Celery DLQ.
- Prod Beat: single instance, no healthcheck.
- Prefetch / Redis visibility timeout not explicitly tuned vs 1800s hard limit.
- **F-1…F-4 fixes are not committed.** HEAD `dfb84c5` is the Phase 1.1 commit; the hardening (`engine.py`, `heartbeat.py`, `service.py`, `templates.py`, `catalogue.py`, `alerts.yml`, `alertmanager/`) is in the uncommitted working tree. "Closed" therefore means closed on disk and in local verification, not in the branch history.
- **No real alert destination.** `infra/monitoring/alertmanager/alertmanager.yml` routes only to a local test stub; `hrms_monitor.sh` alerts only if `HRMS_ALERT_COMMAND` is set, and nothing sets it. No person is paged today.
- **No queue isolation.** Only `default` and `reports_exports` are declared (`celery_app.py` `task_queues`); the prod worker runs `--concurrency=${CELERY_CONCURRENCY:-2}`. AC runs (up to `TASK_BUDGET_SECONDS=600` each) share workers with attendance calculation, recalc, the e-mail outbox sweep and the heartbeat, so a busy AC tick can delay them.
- **Dead sweep has no manual recovery.** `retry_execution` refuses `RULE` rows (`sweeps_retry_automatically`), so a sweep that reaches `DEAD` (3 unproductive claims or `discovery_limit`) is not retried until the next business date, and the UI offers retry only for per-person rows.
- **Statement:** natural long-soak multi-worker production Beat behaviour is **not** established beyond the isolated Phase 3 pack (which did exercise dual workers and a dual-Beat enqueue scenario).

---

## 14. Frontend and role-based capability matrix

**Primary UI:** `/app/automation` (library + history). Digests: `/app/attendance-digests`.

| Capability | Super Admin | Company Admin | HR (company-wide) | Manager / branch HR | Employee |
|---|---|---|---|---|---|
| Nav to Automation | Platform console ≠ company AC | Yes if VIEW | Yes if VIEW | Hidden / NONE detail | No |
| Browse templates | — | Yes | Yes | Settings only if VIEW | No |
| Edit params / enable | — | MANAGE | No (VIEW only grant) | No MANAGE | No |
| Dry-run | — | FULL visibility | No (STATUS) | No | No |
| History / retry | — | FULL + MANAGE for retry | No | No | No |
| Digest toggles | — | POLICY_MANAGE (API) | Depends on grant | No | No |
| Force platform jobs | Ops only | No | No | No | No |
| Receive AC in-app | — | If recipient | If recipient | If recipient | If recipient |

Evidence: `organisation/service.py` grants (COMPANY_ADMIN VIEW+MANAGE; HR_ADMIN VIEW); `router.py` visibility; `nav-items.ts`; web page soft-hides by `visibility` + `can(MANAGE)`.

---

## 15. Security and tenant-isolation assessment

| Control | Assessment |
|---|---|
| RLS on company sessions | Worker uses `session_scope(company_id=…)` |
| Branch restriction | Automation API refuses branch-restricted scope |
| History probing | Identical 403 for restricted detail (`person_detail_access`) |
| Cross-company notify | Phase 3 tenant isolation exercised in harness |
| Alert inhibition cross-tenant | F-2 closed |
| Permissions | Dedicated AUTOMATION.* codes; not inferred from UI alone |

No P0 tenant-break found in this read-only pass. Residual risk: operational alert routing and unverified MR/lease paths.

---

## 16. Completed functionality

- Four AC templates end-to-end (engine + API + web).
- Beat platform jobs listed in §5 (except face cleanup partial).
- Email outbox durability path.
- Termination access sweep.
- Digests (code complete; deployment gated).
- Observability heartbeats + automation alert group (F-1…F-4).
- Dry-run, history, subject retry, enable/disable, If-Match concurrency.

---

## 17. Partially completed functionality

| Item | Why partial |
|---|---|
| Face cleanup | Scheduled; inactive until retention configured; dry-run default |
| Digests | Need env master switch + company toggles |
| AC configuration | Params only; schedules/copy/channel/thresholds (absence) fixed |
| Ops verification | CONDITIONAL PASS — recovery scenarios open |
| Mobile | Consume notifications; no manage UI |
| Planned templates | Docs only |

---

## 18. Missing functionality

- Force-run / “run now” for AC or Beat jobs from product UI.
- AC email (or unified channel picker).
- Custom / user-authored templates.
- Per-company Beat schedule editing.
- Unified ops dashboard for non-AC jobs.
- Celery DLQ.
- Delete-rule API/UI (disable only).
- Many catalogue ideas in `PREBUILT_AUTOMATION_TEMPLATES.md` (late arrival, low balance, payroll prep, etc.).

---

## 19. Unverified functionality

| Item | Why |
|---|---|
| Lease loss takeover under load | Phase 3 skipped L1 / continuation chaos |
| Manual retry acceptance MR-1…MR-4 | Not run in ops pack |
| Real FCM / SMTP / operator pages | Stub / logging only in Phase 3 |
| Staging/prod Beat longevity | Not accessed |
| Face cleanup destructive path | Intentionally report-only until configured |
| Every `.delay` call site in the monorepo | Inventory focused on Beat + primary event paths |

---

## 20. Risk and gap register

| Gap ID | Priority | Description | Current | Expected | Evidence | Modules | Business impact | Tech impact | Blocks controlled beta? | Suggested resolution |
|---|---|---|---|---|---|---|---|---|---|---|
| G-01 | P1 (re-rated from P0: an unverified path, not a security or data-integrity defect) | Manual retry ops acceptance unverified | Code exists; harness skipped | Proven MR matrix | Phase 3 §11–12 | Automation | Support cannot trust retry | Ops risk | **Yes** if beta relies on retry | Run MR-1…MR-4 on disposable stack |
| G-02 | P1 (re-rated from P0, same reason as G-01) | Lease/continuation recovery unverified | Code + unit/integration; no ops chaos | Proven L1/C paths | Phase 3 | Automation | Stuck/noisy sweeps | Reliability | **Yes** if multi-tick likely | Chaos tests + runbook drill |
| G-03 | P1 | No product UI for non-AC job health | Logs/metrics only | Operator-visible status | Architecture | Ops | Silent accrual/calc failures | Ops | Soft | Surface job_health in ops console |
| G-04 | P1 | MISSING_PUNCH vs 10:00 email overlap | Dual channels | Documented product decision / optional suppress | catalogue + reminders.py | Attendance/AC | User fatigue | Support load | No (document) | Decision + copy in UI |
| G-05 | P1 | `automation.run_company` not acks_late | Lost task waits ≤15m | Accept delay or redesign | task_policy / F-12 | Automation | Delayed reminders | Worker kill | Soft | Keep + document; optional acks_late with care |
| G-06 | P1 | Prefetch / visibility vs 1800s | Defaults | Explicit config | celery_app | Celery | Duplicate or stuck | Broker | Soft | Tune + document |
| G-07 | P2 | No AC email / channel choice | In-app only | Product decision | engine | AC | Managers miss if app unused | Product | No | Phase later if needed |
| G-08 | P2 | No force-run | Schedule only | Optional admin run | router/UI | AC | Slow debugging | Ops | No | Add guarded run-now |
| G-09 | P2 | Face cleanup inactive | Partial | Legal retention decision | face cleanup settings | Attendance | Compliance lag | Data | Depends on policy | Configure retention |
| G-10 | P2 | Planned templates unimplemented | Docs only | Prioritised backlog | PREBUILT_* | Product | Feature gap | — | No | Roadmap phases |
| G-11 | P3 | F-5 reclaim over-count | Open | Clean metrics | engine `_claim_sweep` | Monitoring | Noise | Metrics | No | Post-beta fix |
| G-12 | P3 | F-6 single-error threshold | Open accepted | Host monitor + optional change | alerts.yml | Monitoring | Single error may not page | Alerting | No | Keep or tune after traffic |
| G-13 | P3 | No Celery DLQ | Logs + DEAD | Optional DLQ | codebase | Ops | Harder forensics | Ops | No | Evaluate need |
| G-14 | P2 | Digests off by default env | Implemented gated | Explicit deploy checklist | digests.py | Attendance | Feature appears “broken” | Config | No | Release checklist |
| G-15 | P2 | Incomplete reminders + digests bypass `email_outbox` | Direct `EmailSender.send` | Same durability/lease/backoff as transactional mail, or documented exception | `reminders.py`, `digests.py` vs `onboarding/email_outbox.py` | Attendance / email | Lost mid-send mail not recovered by Beat sweep | Dual email paths | Soft | Keep as documented exception or migrate to outbox |
| G-17 | P1 | F-1…F-4 hardening uncommitted | Fixes only in working tree (112 dirty paths) | Committed, reviewable history | `git status` at HEAD `dfb84c5`; `BETA_HARDENING_F1_F4_REPORT.md` | Automation / monitoring | A checkout of HEAD lacks the fixes | Release risk | **Yes** | Commit via reviewed PR from `test` |
| G-18 | P1 | No real alert receiver | Only a test stub; `HRMS_ALERT_COMMAND` unset | A configured destination, tested | `alertmanager.yml`, `hrms_monitor.sh`, `ALERT_DELIVERY.md` | Ops | Failures go unseen | Alerting | **Yes** (operational configuration not completed) | Operator chooses destination; follow `alertmanager.operator.example.yml` |
| G-19 | P2 | Beat times fixed in IST for all companies | Attendance calc 09:30, reminders 10:00, digests fixed IST | Product decision for non-IST tenants | `celery_app.py` | Attendance / leave | Wrong-hour mail for other zones | Config | No | Decide; keep with documented limit, or fan out by company zone |
| G-20 | P2 | No queue isolation | AC and core jobs share `default`, concurrency 2 | Separate queue/worker for AC (or bounded concurrency) | `celery_app.py`, `docker-compose.prod.yml` | Celery | Delay of attendance/outbox work | Reliability | No | Dedicated `automation` queue + worker |
| G-21 | P2 | DEAD sweep not manually recoverable | Waits for next business date | Audited "re-run sweep" for an admin | `engine.retry_execution` | AC | A day's reminders lost | Recovery | No | Allow reset of a `DEAD` sweep (MANAGE, audited) |
| G-22 | P3 | No per-user preference for notifications | Router has no preference endpoints | Product decision (opt-out per type/channel) | `notification/router.py` | Notifications | Cannot silence AC reminders | Product | No | Decide; add only if needed |
| G-23 | P3 | Overtime auto-approval not traced | Status exists in attendance | Confirm it is policy-driven and documented | `attendance/repository.py` | Attendance | Unknown | — | No | Trace in a follow-up |
| G-16 | P3 | Payroll / probation have no platform Beat jobs | Payroll: no `tasks.py` / Beat entries; probation only via AC template | Expected until product adds jobs | Inventory; `PREBUILT_*` | Payroll / employee | N/A today | — | No | Add only with product need |

---

## 21. Recommended implementation roadmap

Do **not** build a generic workflow engine unless a concrete business need appears. Prefer completing notify templates, clarifying overlaps, and finishing ops proof.

### Phase R0 — Controlled-beta reliability (necessary)

| | |
|---|---|
| Scope | Reliability only. Close G-01/G-02 verification; runbook drills; commit the F-1…F-4 hardening (G-17); configure and prove a real alert receiver (G-18); isolate Automation Centre work on its own queue (G-20) |
| Features | None product; ops evidence and deployment configuration |
| Backend/FE/DB | Backend: queue declaration and task routing for G-20 (`celery_app.py` `task_queues`, `task_policy.py` test updated). Frontend: none. DB: no schema. Infra: dedicated worker service or `-Q` split in `docker-compose.prod.yml`; operator Alertmanager receiver (from `alertmanager.operator.example.yml`, secret mounted, never tracked) |
| Dependencies | Disposable DB/Redis; approval for ops runs; operator decision on alert destination (G-18); reviewed PR from `test` for G-17 |
| Risks | Time; false confidence if stub alerts only; a mis-declared queue leaves tasks unconsumed (the PRA-04 failure mode: every routed queue must be in `task_queues` and consumed by a worker); committing G-17 mixes with ~112 unrelated dirty paths, so stage by file name only |
| Acceptance | MR matrix + lease/continuation chaos pass on isolated stack; written evidence. G-17: the hardening files are in branch history and a clean checkout of `test` passes the existing Automation Centre unit, integration and alert (`promtool`) tests. G-18: a deliberately fired test alert is received by a named person within the configured `group_wait`, and an `AlertDeliveryFailing` test fires when the receiver is broken. G-20: during an Automation Centre run, queue-wait for attendance, e-mail-outbox and heartbeat tasks does not rise versus a no-AC baseline measured first, and the unit test that every routed queue is declared still passes |
| Testing | Ops pack extension of Phase 3; two-worker run with AC on its own queue; `promtool test rules` and the Alertmanager e2e harness against the real receiver |

### Phase R1 — Operator clarity, notification governance and auditability (necessary-ish)

| | |
|---|---|
| Scope | Document dual incomplete paths in UI (G-04); digest/AC enablement checklist (G-14); record the product decision on fixed-IST Beat firing (G-19) and document the limit; optional job status read API for ops (G-03); per-user notification preferences (G-22); overtime auto-approval traceability (G-23) |
| Backend | Small copy/metadata; optional health summary endpoint; preference storage and API with `notify()` honouring it (G-22); audit events for auto-approvals if absent (G-23) |
| Frontend | AC card notes; digest empty-state when env off; notification-preference screen on web and mobile (G-22) |
| DB | None for G-04, G-14, G-19, G-03, G-23 (unless an audit event is missing); one new tenant-scoped table under RLS for G-22 |
| Acceptance | Admin understands what runs email vs in-app; G-19 decision recorded in the audit and in the admin-facing copy; G-22 and G-23 criteria below |

R1 stays documentation, governance and audit work. Changing the Beat firing time itself (G-19) is **not** part of R1: if the decision is to fire per company zone, it is a separate approved change.

#### R1-a — Per-user notification preferences (G-22)

| | |
|---|---|
| Scope | A user can choose, per notification type and channel (in-app, push), whether to receive it. Applies to the 4 `AUTOMATION_*` types and the 14 other registered types in `notification/types.py` |
| Implementation considerations | (1) Defaults must equal today's behaviour (everything on), so no existing user is affected. (2) Some types stay mandatory and cannot be switched off (approval requests, face decisions, payslip); the set is defined in code beside the registry. (3) The engine confirms delivery by reading back `notification` rows (`engine._deliver_once`); a notification suppressed by preference would look like `delivery_incomplete` and be retried to `DEAD`. Suppression must therefore be a recorded **skip** (`SKIPPED`, reason such as `recipient_opted_out`), applied where recipients are resolved, not a silent absence. (4) The decision belongs in the shared notification path so in-request notifications and AC behave the same, and push honours the same setting. (5) The table carries `company_id` under forced RLS; preference changes are audited. (6) Dry-run reports counts only, never which users opted out |
| Risks | Reviewers silencing approval reminders and stalling requests (mitigated by the mandatory set and optionally a company-level floor); false failure alerts if suppression is not a skip; preference drift on mobile vs web; scope creep into an e-mail preference centre (AC has no e-mail channel, G-07) |
| Completion criteria | (a) Migration applied and reverted cleanly on a scratch database. (b) With no preference rows, notification output of all 18 types is byte-identical to today (existing tests unchanged and passing). (c) A user opting out of an `AUTOMATION_*` type receives 0 `notification` rows for it, and the execution ends `SKIPPED` with the opt-out reason, with `hrms_automation_delivery_failures_total` unchanged. (d) An attempt to disable a mandatory type returns a 4xx and changes nothing. (e) A cross-tenant test shows one company cannot read or write another's preferences. (f) Each change writes one audit record. (g) The same setting is changeable on web and mobile and takes effect on the next notification, push included |

#### R1-b — Overtime auto-approval traceability (G-23)

| | |
|---|---|
| Scope | Establish, document and make auditable every path that sets overtime status `AUTO_APPROVED` (`attendance/repository.py` and its callers), including its link to comp-off minutes and payroll input. Investigation first; no change to approval outcomes |
| Implementation considerations | (1) Read-only trace: what sets the status, from which policy field, under what conditions, whether it is company-configurable, and who is shown as the decider. (2) Check that a decision record and audit event exist for an automatic decision as they do for a human one; if not, add the audit event only, without changing the outcome. (3) Check whether the employee and reviewer are told, and whether history screens label the decision as automatic. (4) Compare comp-off crediting for `AUTO_APPROVED` and `APPROVED` records. (5) Findings that look like defects are registered as new gaps; they are not fixed inside R1 |
| Risks | Payroll and comp-off amounts depend on this status, so any behaviour change is high-impact; the trace may uncover an undocumented rule or an inconsistency; adding audit writes must not slow or fail the calculation path |
| Completion criteria | (a) A written trace lists every code path that assigns `AUTO_APPROVED`, with file and symbol, and the policy condition for each. (b) A test enumerates those paths. (c) Each automatic decision produces one audit record carrying the policy and rule that caused it, verified by a test. (d) Existing overtime, comp-off and payroll tests pass with no expected-value changes. (e) Every discrepancy found is listed as a numbered gap with a priority, or the trace states there are none |

### Phase R2 — AC product depth (optional)

| | |
|---|---|
| Scope | Force-run (audited) (G-08); audited reset of a `DEAD` sweep (G-21); optional email action for one template (G-07); F-5 metric fix |
| Backend | Router + engine guarded path; a `MANAGE`-only, audited sweep reset that reuses the existing claim and idempotency keys (G-21); notification email adapter if approved |
| Frontend | Run now button; recover action on a `DEAD` sweep row; channel toggle if email approved |
| DB | Possibly action/channel columns — only if product commits |
| Risks | Duplicate sends with BEAT-07; scope creep toward workflow builder; a sweep reset must not re-send what already succeeded (per-person keys and `notify` dedupe must still hold); a new channel would also have to respect the R1 preferences (G-22) |
| Acceptance | No double-send without explicit design; audit log of force-run. G-21: after a reset the sweep completes and the count of notifications for that rule and date equals the count of distinct recipients (no duplicates), and an unauthorised caller is refused |

### Phase R3 — New templates (optional, prioritise)

Candidates with existing detectors: late arrival; low leave balance; payroll prep reminder (G-10). Each: catalogue + tests + UI schema only — **no** business writes. Each new template adds a notification type, which must be registered with the R1 preference model (G-22) as optional (opt-out allowed) before release, and must pass the same dry-run, idempotency and tenant-isolation tests as the existing four.

### Phase R4 — Platform job UX (optional)

Read-only timeline of last success for Beat jobs (from metrics/heartbeats), not a second Automation Centre. If the optional R1 job status endpoint (G-03) was built, R4 is its screen; nothing here can run, retry or change a job.

Separate **reliability** (R0–R1) from **enhancements** (R2–R4).

#### Gap coverage for G-17…G-23

| Gap | Phase | Kind |
|---|---|---|
| G-17 Hardening uncommitted | R0 | Necessary reliability |
| G-18 No real alert receiver | R0 | Necessary reliability |
| G-19 Beat times fixed in IST | R1 (decision and documentation only) | Necessary-ish; re-timing is a separate approved change |
| G-20 No queue isolation | R0 | Necessary reliability |
| G-21 `DEAD` sweep not recoverable | R2 | Optional |
| G-22 Per-user notification preferences | R1 (R1-a) | Necessary-ish governance |
| G-23 Overtime auto-approval traceability | R1 (R1-b) | Necessary-ish auditability |

---

## 22. Final readiness assessment

| Question | Answer |
|---|---|
| AC code usable by company admin? | **Yes** (configure, enable, preview, history, retry) |
| Platform Beat jobs coded? | **Yes** (16 entries; 1 partial) |
| Controlled beta (AC notify-only)? | **Not ready yet; R0 away.** F-1…F-4 are closed only on disk and in local verification; Phase 3 was a CONDITIONAL PASS on an isolated local stack. Blockers: **G-17** (the hardening is uncommitted, so HEAD `dfb84c5` lacks it) and **G-18** (no real alert receiver; only a test stub). Also close **G-01/G-02** (retry, lease-loss and continuation unproven) and complete **G-20** (queue isolation) from R0 before calling it ops-ready |
| Staging/prod verified? | **No** |
| Generic automation platform? | **Not a goal and not present** |

Open decisions that do not block a beta: G-19 (fixed-IST firing for non-IST companies), G-22 (per-user notification preferences), G-23 (overtime auto-approval trace). They are scheduled in R1 (§21).

---

## Appendix A — Answers to the twelve summary questions

1. **How many automations currently exist?**  
   Prefer taxonomy: **4** AC templates + **16** Beat jobs + **≥5** event/API paths. A single fused number is misleading.

2. **Fully implemented?**  
   AC: **4/4**. Beat: **15/16** fully; face cleanup **partial**. Event paths inventoried: implemented.

3. **Partially implemented?**  
   Face cleanup; digests (env-gated); AC config depth (params only); ops verification.

4. **Hardcoded?**  
   Nearly all Beat schedules; AC copy/channel/cadence; many business conditions; retry/lease constants. Digests/AC params are the main exceptions.

5. **Configurable through UI?**  
   **4** AC templates (subset of behaviour) + **2** digest toggles (also need env). Incomplete reminders: env only.

6. **Unverified?**  
   Lease takeover, continuation chaos, manual retry ops acceptance, live paging, staging/prod longevity (see §19).

7. **What runs automatically?**  
   All Beat entries when Beat+worker+broker healthy; AC rules only if enabled and due; digests only if env + company flags; face cleanup only if retention configured.

8. **What requires manual intervention?**  
   Enabling AC rules; digest toggles; retry of failed AC subjects; configuring face retention / turning off dry-run; ops response to alerts; no force-run for sweeps.

9. **What can an administrator actually control?**  
   AC params + on/off + preview/history/retry (with MANAGE/FULL); digest email toggles (with policy permission); company timezone (indirectly affects AC).

10. **Biggest missing capability?**  
    Proven recovery/ops acceptance for AC under failure, plus unified visibility of non-AC automations — not more templates.

11. **Is Automation Centre genuinely usable today?**  
    **Yes** for notify-only admin use on web, subject to conditional ops readiness above.

12. **What should be implemented next?**  
    **R0** verification (retry + lease/continuation), then **R1** operator clarity on overlaps/gates — not a workflow builder.

---

## Appendix B — Key file index

| Area | Paths |
|---|---|
| Beat schedule | `apps/api/src/hrms/core/celery_app.py` |
| Task policy | `apps/api/src/hrms/core/task_policy.py` |
| AC engine/tasks/catalogue | `apps/api/src/hrms/modules/automation/{engine,tasks,catalogue,service,router,heartbeat,templates}.py` |
| Worker entry | `apps/api/entrypoints/worker.py` |
| Web AC | `apps/web/src/app/app/automation/page.tsx`, `components/automation/*` |
| Digests UI | `apps/web/src/app/app/attendance-digests/page.tsx` |
| Incomplete email | `apps/api/src/hrms/modules/attendance/reminders.py` |
| Prod worker/beat | `docker-compose.prod.yml` |
| Alerts | `infra/monitoring/prometheus/alerts.yml` |
| F-1…F-4 closure | `docs/audits/automation-centre/BETA_HARDENING_F1_F4_REPORT.md` |
| Phase 3 ops | `docs/audits/automation-centre/BETA_OPERATIONAL_VERIFICATION_REPORT.md` |

---

*End of audit. No application code or configuration was modified. Deliverables: this file and `AUTOMATION_INVENTORY.md`.*
