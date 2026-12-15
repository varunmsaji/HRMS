# 01 — Application Inventory

**Commit:** `325f11a` · **Date:** 2026-12-13 · Built from the code (automated scans plus reading), not from earlier documents.

---

## 1. Backend (`apps/api`, FastAPI)

### 1.1 Modules (`src/hrms/modules`)

| Module | Lines | Endpoints | Purpose (from code) | Key files |
|---|---:|---:|---|---|
| attendance | 43,895 | 135 | Punch capture (web/mobile/face/GPS), day calculation engine, shifts/rosters/schedules, breaks, policies (attendance/overtime/regularization, versioned), regularization and OT approvals, attendance periods (validate/finalize/reopen), recalculation queue, punch ownership (cross-midnight), geofences, face verification and liveness (CompreFace/Azure/open-source), digests, reminders, pattern alerts, muster/report exports (CSV/XLSX/PDF), monthly statement | `service.py`, `calculation.py`, `recalc.py`, `punch_ownership.py`, `shift_window.py`, `face_*`, `geofence_*`, `muster_export.py`, `tasks.py` |
| organisation | 17,133 | 86 | Company registration and profile, legal entities, branches, departments, designations, grades, holiday calendars, work calendars, weekly-off patterns, policy assignment and resolution, roles and users, setup progress | `service.py`, `router.py` |
| leave | 11,516 | 38 | Leave types, policies (versioned), combination rules, statutory minimums, leave year, ledger and balances, accrual, comp-off, applications, multi-stage approval (MANAGER → HOD → HR), reassign, reconciliation, decision centre | `service.py`, `approval_chain.py`, `year.py`, `tasks.py` |
| employee | 10,331 | 45 | Employee master, employment stints, effective-dated assignment/compensation/statutory/bank, dependents, experience, identity documents, documents, manager-change impact, termination access sweep | `service.py` |
| payroll | 9,788 | 46 | Salary components and structures (versioned), employee salary setup, payroll settings, pay runs (DRAFT → INPUTS_LOCKED → COMPUTED → APPROVED → FINALISED → PAID, rollback), engine, statutory (PF/VPF/ESI/PT/LWF), TDS (new regime), arrears and adjustments, payslips, bank advice | `engine.py`, `statutory.py`, `income_tax.py`, `service.py` |
| onboarding | 6,766 | 20 | Onboarding cases, public token portal for candidates, document upload and review, invitation emails, activation into employee, email outbox | `service.py`, `public_router.py`, `email_outbox.py` |
| automation | 3,960 | 9 | Automation Centre: templates catalogue, rules, dry-run, executions, retries, retention | `engine.py`, `catalogue.py`, `tasks.py` |
| platform | 2,083 | 25 | Platform console: admin login (ADMIN/SUPER_ADMIN), company approval/suspension, subscriptions, platform audit, email log, log reader | `service.py`, `router.py`, `email_log_router.py`, `log_router.py` |
| account_invite | 1,594 | 7 | Invite users to a company, public accept by token | `service.py`, `public_router.py` |
| notification | 1,497 | 7 | In-app notifications, unread count, device registration for push, approval notification fan-out | `service.py`, `approvals.py` |
| employee_import | 1,225 | 5 | CSV/XLSX bulk employee import (async on `reports_exports` queue) | `service.py`, `tasks.py` |
| identity | 1,007 | 10 | Login, refresh, logout, password forgot/reset, email verify | `service.py`, `router.py` |
| health | 204 | 3 | `/health`, `/health/live`, `/health/ready` | `router.py` |
| core + ingestion | — | 3 | `/metrics` (token), `/client-errors`, `/ingestion/health` | `core/observability` |

**Total:** 439 route handlers across 24 router files.

### 1.2 Core and shared infrastructure (`src/hrms/core`, `src/hrms/shared`)

| Component | Role |
|---|---|
| `core/auth` | JWT encode/decode, Argon2 passwords, common-password list, refresh cookie, `get_current_user` |
| `core/rbac` | Permission check and data-scope resolution (`require_permission`) |
| `core/tenancy` | Request tenant context, `X-Company-Id` check, middleware |
| `core/db` | Engine and session (RLS GUC), post-commit hooks, advisory locks, bounded timeouts, shared repositories and identity models |
| `core/crypto` | PII field encryption with a key registry |
| `core/audit` | Audit log writer |
| `core/errors` | Error hierarchy, envelope, handlers (request id and reference on 5xx) |
| `core/observability` | structlog JSON logging, redaction, request context, trace context, Prometheus metrics (multiprocess), security and business events, log reader, client error intake |
| `core/celery_app.py`, `task_policy.py` | Celery app, beat schedule, per-company fan-out, retry and timeout policies |
| `core/storage.py`, `uploads.py` | S3/MinIO client, upload validation |
| `core/security_headers.py` | Security headers including HSTS |
| `core/idempotency.py` | Idempotency-Key handling |
| `shared/` | Pagination (server-capped), rate limiting (Redis), business time and timezone helpers, `If-Match`, auto-code |
| `ops/` | `job_health` (queue and heartbeat checks), `import_backlog` |
| `seed/` | Bootstrap, plan catalogue (demo seed has no environment guard: F-04) |

### 1.3 Background tasks (Celery beat schedule, `core/celery_app.py`)

| Task | Schedule (Celery TZ = `app_timezone_default`) |
|---|---|
| `leave.run_monthly_accrual` | daily 01:00 |
| `leave.run_comp_off_credit_sweep` | hourly :00 |
| `leave.run_comp_off_expiry_sweep` | daily 01:30 |
| `leave.run_year_end_sweep` | daily 02:00 |
| `attendance.run_daily_calculation` | daily 09:30 |
| `attendance.run_recalc_requests` | every 5 min |
| `employee.run_termination_access_sweep` | hourly :15 |
| `attendance.run_incomplete_reminders` | daily 10:00 |
| `attendance.run_manager_daily_digest` | Mon–Fri 11:00 |
| `attendance.run_hr_weekly_digest` | Mon 10:30 |
| `attendance.run_face_cleanup` | daily 03:15 |
| `attendance.run_face_deletions` | every 2 min |
| `email_outbox.sweep` | every 60 s |
| `automation.run_due` | every 15 min |
| `automation.run_retention` | daily 03:45 |
| `health.scheduler_heartbeat` | every 60 s |
| `employee_import.process_batch` | on demand, `reports_exports` queue, 1 h limit |

### 1.4 Integrations
| Integration | Implementation | Status |
|---|---|---|
| Email | SMTP (`aiosmtplib`), Mailtrap API, Hostinger mail API, logging sender (dev); transactional outbox with sweep | Code present; delivery not verified |
| Object storage | S3 API to MinIO-compatible `pgsty/silo` | Code present; CI integration tests use real MinIO |
| Face recognition | CompreFace (self-hosted), Azure Face, Face++ secrets referenced, in-process open-source embeddings; MiniFASNet liveness (off by default) | Provider-dependent; not verified on devices |
| Push | Firebase Cloud Messaging (mobile `firebase_messaging`; API device registration) | Not configured in builds (F-22) |
| Payment | None found | — |
| SMS | None found | — |
| AI services | None in the product (automation has an "AI assessment" document only) | — |

---

## 2. Web (`apps/web`, Next.js 16, React 18)

- **104 pages** under `src/app`. Error boundaries: `global-error.tsx`, `error.tsx`, `app/error.tsx`.
- **Public:** `/login`, `/register`, `/forgot-password`, `/reset-password/[token]`, `/verify-email/[token]`, `/accept-invite/[token]`, `/onboarding/[token]`.
- **Platform console:** `/platform`, `/platform/login`, `/platform/companies(/[id])`, `/platform/admins`, `/platform/audit`, `/platform/emails`, `/platform/logs`.
- **Tenant app (`/app/...`):**

| Area | Pages |
|---|---|
| Home | `dashboard`, `setup`, `notifications` |
| Self-service | `me`, `me/calendar`, `me/payslips(/[runId])` |
| Organisation | `company`, `legal-entities(/[id])`, `branches(/[id])`, `departments(/[id])`, `designations(/[id])`, `grades(/[id])`, `users` |
| Calendars | `holiday-calendars(/[id])`, `work-calendars(/[id], /setup)`, `weekly-off-patterns(/[id])` |
| Attendance | `attendance`, `attendance/calendar`, `attendance/[id]`, `attendance/employee/[employeeId]`, `attendance/face-setup`, `attendance-geofences`, `attendance-digests`, `attendance-periods(/[id])`, `attendance-policies(/[id], /new)` |
| Shifts and rosters | `shifts(/[id])`, `rosters`, `rosters/board`, `rosters/calendar`, `rosters/coverage`, `rosters/grid`, `rosters/schedule` (+ day/week/month/list) |
| Overtime and regularization | `overtime(/[id])`, `overtime-policies(/[id], /new)`, `regularizations(/[id])`, `regularization-policies(/[id], /new)` |
| Leave | `leave-applications(/[id])`, `leave-balances`, `leave-types`, `leave-policies(/[id], /new)`, `leave-combination-rules`, `leave-year-setting`, `statutory-leave-minimums` |
| Policy | `policy-assignments`, `policy-resolution` |
| Employees | `employees(/[id])`, `onboarding(/[id])` |
| Payroll | `payroll/pay-runs(/[id])`, `payroll/pay-runs/[id]/payslips/[employeeId]`, `payroll/salary-components`, `payroll/salary-structures(/[id])`, `payroll/statutory-rates` |
| Automation | `automation` |
| Settings | `settings`, `settings/guide`, `settings/[module]` |

- **No pages for:** privacy/terms, change password, MFA, employee bulk import (the API exists).
- **API client:** `src/lib/api/client.ts`: bearer access token in memory, HttpOnly refresh cookie, cross-tab Web-Lock single-flight refresh, request id header, timeout.
- **Security:** nonce CSP in `src/middleware.ts`.
- **Tests:** 184 Vitest files (jsdom); Playwright `e2e/` (2 specs) and `e2e-csp/` (1 spec), neither in CI.

---

## 3. Mobile (`apps/mobile`, Flutter)

| Feature folder | Files | Lines | Content |
|---|---:|---:|---|
| attendance | 102 | 20,727 | Punch (GPS, face with liveness challenge), history, calendar, statement, regularization, OT, rosters/schedules, filters, drill-downs, exports, pattern alerts |
| payroll | 15 | 3,918 | Payslips, employee salary panel (uses legacy POST, F-10), pay-run views |
| onboarding | 12 | 2,771 | Onboarding cases |
| leave | 11 | 2,380 | Apply, balances, approvals |
| organisation | 10 | 2,266 | Company profile, structure |
| auth | 13 | 2,070 | Login (company code), session |
| profile | 5 | 2,019 | Own profile |
| home | 5 | 1,767 | Home |
| employees | 4 | 1,113 | Employee records and actions |
| dashboard | 2 | 1,095 | Dashboard |
| notifications | 9 | 1,051 | Feed, push registration |
| shell | 3 | 440 | Navigation shell |
| approvals | 2 | 367 | Unified approvals inbox |
| splash | 1 | 28 | Splash |

- **Core:** `core/api` (Dio, `PersistCookieJar` file storage), `core/auth` (secure storage for the access token), `core/router` (go_router, ~67 `path:` entries), `core/resource`, `core/forms`, `core/validation`, `core/export`, `core/diagnostics`.
- **Platform:** Android `applicationId com.staffspectrum.hrms_mobile`, minSdk from Flutter defaults, permissions INTERNET, POST_NOTIFICATIONS, CAMERA, FINE/COARSE_LOCATION, `data_extraction_rules.xml`; iOS deployment target 12.0, camera and location usage strings present.
- **Tests:** 133 test files; 1,665 passing locally. No `integration_test/`.

---

## 4. Infrastructure inventory

| Item | Location |
|---|---|
| Compose: dev / prod (nginx+certbot) / VPS / monitoring | `docker-compose.yml`, `docker-compose.prod.yml`, `docker-compose.vps.yml`, `docker-compose.monitoring.yml` |
| Images | `apps/api/Dockerfile` (python 3.12-slim, non-root, gunicorn), `apps/web/Dockerfile` (node 20-alpine) |
| DB init | `infra/docker/postgres/init/001_extensions.sql`, `002_app_role.sh` |
| Reverse proxy | `infra/nginx/` (prod compose only) |
| Backups | `infra/backup/` (pg and MinIO backup/restore, systemd timer) |
| Monitoring | `infra/monitoring/` (Prometheus alerts ×30, Alertmanager with stub receiver, Grafana dashboards ×3, host monitor script and timer, email notifier) |
| CI | `.github/workflows/ci.yml`, `auto-merge.yml` |
