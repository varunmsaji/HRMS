# 06 — Backend Deep Dive (`apps/api`)

Scope: the cross-cutting backbone in `hrms/core`, `hrms/shared` and `app.py` — read in full — plus the module pattern. Business modules are in doc 10 (attendance, payroll) and the file index (21). Status: ✅ for everything in §1–§12; module internals other than attendance/payroll/identity are ⚠️ (index-level).

## 0. Directory map

```
apps/api/
  entrypoints/{api,worker,beat,ingestion}.py   ← process entry points
  src/hrms/
    app.py                 ← create_app(): middleware, routers, lifespan
    main.py                ← 11 lines (dev convenience)
    core/                  ← cross-cutting (no business rules)
      config/settings.py   ← pydantic-settings Settings (≈870 lines) + production guards
      db/                  ← session.py, base.py, locks.py, post_commit.py, timeouts.py, models/identity.py, repositories/identity.py
      auth/                ← jwt.py, passwords.py, refresh_cookie.py, dependencies.py, company_access.py, common_passwords.py
      tenancy/             ← context.py, middleware.py, dependencies.py
      rbac/                ← service.py, dependencies.py, types.py
      errors/              ← base.py, auth.py, company.py, envelope.py, handlers.py
      audit/               ← models.py, service.py, redact.py
      crypto/              ← field.py, aad.py, keys.py, master_key.py, service.py, registry.py, provisioning.py, models.py
      observability/       ← logging, metrics, request_context, security_events, business_events, db_metrics, redaction…
      celery_app.py, idempotency.py, storage.py, uploads.py, security_headers.py, task_policy.py, links.py
    shared/                ← pagination, rate_limit, timezone, business_time, auto_code, if_match, limits, value_objects/
    modules/<domain>/      ← router.py service.py repository.py models.py schemas.py [dependencies.py permissions.py tasks.py exceptions.py …]
    seed/, ops/, ingestion/
  alembic/versions/        ← 150 migrations
  tests/{unit,integration,security}/
```

## 1. `app.py` — building the application

**Original code:** `apps/api/src/hrms/app.py:33-74` (`lifespan`) and `:77-254` (`create_app`).

**Purpose.** One function assembles a fully configured FastAPI app so tests can build isolated instances (`create_app(settings)`), and so the API, and the stub ingestion app (`entrypoints/ingestion.py`), share it.

**Line-by-line (condensed).**
* `lifespan` (an `@asynccontextmanager` — code before `yield` is startup, after is shutdown). Startup: `get_engine(settings)`; **if not development**, open a session and require *exactly one* `ACTIVE` row in `encryption_keys` else `RuntimeError` (fail at boot, not on first request). If liveness is enabled, load + checksum the MiniFASNet model in a thread (`asyncio.to_thread`) so a missing/tampered asset prevents boot; same for the open-source face engine when `face_verification_provider == "opensource"`. Shutdown: close face provider HTTP clients and `dispose_engine()`.
* `create_app`: `configure_logging()`; docs (`/docs`, `/redoc`, `/v1/openapi.json`) exist **only when `settings.is_development`** — passing `None` makes FastAPI not register the routes at all (so they 404; no custom auth to maintain).
* `cors_options` is built once and reused by `RequestContextMiddleware` to replay CORS on a crash-500. `allow_credentials=True` with an explicit origin list (`settings.effective_cors_origins`) — never `*`, because browsers reject credentials with wildcard.
* Six `MaxUploadSizeMiddleware` registrations, each scoped by **path prefix** (public onboarding uploads, employee import CSV, `/v1/employees`, face punch, face enrollment, client-errors) with ceilings = business per-file limit + multipart overhead. Purpose: reject an oversize body *before* FastAPI buffers it (`core/uploads.py`).
* `OnboardingUploadRateLimitMiddleware(ip_limit=30, token_limit=10, window_seconds=60)` for the public unauthenticated upload endpoint.
* `TenancyMiddleware`, `SecurityHeadersMiddleware`, `ProxyHeadersMiddleware(trusted_hosts=settings.trusted_proxy_hosts)`, `RequestContextMiddleware(cors_options=…)` (see doc 04 §1 for why order is reversed).
* `register_exception_handlers(app)`; 21 `include_router` calls. **Order matters**: `schedule_router` is mounted before `attendance_router` because the latter has `/rosters/{roster_id}` which would swallow the schedule paths (comment at line 238).

**Concepts.** Application factory pattern; ASGI middleware stack; lifespan events; fail-fast boot validation; defence in depth for uploads.

**Debugging.** App won't boot in staging/prod → read the `RuntimeError`/`ValueError` text: it names the missing item (`encryption_keys has 0 ACTIVE row(s)`, dev default secrets, missing `S3_ENDPOINT_URL`, `email_provider="logging"`). `/docs` 404 in prod is expected.

## 2. `core/config/settings.py` — configuration

`Settings(BaseSettings)` (pydantic-settings): fields come from environment variables / `.env`, validated at construction. Highlights ✅:

| Group | Fields (examples) | Notes |
|---|---|---|
| Env | `environment` ∈ development/staging/production; `is_development` property | everything not "development" is treated as production-like |
| DB/Redis | `database_url` (auto-rewritten to `postgresql+asyncpg://`), `redis_url` | dev defaults: DB `localhost:5433`, Redis `localhost:6380` |
| Auth | `jwt_access_secret`, `jwt_refresh_secret` (min 16 chars), `jwt_access_ttl_minutes=15`, `jwt_refresh_ttl_days=30` | dev defaults are 31 chars and **rejected outside development** by `_guard_non_development_config` (needs 32+ with entropy per pytest config comment) |
| Tenancy | `cors_allowed_origins`, `trusted_proxy_hosts` (`NoDecode` so a comma string works), `allowed_company_timezones`, `app_timezone_default="Asia/Kolkata"` | |
| Storage | `s3_*`, `aws_*` names for the S3-compatible MinIO | non-dev refuses to boot without `s3_endpoint_url` (else boto silently targets real AWS) |
| E-mail | `email_provider`, `email_outbox_*` (max attempts 6, backoff 30 s → cap 3600 s, lease 300 s, batch 10) | |
| Push | `push_provider` ∈ disabled/fcm | |
| Face | provider selectors, thresholds (`face_match_min_similarity=0.90`…), liveness (`face_liveness_*`) | doc 11 |
| Ops | `metrics_token` (≥24 chars), `log_*` | |
| Crypto | `pii_master_key` | non-dev required |

`get_settings()` is cached (`lru_cache`) — a process-wide singleton, so tests construct `Settings(...)` explicitly instead.

**Debugging:** a value ignored? Env var names are the upper-cased field names; process env beats `.env` (tests *force* some env values for isolation: `tests/conftest.py`).

## 3. Sessions, transactions, RLS GUC — `core/db/session.py` ✅

```python
async def get_session() -> AsyncIterator[AsyncSession]:          # session.py:98
    factory = get_session_factory()
    async with factory() as session:
        tenant_id = current_tenant_company_id()
        if tenant_id: await set_rls_company_id(session, tenant_id)
        try:
            yield session
            await session.commit()
        except Exception:
            await _rollback_preserving_cause(session)
            raise
        await run_post_commit(session)
```
**Meaning.** The *dependency itself is the transaction boundary*: everything the request does shares one `AsyncSession`; if the handler returns normally → commit; if anything raises → rollback and re-raise; after commit → run deferred actions.
* `set_rls_company_id` executes `SELECT set_config('app.company_id', :company_id, true)` — the third argument `true` makes it **transaction-local** (like `SET LOCAL`), so a pooled connection cannot leak one tenant's id into another request.
* `expire_on_commit=False` on the session factory: ORM objects stay readable after commit (important because post-commit work and response serialisation touch them).
* `_rollback_preserving_cause`: if the connection is dead, `rollback()` itself raises; the original exception must win in logs, so the second failure is logged separately.
* `pool_pre_ping=True` detects stale pooled connections; `hide_parameters=True` keeps bound values (names, salaries, ciphertext) out of exception text.
* `session_scope(company_id=…)` is the same pattern for code **outside a request** (Celery tasks, scripts).
* `run_task(coro)` runs async work in Celery's sync tasks: new event loop per task + `dispose_engine()` in `finally`.

**Gotcha explicitly handled:** `IdentityService.login` calls `self._session.commit()` before raising `InvalidCredentialsError` so the failed-login counter survives the rollback that `get_session` would otherwise perform.

### 3.1 `core/db/post_commit.py` — "after the commit" actions
`defer_until_commit(session, action)` queues an async callable on the session, tied to the (nested) transaction it was queued in. SQLAlchemy events (`after_soft_rollback`, `after_commit`) drop the actions if the savepoint/transaction rolls back and mark them ready on commit; `run_post_commit` awaits them in order and **swallows exceptions** (logged as `post_commit_action_failed`). The module docstring is explicit: delivery is **at-most-once and non-durable** — a crash between commit and delivery loses the action; fine for re-issuable invite e-mails; the durable alternative is the e-mail **outbox** table.

### 3.2 `core/db/locks.py` — advisory locks
Documented lock ordering (comment at top): `leave-dates` (per employee) is **always first**, then `attendance-period-close` (company; **shared** for leave changes, **exclusive** for period close/reopen), then leave balance; `payroll-finalise` per legal entity; `pay-adjustment` is a leaf lock. Following the ordering prevents deadlocks; `core/db/timeouts.py::bounded_lock_wait` bounds waits.

## 4. Authentication building blocks ✅

| File | Function | Key facts |
|---|---|---|
| `auth/jwt.py` | `create_access_token`, `decode_access_token` | HS256; claims `sub, company_id, session_id, employee_id, exp, iat, type`; decode rejects wrong `type`; any `PyJWTError` → `InvalidTokenError` |
| `auth/passwords.py` | `hash_password`, `verify_password`, `is_password_strong_enough` | Argon2 via `argon2-cffi` `PasswordHasher()` defaults; length 8–128 (upper bound stops giant-body DoS); needs letter+digit; blocklist `common_passwords.py`; intentionally no forced rotation/special chars (NIST 800-63B) |
| `auth/refresh_cookie.py` | `set_refresh_cookie`, `clear_refresh_cookie` | see doc 04 §2.2 |
| `auth/dependencies.py` | `get_current_user`, `get_optional_user` | server-side re-validation every request |
| `auth/company_access.py` | `assert_can_sign_in`, `assert_request_allowed` | PENDING_APPROVAL & SUSPENDED = read-only (GET/HEAD/OPTIONS or `/v1/auth/` writes allowed); REJECTED/TERMINATED = blocked; one function shared by login, refresh and per-request check so they cannot disagree |

## 5. Tenancy ✅

`core/tenancy/context.py` holds **`ContextVar`s** (`_tenant_var`, `_request_id_var`, `_request_holder_var`). A `ContextVar` is async-safe "thread-local" storage: each asyncio task sees its own value. The subtlety documented in the file: Starlette's `BaseHTTPMiddleware` runs the downstream app in a *child task with a copy* of the context, so a `set_tenant()` in a dependency is invisible to the outermost middleware; `_request_holder_var` is a **mutable dict shared by reference** so the outermost error logger can still see the *verified* tenant of a crashed request. Only a **membership-verified** context (has `user_id`) is stored there — never the raw `X-Company-Id` header.

`TenancyMiddleware` deliberately does **not** read `X-Company-Id` any more (docstring: it used to, which let an unauthenticated header feed the RLS variable). The tenant is established only from the signed token (`get_current_user`) and cross-checked against the header (`get_tenant_context`).

## 6. RBAC and data scope ✅

* `require_permission(code)` (`rbac/dependencies.py:48`) returns a dependency that depends on `get_current_user` and `RbacService`; `_check_permission` calls `resolve_data_scope(user_id, company_id, code)` **once** (the comment notes a single query both proves the permission and returns the scope) → empty `levels` ⇒ `security_event("authorization.denied")` + `PermissionDeniedError` (403, code `PERMISSION_DENIED`).
* `DataScope` (`rbac/types.py`): frozen dataclass of `levels` (`SELF, REPORTEES, REPORTEE_TREE, BRANCH, ASSIGNED_BRANCHES, COMPANY`), `branch_ids`, `company_grant_restricted`. **Empty levels = no access (fail closed)**, never implies COMPANY.
* `RbacService.resolve_data_scope` (`rbac/service.py`): for permission families whose data is per-employee (`EMPLOYEE.`, `ATTENDANCE.`, `LEAVE.`, `ONBOARDING.`) it reads `(data_scope, role_code)` grants; if a grant comes from `HR_ADMIN` or `BRANCH_MANAGER` with `COMPANY`/`BRANCH` scope and the user is **not** also `COMPANY_ADMIN`, it is **narrowed to `ASSIGNED_BRANCHES`** with the user's live `user_branch_access` ids. Other roles' grants are kept as written.
* Boundary: `core/rbac` returns *levels only*; the consuming module (e.g. `EmployeeService.resolve_visible_employee_ids`) converts levels to IDs, because `core` cannot import `modules`.

**Example:** HR admin "Asha" has `HR_ADMIN` with branches {Pune, Delhi}. `GET /employees` → `require_permission("EMPLOYEE.VIEW_ALL")` returns `DataScope(levels={ASSIGNED_BRANCHES}, branch_ids={Pune,Delhi})` → the employee service filters `employee_assignment.branch_id IN (…)` → RLS still enforces `company_id`.

**Debugging 403s:** (1) does the user's role have the permission row? (2) is the user's membership `ACTIVE`? (3) `authorization.denied` log event shows `permission` and `user_id`; (4) a *404* where you expected 403 usually means tenant mismatch or an out-of-scope employee id (modules intentionally return 404 for cross-tenant ids).

## 7. Error model ✅

`AppError` (`errors/base.py`) carries `code`, `status_code`, `message`, `details`, optional `headers`; subclasses set class attributes. **Security rule baked in:** for `status_code >= 500` the client sees only `public_message` or `"An unexpected error occurred"` and no details (`client_message`, `client_details` properties), so internal messages (field names, key versions, provider names) go to logs only. `errors/envelope.py` defines `ErrorEnvelope{error:{code,message,details[],request_id,reference?}}`; `reference` (`ERR-` + first 8 hex chars of SHA-256(request_id), uppercased) is added only on 5xx. `errors/handlers.py` (402 lines) registers handlers (decorators at lines 141–251) for `AppError`, `RequestValidationError` (→ 422 with field details), SQLAlchemy `PoolTimeoutError` and `DBAPIError` (database trouble → a safe 5xx/503 envelope rather than a raw driver message ⚠️ mapping not read in detail), Starlette `HTTPException`, and a catch-all `Exception` handler. Domain-specific exceptions live in each module's `exceptions.py` (e.g. employee 595+ lines).

## 8. Audit ✅
`AuditService.record(...)` adds an `AuditLog` row (company_id, actor, action, entity_type/id, `before_json`/`after_json`, ip, user_agent, `request_id`) **in the caller's transaction**, and `emit_after_commit(...)` writes one slim operational log line (`business.audit_recorded`) only if the transaction commits. `audit/redact.py` strips sensitive keys from snapshots (not read line-by-line ⚠️).

## 9. Idempotency ✅ (`core/idempotency.py`, 200 lines)
Lifecycle (from the module docstring): `claim` = `INSERT … ON CONFLICT DO NOTHING` on unique `(company_id, operation, key)`; a concurrent same-key request blocks on that unique index until the first transaction ends (bounded wait); the business mutation runs; on failure the transaction rolls back **including the claim** so a failed attempt cannot poison the key; `complete` stores the response on the same row so mutation + audit + stored response commit atomically. A later request with the same key compares a SHA-256 **fingerprint** of canonical JSON of business fields (+ acting user; not headers/IP): equal ⇒ replay the stored response; different ⇒ 409. Table `idempotency_key` (core/db/models/idempotency.py).
Punches use a *different*, simpler mechanism (unique partial index on `punch.idempotency_key` + SAVEPOINT) — see doc 04 §4.

## 10. Rate limiting ✅ (`shared/rate_limit.py`)
Redis `INCR` + `EXPIRE` (fixed window per key, despite the docstring saying "sliding"); dependency factories: `rate_limit(bucket, limit, window_seconds)` (per IP), `rate_limit_by_ip_and_email`, `enforce_rate_limit(bucket, subject=…)` for composite keys, and `OnboardingUploadRateLimitMiddleware` (per IP + per token). **Fail closed:** Redis errors raise `RateLimiterUnavailableError` (503). First over-limit hit per window is logged (`_log_rate_limited`), later ones are not, so an attacker cannot flood logs. ⚠️ Fixed-window counters permit up to 2× burst at a window boundary — acceptable for abuse control, not for billing quotas.

## 11. PII encryption ✅ (`core/crypto/`)
Envelope encryption: **DEK** (32-byte AES key) per key version, stored wrapped in `encryption_keys` (wrapped with a key derived from `Settings.pii_master_key`, AES-GCM with a fixed AAD; AWS KMS was removed — `master_key.py` docstring). Field ciphertext format `v1:<key_version>:<b64 nonce>:<b64 ciphertext+tag>` using AES-256-GCM, 12-byte random nonce, **AAD = `table:column:record_id`** (`aad.py`) so a ciphertext copied to another row/column fails authentication. `DekCache` keeps unwrapped DEKs in process memory with a TTL. `PiiCryptoService` is the only API modules should call and **does not check authorization** — callers must check permissions first. Encrypted columns seen: `employee.pan_number_enc`, `aadhaar_number_enc`, bank account numbers, onboarding bank info JSONB key. `pii_backfill.py` + `scripts/provision_encryption_key.py` handle initial provisioning/backfill. Non-dev boot requires exactly one `ACTIVE` key row.

## 12. Celery (`core/celery_app.py`, 407 lines) ✅/⚠️
Defines `celery_app`, a `beat_schedule` (doc 10 §5), metrics hooks (published/started/finished/retries/failures/duration/queue-wait/last-success) and the shared `IDEMPOTENT_TASK_OPTIONS` (late ack, redelivery on worker loss, bounded retry of transient DB failures).

**Retry policy is enforced by a test, not convention.** `core/task_policy.py` lists every task that must *not* retry (`NO_RETRY_TASKS`) with the reason — fan-out entrypoints (Beat re-fires them), tasks that send e-mail/push (a blind retry would duplicate), the e-mail outbox (owns its own lease/backoff), destructive retention cleanup, the create-only employee import (retry would duplicate employees), health probes. `tests/unit/core/test_task_retry_policy.py` fails for any task in neither category, so a new task *must be classified when written*. Leave tasks carry equivalent options in `modules/leave/tasks.py`.

**Registration:** tasks are registered by importing each module's `tasks.py` in `entrypoints/worker.py` (attendance, employee, employee_import, health, leave, notification, onboarding). If you add a `tasks.py` you must import it there or the worker never sees it. `organisation/tasks.py` is a one-line placeholder docstring (no tasks), which is why it is absent from that list ✅.

## 13. The module pattern (how to read any module)

```
router.py      @router.get("/x") async def handler(tenant: …Depends(get_tenant_context), scope: …Depends(require_permission(CODE)), service: …Depends(get_x_service))
dependencies.py def get_x_service(session=Depends(get_session)) -> XService: return XService(session)
service.py     class XService: __init__(session); async def do_thing(...): rules → repo → audit → return Read schema
repository.py  class XRepository: async def get(session, *, company_id, id): select(Model).where(Model.company_id==…)
models.py      class Model(Base, TimestampMixin): __tablename__ = …; Mapped columns
schemas.py     class XCreate(BaseModel); class XRead(BaseModel); validators
permissions.py CODE = "FAMILY.ACTION"; PERMISSIONS = [(code, family, description)…] seeded to roles by migration
```
Reading order for any feature: **router → schemas → service → repository → models → migration → tests**.
