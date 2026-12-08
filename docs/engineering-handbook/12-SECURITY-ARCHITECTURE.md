# 12 — Security Architecture

Format: **Control → how it works internally → where → status**. Gaps are listed separately in §14. Finding IDs like `SEC-06`, `OPS-02`, `LOG-04` are the repo's own audit references (`docs/audits/*`); they appear in code comments and are searchable.

## 1. Authentication ✅

| Aspect | Implementation | Where |
|---|---|---|
| Credential | email+password, or `company_code + employee_code + password` (employee-ID login) | `identity/service.py:62` |
| Password hashing | Argon2 (`argon2-cffi` `PasswordHasher()` defaults) | `core/auth/passwords.py` |
| Password policy | 8–128 chars, ≥1 letter and ≥1 digit, not in common-password list; no forced rotation/special characters (NIST 800-63B) | `passwords.py`, `common_passwords.py` |
| Brute force | failed counter + `locked_until`; per-IP **and** per-identity Redis rate limit 10/min on login | `identity/service.py`, `shared/rate_limit.py:181` |
| User enumeration | identical `INVALID_CREDENTIALS` for unknown / bad password / inactive / no membership; e-mail-unverified is revealed **only after** the password is correct | `identity/service.py:87-135` |
| Access token | JWT HS256, 15 min, claims `sub, company_id, session_id, employee_id, type=access` | `core/auth/jwt.py` |
| Refresh token | opaque random token, **only its hash stored**, 30 days, rotated on every use, grouped in a *family*; presenting a revoked token **revokes the whole family** | `identity/service.py:213+`, table `refresh_token` |
| Refresh transport | HttpOnly cookie `hrms_refresh`, `Path=/v1/auth`, `SameSite=Lax`, `Secure` when HTTPS | `core/auth/refresh_cookie.py` |
| Server-side revocation | every request re-checks user status, `session.revoked_at`, membership, company status | `core/auth/dependencies.py:19-79` |
| Platform operators | separate table/login/token (`platform_session`, `get_current_platform_admin`), lockout fields, shorter TTL (`platform_access_ttl_minutes=30`) | `modules/platform/security.py` |
| E-mail verification / reset | single-use tokens in `email_verification_token`, `password_reset_token`; 202 responses that do not reveal existence | `identity/router.py` |
| MFA / SSO / OAuth | **not present** (searched for totp/mfa/2fa/saml/oauth; only unrelated substring hits) | — |

## 2. Authorization ✅
Three layers (doc 03 §5): permission code → data scope (`SELF/REPORTEES/REPORTEE_TREE/BRANCH/ASSIGNED_BRANCHES/COMPANY`) → RLS. Key properties:
* **Fail closed**: empty scope ⇒ 403.
* **Static permission per route**: `Depends(require_permission(CODE))` is resolved before the body is parsed; the self-service punch schema has no `employee_id`/`punch_time`/`source` field, so a caller cannot choose what to authorise against (comment "ED-4").
* **Maker≠checker** in payroll (D9) and approvers resolved per request (leave stages MANAGER → HOD → HR).
* **Automated coverage:** `tests/integration/test_route_authorization_matrix.py` and `test_route_robustness.py` exist (names only; ⚠️ bodies not read) — the matrix test is what protects against "added a route and forgot a permission".
* **Cross-tenant ids return 404, not 403**, to avoid confirming existence (`get_tenant_context`).

## 3. Tenant isolation ✅
Described in doc 07 §3. Residual risk: if the runtime DB role is not `hrms_app`, RLS is a no-op (guarded by CI and docs, not by a runtime assertion ❓ — consider a boot-time `SELECT rolbypassrls FROM pg_roles WHERE rolname=current_user` check; see §14).

## 4. Input validation and injection ✅
* Pydantic v2 models validate every body/query; violations → 422 `VALIDATION_ERROR`.
* **SQL injection:** all queries go through SQLAlchemy Core/ORM with bound parameters (asyncpg `$n`). Raw SQL appears in migrations (static) and `set_config('app.company_id', :company_id, true)` via `text()` with a bound parameter. ⚠️ I did not grep every `text(` call site for string formatting.
* **Path-segment tokens** (onboarding/invites) are bearer secrets: logs mask them (`core/observability/redaction.py`, mirrored in `infra/nginx/nginx.conf` `map`).
* **Uploads:** size ceilings via `MaxUploadSizeMiddleware` *before* parsing; **magic-byte sniffing** (PDF/JPEG/PNG signatures) — the client's `content_type` is never trusted; filename sanitised to `[A-Za-z0-9._ -]`; storage key built server-side (`employee/document_validation.py`, `onboarding/document_validation.py`, `core/uploads.py`, `core/storage.py`). Storage is a **private bucket** (`mc anonymous set none`) served via **presigned URLs** only.
* **Rate limit on public upload endpoint** 30/IP and 10/token per 60 s (`app.py:181-186`).

## 5. Web-side protections ✅
* **CSP with per-request nonce** (`apps/web/src/middleware.ts` + `lib/security/csp.ts`): `default-src 'self'`; `script-src 'self' 'nonce-…' 'strict-dynamic'` (+`'unsafe-eval'` only in dev); `style-src 'self' 'unsafe-inline'` (documented exception: one component sets inline width); `connect-src 'self' <API origin>`; `object-src 'none'`; `frame-ancestors 'none'`; `form-action 'self'`; `upgrade-insecure-requests` in production. The root layout calls `connection()` so *every* page is rendered per request (otherwise prerendered HTML would lack a valid nonce and never hydrate). Tests: `csp.test.ts`, and Playwright CSP config `playwright.csp.config.ts`.
* **XSS exposure of the access token:** the 15-minute access token and company metadata live in `localStorage` (`token-storage.ts`) — readable by any script that runs on the page; the strict CSP is the compensating control; the long-lived refresh token is *not* in JS-readable storage (SEC-06).
* **CSRF:** the cookie is only sent to `/v1/auth/*` and is `SameSite=Lax`; all state-changing business endpoints require a bearer header that a cross-site form cannot set. No CSRF token needed for that design; there is no CSRF middleware ✅.
* **Client error reporting** (`/v1/client-errors`): unauthenticated, body capped (`MAX_CLIENT_ERROR_BODY_BYTES`), so the endpoint cannot be used for large payload abuse.

## 6. API-side headers ✅ (`core/security_headers.py`)
`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy: camera=(), microphone=(), geolocation=(), payment=(), usb=()`, API CSP `default-src 'none'; frame-ancestors 'none'; base-uri 'none'` (not on `/docs`,`/redoc`), and **HSTS only when the request scheme is https** (`max-age=63072000; includeSubDomains`) — never on plain HTTP (it would lock browsers out). ⚠️ `Permissions-Policy` blocks `camera`/`geolocation` for the *API's own* responses; the **web app** needs those only if it uses them — mobile uses native APIs.

## 7. Transport and proxy trust ✅
Nginx terminates TLS 1.2/1.3 and sets `X-Forwarded-For/Proto`; the API trusts them **only from `trusted_proxy_hosts`** (uvicorn `ProxyHeadersMiddleware`). Rate limiting and audit IPs therefore use the resolved client address; with the empty default, forwarded headers from untrusted peers are ignored (tested by `tests/integration/test_proxy_aware_rate_limiting.py`).

## 8. Secrets management ✅/⚠️
* Dev: repo-visible dev-only credentials, clearly labelled.
* Non-dev boot guard (`Settings._guard_non_development_config`): refuses default JWT secrets, missing `pii_master_key`, missing S3 endpoint, `email_provider="logging"`, empty CORS origins, etc. (34 `raise ValueError`s in `settings.py`).
* Compose `${VAR:?}` forces operators to supply production secrets; `.env`/`.env.production` are git-ignored; Gitleaks in CI.
* **Secrets in process env/`env_file`** — no external secret manager (Vault/SSM) ⚠️ (acceptable for a single VPS; note for scale).
* Metrics endpoint protected by `METRICS_TOKEN` (≥24 chars) (`core/observability/metrics_router.py` ⚠️ not read line-by-line).

## 9. PII protection ✅
* **Field-level AES-256-GCM** with AAD binding (doc 06 §11) for PAN, Aadhaar, bank account numbers.
* **Explicit decryption** service; callers must check permission first (`EMPLOYEE.VIEW_BANKING`, `EMPLOYEE.VIEW_STATUTORY`, `EMPLOYEE.VIEW_COMPENSATION`, …).
* **Logs:** structlog JSON with `redact_event` (`observability/redaction.py`), `safe_error`/`safe_log` wrappers that never raise and avoid dumping bodies; DB `hide_parameters=True`; error envelopes hide 5xx internals; audit `before/after` snapshots go through `audit/redact.py` ⚠️.
* **Bank advice file** with full account numbers is limited to `COMPANY_ADMIN` (`PAYROLL.BANK_ADVICE_DOWNLOAD`).
* **Face data:** enrolment review photos go to the private object bucket through `FacePhotoStorage` (`face_service.py:265`) for HR review; CompreFace is configured `save_images_to_db=false` (embeddings only, per compose comment); a Face++ FaceSet / review photo deletion queue is drained by `attendance.run_face_deletions` (every 2 min) after approve/reject/revoke; retention job `attendance.run_face_cleanup` is a no-op until retention periods are configured and report-only until `FACE_CLEANUP_DRY_RUN=false` (beat comments). Whether review photos are deleted immediately after a decision is ❓ (read `face_deletion.py`).

## 10. Rate limiting ✅
Redis counters: login (10/min per IP and per email), token refresh (10/min per IP), email verification (10/min), punch / face requests (settings), public onboarding upload (30 IP / 10 token per minute), face liveness sessions (`face_liveness_sessions_per_window`). Fail-closed on Redis loss.

## 11. Security observability ✅
`security_event(name, level, **fields)` (`core/observability/security_events.py`) emits structured events and increments a metric: `login.failed`, `login.succeeded`, `account.locked`, `access_token.rejected`, `tenant.rejected`, `authorization.denied`, `refresh.rejected`, rate-limit events. Failed-login logs store a **hash** of the subject, never the e-mail (`subject_hash`). Prometheus counter `SECURITY_EVENTS`; alert rules in `infra/monitoring/prometheus/alerts.yml`.

## 12. Dependency and supply-chain controls ✅
`pip-audit` and `npm audit --audit-level=high` in CI; Dependabot PR branches exist (`origin/dependabot/...`); lock files committed; Docker image runs as non-root `hrms` (uid 1000); liveness model files verified by SHA-256 at build and at boot; MinIO image pinned by digest in CI/prod (dev uses `latest`, per the audit note).

## 13. Face-specific security ✅
Server-side passive liveness (never trusts the client), attempt limits (`face_punch_max_failed_attempts=5` in `face_punch_attempt_window_minutes=10`), enrolment windows and HR approval, review photos in private storage, shadow-provider comparison tooling to evaluate engines before switching. See doc 11.

## 14. Gaps and risks (not protections) — identified from code, not exploited

| # | Gap / risk | Evidence | Suggested direction |
|---|---|---|---|
| G1 | **No MFA / SSO** | no code | add TOTP for admins first |
| G2 | **HS256 shared-secret JWT**: any service holding the secret can mint tokens; rotating `jwt_access_secret` logs everyone out; no `kid` | `core/auth/jwt.py` | RS256/EdDSA + key ids if a second verifier ever appears |
| G3 | **Access token in `localStorage`** | `token-storage.ts` | accepted trade-off with strict CSP; alternative: keep in memory only |
| G4 | **RLS depends on the runtime role**; no boot-time assertion that the connected role is `NOBYPASSRLS` | init script + CI only | add startup check in `lifespan` |
| G5 | **RLS coverage for identity tables unverified** (doc 07 §3.3) | — | run catalog query; add a test enumerating tables with `company_id` and asserting `relrowsecurity` |
| G6 | **Fixed-window rate limiter** allows 2× burst at boundaries; keyed per IP (shared NATs) | `rate_limit.py` | sliding window / token bucket if needed |
| G7 | **CORS** `allow_methods=["*"]`, `allow_headers=["*"]` with credentials (origins are explicit) | `app.py:102-110` | narrow to used verbs/headers |
| G8 | **Liveness is passive, single-frame**; the module itself says it is not active challenge-response, depth or camera attestation; default thresholds are "uncalibrated engineering defaults"; **disabled by default** | `liveness.py` docstring, `settings.py` | calibrate on real data; consider active liveness; keep enabled in production |
| G9 | **PAN/Aadhaar not searchable** (no blind index) means support may be tempted to decrypt in bulk | models | add HMAC blind index if search is needed |
| G10 | **Pre-push hook is local-only**; branch protection on GitHub not verifiable from the repo | `.git/hooks/pre-push` | enforce with GitHub branch protection |
| G11 | **Prometheus alert delivery "NOT configured"** (file header) | `alerts.yml` | wire Alertmanager or the provided `hrms-alert@.service` e-mail script |
| G12 | **Backups**: scripts and systemd timer exist; restore drills and off-site copy are documented but unverified | `infra/backup`, `docs/deployment/DISASTER_RECOVERY.md` | schedule restore tests |
| G13 | **Secrets via env files** on the VPS; no rotation automation (only a documented `hrms_app` password rotation procedure) | compose | Vault/SOPS when team grows |
| G14 | `pii_master_key` derived by SHA-256 (no KDF stretching) — acceptable only if the key is a high-entropy random value | `master_key.py` | document required entropy; the boot guard enforces a floor ❓ |

## 15. Practice
1. Try `GET /v1/employees` with `X-Company-Id` set to another company's UUID; predict and confirm the status (404) and the log event (`tenant.rejected`).
2. Read `tests/security/test_rls_runtime_role.py`; explain why it connects with two URLs.
3. Write a unit test asserting `is_password_strong_enough("password1")` is False (blocklist) — find the data in `common_passwords.py`.
