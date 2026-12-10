# Technology Stack

**Purpose:** for each technology, say what it is, where this codebase uses it, why (only if a source states the reason), and what configuration it needs.
**Scope:** everything declared in `apps/api/pyproject.toml`, `apps/web/package.json`, `apps/mobile/pubspec.yaml`, compose files and CI. Versions are the *declared ranges*; installed versions are in `uv.lock`, `package-lock.json`, `pubspec.lock` (not inspected).
**Last verified:** 2026-12-08.
**Related:** [System architecture](system-architecture.md) · [Handbook 02](../../engineering-handbook/02-TECHNOLOGY-STACK.md) · ADRs [0013](../../adr/0013-fastapi-python-backend.md), [0014](../../adr/0014-celery-redis-job-queue.md), [0015](../../adr/0015-sqlalchemy-alembic-orm.md)

"Why" column rule: **Documented** = a repo document or code comment states the reason (cited). **Not stated** = I found no reason and am not guessing one.

## 1. Backend (`apps/api`)

| Technology | Declared | Used for | Where | Why |
|---|---|---|---|---|
| Python | `>=3.12` | Language | `pyproject.toml:requires-python`; CI uses 3.12 | Not stated |
| FastAPI | `>=0.115` | HTTP framework, dependency injection | `hrms/app.py`, every `router.py` | ADR-0013 (title only read) |
| Uvicorn + Gunicorn | `>=0.32`, `>=23` | Server. Dockerfile runs `gunicorn entrypoints.api:app -k uvicorn.workers.UvicornWorker`, workers `${GUNICORN_WORKERS:-2}` | `apps/api/Dockerfile:94` | Gunicorn arbiter forwards SIGTERM and waits for graceful shutdown (Dockerfile comment) |
| SQLAlchemy 2 (asyncio) + asyncpg | `>=2.0.36`, `>=0.30` | ORM and async driver for the API | `core/db/session.py`, every `repository.py` | ADR-0015 |
| psycopg 3 | `>=3.2` | Sync driver; likely used by Alembic. **Inferred**, `alembic/env.py` not read | `pyproject.toml` | Not stated |
| Alembic | `>=1.14` | Schema migrations, 152 revision files in `apps/api/alembic/versions` | `alembic.ini` | ADR-0015 |
| Pydantic v2, pydantic-settings | `>=2.10`, `>=2.6` | Request/response schemas; typed settings from environment | `*/schemas.py`, `core/config/settings.py` | Not stated |
| PyJWT | `>=2.9` | Access tokens, HS256 | `core/auth/jwt.py` | — |
| argon2-cffi | `>=23.1` | Password hashing (`PasswordHasher()` defaults) | `core/auth/passwords.py` | — |
| cryptography | `>=43` | AES-256-GCM field encryption for PII | `core/crypto/` | Comment in `pyproject.toml` explains it is declared explicitly because a cold Docker build had failed when it was only a transitive dependency |
| Celery + Redis | `celery[redis]>=5.4`, `redis>=5.2` | Background jobs, scheduled jobs | `core/celery_app.py`, `modules/*/tasks.py` | ADR-0014 |
| structlog | `>=24.4` | JSON logging | `core/observability/logging.py` | — |
| prometheus-client | `>=0.21` | Metrics, multiprocess mode | `core/observability/metrics.py`, `metrics_router.py` | Comment in `pyproject.toml`: pure Python, no agent; multiprocess aggregates gunicorn and Celery workers |
| aioboto3 | `>=13.3` | S3-compatible storage client | `core/storage.py` | — |
| aiosmtplib | `>=3.0` | SMTP e-mail | e-mail senders in `modules/onboarding` | `pyproject.toml` comment: "non-AWS transactional email transport… no AWS/vendor ties; replaces SesEmailSender's aioboto3-based AWS SES usage" |
| httpx | `>=0.28` | Outbound HTTP (face providers, push — **Inferred**) | — | — |
| openpyxl, reportlab | `>=3.1.5,<4`, `>=4.2,<6` | `.xlsx` / PDF export for attendance reports and employee monthly statement | `modules/attendance/documents.py` | Comment: same scoped, audited data as CSV exports |
| opencv-python-headless | `>=4.10,<5` (optional extra `liveness`) | Face liveness model | `modules/attendance/liveness.py`; CI installs `--extra liveness` | — |
| uv | — | Dependency manager (`uv.lock`, `uv sync`) | CI, `package.json` script `dev:api` | Not stated |

**Dev tools** (`[project.optional-dependencies].dev` and `[tool.*]`): pytest + pytest-asyncio (`asyncio_mode = "auto"`), ruff (line length 100; rules E,F,I,N,B,UP,BLE,TRY), mypy (`strict = true`), import-linter, pre-commit.

### Configuration

All server configuration is one `Settings` class (`core/config/settings.py`, 867 lines). Notable fields and rules, all **Verified** from that file:

| Setting | Default / rule |
|---|---|
| `database_url` | Required; a validator normalises it (line 522). |
| `redis_url` | `redis://localhost:6380/0`. Celery broker/result backend fall back to it (`settings.py:854-858`). |
| `jwt_access_secret`, `jwt_refresh_secret` | Dev defaults exist; non-development boot is guarded against them (`_guard_non_development_config`, around lines 752-776). |
| `jwt_access_ttl_minutes` | 15 |
| `jwt_refresh_ttl_days` | 30 |
| `cors_allowed_origins` | Must list at least one explicit origin outside development (`settings.py:774`). |
| `trusted_proxy_hosts` | Empty by default. |
| `email_provider` | `logging` (default) \| `smtp` \| `mailtrap` \| `hostinger`. Each non-default provider has a boot guard requiring its fields. |
| `email_outbox_dispatch` | `celery` (default) \| `inline` \| `none`. Outbox retry: max attempts 6, backoff base 30 s, cap 3600 s. |
| `face_verification_provider` | A `Literal` selecting the face engine (values at line 270, not listed here). |
| `app_timezone_default` | `Asia/Kolkata` (`settings.py:167`). |
| `pii_master_key` | Required outside development; plus one `ACTIVE` row in `encryption_keys` or the app refuses to boot (`app.py:46-55`). |
| `is_development` | Controls API docs exposure and several boot guards: "everything but real development is treated as production" (comment at `app.py:85-88`). |

Never copy real values from `.env*` files into documentation. The repo root contains a local `.env` and `apps/api/env/` files; they were deliberately not opened.

## 2. Frontend web (`apps/web`)

| Technology | Declared | Used for | Notes |
|---|---|---|---|
| Next.js (App Router) | `^16.3.8` | Routing, server rendering, middleware | `apps/web/AGENTS.md` warns this Next.js version has breaking changes and tells agents to read `node_modules/next/dist/docs/` before writing code. Follow it when working on web. |
| React | `^18.3.1` | UI | — |
| TypeScript | `^5.7.2` | — | `tsconfig.json` |
| Tailwind CSS | `^3.4.17` | Styling | `tailwind.config.ts`, `postcss.config.mjs` |
| Radix UI (dialog seen), shadcn-style `components/ui/` | `@radix-ui/react-dialog ^1.1.23`; `components.json` present | Component primitives | Full dependency list not read |
| lucide-react | `^1.29.0` | Icons | — |
| Vitest + Testing Library | `^4.1.10` | Unit/component tests (182 `*.test.ts(x)` files) | `vitest.config.ts` |
| Playwright | `^1.55.1` | E2E tests; second config for CSP checks | `apps/web/e2e`, `e2e-csp`, `playwright*.config.ts` |

Request path: components call typed functions in `apps/web/src/lib/<domain>/api.ts`, which use `apiClient` (`lib/api/client.ts`). Auth state lives in `lib/auth/auth-context.tsx`. Security headers and a per-request CSP nonce are set in `src/middleware.ts` (its long docstring documents the CSP design). The `src/hooks/use-api-resource.ts` hook is the shared data-loading hook (contents not yet read). Full web architecture is Phase 3.

## 3. Mobile (`apps/mobile`)

| Package (pubspec) | Used for |
|---|---|
| Flutter, Dart `^3.7.2` | Framework |
| `flutter_riverpod ^2.6.1` | State management |
| `go_router ^14.6.2` | Navigation (`lib/core/router/app_router.dart`) |
| `dio ^5.7.0`, `cookie_jar`, `dio_cookie_manager` | HTTP and the refresh cookie |
| `flutter_secure_storage ^9.2.2` | Session storage |
| `camera`, `google_mlkit_face_detection`, `image_picker` | Face capture and detection |
| `geolocator` | Location for geofenced punches |
| `firebase_core`, `firebase_messaging` | Push notifications (see `docs/deployment/PUSH_NOTIFICATIONS_SETUP.md`) |
| `pdf`, `printing`, `share_plus`, `file_picker`, `url_launcher` | Exports and files |
| `timezone` | Time zone handling |

Structure: `lib/core/` (api, auth, router, theme, widgets, forms, requests, ...) and `lib/features/<area>/{data,domain,presentation,state}` (attendance verified to have those four subfolders plus `face` and `liveness`). Phase 3 covers it.

## 4. Data and infrastructure

| Technology | Image / version | Used for | Source |
|---|---|---|---|
| PostgreSQL | `postgres:16-alpine` (CI and dev compose) | Primary database with row-level security | `docker-compose.yml`, `.github/workflows/ci.yml` |
| Redis | `redis:7-alpine` (CI) | Celery broker | CI file; prod compose service `redis` |
| MinIO | service `minio` + `minio-init` | S3-compatible object storage | `docker-compose.prod.yml` |
| Nginx | `nginx:1.27-alpine` | TLS termination and reverse proxy for web/API/storage domains | `docker-compose.prod.yml`, `infra/nginx/` |
| certbot | service `certbot` | TLS certificates | `docker-compose.prod.yml` |
| Prometheus-style metrics/monitoring | `docker-compose.monitoring.yml`, `infra/monitoring/` | Monitoring stack | Not read |
| CompreFace | services in `docker-compose.yml` (`compreface-*`) | Optional open-source face recognition provider | `docker-compose.yml`, `modules/attendance/compreface_face_provider.py` |

### Database roles (important for tenancy)

`infra/docker/postgres/init/002_app_role.sh` creates `hrms_app` as a plain login role that is **not** superuser, not `BYPASSRLS`, not `CREATEDB`/`CREATEROLE`, with `SELECT, INSERT, UPDATE, DELETE` on public tables. **Verified design:** `.env.prod.example` says `POSTGRES_PASSWORD` (schema owner `hrms`) must match `MIGRATIONS_DATABASE_URL`, and `HRMS_APP_PASSWORD` (`hrms_app`) must match `DATABASE_URL`, both in `apps/api/env/.env.production`; `alembic/env.py:20-27` reads `MIGRATIONS_DATABASE_URL` first and falls back to `DATABASE_URL`. So production is designed as API → `hrms_app`, migrations → owner. **Dev is different:** the default `database_url` in `Settings` (`settings.py:122`) connects as `hrms`, a superuser with BYPASSRLS, so RLS is not enforced in default local runs. What the real production env file contains was not checked (it lives in the production env file, which was not opened). See [Multi-tenancy](../02-platform-systems/multi-tenancy.md#4-row-level-security).

## 5. CI (what "green" means)

`.github/workflows/ci.yml` job `api` (read to line 120): Postgres 16 and Redis 7 service containers; `uv sync --all-groups --extra liveness`; a step checking "Mobile contract fixtures match the API schemas"; `ruff check`, `ruff format --check`, `mypy src/hrms`, `lint-imports`; applies DB init scripts (extensions plus the `hrms_app` role); then tests. The remainder of the file (web and mobile jobs, if any) was not read. `.github/workflows/auto-merge.yml` merges `test` → `main` PRs when CI passes (rules in `AGENTS.md`). No CI run was triggered or inspected.

## 6. Known limitations and unverified areas

- Reasons for choosing each technology are only given where ADRs/comments state them; the ADR bodies (except titles) were not read for this page.
- Installed versions were not inspected; ranges above are not guarantees of what runs.
- Monitoring, certbot, nginx tuning and MinIO bucket setup are described only from compose-file service names.
