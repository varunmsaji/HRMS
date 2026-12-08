# Application Overview

**Purpose:** explain what the HRMS is, who uses it, and how its parts fit together — first in plain language, then for developers.
**Scope:** whole product, at module level. Feature internals are in `05-features/` (Phase 4).
**Last verified:** 2026-12-08 (branch `test`, HEAD `d82a86e` + uncommitted working tree).
**Related:** [System architecture](system-architecture.md) · [Project structure](project-structure.md) · [Handbook 01](../../engineering-handbook/01-APPLICATION-OVERVIEW.md)

---

## 1. For someone new to the product

This is a multi-company HR management system ("Staff Spectrum HRMS", per `smtp_from_name` in `apps/api/src/hrms/core/config/settings.py:237`; the production domain is referred to as krewoxa.com in project notes). One installation serves many separate companies; each company only ever sees its own data (see [Multi-tenancy](../02-platform-systems/multi-tenancy.md)).

Day to day it handles:

- **Who works here and where** — employees, branches, departments, designations, grades, legal entities.
- **When they work** — shifts, rosters, weekly-off patterns, work and holiday calendars.
- **Whether they showed up** — attendance punches (including face-verified and geofenced punches), breaks, late/early/overtime calculation, monthly attendance periods that can be locked.
- **Time off** — leave types, policies, balances, applications and approvals.
- **Pay** — salary components and structures, statutory rates, pay runs, payslips.
- **People joining** — onboarding cases with a public, token-based employee form, and account invitations.
- **Housekeeping** — notifications, scheduled automations and reminders, and an operator console for the SaaS owner.

### Who uses it (roles)

The five default roles created for every new company are defined in `apps/api/src/hrms/modules/organisation/service.py:249-275` and granted permissions in `register_company` (`service.py:317` onward). Companies can have custom roles too, so treat this as the starting set, not a closed list.

| Role code | In plain terms | Evidence |
|---|---|---|
| `COMPANY_ADMIN` | The person who registered the company. Holds every permission at company scope. | `service.py:249`, grants at `~560-650` |
| `HR_ADMIN` | Runs HR operations: company-wide attendance and leave visibility, HR-stage approvals, payroll setup and pay-run preparation. Cannot approve a pay run (that stays with `COMPANY_ADMIN`, per a code comment). Narrowed to assigned branches when branch access is configured. | `service.py:256`, `~655-720`; `core/rbac/service.py:17` |
| `REPORTING_MANAGER` | A manager of a reporting line. | `service.py:257` |
| `BRANCH_MANAGER` | Manager scoped to a branch. Deliberately **not** given approval permissions for regularization, overtime or leave (comment at `service.py:262-273` explains the approval services would ignore the grant). | `service.py:274` |
| `EMPLOYEE` | Self-service. | `service.py:275` |

A separate, **platform** identity exists for the SaaS operator (`platform_admin` table, `modules/platform`). It is not a company role. See [Authentication](../02-platform-systems/authentication-and-authorization.md#6-platform-console-authentication).

### Three illustrative journeys

These are drawn from routes and permissions that exist in the code; the sequences are summarised, not step-for-step verified. Full verified versions come in Phase 5.

- **HR administrator.** Registers the company → completes the setup checklist (`/app/setup`) → defines branches, departments, shifts, attendance and leave policies under `/app/*` → imports or creates employees (`/app/employees`) → reviews regularizations and overtime (`/app/regularizations`, `/app/overtime`) → runs payroll (`/app/payroll/pay-runs`).
- **Manager.** Sees pending approvals for their reportees (leave, regularization, overtime) and the team's attendance.
- **Employee.** Punches in on mobile (optionally with a face check), applies for leave, requests an attendance correction, views payslips (`/app/me/payslips`).

---

## 2. For a developer

### 2.1 Shape of the system

| Part | Technology | Location | Size (counted 2026-12-08) |
|---|---|---|---|
| API | Python 3.12+, FastAPI, SQLAlchemy 2 async, PostgreSQL | `apps/api` | 13 module directories under `hrms/modules` (incl. `platform`, `employee_import`, `health`), 439 route decorators, ~133 `__tablename__` declarations, 152 Alembic revisions |
| Web | Next.js (App Router), React 18, TypeScript, Tailwind | `apps/web` | 104 `page.tsx` files |
| Mobile | Flutter / Dart, Riverpod, go_router, Dio | `apps/mobile` | 380 `.dart` files, 14 feature folders |
| Background work | Celery workers + Celery beat, Redis broker | `apps/api/src/hrms/core/celery_app.py`, `entrypoints/worker.py`, `entrypoints/beat.py` | 26 task decorators, 2 queues (`default`, `reports_exports`) |
| Object storage | S3 API (MinIO in the compose stacks) | `core/storage.py` | — |
| Edge | Nginx + certbot | `infra/nginx`, `docker-compose.prod.yml` | — |

Counts come from `grep`/`find` over the working tree and are approximations of structure, not audited totals (for example, `grep -c "@router."` counts decorator lines, not distinct URL+method pairs).

### 2.2 Architectural style

The API is a **modular monolith**: one deployable FastAPI app, with business code split into `hrms/modules/<name>/`, and cross-cutting code in `hrms/core/` and `hrms/shared/`. A rule enforced by `import-linter` (`apps/api/.importlinter`, a `layers` contract named "Modules depend on shared and core only") orders the packages `hrms.modules` → `hrms.shared` → `hrms.core`: a lower layer may not import a higher one, so `core` cannot import `modules`. **Verified** by reading the file. The contract says nothing about modules importing *each other* (several do, e.g. leave calls `OrganisationService`), so module-to-module boundaries are by convention only. The design is recorded in [ADR-0001](../../adr/0001-modular-monolith.md). That the contract passes today was not checked (the linter was not run).

Each module follows the same internal layout (verified by listing `modules/leave`, `modules/payroll`, `modules/organisation`): `router.py` (HTTP) → `service.py` (business rules) → `repository.py` (SQL) with `models.py` (ORM), `schemas.py` (Pydantic), `permissions.py` (permission codes), `exceptions.py`, and optionally `tasks.py` (Celery). Attendance is much larger and splits further (see [Project structure](project-structure.md)).

### 2.3 How the three clients talk to the API

All three use the same REST/JSON API under `/v1` with a Bearer access token (JWT) and a JSON error envelope. Differences:

| | Web | Mobile |
|---|---|---|
| Access token storage | `localStorage` key `hrms.session` (`apps/web/src/lib/auth/token-storage.ts:21`) | `flutter_secure_storage` (`apps/mobile/lib/core/auth/token_storage.dart:65`) |
| Refresh token | HttpOnly cookie `hrms_refresh`, sent via `credentials: "include"` (`apps/web/src/lib/api/client.ts:139`) | Cookie jar (`cookie_jar`, `dio_cookie_manager` in `pubspec.yaml`; `core/api/cookie_storage.dart`) — **Inferred** to mirror web; code not yet read |
| Tenant header | `X-Company-Id` on every authenticated call (`client.ts:107`) | Not yet verified |

Details and enforcement are in [Authentication and authorization](../02-platform-systems/authentication-and-authorization.md).

### 2.4 Module map

| Module (`hrms/modules/`) | LOC (Python, counted) | Core responsibility (from router prefix and files) | Web areas |
|---|---|---|---|
| `identity` | ~1.0k | Login, refresh, logout, password reset, email verification, `/auth/me` | `login`, `register`, `forgot-password`, `reset-password`, `verify-email` |
| `organisation` | ~17.1k | Company registration/profile, org structure, shifts, calendars, policy resolution, setup checklist, dashboard insights | `/app/company`, `branches`, `departments`, `designations`, `grades`, `legal-entities`, `shifts`, `work-calendars`, `holiday-calendars`, `weekly-off-patterns`, `policy-*`, `setup`, `settings` |
| `employee` (+`employee_import`) | ~10.3k + ~1.2k | Employee master data, documents, assignments, CSV import, termination access sweep | `/app/employees`, `/app/users` |
| `attendance` | ~43.8k | Punches, face verification, geofences, breaks, daily calculation, regularization, overtime, periods, digests, exports | `/app/attendance*`, `regularizations`, `overtime*`, `rosters/*` |
| `leave` | ~11.5k | Leave types/policies/balances/applications, accrual, year-end, comp-off | `/app/leave-*`, `statutory-leave-minimums` |
| `payroll` | ~9.8k | Salary components/structures, statutory rates, pay runs, payslips | `/app/payroll/*`, `/app/me/payslips` |
| `onboarding` | ~6.8k | Onboarding cases, public employee form, document upload, e-mail outbox | `/app/onboarding`, `/onboarding/[token]` |
| `account_invite` | ~1.6k | Invite a person to the company and let them accept | `/accept-invite/[token]` |
| `notification` | ~1.5k | In-app and push notifications | `/app/notifications` |
| `automation` | ~4.0k | "Automation Centre": scheduled reminders and sweeps | `/app/automation` |
| `platform` | ~2.1k (uncommitted edits) | Operator console: companies, admins, audit, logs, e-mail log | `/platform/*` |
| `health` | ~0.2k | Liveness/readiness probes | — |

LOC are Python lines in the module directory, from `cat | wc -l` on 2026-12-08. They are a rough size indicator only.

### 2.5 Status of claims about "AI"

The only machine-learning-like features found in the dependency list and settings are face verification providers (`face_verification_provider` in `core/config/settings.py:270`: Face++, Azure, CompreFace, an "opensource" in-process engine) and an optional liveness model (`modules/attendance/liveness.py`, `opencv-python-headless` as an optional extra in `pyproject.toml`). No LLM client was found in `pyproject.toml`. [Handbook 11](../../engineering-handbook/11-AI-AND-ML-ARCHITECTURE.md) states the same absence. Detailed coverage comes with the attendance feature page.

## 3. Known limitations and unverified areas

- Role descriptions beyond what the cited code comments say (for example what `REPORTING_MANAGER` can do exactly) are filled in during Phase 4.
- Mobile token handling and `X-Company-Id` use are not yet read (Phase 3).
- Whether every listed web route is reachable from navigation was not checked; counts are of `page.tsx` files.
