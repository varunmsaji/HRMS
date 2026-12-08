# 04 — Data Flow and Request Lifecycle

Three complete traces, each with real file paths, function names and line numbers (snapshot lines; names are stable). Each trace uses the Code-explanation format: **code → purpose → line-by-line → concepts → flow → dependencies → I/O → example → design reasoning → debugging**.

Contents: §1 the generic request pipeline · §2 Trace A: login · §3 Trace B: an authenticated call + token refresh · §4 Trace C: self-service punch (attendance) · §5 error path · §6 background path.

---

## 1. The generic request pipeline ✅

```mermaid
flowchart TD
  U[Client] --> NG[nginx]
  NG --> RC[RequestContextMiddleware<br/>outermost: request id, last-resort 500]
  RC --> PH[ProxyHeadersMiddleware<br/>real client IP from X-Forwarded-For if proxy trusted]
  PH --> SHd[SecurityHeadersMiddleware]
  SHd --> TN[TenancyMiddleware<br/>clears tenant contextvar in finally]
  TN --> RL[OnboardingUploadRateLimitMiddleware]
  RL --> UP[MaxUploadSizeMiddleware × N by path prefix]
  UP --> CO[CORSMiddleware]
  CO --> RO[Starlette router → path match]
  RO --> DEP[FastAPI dependencies:<br/>get_session → get_current_user → get_tenant_context → require_permission → get_xxx_service]
  DEP --> H[route handler]
  H --> SV[service method] --> RP[repository] --> DB[(Postgres)]
  H --> RESP[DataEnvelope / ListEnvelope]
  H -. AppError .-> EH[exception handlers → ErrorEnvelope]
```

**Why the order looks reversed:** Starlette wraps middleware in reverse order of `add_middleware` calls, so the *last added* is the *outermost*. `app.py` adds CORS first and `RequestContextMiddleware` last (lines 111 → 208), therefore `RequestContextMiddleware` sees every request first and every response last. The comments in `app.py` explain each position (e.g. line 188–193 for SecurityHeaders vs ProxyHeaders).

**One DB session per request** (`core/db/session.py::get_session`, lines 98–113): FastAPI caches a dependency per request, so `get_current_user`, `get_tenant_context`, `require_permission`, and the service all share *one* `AsyncSession`/transaction. On success the generator commits; on any exception it rolls back; only after the commit returns does `run_post_commit` fire follow-up work (e-mail dispatch, Celery kicks) — so nothing is announced for data that did not commit.

---

## 2. Trace A — Login (`POST /v1/auth/login`) ✅

### 2.1 Frontend side

`apps/web/src/lib/auth/auth-context.tsx` → `AuthProvider.login(body)`:

```ts
const data = await apiClient.post<TokenResponseData>("/auth/login", body, { authenticated: false });
return applyTokenResponse(data);
```
* `authenticated: false` makes `rawRequest` (client.ts:82) skip the session check and the `Authorization` header.
* `applyTokenResponse` → `sessionFromTokenResponse` (token-storage.ts:28) → `saveSession` writes `{accessToken, companyId, companies, expiresAt}` to `localStorage["hrms.session"]`, then `loadCurrentUser` calls `GET /auth/me`.
* The **refresh token is never visible to JavaScript**: the browser receives it as an HttpOnly cookie because `fetch` is called with `credentials: "include"` (client.ts:139).

### 2.2 Router — `modules/identity/router.py:60`

```python
@router.post("/login", status_code=status.HTTP_200_OK)
async def login(body: LoginRequest, request: Request, response: Response,
                _rate_limit: Annotated[None, Depends(_login_rate_limit)],
                service: Annotated[IdentityService, Depends(get_identity_service)]) -> DataEnvelope[PublicTokenResponseData]:
    data = await service.login(body, ip_address=request.client.host if request.client else None,
                               user_agent=request.headers.get("User-Agent"))
    set_refresh_cookie(response, request, raw_refresh_token=data.refresh_token, settings=get_settings())
    return DataEnvelope(data=to_public_token_response(data), meta=build_meta(current_request_id() or "unknown"))
```
* `_login_rate_limit = rate_limit_by_ip_and_email("login", limit=10, window_seconds=60)` (`identity/router.py:46`, implementation `shared/rate_limit.py:181`): 10 requests/minute per IP *and* 10/minute per submitted identity — two independent Redis counters (per IP and per submitted identity) so neither password spraying from one IP nor distributed stuffing of one account works. If Redis is down it **fails closed** with 503 (`RateLimiterUnavailableError`).
* `request.client.host` is already the *real* client address because `ProxyHeadersMiddleware` rewrote it.
* The raw refresh token goes only into `Set-Cookie`; `to_public_token_response` strips it from the JSON body. Cookie attributes (`core/auth/refresh_cookie.py:37-48`): `HttpOnly`, `Secure` iff the request scheme is https, `SameSite=Lax`, `Path=/v1/auth`, `Max-Age = jwt_refresh_ttl_days·86400` (30 days).

### 2.3 Service — `IdentityService.login` (`identity/service.py:62`)

| Step (line ≈) | What happens | Why |
|---|---|---|
| 69–86 | `subject = body.login_subject`; look up user by lower-cased email, **or** by `company_code + employee_code` via `find_employee_login` | two login styles: staff by e-mail, factory-floor employees by ID |
| 87–91 | unknown user or no password hash → `InvalidCredentialsError("Invalid email or password")` | **same message** for all failures → no account enumeration |
| 94–96 | `user.locked_until > now` → `AccountLockedError` | brute-force lockout |
| 98–116 | wrong password → `increment_failed_login`, **`await self._session.commit()`** (comment: `get_session` rolls back on exception which would silently discard the counter), emit `account.locked` if threshold crossed, raise `InvalidCredentialsError` | the explicit commit is the subtle part: without it lockout could never persist |
| 118 | success → `reset_failed_login` | |
| 123–125 | status ≠ `ACTIVE` → same generic error, *after* password verified | not an existence oracle |
| 133–135 | `email_verified_at is None` → `EmailNotVerifiedError` (only after password OK) | SEC-09 |
| 137–148 | load memberships, build `CompanySummary` list for the company switcher | |
| 150–164 | pick active company: explicit `company_id`, else the employee-login's company, else the primary membership; reject non-member | |
| 167–171 | `assert_can_sign_in(company.status)`: REJECTED/TERMINATED cannot sign in; PENDING/SUSPENDED can (read-only, `core/auth/company_access.py`) | |
| 178 | `set_rls_company_id(session, company_id)` | **must precede** any RLS-protected read; `issue_tokens_for` reads the employee row |
| 180–187 | `issue_tokens_for(...)` (line 376) then `security_event("login.succeeded")` | |

`issue_tokens_for` (376–436): create `session` row (30-day expiry) → generate `raw_refresh` → store **only its hash** (`hash_token`) in `refresh_token` with a `token_family_id` → resolve `employee_id` → `create_access_token` (15 min, HS256) → write an `audit_log` row (`action="LOGIN"`).

**Concepts:** dependency injection; constant-time-ish generic errors; account lockout; token family (reuse detection); hash-at-rest for refresh tokens; JWT claims; audit trail; RLS GUC ordering.

**Input/Output:** In: `LoginRequest` (email|company_code+employee_code, password, optional company_id). Out: `TokenResponseData` internally; the HTTP body is `{data:{access_token, company_id, companies[], expires_in_minutes,…}, meta:{request_id…}}` plus the cookie. Side effects: 3–4 inserts/updates, one audit row, structured log event.

**Practical example (curl):**
```bash
curl -i -X POST http://localhost:8000/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"admin@example.com","password":"DemoPass123!"}'
# → 200, Set-Cookie: hrms_refresh=...; HttpOnly; Path=/v1/auth; SameSite=lax
```
(`admin@example.com / DemoPass123!` are the demo-seed values in `seed/constants.py`; they exist only if the seed was run.)

**Design reasoning:** keeping the access token short-lived but *re-validating server state on every request* gives instant revocation without a token blacklist; the refresh cookie scoped to `/v1/auth` limits CSRF/XSS exposure; storing token hashes means a DB leak does not leak usable refresh tokens. *Alternative:* opaque server-side sessions in Redis (simpler revocation, one lookup per request — this design already does one DB lookup per request).

**Debugging:** 401 `INVALID_CREDENTIALS` for everything is intentional → look at the server log event `login.failed` (field `reason`: `unknown_account`, `bad_password`, `account_locked`, `inactive_account`, `email_not_verified`, `no_membership`, `company_not_member`). 503 on login → Redis down. 429 → rate limit (`Retry-After`). Login OK but next call 401 → check `session` revoked / company status.

---

## 3. Trace B — Authenticated call and silent refresh ✅

### 3.1 Dependency chain (`core/auth/dependencies.py:19`, `core/tenancy/dependencies.py:26`, `core/rbac/dependencies.py`)

```mermaid
flowchart LR
  A[Authorization: Bearer JWT] --> B[decode_access_token<br/>HS256, exp, type=='access']
  B --> C[parse sub/company_id/session_id/employee_id as UUID<br/>else 401 malformed_claims]
  C --> D[set_rls_company_id from the SIGNED claim]
  D --> E[user ACTIVE & not deleted?]
  E --> F[session not revoked?]
  F --> G[membership ACTIVE?]
  G --> H[company exists & assert_request_allowed method/path]
  H --> I[AuthenticatedUser]
  I --> J[get_tenant_context: X-Company-Id header must == token company, membership row exists, set_tenant + set_rls_company_id again]
  J --> K[require_permission CODE → DataScope or 403]
```

Key lines: `set_rls_company_id(session, str(company_id))` at auth/dependencies.py:45 — the comment explains `user_company` is FORCE-RLS, so under `hrms_app` it is *invisible* until the GUC is set. `get_tenant_context` raises **404** (not 403) on a header/company mismatch ("Resource not found") so a probing user cannot confirm another tenant exists.

### 3.2 The frontend 401 → refresh → retry loop (`apps/web/src/lib/api/client.ts`)

1. `apiRequest` (265) calls `rawRequest`. A 401 raises `ApiError`.
2. If a session exists, `refreshOnce(staleAccessToken)` (256): a module-level `refreshInFlight` promise guarantees **one** refresh per page even if ten requests 401 simultaneously.
3. `refreshAcrossTabs` (242) wraps it in a **Web Lock** (`navigator.locks.request("hrms-session-refresh", …)`): the server treats re-presenting an already-rotated refresh token as theft and revokes the whole session. Two tabs would both send the same cookie → false theft detection. The lock serialises them; the second tab notices the shared `localStorage` token already changed and just retries.
4. `refreshSession` (204) posts to `/auth/token/refresh` with `credentials:"include"` and stores the new session.
5. The original request is re-sent **once**; failure → `clearSession()` + `notifySessionExpired()` → `AuthProvider` flips to `unauthenticated` → the `/app` layout redirects to login.

Server side `IdentityService.refresh` (`identity/service.py:213`): hash the cookie value → find row; unknown → 401; **already-revoked token presented → `_revoke_family_on_reuse` (kills the entire family)**; expired → 401; re-check session, user, membership and company status; `rotate_refresh_token` is an atomic "revoke if still active" — if it returns false another request won the race and it is treated as reuse; then issue a new access + refresh pair in the same family.

**Debugging tip:** users being logged out "randomly" in several tabs ⇒ look for `refresh.rejected` / reuse events in the logs and confirm the Web Lock path is active (HTTPS/secure context needed for `navigator.locks`).

---

## 4. Trace C — Self-service punch (`POST /v1/attendance/punches/me`) ✅

The most important write path in the product.

### 4.1 Router — `modules/attendance/router.py:919 create_self_punch`

Dependencies declared in the signature, in the order FastAPI resolves them: `punch_rate_limit` (= `face_request_rate_limit("punch", "punch_requests_per_minute_per_ip")`, `attendance/face_rate_limit.py:66`; the per-minute number is a setting) → `get_tenant_context` → `get_current_user` → **`require_permission(ATTENDANCE_PUNCH)`** → `get_punch_service`. The docstring stresses *"the permission is static"*: the permission is resolved before the body is read so no caller-controlled value can route into a different authorization branch (this is the "ED-4" decision). The schema `PunchCreateSelf` has **no** `punch_time`, `source` or `employee_id` field: the server assigns `requested_punch_time=None` (server clock), `source="WEB"`, and the employee from the token (`user.employee_id`; 422 if the account has no employee). That removes a whole class of "punch for someone else / at another time" attacks by construction.

### 4.2 Service — `PunchService.record_punch` → `record_punch_outcome` (`attendance/service.py:2990`, `:3028`)

Ordered pipeline (each is a guard that can raise a domain error):

| # | Call | Purpose |
|---|---|---|
| 1 | `_ensure_employee_visible(scope, caller_employee_id)` | caller's `DataScope` must include the target employee (for self-punch it is themself) — checked **first**, before touching any punch state |
| 2 | `_lock_manual_day(session, company_id, employee_id)` | per-employee advisory lock (`core/db/locks.py`) so HR's bulk "day entry" and a punch cannot interleave; re-entrant |
| 3 | `_ensure_plain_punch_allowed` (WEB + IN) | if the company requires face verification, a plain web check-in is refused (check-out always allowed) |
| 4 | idempotency lookup by `idempotency_key` | replay returns the original row with `replayed=True`; a key reused for a *different employee* → `DuplicatePunchIdempotencyKeyError`; `_ensure_same_logical_punch` guards same-key/different-content |
| 5 | `_ensure_punch_sequence_and_gap` (geofenced sources) | IN/OUT alternation and minimum gap (flags `ATTENDANCE_PUNCH_ORDER_CHECK_ENABLED`, `…MIN_GAP_SECONDS`, disabled in tests) |
| 6 | `GeofenceService.enforce` | location vs geofence rules; may reject |
| 7 | `now = datetime.now(UTC)`; `punch_time = now if requested_punch_time is None else requested_punch_time` | **DEC-TZ-01: server clock is authoritative for self-service** |
| 8 | `enforce_shift_window` | too-early check vs shift start − `early_in_allowance_minutes`; resolves branch/company/shift timezones; **fails open** when it cannot resolve (logs `punch_shift_window_skipped`) |
| 9 | (on-behalf only) future-time check + `_ensure_within_employment` | corrections must be in the past and inside employment dates |
| 10 | `_ensure_not_after_last_working_day`, `_ensure_punch_date_open` | cannot punch after termination/into a locked attendance period |
| 11 | `async with session.begin_nested(): repo.insert(...)` | **SAVEPOINT** so a lost race on the partial unique index on `idempotency_key` does not poison the outer transaction; on `IntegrityError` re-read the winner and replay it |
| 12 | `AuditService.record(action="PUNCH_CREATED", after=...)` | audit row in the same transaction |
| 13 | `GeofenceService.record_accepted` | attach geofence evidence to the punch |
| 14 | `_try_immediate_calculate` (if `calculate`) | recompute that day immediately so the UI shows today's status; the nightly job is the safety net |

Decorator `@logged_operation("attendance.punch.record", …)` wraps the method to emit an operation metric/log (`core/observability/operations.py`).

### 4.3 Where the data ends up

`punch` table row (id, company_id, employee_id, `punch_time` UTC, `direction` IN/OUT, `source`, `idempotency_key`, `recorded_by_user_id`, `reference`, `created_at`) → later consumed by `attendance/service.py` + `calculation.evaluate_day` to produce `attendance_day` (doc 10 §1). Punches are **append-only facts**; corrections are new rows (regularization → synthetic punches), never edits.

### 4.4 Response to UI

`DataEnvelope[PunchRead]` → `{data:{id, punch_time, direction, source, geofence?…}, meta:{request_id,…}}` → `apiClient` unwraps `.data` → component updates state → toast.

**Failure scenarios & where to look**

| Symptom | Likely cause | Investigate |
|---|---|---|
| 403 `PERMISSION_DENIED` | role lacks `ATTENDANCE.PUNCH` | `role_permission` rows; log event `authorization.denied` |
| 422 "no linked employee record" | user has no `employee` row | `employee.user_id`; login's `_resolve_employee_id` |
| 4xx `OutsideShiftWindow` | punch earlier than allowance | policy `early_in_allowance_minutes`; log `punch_shift_window_skipped` if you expected a skip |
| 409 duplicate idempotency | client reused a key | request log `request_id` |
| Locked day | attendance period closed | `attendance_period` status |
| Punch recorded but status stale | `_try_immediate_calculate` failed (logged, non-fatal) | `attendance_recalc_request` rows + 5-min sweep (`attendance.run_recalc_requests`) |

---

## 5. The error path ✅

Any `AppError` subclass (`core/errors/base.py`: `NotFoundError 404`, `ValidationError 422`, `ConflictError 409`, `PermissionDeniedError 403`, `LockedError 423`, auth errors 401, rate limit 429, …) is turned into:

```json
{"error": {"code": "PERMISSION_DENIED", "message": "...", "details": [], "request_id": "…"}}
```
by handlers registered in `core/errors/handlers.py` (402 lines). For **5xx** the client gets only `public_message` or the generic "An unexpected error occurred" plus `reference: "ERR-1A2B3C4D"` (a SHA-256-derived short code of the request id, `errors/envelope.py:error_reference`); the detailed message stays in the log. The frontend turns this into `ApiError` (`lib/api/errors.ts`) and can show the reference for support. Anything that escapes all handlers is caught by `RequestContextMiddleware`, logged once, and answered with the same envelope plus CORS headers (so the browser can actually read the error).

## 6. Background path ✅/⚠️

Beat enqueues → worker runs `tasks.py` function → `run_task(asyncio.run(...))` → per-tenant `session_scope(company_id=…)` sets the RLS GUC → results written → metrics. See doc 03 §6 and doc 10 §5.
