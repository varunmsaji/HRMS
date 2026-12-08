# 03 — System Architecture

Every diagram below was drawn from code I read; the "Evidence" line under each names the files.

## 1. High-level system ✅

```mermaid
flowchart TB
  subgraph Internet
    B[Browser<br/>Next.js SPA-style pages]
    MOB[Flutter app<br/>Android / iOS]
    OPS[Platform operator<br/>same web app, /platform]
  end

  subgraph VPS["VPS — Docker Compose (docker-compose.prod.yml)"]
    NG[nginx 1.27<br/>TLS, reverse proxy]
    WEB[web: next start :3000]
    API[api: gunicorn + uvicorn workers :8000]
    WRK[worker: celery]
    BEAT[beat: celery beat — exactly 1]
    MIG[migrate: alembic upgrade head<br/>profile 'tools', run manually]
    PG[(postgres 16)]
    RD[(redis 7)]
    MN[(minio — S3 API)]
    CB[certbot]
  end

  subgraph External["External, optional"]
    FPP[Face++ API]
    CF[CompreFace containers]
    SMTP[SMTP / Mailtrap / Hostinger mail]
    FCM[Firebase Cloud Messaging]
  end

  B & OPS -->|HTTPS| NG
  MOB -->|HTTPS| NG
  NG -->|WEB_DOMAIN| WEB
  NG -->|API_DOMAIN| API
  NG -->|STORAGE_DOMAIN presigned URLs| MN
  B -.->|fetch /v1 with Bearer + cookie| NG
  API --> PG
  API --> RD
  API --> MN
  WRK --> PG
  WRK --> RD
  WRK --> MN
  BEAT --> RD
  MIG --> PG
  API -.-> FPP
  API -.-> CF
  WRK -.-> SMTP
  WRK -.-> FCM
  CB --> NG
```

**Evidence:** `docker-compose.prod.yml` (services `postgres, redis, minio, minio-init, api, migrate, worker, beat, web, nginx, certbot`), `infra/nginx/conf.d/hrms.conf.template` (three server blocks → `web:3000`, `api:8000`, `minio:9000`), `app.py`. Note the **web container serves HTML only**; the browser calls the API origin directly (`NEXT_PUBLIC_API_URL`, baked in at build via compose `args`), so CORS (`settings.effective_cors_origins`) and `credentials: "include"` matter.

Why each box exists:

| Box | Reason |
|---|---|
| nginx | Single public entry; terminates TLS; sets `X-Forwarded-*` which the API trusts only from `trusted_proxy_hosts`. Adds *no* security headers itself (the apps do). |
| web | Server-renders per request so each response can carry a CSP nonce (`app/layout.tsx` calls `connection()`). |
| api | Stateless; scale by adding workers/containers. |
| worker | Anything slow, scheduled, or retryable — calculation, e-mail, imports, cleanup. |
| beat | The *scheduler only*. Must be a singleton. |
| migrate | Schema changes are an explicit step, never automatic at boot (race-free). |
| postgres | System of record; RLS isolates tenants. |
| redis | Broker + rate limiter + heartbeat. |
| minio | Documents, face review photos; served to browsers via **presigned URLs** on a public storage domain. |

## 2. Backend internal architecture (modular monolith) ✅

```mermaid
flowchart TB
  subgraph Entry["entrypoints/"]
    E1[api.py] 
    E2[worker.py]
    E3[beat.py]
  end
  subgraph APP["hrms/app.py create_app()"]
    MW[Middleware stack<br/>RequestContext → ProxyHeaders → SecurityHeaders → Tenancy → rate-limit/upload-size → CORS]
    EX[register_exception_handlers]
    RT[21 routers under /v1]
  end
  subgraph MOD["hrms/modules/* — one folder per business domain"]
    direction LR
    R[router.py<br/>HTTP, DI, permission] --> S[service.py<br/>business rules, transactions] --> RP[repository.py<br/>SQLAlchemy queries] --> M[models.py<br/>ORM tables]
    SC[schemas.py<br/>Pydantic DTOs] -.-> R
    SC -.-> S
    T[tasks.py<br/>Celery]
    PM[permissions.py<br/>codes + seed rows]
  end
  subgraph CORE["hrms/core/* — cross-cutting, may NOT import modules"]
    AU[auth: jwt, passwords, refresh cookie]
    TN[tenancy: context, middleware, get_tenant_context]
    RB[rbac: require_permission, DataScope]
    DB[db: session, locks, post_commit, models/identity]
    ER[errors: AppError + envelope + handlers]
    OB[observability: logging, metrics, security_events]
    CR[crypto: field encryption + key registry]
    OT[idempotency, storage, uploads, celery_app]
  end
  SH[hrms/shared: pagination, rate_limit, timezone, auto_code, if_match]
  E1 --> APP
  E2 --> T
  APP --> MW --> RT --> R
  S --> CORE
  R --> CORE
  MOD --> SH
```

**Layer contract (the pattern you will see everywhere):**

1. **router** — declares path, status code, request model, `Depends(...)` for tenant + permission + service; does almost no logic.
2. **service** — enforces business rules, opens the transaction boundary implicitly through the request session, writes audit rows, calls other services.
3. **repository** — only place that builds SQL (`select(...)`, `insert(...)`), returns ORM objects.
4. **schemas** — Pydantic models are the API contract; `DataEnvelope[T]` / `ListEnvelope[T]` wrap responses (`{"data": ..., "meta": ...}`).
5. **pure engines** — the attendance `calculation.py` and payroll `engine.py` are deliberately free of DB access so they can be unit-tested with plain dataclasses (their module docstrings say so).

Boundary rule: **`hrms.core` must not import `hrms.modules`** (documented in `core/rbac/types.py`; enforced by `lint-imports` in CI). Example consequence: `core/rbac` returns only data-scope *levels*; each module turns levels into visible IDs.

## 3. Frontend → backend communication ✅

```mermaid
sequenceDiagram
  participant UI as React component
  participant Hook as use-xxx.ts hook
  participant API as lib/api/client.ts apiClient
  participant LS as localStorage 'hrms.session'
  participant S as FastAPI /v1
  UI->>Hook: user action
  Hook->>API: apiClient.post('/leave-applications', body, {…})
  API->>LS: loadSession() → accessToken, companyId
  API->>S: fetch, headers: Authorization Bearer, X-Company-Id, X-Request-Id, credentials include
  alt 401
    S-->>API: error envelope
    API->>API: refreshOnce() (Web Lock across tabs) → POST /auth/token/refresh (HttpOnly cookie)
    API->>S: retry original request once
  end
  S-->>API: {data: …}  or  {error:{code,message,details,request_id,reference?}}
  API-->>Hook: unwrapped data  or throw ApiError
  Hook-->>UI: setState → re-render
```

Mobile uses the same contract (`apps/mobile/lib/core/api/api_client.dart`, "mirrors `apps/web/src/lib/api/client.ts` end to end").

## 4. Authentication architecture ✅

```mermaid
sequenceDiagram
  participant C as Client
  participant I as identity.router /v1/auth/login
  participant SV as IdentityService.login
  participant DB as Postgres
  C->>I: POST {email|company_code+employee_code, password}
  I->>I: rate_limit_by_ip_and_email (Redis)
  I->>SV: login()
  SV->>DB: user by email (or employee login lookup)
  SV->>SV: locked_until? → AccountLockedError
  SV->>SV: verify_password (argon2)
  alt wrong
    SV->>DB: increment_failed_login; COMMIT (so lockout persists)
    SV-->>C: 401 INVALID_CREDENTIALS (same message for unknown/inactive)
  end
  SV->>SV: status ACTIVE? email verified? has memberships?
  SV->>DB: create session + refresh_token rows
  SV-->>I: access JWT (15 min) + raw refresh token
  I-->>C: body: access_token, company_id, companies[]; Set-Cookie hrms_refresh (HttpOnly, SameSite=Lax, Path=/v1/auth)
```

Access token claims (`core/auth/jwt.py`): `sub, company_id, session_id, employee_id, exp, iat, type="access"`, signed HS256. **On every request** `get_current_user` (`core/auth/dependencies.py`) re-checks server state: user ACTIVE, DB session not revoked, membership ACTIVE, company status allows this HTTP method/path. So suspending a company or revoking a session takes effect immediately, not at token expiry.

## 5. Authorization architecture ✅

```mermaid
flowchart LR
  T[Bearer JWT] --> GU[get_current_user<br/>sets RLS GUC from signed claim]
  GU --> GT[get_tenant_context<br/>header X-Company-Id must equal token company;<br/>membership row must exist]
  GT --> RP[require_permission CODE<br/>RbacService.resolve_data_scope]
  RP -->|empty levels| D[403 PERMISSION_DENIED<br/>+ security_event authorization.denied]
  RP -->|DataScope levels + branch_ids| SV[service narrows visible employees<br/>SELF / REPORTEES / REPORTEE_TREE / BRANCH / ASSIGNED_BRANCHES / COMPANY]
  SV --> Q[SQL with company_id predicate]
  Q --> RLS[(Postgres RLS: company_id = app.company_id)]
```

Three independent layers: (1) permission code, (2) data scope computed per module, (3) database RLS as the final backstop (ADR-0002). A developer who forgets a `WHERE company_id = …` gets zero rows, not another tenant's rows — provided the **runtime role** is `hrms_app` (doc 07 §3).

## 6. Background-job lifecycle ✅/⚠️

```mermaid
sequenceDiagram
  participant BT as beat (cron)
  participant RD as Redis broker
  participant WK as worker
  participant DB as Postgres
  BT->>RD: enqueue 'attendance.run_daily_calculation' (09:30)
  RD->>WK: deliver
  WK->>WK: task body → run_task(asyncio.run(...))
  WK->>DB: per-company sessions with RLS GUC set (session_scope(company_id=…))
  WK->>DB: write attendance_day rows, summaries
  WK->>WK: metrics: started/finished/retries/failures/duration/queue wait
  Note over WK: engine disposed in finally → no cross-loop pooled connections
```

Also: *request-triggered* jobs (e.g. e-mail outbox) use "commit then dispatch" via `run_post_commit` (`core/db/session.py:82`) and rely on a Beat sweep as a safety net for lost dispatches (`celery_app.py` comments on B13). Full schedule: `celery_app.py` lines ≈77–200 (see doc 10 §5).

## 7. AI processing lifecycle (face punch) ✅/⚠️

```mermaid
sequenceDiagram
  participant M as Mobile
  participant A as attendance router (face-punches)
  participant FP as FacePunchService
  participant L as LivenessEngine (MiniFASNet, server-side)
  participant V as FaceVerificationProvider
  M->>A: POST /attendance/face-punches/me/liveness-sessions
  A->>FP: issue_liveness_session (TTL 120 s default)
  M->>A: POST /attendance/face-punches/me (multipart: ≤N frames)
  A->>FP: punch_self()
  FP->>L: classify each frame LIVE / SPOOF_SUSPECTED / INCONCLUSIVE
  FP->>V: verify(probe vs enrolled references)
  FP->>FP: attempt limits, idempotency, record punch + verification attempt
  FP-->>M: punch result
```

Details in doc 11.

## 8. Deployment architecture ✅

See doc 15 for the compose networks (`data`, `edge`, and `face` in the VPS file), healthchecks, volumes, backups, monitoring.

## 9. CI/CD pipeline ✅

See doc 16: PR from `test` → CI (api job: lint/format/mypy/import-linter/RLS harness/unit/integration; web job; mobile ❓) → `auto-merge.yml` merges if no protected path changed → human releases.

## 10. Architectural principles (what to remember when reading any file)

1. **Server is authoritative** (clock, permissions, tenant, money).
2. **Fail closed** (empty scope = no access; missing config = `CONFIG_ERROR`; non-dev boot refuses defaults).
3. **Idempotent writes** (DB `Idempotency-Key` table, calculation recomputation, sweep jobs safe to repeat).
4. **Pure core, impure shell** (engines pure; services do I/O).
5. **Everything is auditable** (`audit_log`, per-module `*_action` tables, `engine_version` and `computation_snapshot` stored on each attendance day).
6. **Observability is built in** (request id on every response, `ERR-XXXXXXXX` support references on 5xx, structured logs, Prometheus metrics).
