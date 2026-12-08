# Project Structure

**Purpose:** a map of the repository — what each important directory is for and how code is organised inside it.
**Scope:** top level, `apps/api`, `apps/web`, `apps/mobile`, `infra`, `docs`. Not every file; the handbook's [file-by-file index](../../engineering-handbook/21-FILE-BY-FILE-INDEX.md) lists all of them mechanically.
**Last verified:** 2026-12-08 (directory listings, not file contents, except where cited).
**Related:** [Application overview](application-overview.md) · [System architecture](system-architecture.md)

---

## 1. Repository root (`/`)

| Path | What it is |
|---|---|
| `apps/api`, `apps/web`, `apps/mobile` | The three applications (monorepo; root `package.json` only holds convenience scripts such as `dev`, `dev:api`, `dev:web`). |
| `infra/` | `docker/postgres/init` (DB init scripts incl. the `hrms_app` role), `nginx/`, `monitoring/`, `backup/` (`hrms_backup.sh`). |
| `docker-compose.yml` | Local development stack (Postgres on host port 5433, Redis, MinIO, CompreFace, ...). |
| `docker-compose.prod.yml`, `docker-compose.vps.yml`, `docker-compose.monitoring.yml` | Production, VPS and monitoring stacks. |
| `.github/workflows/` | `ci.yml`, `auto-merge.yml`. Changes here need a person to merge (see `AGENTS.md`). |
| `AGENTS.md`, `CLAUDE.md` | Rules for working in the repo (branches, PR flow). `CLAUDE.md` just includes `AGENTS.md`. |
| `docs/` | About 600 markdown files, see §5. |
| `scripts/dev.sh`, `scripts/dev.py` | Start the local stack: Docker services + API + web. |
| `start-web.sh`, `start-mobile.sh`, `dev.sh` | Older helper scripts. |
| `run_full_tests.py` | A large root-level test runner script (26 KB). Not read. |
| `.env`, `.env.prod.example` | Environment files. **`.env` is not read or quoted anywhere in this knowledge base**; `.env.prod.example` is the template. |
| `backups/`, `.dev-logs/`, `.ops-verify/`, `.verify-logs/`, `.verify-tmp/`, `test-results/`, `__pycache__/`, `.pytest_cache`, `.ruff_cache` | Local run artefacts, logs and caches, not source. |
| `stitch_hrms_employer_decision_dashboard (1)/`, `landing-page-code.md`, `work done/`, `documents/` | Design exports and miscellaneous material. Purpose not investigated. |

## 2. `apps/api` — backend

```
apps/api/
  alembic/            migration environment + versions/ (152 revisions, timestamp-named)
  entrypoints/        process entry points: api.py, worker.py, beat.py, ingestion.py
  scripts/            ops scripts (e.g. create_platform_admin.py) and scripts/sql/ seed SQL
  src/hrms/           the application package
  tests/              unit/, integration/, security/, fixtures/, conftest.py, rls_support.py
  Dockerfile, pyproject.toml, uv.lock, alembic.ini, .importlinter
```

### 2.1 `entrypoints/`

Thin files that build the app for each process type (verified by the compose commands and `ingestion.py`):

| File | Process | Started by |
|---|---|---|
| `api.py` | `gunicorn entrypoints.api:app` | Dockerfile `CMD`, compose `api`; locally `uvicorn entrypoints.api:app --reload --port 8000` (root `package.json`) |
| `worker.py` | `celery -A entrypoints.worker worker` | compose `worker` |
| `beat.py` | `celery -A entrypoints.worker beat`. `beat.py` just re-exports `entrypoints.worker.app`. `worker.py` imports the `tasks` module of attendance, automation, employee, employee_import, health, leave, notification and onboarding so their tasks register. `organisation/tasks.py` contains only a docstring, and payroll has no `tasks.py`. | compose `beat` |
| `ingestion.py` | `create_app()` + health router | (Not found in the prod compose; a stub, see README drift D1) |

### 2.2 `src/hrms/` package

| Path | Responsibility |
|---|---|
| `app.py` | `create_app()`: middleware, exception handlers, router registration. `lifespan()` boot checks (encryption key, liveness model). |
| `main.py` | Not read. |
| `core/` | Cross-cutting infrastructure, the lowest layer: per the import-linter layers contract it may not import from `shared` or `modules`. See table below. |
| `shared/` | Small utilities used by modules: `business_time.py`, `timezone.py`, `pagination.py`, `rate_limit.py`, `if_match.py` (optimistic concurrency via `If-Match`, **Inferred** from name), `auto_code.py`, `limits.py`, `value_objects/`. |
| `modules/` | One folder per business area, see §2.3. |
| `seed/` | Demo/bootstrap data: `bootstrap.py`, `constants.py`, `plan_catalogue.py` (subscription plan catalogue). |
| `ops/` | `job_health.py`, `import_backlog.py` (operational helpers). |
| `ingestion/` | Health stub only (README drift D1). |
| `pii_backfill.py` | One-off encryption backfill of PII columns (test exists: `tests/integration/test_pii_encryption_backfill.py`). Not read. |

`core/` sub-packages (all listed from the filesystem; responsibilities from file names and cited docstrings):

| Sub-package / file | Responsibility |
|---|---|
| `config/settings.py` | The `Settings` class. |
| `db/` | `session.py` (engine, `get_session`, `session_scope`, `run_task`), `post_commit.py`, `locks.py`, `timeouts.py`, `base.py`, `models/identity.py` (company, user, role, session tables), `models/idempotency.py`, `repositories/identity.py`. |
| `auth/` | `jwt.py`, `tokens.py`, `passwords.py`, `refresh_cookie.py`, `company_access.py`, `dependencies.py` (`get_current_user`), `types.py`. See [Authentication](../02-platform-systems/authentication-and-authorization.md). |
| `rbac/` | `service.py` (`RbacService`, data-scope resolution), `dependencies.py` (`require_permission`), `types.py` (`DataScope`, `DataScopeLevel`). |
| `tenancy/` | `context.py` (contextvars), `dependencies.py` (`get_tenant_context`), `middleware.py`. |
| `errors/` | Exception classes and the handler that builds the JSON error envelope. |
| `audit/` | `AuditService`, audit-log model, redaction of sensitive fields. |
| `crypto/` | PII field encryption, key registry and master key. |
| `observability/` | Logging, request context, metrics, client-error ingestion endpoint, log readers used by the platform console. |
| `celery_app.py`, `task_policy.py` | Celery app, beat schedule, retry policy. |
| `idempotency.py` | Support for `Idempotency-Key` handling (web client sends one per user intent, `lib/api/client.ts:75`). Details Phase 2. |
| `storage.py`, `uploads.py` | S3 client and upload-size middleware. |
| `security_headers.py`, `links.py` | Response headers; link building. |

### 2.3 `src/hrms/modules/`

Standard layout (verified in `identity`, `leave`, `organisation`, `payroll`):

| File | Role |
|---|---|
| `router.py` | `APIRouter`; thin; declares dependencies (`require_permission(...)`). |
| `service.py` | Business rules; takes an `AsyncSession`. |
| `repository.py` | SQLAlchemy queries; instances are stateless (`IdentityRepository()`). |
| `models.py` | ORM tables (the `identity` tables live in `core/db/models/identity.py` instead). |
| `schemas.py` | Pydantic request/response models. |
| `permissions.py` | Permission code constants and a list for registration (e.g. `ATTENDANCE_VIEW = "ATTENDANCE.VIEW"`). |
| `exceptions.py`, `dependencies.py`, `tasks.py`, `email_templates.py` | Module errors, module-specific FastAPI dependencies, Celery tasks, mail bodies. |

Attendance (70 files) adds many focused files: `calculation.py`, `day_classification.py`, `recalc.py`, `resolution.py`, `work_schedule.py`, `shift_window.py`, `break_*.py`, `geofence*.py`, `face_*.py`, `liveness.py`, `regularization_decision_center.py`, `pending_approvals.py`, `digests.py`, `documents.py`, `report_export.py`, `muster_export.py`, plus three extra routers (`schedule_router.py`, `geofence_router.py`, `break_router.py`) registered in `app.py`. Organisation (21 files) similarly holds calendar, policy-coverage and setup files. These are described when each feature page is written.

Module router registration order matters in at least one place: `schedule_router` is included before `attendance_router` because the latter's `/rosters/{roster_id}` would otherwise capture the schedule paths (comment, `app.py:239`).

### 2.4 `tests/`

| Path | Contents |
|---|---|
| `unit/` | Tests not needing a database (not yet surveyed). |
| `integration/` | Per-module and cross-cutting tests, including `migrations/`, `auth/`, `core/`, `modules/*`, `test_route_authorization_matrix.py`, `test_api_contract_core.py`. |
| `security/` | Security tests, including the RLS harness (`test_rls_harness.py`, per handbook doc 26). |
| `conftest.py`, `isolation_guard.py`, `rls_support.py` | Shared fixtures and RLS test helpers. |

470 `test_*.py` files were counted. **No test was executed** for this documentation.

## 3. `apps/web` — web frontend

```
apps/web/
  src/
    app/          App Router pages (104 page.tsx)
    components/   ~40 feature folders + ui/ + layout/
    lib/          API clients, auth, domain logic per feature
    hooks/        use-api-resource.ts
    middleware.ts CSP and security headers
  e2e/, e2e-csp/ Playwright tests
  public/, krewoxa-landing-assets/, "Krewoxa landing page system"/   static and landing assets
```

| Area | Detail |
|---|---|
| `src/app/` | Public pages (`/`, `/login`, `/register`, `/forgot-password`, `/reset-password/[token]`, `/verify-email/[token]`, `/accept-invite/[token]`, `/onboarding/[token]`), the authenticated tenant app under `/app/*` (88 pages), and the operator console under `/platform/*` (8 pages). |
| `src/components/<feature>/` | UI for one feature (e.g. `leave-policy`, `shift-roster`, `payroll`). `ui/` holds primitives, `layout/` holds `app-shell.tsx`, `sidebar-nav.tsx`, `nav-items.ts`, `company-status-banner.tsx`, `user-menu.tsx`. |
| `src/lib/<feature>/` | Per-feature API wrapper and pure logic, with tests next to the source (e.g. `lib/attendance/dashboard.ts` + `dashboard.test.ts`). Cross-cutting: `lib/api/` (client, errors, types), `lib/auth/`, `lib/security/csp.ts`, `lib/observability/`, `lib/dates/`, `lib/timezones.ts`. |
| `src/lib/platform/` | API wrapper for the platform console. **Has uncommitted edits** (`api.ts`, `api.test.ts`). |

## 4. `apps/mobile` — Flutter app

```
apps/mobile/lib/
  main.dart
  core/       api, auth, router, theme, widgets, forms, requests, resource, nav, export, diagnostics, providers.dart ...
  features/   approvals, attendance, auth, dashboard, employees, home, leave, notifications,
              onboarding, organisation, payroll, profile, shell, splash
```

`test/` holds Dart tests (filenames seen: `approvals_test.dart`, `attendance_calendar_test.dart`, liveness tests, ...). `tool/` has generator tooling (contents not read); CI step "Mobile contract fixtures match the API schemas" relates to it (**Inferred**). Platform folders: `android/`, `ios/`, `web/`.

## 5. `docs/`

Existing material, not re-organised by this work. Orientation:

| Folder | Content |
|---|---|
| `engineering-handbook/` | Numbered engineering manual + `file-index/` (mechanical index of all source files) + `99-COVERAGE-REPORT.md` (states it is not complete). |
| `adr/` | 15 architecture decision records. |
| `architecture/`, `product/`, `business-rules/`, `modules/`, `api/` | Design baselines, PRD/SRS, rules, per-module plans, API inventories (`docs/api/openapi.json`, `ENDPOINT_INVENTORY.md`). |
| `audits/`, `audit/`, `blind-audit-2026-10-29/`, `production-readiness/`, `qa/`, `testing/` | Audit and test reports. These record the state at their date and may be stale. |
| `deployment/`, `operations/`, `devops/`, `infrastructure/`, `security/` | Runbooks and ops docs. |
| `user-guide/`, `tutorila/` | End-user material. |
| `technical/` | **This knowledge base.** |

## 6. Known limitations and unverified areas

- `main.py`, `ops/*`, `pii_backfill.py`, `run_full_tests.py`, `tool/` and the design export folders were listed, not read.
- Counts of files come from `find`/`wc` on the date above and include only tracked and untracked files in the working tree, not build output (`apps/mobile/build/`, `apps/web/node_modules/` were excluded where counted).
