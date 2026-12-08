# 02 — Technology Stack

Every entry: **what it is → why it is here → how this repo uses it → where → talks to → trade-offs/alternatives.** Versions are the *declared minimums* from `pyproject.toml`, `package.json`, `pubspec.yaml`; the exact installed versions are pinned in `apps/api/uv.lock`, `apps/web/package-lock.json`, `apps/mobile/pubspec.lock` (✅ declared; the lock files were not diffed).

## 1. Languages

| Language | Used for | Where |
|---|---|---|
| Python ≥ 3.12 | API, workers, scripts, migrations, tests | `apps/api` (uses 3.12 syntax such as `def run_task[T](...)` in `core/db/session.py:124`) |
| TypeScript 5.7 | Web app | `apps/web/src` |
| Dart ≥ 3.7 (SDK `^3.7.2`) | Mobile app | `apps/mobile/lib` |
| SQL | Migrations (many written as raw `op.execute("""…""")`), RLS policies, init scripts | `apps/api/alembic/versions`, `infra/docker/postgres/init` |
| Bash | Backup, monitoring, Nginx start, dev launcher | `infra/*`, `scripts/dev.sh`, `dev.sh` |

## 2. Backend

### 2.1 FastAPI (≥0.115) + Starlette + Pydantic v2 (≥2.10)
* **What:** an async Python web framework. Routes are plain `async def` functions; **dependency injection** (`Depends`) resolves auth, DB session, tenant, permission for each request; Pydantic models validate input and serialise output.
* **Why here:** type-driven validation, automatic OpenAPI (disabled outside development, `app.py:89-97`), first-class async for I/O-bound work (DB, Redis, HTTP to face providers).
* **How:** `apps/api/src/hrms/app.py::create_app` builds the app, middleware stack and mounts 21 routers (two — health and metrics — without the `/v1` prefix). Entry points: `entrypoints/api.py` (API), `entrypoints/worker.py` (Celery), `entrypoints/beat.py` (scheduler), `entrypoints/ingestion.py` (stub, doc 22).
* **Server:** `gunicorn entrypoints.api:app -k uvicorn.workers.UvicornWorker` with `GUNICORN_WORKERS` (default 2) and `GUNICORN_TIMEOUT` (60) — `apps/api/Dockerfile` last line.
* **Trade-offs:** Python is slower than Go/Java per request but the workload is I/O-bound; the engine's CPU-heavy parts (face inference) are pushed to threads (`asyncio.to_thread` in `app.py` lifespan). *Alternatives:* Django (batteries included but sync-first), NestJS (the project originally planned NestJS — ADR-0013 records the switch to FastAPI).

### 2.2 SQLAlchemy 2.x (async) + asyncpg + Alembic
* **What:** SQLAlchemy is the ORM/SQL toolkit; `asyncpg` the async PostgreSQL driver; Alembic generates/applies schema migrations. `psycopg[binary]` is also installed (used for sync paths such as Alembic/tests ❓ not verified which call-sites).
* **How:** models use the typed 2.0 style `Mapped[...] = mapped_column(...)` (`core/db/base.py`, each `models.py`). The URL is rewritten from `postgresql://` to `postgresql+asyncpg://` by a settings validator (`ensure_asyncpg_driver`, `settings.py:524`). `create_async_engine(..., pool_pre_ping=True, hide_parameters=True)` — `core/db/session.py:25-39`.
* **Why Alembic:** reproducible schema history — 150 revisions, applied by the `migrate` container before each release.

### 2.3 PostgreSQL 16
* **Why:** relational integrity, **row-level security** (the multi-tenant safety net), partial/GIN indexes, JSONB, advisory locks (`core/db/locks.py`). Image `postgres:16-alpine` in all compose files.
* **Roles:** `hrms` (owner, runs migrations, superuser+BYPASSRLS in the docker image) vs `hrms_app` (runtime role, NOSUPERUSER, NOBYPASSRLS — created by `infra/docker/postgres/init/002_app_role.sh`). Details in doc 07.

### 2.4 Redis 7
Three uses ✅: (1) **Celery broker/result backend**; (2) **rate-limit counters** (`shared/rate_limit.py`, keys `ratelimit:<bucket>:…`); (3) scheduler heartbeat / health probes (`modules/health`, metric `hrms_celery_scheduler_heartbeat_age_seconds`). Not used as a cache for business data — ADR-0004 says leave balances must never be served from cache.

### 2.5 Celery 5.4 (+beat)
* **What:** distributed task queue. `worker` executes tasks; `beat` is the cron-like scheduler that *enqueues* them.
* **How:** `core/celery_app.py` defines the app and a `beat_schedule` of ≥15 jobs (leave accrual, attendance daily calculation at 09:30, recalculation sweep every 5 min, termination access sweep hourly, e-mail outbox sweep, face cleanup…). `core/db/session.py::run_task` runs an async body inside a sync Celery task and disposes the engine afterwards so pooled connections never cross event loops (docstring explains the "attached to a different loop" bug).
* **Rule:** exactly **one** beat instance (compose comment: two schedulers would double-fire).
* **Alternatives:** RQ/Dramatiq (simpler), cloud queues (SQS) — rejected in ADR-0014 in favour of Celery+Redis.

### 2.6 Security libraries
| Library | Use | Where |
|---|---|---|
| `pyjwt` | HS256 access tokens | `core/auth/jwt.py` |
| `argon2-cffi` | Password hashing (Argon2id defaults of `PasswordHasher`) | `core/auth/passwords.py` |
| `cryptography` | AES-256-GCM field encryption of PII (PAN, Aadhaar, …) with a key registry | `core/crypto/` |
| `email-validator` | e-mail syntax | schemas |
| `python-multipart` | file uploads | upload routes |

### 2.7 Other backend libraries
`structlog` (JSON logging), `prometheus-client` (metrics, multiprocess mode), `httpx` (calls to Face++ / FCM / Mailtrap), `aiosmtplib` (SMTP e-mail), `aioboto3` (S3-compatible object storage client, pointed at MinIO), `openpyxl` (Excel exports), `reportlab` (PDF: payslips/statements), optional extra `opencv-python-headless` (**liveness**), `gunicorn`.

### 2.8 Dev/quality tooling
`ruff` (lint+format, line length 100, rules E,F,I,N,B,UP,BLE,TRY), `mypy --strict` for package `hrms`, `import-linter` (module boundaries), `pytest` + `pytest-asyncio` (`asyncio_mode = "auto"`), `pre-commit`, `uv` (dependency manager; `uv.lock`).

## 3. Web (`apps/web`)

| Technology | Declared | Role |
|---|---|---|
| Next.js | ^16.3.8 (App Router, `--webpack`) | Routing, server rendering, middleware (CSP nonce) |
| React | ^18.3.1 | UI |
| TypeScript | ^5.7.2 | Types |
| Tailwind CSS | ^3.4.17 (+ `tailwindcss-animate`, `tailwind-merge`, `class-variance-authority`, `clsx`) | Styling; shadcn-style components in `src/components/ui` |
| Radix UI primitives | dialog, dropdown-menu, label, scroll-area, separator, slot, tooltip | Accessible headless components |
| lucide-react | icons |
| Vitest 4 + Testing Library + jsdom | unit/component tests (178 test files under `src`) |
| Playwright | E2E (`e2e/`, plus a CSP-specific config `playwright.csp.config.ts`) |
| ESLint 9 + `eslint-config-next` | lint |

**Notably absent:** no Redux/Zustand/React-Query/SWR/axios/zod/react-hook-form. State is React state + Context + hand-written `use-*.ts` hooks; HTTP is a hand-written `fetch` wrapper (`lib/api/client.ts`); validation is hand-written (`lib/*/validate-*.ts`). This keeps the dependency list to 13 runtime packages but means patterns (caching, retries, form state) are implemented per feature — see doc 05 trade-offs.

## 4. Mobile (`apps/mobile`)

| Package | Role |
|---|---|
| `flutter_riverpod ^2.6` | State management / DI |
| `go_router ^14` | Navigation (`core/router/app_router.dart`) |
| `dio ^5.7` + `cookie_jar` + `dio_cookie_manager` | HTTP, persists the HttpOnly `hrms_refresh` cookie like a browser |
| `flutter_secure_storage` | Token storage |
| `camera`, `google_mlkit_face_detection`, `image_picker` | Face capture / on-device face detection for liveness UX |
| `geolocator` | Geofenced punches |
| `firebase_core`, `firebase_messaging` | Push notifications (optional; app boots without config) |
| `pdf`, `printing`, `share_plus`, `file_picker`, `url_launcher` | exports, documents |
| `timezone` | company-timezone rendering |

## 5. Infrastructure

| Component | Version / image | Role | Defined in |
|---|---|---|---|
| Docker / Compose | — | Packaging | `docker-compose.yml` (dev), `docker-compose.prod.yml`, `docker-compose.vps.yml`, `docker-compose.monitoring.yml` |
| Nginx | `nginx:1.27-alpine` | TLS termination, reverse proxy for web/api/storage domains | `infra/nginx/` |
| Certbot | — | Let's Encrypt certificates | `docker-compose.prod.yml` (`certbot`) |
| MinIO-compatible store | `pgsty/silo` (dev), pinned digest in CI/prod | S3-compatible object storage for documents/face review photos | compose files |
| CompreFace | `exadel/compreface-*:1.2.0` | Optional self-hosted face recognition (profile `compreface`) | compose |
| Prometheus + node-exporter + Grafana dashboards | — | Metrics/alerts (optional) | `docker-compose.monitoring.yml`, `infra/monitoring/` |
| systemd units/timers | — | Backups, host monitor, alert e-mail | `infra/backup/systemd`, `infra/monitoring/systemd` |
| Hosting | Hostinger VPS (self-hosted compose) | Target environment | `docs/deployment/HOSTINGER_*` ❓ docs only |
| GitHub Actions | — | CI + auto-merge | `.github/workflows` |

## 6. Third-party services (all optional / config-selected)

| Service | Purpose | Switch | Verified in |
|---|---|---|---|
| Face++ (faceplusplus.com) | face matching | `face_verification_provider` | `face_verification.py` |
| Azure Face | alternative provider | `azure_*` settings | `azure_face_provider.py` ⚠️ read at settings level only |
| CompreFace | self-hosted matching | `compreface_*` | `compreface_face_provider.py` |
| Open-source in-process engine | local ONNX embeddings, encrypted store | `face_os_enabled`, provider `opensource` | `opensource_face/` |
| SMTP / Mailtrap / Hostinger Mail API | outgoing e-mail | `email_provider` ∈ {logging, smtp, mailtrap, hostinger} | `onboarding/email_sender.py` ⚠️ |
| Firebase Cloud Messaging | mobile push | `push_provider` ∈ {disabled, fcm} | `notification/push.py` ⚠️ |
| AWS | **not used**. Settings keep `aws_*` names because the S3 client is boto-compatible; MinIO is the real target and boot is refused in non-dev if `S3_ENDPOINT_URL` is unset | `settings.py` comment at `s3_endpoint_url` | ✅ |

## 7. "Technology that is not here" (to avoid wrong assumptions)

| Often assumed | Reality |
|---|---|
| Stripe/Razorpay payments | none |
| LLM / OpenAI / Anthropic | none |
| pgvector / embeddings DB | face embeddings are stored in `face_embedding` rows (open-source engine) and compared with cosine similarity in Python (`opensource_face/similarity.py`) — not a vector index |
| GraphQL / WebSockets | none; plain REST/JSON |
| Server-side sessions in Redis | none; JWT + DB `session` rows + refresh tokens |
| Kubernetes | none; Docker Compose on a VPS |
