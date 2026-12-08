# 01 — Application Overview

**Written for:** an engineer who understands basic programming and needs to master this application.

## 1. What the application is ✅

A **multi-tenant HRMS (Human Resource Management System)** delivered as:

| Surface | Tech | Path | Audience |
|---|---|---|---|
| REST API | FastAPI (Python 3.12) | `apps/api` | Everything talks to this |
| Web app | Next.js 16 / React 18 / TypeScript | `apps/web` | HR admins, managers, employees on a desktop; also a public landing page |
| Mobile app | Flutter (Dart ≥3.7) | `apps/mobile` | Employees (punching, leave, payslips, approvals), managers |
| Background workers | Celery + Redis | `apps/api/src/hrms/core/celery_app.py`, `entrypoints/worker.py`, `entrypoints/beat.py` | Scheduled calculations, e-mail delivery, face-record cleanup |

"Multi-tenant" means many customer companies share one deployment and one database; each is isolated by a `company_id` and by PostgreSQL row-level security (doc 07 §3).

## 2. Problems it solves

| Business problem | How the app addresses it | Where |
|---|---|---|
| Know who worked, when, and whether late/absent | Punches → a pure calculation engine → one `attendance_day` row per employee/date with a status, worked minutes, late/early flags, overtime | `modules/attendance/calculation.py`, `service.py`, `tasks.py` |
| Prove it was really the employee | Face verification + server-side liveness check on mobile punch; geofencing | `attendance/face_*.py`, `liveness.py`, `geofence*.py` |
| Manage leave fairly and explainably | Append-only ledger instead of a mutable balance; accrual, carry-forward, encashment, comp-off | `modules/leave/` |
| Pay people correctly and defensibly | Salary structures with versions; pay runs computed from a snapshot; PF/ESI/PT/LWF/TDS; immutable once finalised | `modules/payroll/` |
| Onboard new hires | Token-based public onboarding form, document upload, HR review per section, convert to employee | `modules/onboarding/` |
| Model the organisation | Legal entities, branches, departments, designations, grades, holiday/work calendars, weekly-off patterns, shifts and rosters | `modules/organisation/` |
| Run the SaaS | Platform console: approve/reject/suspend/terminate companies, plans, subscriptions, audit, log viewer | `modules/platform/` |

## 3. User roles ✅

There are **two separate identity worlds**:

### 3.1 Tenant users (company staff)
Table `user` + `user_company` (membership) + `user_role` + `role` + `role_permission` + `permission` (`core/db/models/identity.py`). A login produces a JWT bound to **one company** (`company_id` claim). One person can belong to several companies; the web app lets them switch.

Default roles (verified in `modules/account_invite/service.py: ASSIGNABLE_ROLE_CODES` and the `default_roles_backfill` migration):

| Role code | Typical person | Data reach (see `core/rbac/types.py`) |
|---|---|---|
| `COMPANY_ADMIN` | Owner/head of HR; created at company registration | `COMPANY` – whole company |
| `HR_ADMIN` | HR staff | `COMPANY` grants are **narrowed to assigned branches** (`ASSIGNED_BRANCHES`) unless the user also holds `COMPANY_ADMIN` |
| `BRANCH_MANAGER` | Site/branch head | Same narrowing to assigned branches |
| `REPORTING_MANAGER` | Line manager | `REPORTEES` / `REPORTEE_TREE` |
| `EMPLOYEE` | Everyone | `SELF` |

Roles are **per-company data rows** (`role.company_id`), not code constants; the five above are seeded for every company. The set a user can be *assigned* is deliberately fixed (the code comment calls it "not a role-authoring surface").

Permission codes are strings of the form `FAMILY.ACTION[.SUB]`. Counted from the `permissions.py` files: ATTENDANCE 15, EMPLOYEE 20, LEAVE 13, ONBOARDING 5, ORG 9, PAYROLL 7, SETTINGS 2, DASHBOARD 1 (72 constants; 8 `permissions.py` files — `attendance`, `employee`, `employee_import`, `identity`, `leave`, `onboarding`, `organisation`, `payroll`; counted constants may omit permissions defined in other shapes, so ❓ treat 72 as a lower bound).

### 3.2 Platform operators
Table `platform_admin` + `platform_session` (`modules/platform/models.py`). A **separate login** (`/v1/platform/...`, `get_current_platform_admin` in `platform/security.py`). They are not members of any company. They approve newly registered companies (config flag `company_approval_required`, default `True`), suspend/terminate them, patch subscriptions and read the audit log and application logs.

## 4. Modules ✅ (counted from `apps/api/src/hrms/modules/`)

| Module | Python LOC | Routes | Tables (ORM) | One-line responsibility |
|---|---:|---:|---:|---|
| `identity` | 1,007 | 10 | 13 shared identity tables in `core/db/models/identity.py` (user, company, session, role, …) | login, refresh, logout, password reset, e-mail verification, `/auth/me` |
| `account_invite` | 1,594 | 7 | 1 | invite staff/employees to log in; public accept link |
| `organisation` | 17,115 | 86 | 22 | company profile, registration, legal entities, branches, departments, designations, grades, calendars, shifts, policy assignment, plans/features, setup checklist, dashboard |
| `employee` | 10,331 | 45 | 11 | employee master, assignments (history), bank, statutory, documents, directory, termination sweep |
| `employee_import` | 1,225 | 5 | 2 | bulk CSV import via Celery |
| `onboarding` | 6,766 | 20 | 5 | pre-joining workflow; also hosts the transactional **e-mail outbox** code (`email_outbox.py`; the `email_outbox` table itself is declared in `platform/models.py`) |
| `attendance` | 43,749 | 135 | 42 | punches, calculation engine, policies, regularization, overtime, periods/lock, breaks, geofences, rosters, swaps, face enrolment/verification, reports, digests |
| `leave` | 11,516 | 38 | 12 | leave types/policies, applications, approvals, ledger, accrual, year-end, comp-off |
| `payroll` | 9,788 | 46 | 12 | salary components/structures, employee salary, pay runs, statutory rates, TDS, payslips, bank advice |
| `notification` | 1,476 | 7 | 2 | in-app notifications, device tokens, FCM push |
| `platform` | 2,028 | 25 | 5 (incl. `email_log`, `email_outbox`) | operator console |
| `health` | 204 | 3 | 0 | `/health`, `/health/live`, `/health/ready`, scheduler heartbeat |

Route and table counts are 🧮 from static extractors (doc 08 / 07b). Attendance's 135 routes = `router.py` 104 + `break_router.py` 10 + `schedule_router.py` 9 + `geofence_router.py` 6 + `face_comparison_router.py` 6 (the last is mounted *inside* `attendance/router.py`, line 204). Tables are those declared in ORM `models.py` files (129 in total); a table created only in a migration would not be counted.

How modules relate (import direction rule, enforced by `import-linter`, config `apps/api/.importlinter`): `hrms.core` may **not** import `hrms.modules`; modules call each other only through their `service`/exported seams. Example: attendance's calculation reads leave via `leave_day_projection` rows rather than importing leave internals ✅ (table `leave_day_projection` lives in `attendance/models.py`).

## 5. The complete user journey (happy path)

```mermaid
sequenceDiagram
  autonumber
  participant Op as Platform operator
  participant Own as Company owner
  participant HR as HR admin
  participant Emp as Employee
  participant Sys as System (Celery)
  Own->>Sys: POST /v1/companies/register
  Sys-->>Own: access token (company PENDING if approval required)
  Op->>Sys: POST /v1/platform/companies/{id}/approve
  Own->>HR: sets up org, calendars, shifts, policies (setup checklist)
  HR->>Emp: onboarding invite link (public token)
  Emp->>Sys: fills sections + uploads documents (public endpoints)
  HR->>Sys: reviews, converts to employee, assigns shift/policy/salary
  Emp->>Sys: punch IN / OUT (web or mobile, optionally with face)
  Sys->>Sys: 09:30 daily calculation -> attendance_day rows
  Emp->>Sys: apply leave / regularization
  HR->>Sys: approve (chain: manager -> HOD -> HR)
  HR->>Sys: close attendance period (freezes summary)
  HR->>Sys: create pay run -> lock inputs -> compute -> approve -> finalise
  Emp->>Sys: download payslip
```

Each arrow is a real endpoint; find it in doc 08.

## 6. Business rules worth knowing early

* **Time:** all timestamps stored in UTC; the *business date* of a punch is decided in the company/shift timezone, never the server's (ADR-0010; `shared/timezone.py`, `shared/business_time.py`). CI runs with `TZ=UTC` on purpose so a regression to `date.today()` fails.
* **Money:** integer minor units (paise); `Decimal` during calculation; each payslip line rounded half-up to the paisa, **net pay is not rounded to the rupee** (payroll `engine.py` docstring, "D8").
* **Maker–checker in payroll:** whoever last computed a pay run can never approve it (`payroll/permissions.py` docstring D9).
* **Leave balance = sum of ledger rows**, never a stored counter (ADR-0004; table `leave_ledger`).
* **Effective dating:** policies, shifts, salary structures and assignments are *versioned* (`*_version` tables) so history can be recalculated with the rules in force at that time.
* **Fail closed:** missing calendar/policy → day status `CONFIG_ERROR` rather than guessing (`calculation.evaluate_day`).
* **Soft delete:** many tables carry `deleted_at`; queries filter `deleted_at IS NULL` ✅ (seen in `RbacRepository`, partial index `employee_company_status_idx ... WHERE deleted_at IS NULL`).

## 7. What exists, what is partial, what is absent

| Capability | Status | Evidence |
|---|---|---|
| Attendance calculation engine (fixed/flex/split shifts, breaks, overtime, half-day leave overlay) | ✅ Implemented | `calculation.py` (3,716 lines, `ENGINE_VERSION` history in its docstring) |
| Face verification (Face++, CompreFace, in-process open-source) | ✅ Implemented, provider chosen by config | `face_verification.py`, `compreface_face_provider.py`, `opensource_face/` |
| Face liveness (MiniFASNet, passive) | ✅ Implemented, **off by default** (`face_liveness_engine: "disabled"`) | `liveness.py`, `settings.py` |
| Leave | ✅ Implemented (service 4,502 lines) | ⚠️ internals not yet deep-dived in this handbook |
| Payroll compute, statutory, TDS, payslips | ✅ Implemented | `payroll/engine.py`, `statutory.py`, `income_tax.py` |
| Separate ingestion service | 📋 ADR-0007 only; `hrms/ingestion/routes.py` is an 8-line `/ingestion/health` stub | `entrypoints/ingestion.py` |
| Generic workflow engine (ADR-0008) | 📋 Not found. Approval chains exist but are leave-specific (`leave/approval_chain.py`) and attendance-specific | no `workflow` table among 129 ORM tables |
| Domain-event outbox (ADR-0012) | ⚠️ Only the **e-mail outbox** table exists (`email_outbox`); no general event-outbox table found | table list in doc 07b |
| LLM / semantic search / vector DB / resume parsing / payment gateway | ❌ Not present | repo-wide search; dependency files |
| Mobile app | ✅ Implemented (≈241 Dart files in `lib`) | doc 05 |

## 8. Where to go next

* Architecture diagrams → [03](03-SYSTEM-ARCHITECTURE.md)
* A request traced end-to-end → [04](04-DATA-FLOW-AND-REQUEST-LIFECYCLE.md)
* Existing module-level business docs (human-written, may lag code) → `docs/modules/*`, `docs/business-rules/*`
