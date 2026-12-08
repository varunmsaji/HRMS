# System Architecture

**Purpose:** show the runtime components, how a request travels through the API, and how the production stack is wired.
**Scope:** API process, middleware, session/transaction handling, Celery, deployment topology. Module internals are in later phases.
**Last verified:** 2026-12-08 (branch `test`, HEAD `d82a86e` + uncommitted tree). No process was run; everything is from reading source.
**Related:** [Technology stack](technology-stack.md) · [Authentication](../02-platform-systems/authentication-and-authorization.md) · [Multi-tenancy](../02-platform-systems/multi-tenancy.md) · [Handbook 03](../../engineering-handbook/03-SYSTEM-ARCHITECTURE.md), [04](../../engineering-handbook/04-DATA-FLOW-AND-REQUEST-LIFECYCLE.md)

---

## 1. Runtime components

```mermaid
flowchart LR
  subgraph Clients
    W[Web app<br/>Next.js]
    M[Mobile app<br/>Flutter]
  end
  subgraph Edge
    N[Nginx + certbot]
  end
  subgraph App["Application containers"]
    A[api<br/>gunicorn + uvicorn workers<br/>FastAPI]
    WK[worker<br/>Celery]
    B[beat<br/>Celery beat, exactly 1]
    WEB[web<br/>Next.js server :3000]
  end
  subgraph Data
    PG[(PostgreSQL)]
    R[(Redis)]
    S3[(MinIO / S3)]
  end
  EXT[External: SMTP mail, face providers,<br/>push - Firebase]
  W -->|HTML| N
  N -->|:3000| WEB
  W -->|JSON /v1| N
  M -->|JSON /v1| N
  N -->|:8000| A
  A --> PG
  A --> R
  A --> S3
  A -.enqueue.-> R
  R -.deliver.-> WK
  B -.schedule.-> R
  WK --> PG
  WK --> S3
  WK --> EXT
  A --> EXT
```

**Verified from:** `docker-compose.prod.yml` (services `postgres`, `redis`, `minio`, `minio-init`, `api`, `migrate`, `worker`, `beat`, `web`, `nginx`, `certbot`); `infra/nginx/conf.d/hrms.conf.template` (`proxy_pass http://web:3000`, `http://api:8000`, `http://minio:9000`, three server names `WEB_DOMAIN`, `API_DOMAIN`, `STORAGE_DOMAIN`). Whether the deployed host currently matches this file was not checked (no host access, by instruction).

Key facts:

- The web app is a **separate-origin client**: the browser loads pages from `web` and then calls the API at `NEXT_PUBLIC_API_URL` directly (`apps/web/src/lib/api/client.ts:12`). That is why the API configures CORS with credentials (`app.py:102-110`).
- `migrate` is a one-off container, deliberately not in the default `up`, so migrations never race with `api`/`worker` start (comment in `docker-compose.prod.yml`).
- `beat` must be a single instance, or every schedule fires twice (comment in `docker-compose.prod.yml`).
- Three compose variants exist (`docker-compose.yml`, `.vps.yml`, `.prod.yml`) plus `docker-compose.monitoring.yml`; this page uses `.prod.yml`. Differences between the others are covered in the deployment guide (later phase).
- `entrypoints/ingestion.py` builds the same app plus a health route. See drift item D1 in the [README](../README.md#drift-register).

## 2. Request lifecycle inside the API

### 2.1 Middleware stack

`create_app()` (`apps/api/src/hrms/app.py:77`) adds middleware in a specific order. Starlette wraps in reverse order of `add_middleware` calls, so **the last one added is outermost**.

```mermaid
flowchart TB
  REQ[Incoming request] --> RC["RequestContextMiddleware<br/>(added last = outermost)<br/>request id, catches unhandled errors → 500 envelope"]
  RC --> PH["ProxyHeadersMiddleware<br/>trusts X-Forwarded-For only from trusted_proxy_hosts"]
  PH --> SH["SecurityHeadersMiddleware"]
  SH --> TN["TenancyMiddleware<br/>clears tenant contextvar after the request"]
  TN --> RL["OnboardingUploadRateLimitMiddleware<br/>30/IP and 10/token per 60s"]
  RL --> UP["MaxUploadSizeMiddleware x N<br/>per path prefix"]
  UP --> CORS[CORSMiddleware]
  CORS --> ROUTE["Router → dependencies → handler"]
```

| Layer (outer → inner) | File | What it does |
|---|---|---|
| `RequestContextMiddleware` | `core/observability/request_context.py` | Owns `X-Request-Id`; catches escaped exceptions, logs once, returns the standard 500 envelope with CORS and security headers (comment at `app.py:203-208`). |
| `ProxyHeadersMiddleware` | uvicorn | Resolves the real client IP; trusts forwarded headers only from `settings.trusted_proxy_hosts` (empty by default → socket peer used as-is). |
| `SecurityHeadersMiddleware` | `core/security_headers.py` | Adds security headers; the HSTS decision needs the scheme resolved by the proxy layer, hence the ordering comment at `app.py:188-193`. |
| `TenancyMiddleware` | `core/tenancy/middleware.py:8` | Only resets the tenant contextvar in a `finally`. It does **not** read `X-Company-Id` (explained in its docstring). |
| `OnboardingUploadRateLimitMiddleware` | `shared/rate_limit.py` | Rate limits the public onboarding upload path. Backing store (Redis vs memory) not yet read. |
| `MaxUploadSizeMiddleware` (several) | `core/uploads.py` | Rejects bodies over a ceiling for path prefixes `/v1/public/onboarding/`, `/v1/employee-imports`, `/v1/employees`, `/v1/attendance/face-punches`, `/v1/attendance/face-enrollment`, `/v1/client-errors`. |
| `CORSMiddleware` | Starlette | Origins from `settings.effective_cors_origins`; credentials allowed; exposes `X-Request-Id`. |

Exception handlers are registered by `register_exception_handlers(app)` (`core/errors/handlers.py`, 402 lines, not yet read in detail) and produce the JSON error envelope.

Interactive docs (`/docs`, `/redoc`, `/v1/openapi.json`) exist **only when `settings.is_development`** (`app.py:89-97`).

### 2.2 Dependencies, session and transaction

Route handlers get their database session and identity through FastAPI dependencies, not globals.

```mermaid
sequenceDiagram
  participant C as Client
  participant R as Route (FastAPI)
  participant GU as get_current_user
  participant DB as get_session (AsyncSession)
  participant RB as require_permission
  participant S as Service / Repository
  C->>R: HTTP + Bearer token (+ X-Company-Id)
  R->>DB: open session (function-scoped)
  R->>GU: decode JWT, set app.company_id, check user/session/membership/company
  GU-->>R: AuthenticatedUser
  R->>RB: resolve role permission + data scope
  RB-->>R: DataScope (or 403 PERMISSION_DENIED)
  R->>S: call service with session + scope
  S->>DB: queries (RLS filters by app.company_id)
  R-->>C: response
  Note over DB: after handler returns: commit; on exception: rollback<br/>then post-commit hooks run
```

Concretely, `get_session` (`core/db/session.py:98-113`):

1. Creates an `AsyncSession` from a process-global factory (`expire_on_commit=False`).
2. If a tenant is already in the contextvar, sets the Postgres setting `app.company_id` (`set_rls_company_id`, line 53). On a normal authenticated request the contextvar is still empty at this point, so the setting is applied later by `get_current_user` / `get_tenant_context` (see [Multi-tenancy](../02-platform-systems/multi-tenancy.md#3-how-the-tenant-is-established-on-a-request)).
3. Yields the session to the handler. **One request = one transaction.** After the handler returns without raising, `get_session` commits; on any exception it rolls back (`_rollback_preserving_cause`) and re-raises.
4. After a successful commit, runs registered post-commit callbacks (`core/db/post_commit.py`). A failure there does not undo the commit.

Consequence worth remembering: code that must survive a later error in the same request has to `commit()` itself. The login lockout counter does exactly that (`modules/identity/service.py:99-103`).

`set_config('app.company_id', ..., true)` uses `is_local=true`, so the value lasts only for the **current transaction**. The comment at `core/tenancy/dependencies.py:60-63` notes the session may commit between steps, which is why the setting is applied again.

### 2.3 Layering inside a module

```mermaid
flowchart LR
  RT[router.py<br/>HTTP, dependencies] --> SV[service.py<br/>rules, orchestration]
  SV --> RP[repository.py<br/>SQLAlchemy queries]
  RP --> MD[models.py<br/>ORM tables]
  RT --> SC[schemas.py<br/>Pydantic in/out]
  SV --> AU[core.audit<br/>AuditService]
```

Example, verified: `modules/identity/router.py` `login` (line 60) → `IdentityService.login` (`service.py:62`) → `IdentityRepository` methods (`core/db/repositories/identity.py`) → tables in `core/db/models/identity.py`. The service also calls `AuditService` (`service.py:59`) and `RbacService` (`:60`).

## 3. Background processing

```mermaid
flowchart LR
  B[Celery beat] -->|cron entries in beat_schedule| Q[(Redis queues<br/>default / reports_exports)]
  API[API request] -->|task.delay| Q
  Q --> W[Celery worker]
  W -->|fan-out task lists active companies| F[per-company tasks]
  F -->|session_scope company_id=...| DB[(PostgreSQL)]
```

Verified in `core/celery_app.py`:

- Queues: `default` and `reports_exports` (lines 66-69). Every queue a task routes to must be declared; a past bug left `employee_import.process_batch` unconsumed (comment, lines 60-65).
- Beat entries seen so far (list truncated in this read): `leave.run_monthly_accrual` (daily 01:00 — the comment explains it acts in the first N days of a month and otherwise catches up), `leave.run_comp_off_credit_sweep` (hourly), `leave.run_comp_off_expiry_sweep` (01:30), `leave.run_year_end_sweep` (02:00), `attendance.run_daily_calculation` (09:30), `attendance.run_recalc_requests` (every 5 min), `employee.run_termination_access_sweep` (every hour at :15), `attendance.run_incomplete_reminders` (10:00), `attendance.run_manager_daily_digest` (11:00 Mon–Fri). More exist (HR weekly digest, face cleanup, automation, e-mail outbox sweep, health heartbeat — named in `core/task_policy.py`). The complete schedule table is a Phase 2 deliverable.
- **Tenant context in tasks:** a fan-out task lists company ids, then `dispatch_per_company` (`celery_app.py:216`) queues one task per company with the id as an argument (a failure to enqueue one company is logged and does not stop the rest). Each per-company task opens `session_scope(company_id=...)` (seen in `modules/leave/tasks.py:97`), which sets the RLS variable. The fan-out step itself lists companies using `session_scope()` with no tenant (`leave/tasks.py:87-88`); the `company` table has no RLS (see [Multi-tenancy](../02-platform-systems/multi-tenancy.md#5-known-exceptions-and-weak-spots)).
- **Retry policy:** tasks are either idempotent (`IDEMPOTENT_TASK_OPTIONS`: late ack, redelivery on worker loss, up to 3 retries on connection-level DB errors only) or listed with a reason in `NO_RETRY_TASKS` (`core/task_policy.py`). A unit test (`tests/unit/core/test_task_retry_policy.py`, cited in the docstring) is said to fail for any task in neither group. That test was **not executed** here.
- **Sync/async bridge:** Celery task bodies are synchronous, so `run_task` (`core/db/session.py:124`) runs the async body in `asyncio.run` and disposes the engine afterwards to avoid "attached to a different loop" errors.
- Request ids propagate from API to worker through task headers (`_propagate_request_id`, `celery_app.py:~350`), so logs can be joined.

## 4. Where state lives

| State | Where | Source |
|---|---|---|
| Business data | PostgreSQL, one schema, company-scoped by `company_id` + RLS | `core/db/`, Alembic |
| Sessions, refresh-token hashes | PostgreSQL tables `session`, `refresh_token` | `core/db/models/identity.py` |
| Access token | Client only (JWT, not stored server-side); validity re-checked against DB each request | `core/auth/dependencies.py` |
| Queue messages | Redis | `Settings.celery_broker_url` falls back to `redis_url` |
| Uploaded documents, face images, exports | S3-compatible bucket(s) (`s3_bucket_documents` and others) | `core/storage.py`, settings |
| Request-scoped tenant/request id | Python `ContextVar`s | `core/tenancy/context.py` |
| Logs | JSON to stdout plus file sink; Prometheus metrics endpoint | `core/observability/` |

## 5. Known limitations and unverified areas

- Redis use beyond Celery is not yet read: a case-insensitive grep for "redis" matched `shared/rate_limit.py` and `core/celery_app.py` but not `core/idempotency.py`. How rate limiting stores its counters is **Unverified**.
- `core/errors/handlers.py` and `core/observability/*` are summarised from comments, not read line by line.
- Nginx hardening, TLS settings, and the monitoring compose file were not read.
