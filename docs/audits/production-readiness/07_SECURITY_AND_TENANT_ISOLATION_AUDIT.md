# 07 — Security and Tenant Isolation Audit

**Commit:** `325f11a` · **Date:** 2026-12-13 · **Method:** source reading, static scans of all routers and migrations, existing CI evidence. **No penetration test, no runtime request against any running API, no database query.**

Verification labels used throughout: **Confirmed (source)** means the defect is visible in the code, with exact lines cited. **Confirmed (run)** means it was reproduced by running something in this audit. **Probable** means strongly indicated but one link is unread. **Carried forward** means a claim from an earlier audit that was not re-checked.

---

## 1. Summary

| Area | Verdict | Strongest evidence |
|---|---|---|
| Cross-tenant isolation (database) | **Strong design, partly proven at runtime** | Forced RLS on 113 of 120 tables that carry `company_id`. The other 7 are deliberate pre-tenant lookup tables. Runtime role `hrms_app` is NOSUPERUSER/NOBYPASSRLS (CI asserts it). Runtime cross-tenant tests exist for the employee/automation/geofence tables only. |
| Cross-tenant isolation (application) | **Strong** | Tenant taken from the signed token. `X-Company-Id` mismatch rejected. Every request re-checks user, session, membership and company. |
| Intra-tenant authorisation (RBAC data scope) | **Mostly sound, with two gaps** | Branch narrowing deliberately excludes `PAYROLL.*` (F-09). The legacy salary POST skips the scope and compensation-permission checks (F-10). |
| Authentication | **Sound design, one operational defect** | Argon2, lockout, 15-min access JWT, rotating refresh with replay revocation. **Refresh/reset/verify are rate-limited 10/min per IP, and a 429 on refresh signs the web user out** (F-03). |
| Missing controls | **Open** | No MFA (including the platform console), no signed-in password change (F-15). |
| Privacy / sensitive data | **Encryption present; legal and retention controls absent** | PII field encryption (carried forward). No privacy notice or consent (F-02), no retention purge (F-16). Plaintext production dumps sit on the developer laptop (F-07). |

**No P0 (cross-tenant breach) was found.** That conclusion rests on source analysis plus CI's RLS runtime tests. It is not a penetration test.

---

## 2. Authentication

### 2.1 What is implemented (Confirmed, source)

| Control | Evidence |
|---|---|
| Access token TTL 15 min, refresh 30 days | `core/config/settings.py:129,131` |
| Per-request re-validation: token decoded → `set_rls_company_id` → user ACTIVE and not deleted → session not revoked → membership ACTIVE → company exists → `assert_request_allowed(company.status, …)` (blocks writes for suspended companies) | `core/auth/dependencies.py` `get_current_user` |
| Tenant header cannot override the token | `core/tenancy/dependencies.py:26-40` — `X-Company-Id` must equal `user.company_id`, else a `tenant.rejected` security event |
| Refresh token in an HttpOnly cookie (web); the access token is never written to `localStorage` | `apps/web/src/lib/auth/token-storage.ts:5`, `lib/api/client.ts:204-226` |
| Cross-tab single-flight refresh (avoids false replay revocation) | `lib/api/client.ts:229-262` |
| Refresh-token reuse detection revokes the whole family | `modules/identity/service.py:300-311` |
| Login lockout (failed-count + `locked_until`) | `modules/identity/service.py:~100` |
| Production boot guard: rejects missing/default/weak JWT secrets, empty CORS, missing S3 config | `core/config/settings.py:748-800` (`_guard_non_development_config`) |
| Real client IP behind proxy: `ProxyHeadersMiddleware` with `TRUSTED_PROXY_HOSTS` (prod example `172.16.0.0/12`) | `app.py:197-201`, `env/.env.production.example:65` |
| Rate limiter fails **closed** (503) when Redis is down | `shared/rate_limit.py` `RateLimiterUnavailableError` |

### 2.2 F-03 (P1, Confirmed source): refresh, password reset and email verification are limited to 10 per minute **per client IP**

- `modules/identity/router.py:36` `_password_rate_limit = rate_limit("auth", limit=10, window_seconds=60)`
- `:51` `_refresh_rate_limit = rate_limit("token_refresh", limit=10, window_seconds=60)`
- `:57` email verification, same.
- `shared/rate_limit.py` `rate_limit()` keys on `ratelimit:{bucket}:{client_ip}`.
- Login was fixed to IP **and** email (`:46`), so the 21 Nov item H-1 is only partly resolved.

**Consequence traced through the web client.** `refreshSession()` returns `false` on any non-OK response, including 429 (`apps/web/src/lib/api/client.ts:221`). `apiRequest` then calls `clearSession()` and `notifySessionExpired()` (`:282-284`), so **the user is signed out**.

**Arithmetic.** Every active browser tab group or mobile app needs one refresh per 15 minutes. All users behind one office NAT share one bucket of 10 per 60 s. If more than 10 people resume work in the same minute (start of shift, after lunch, after a VPN reconnect), everyone after the 10th is logged out and has to log in again. Login itself is per IP+email, so they can get back in. Mobile users on the office Wi-Fi share the same bucket.

**Fix direction.** Key refresh on the refresh-token family (or the user) plus a generous per-IP ceiling. Treat 429 on refresh as "retry later", not "session expired", in both clients.

### 2.3 F-15 (P2, Confirmed): no MFA and no signed-in password change
- No TOTP/MFA route anywhere in `src/hrms` (the only hit is a model field name).
- No change-password route; users can only use forgot-password.
- The platform console, which reads all companies, is also single-factor (`modules/platform/router.py` `POST /auth/login`).

### 2.4 Web and mobile token handling
| Item | Status |
|---|---|
| Web tenant refresh token | HttpOnly cookie (good) |
| Web platform-admin token | **`sessionStorage`** (`apps/web/src/lib/platform/api.ts:131,219`). Readable by any XSS on the platform origin; mitigated by the nonce-based CSP in `src/middleware.ts`. **F-25, P3.** |
| Mobile refresh token | Dio `PersistCookieJar(FileStorage(...))` in the app sandbox (`apps/mobile/lib/core/api/api_client.dart:74`), **not** `flutter_secure_storage`. The access token and login prefs use secure storage (`core/auth/token_storage.dart:65`). **F-30, P3** (carried forward as M-2, re-verified). |

---

## 3. Authorisation (RBAC and data scope)

### 3.1 Model
- Permissions are `FAMILY.ACTION` codes granted per role with a `data_scope` (`SELF`, `REPORTEES`, `REPORTEE_TREE`, `BRANCH`, `ASSIGNED_BRANCHES`, `COMPANY`) — `core/rbac/types.py`.
- `RbacService.resolve_data_scope` narrows HR_ADMIN/BRANCH_MANAGER COMPANY/BRANCH grants to `ASSIGNED_BRANCHES` (`user_branch_access`), **only for codes starting with `EMPLOYEE.`, `ATTENDANCE.`, `LEAVE.` or `ONBOARDING.`** (`core/rbac/service.py`, `BRANCH_SCOPED_PERMISSION_PREFIXES`).

### 3.2 Endpoint scan (Confirmed, automated)
- 439 route handlers in 24 router files (attendance 135, organisation 86, payroll 46, employee 45, leave 38, platform 25, onboarding 20, identity 10, automation 9, notification 7, account_invite 7, employee_import 5, health 3, core 2, ingestion 1).
- 207 handlers take a permission dependency but **discard** its scope (`_scope: …`), and 185 use the scope. Discarding is correct for company-level configuration (policies, structures, periods). The ones that matter are below.
- The handlers with no auth dependency are the expected public ones: login, refresh, forgot/reset, verify, registration, public invite/onboarding token endpoints, health, `/metrics` (bearer `METRICS_TOKEN`, HMAC-compared), `/client-errors` (rate-limited 20/min/IP, size-capped).

### 3.3 F-09 (P2, Confirmed source, design inconsistency): payroll data ignores branch restriction
- `PAYROLL.RUN_VIEW` and `PAYROLL.RUN_PROCESS` are granted to HR_ADMIN (`alembic/versions/20261004106000_payroll_pay_run.py:30`).
- Pay-run employee list, employee pay detail and payslip discard the scope:
  - `modules/payroll/router.py:717-720` `get_pay_run_employee(... _scope: _RunView ...)`
  - `modules/payroll/router.py:826-830` `get_pay_run_payslip(...)`
  - `service.get_employee` / `list_employees` / `get_for_run` take only `company_id`.
- Because `PAYROLL.` is not in `BRANCH_SCOPED_PERMISSION_PREFIXES`, this is **by design**. But the same branch-limited HR admin **is** blocked from that employee's compensation through `EMPLOYEE.VIEW_COMPENSATION` (`router.py:398-406`). One path hides the salary and the other shows it in full on the payslip.
- No test covers it: `tests/integration/modules/payroll/*` contains no branch or `ASSIGNED_BRANCHES` case.
- **Decision needed:** either payroll is a company-wide function (then say so, and keep branch-limited HR off `PAYROLL.*`), or apply the branch filter to the pay-run employee and payslip reads.

### 3.4 F-10 (P2, Confirmed source): the legacy salary-assignment POST skips scope, compensation permission and the self-check
- `POST /employees/{employee_id}/salary` (`modules/payroll/router.py:383-395`) needs only `PAYROLL.SETUP_MANAGE` and calls `EmployeeSalaryService.create` (`service.py:1409-1429`), which runs `_ensure_visible(..., scope=None, caller_employee_id=None)`.
- The replacement endpoint `POST /employees/{id}/salary/setup` (`router.py:449-470`) requires **both** `PAYROLL.SETUP_MANAGE` and `EMPLOYEE.UPDATE_COMPENSATION` within scope, and passes `caller_employee_id` (the B-2 fix).
- Through the legacy path, any HR admin can assign any salary structure or, for daily-wage staff, **any daily rate** (`_validate`, `service.py:1309-1313`) to any employee, including themselves.
- **Still used by the mobile app:** `apps/mobile/lib/features/payroll/presentation/employee_salary_panel.dart:113`.
- **Mitigation:** pay-run approval enforces maker-checker (`service.py:3246` raises `PayRunMakerCheckerError` when the approver computed the run), and `PAYROLL.RUN_APPROVE` is COMPANY_ADMIN only (`…pay_run.py:36`). An inflated rate would still need a company admin to approve the run. This is why it is P2, not P1.

### 3.5 Approval authorisation (Confirmed source, positive)
Leave, regularization and overtime approvals all:
- block self-approval unconditionally (`leave/service.py:3450`, `attendance/service.py:6542`, `:7199`);
- require the caller to be the approver **snapshotted at submission** for the MANAGER/HOD stages (`leave/service.py:3453-3458`, `attendance/service.py:6548`, `:7202`);
- check branch scope at the HR stage (`_hr_stage_allowed`).
- Notifications are read and changed only through `get_owned(... recipient_user_id == user_id ...)` (`notification/repository.py:92`).

---

## 4. Tenant isolation

### 4.1 Database layer (RLS)
- Policy form (106 occurrences): `USING (company_id = current_setting('app.company_id', true)::uuid)`. An unset GUC compares NULL, so it **fails closed**.
- The GUC is set **transaction-locally** (`set_config(..., true)`) in `get_session`, in `session_scope` and again in `get_current_user` (`core/db/session.py`, `core/auth/dependencies.py`).
- **Coverage scan (automated, then manual follow-up of every exception).** 132 ORM tables; 120 carry `company_id`.
  - RLS ENABLE+FORCE+policy found for **113**: through inline migration SQL, f-string loops (e.g. `20261004109000_payroll_arrears.py:67-74` for `pay_adjustment`/`pay_run_arrear`), and the initial schema loop (`scripts/sql/001_init_schema.sql:471-477` for `user_company`, `role`, `holiday_calendar`, …).
  - **7 tables deliberately without RLS** (pre-tenant lookups or platform-level): `session`, `refresh_token`, `account_invite` (`20260921090000_account_invite.py:5-9,61`), `onboarding_token` (`20260906090000_onboarding_o2.py`), `email_log`, `email_outbox`, `platform_audit_log`. Their isolation depends on application code: token-hash lookup, or platform super-admin only (`platform/email_log_router.py:31` `require_super_admin`). **F-26, P3.**
  - Every `DISABLE ROW LEVEL SECURITY` statement found is in a `downgrade()`, except the deliberate `onboarding_token` change.
- **Runtime role:** `infra/docker/postgres/init/002_app_role.sh` creates `hrms_app`; CI asserts it is NOSUPERUSER/NOBYPASSRLS (`ci.yml`).

### 4.2 What is actually proven at runtime (honest scope)
- CI's main integration suite runs as the **schema owner** `hrms`, which bypasses RLS. The `ci.yml` comment says so: pointing it at `hrms_app` produced 130 fixture errors.
- RLS is exercised as the unprivileged role only in `tests/security/`: `test_rls_runtime_role.py` (employee, employment, assignment, compensation, statutory, bank, number_series; cross-tenant SELECT/INSERT/UPDATE/DELETE), `test_automation_rls.py` (automation tables, checks `relforcerowsecurity`), `test_geofence_rls.py`, `test_tenant_resolution_runtime_role.py`, `test_account_invite_onboarding_token_isolation.py`.
- **Not proven at runtime:** RLS on the attendance, leave, payroll, onboarding-document and notification tables. Their policies exist in the migrations (source), but no test runs a cross-tenant read against them as `hrms_app`.
- **No CI catalog check** that *every* table with `company_id` has `relrowsecurity AND relforcerowsecurity`. A future migration that forgets RLS would pass CI. **F-19, P2.**

### 4.3 GUC loss after mid-request commit (earlier item D-4), re-verified
All 21 explicit `commit()` calls in `modules/` were inspected:
- identity/platform/account_invite commits come immediately before raising (persisting a failed-login counter);
- `employee_import/service.py:632-633` and `attendance/face_service.py:256-262` re-apply `set_rls_company_id` after committing;
- the remaining import commits are terminal.

**Status: addressed.** No path was found that queries tenant data after a commit without restoring the GUC. Because the policy fails closed, a miss would return nothing rather than leak.

### 4.4 Other isolation surfaces
| Surface | Finding |
|---|---|
| Background tasks | `session_scope(company_id=...)` sets the GUC per task. `dispatch_per_company` fans out one task per company and logs a partial fan-out as ERROR (`core/celery_app.py`). |
| Storage | Private bucket (`mc anonymous set none`), presigned short-lived links (carried forward from the upload audits). |
| Redis keys | Rate-limit keys are not tenant-scoped (they are per IP, which is the problem in F-03). There is no tenant data cache in Redis. |
| Exports | Run through the same scoped services (attendance `summary.py`, `muster_export.py`). |

---

## 5. Sensitive data

| Data | Control (status) |
|---|---|
| PAN, Aadhaar, bank account, face data | AES-256-GCM field encryption with versioned keys (`core/crypto`). **Carried forward** from `DATA_01_*`; the 9 key-registry unit tests need a database and were **NOT RUN** here. |
| Bank advice with full account numbers | `PAYROLL.BANK_ADVICE_DOWNLOAD`, COMPANY_ADMIN only (engineering handbook 12; router `_BankAdviceScope`) |
| Face liveness | `face_liveness_engine` defaults to `"disabled"` (`settings.py:323`). A printed photo may pass face punch unless a company enables it. **F-21, P2.** |
| GPS | Location read once per punch (iOS usage string); geofence attempts retained 90 days (`settings.py:399`) |
| Logs | Tokens in public URLs are redacted at nginx (`infra/nginx/nginx.conf` `map $uri $hrms_log_uri`); the rate-limit log uses a subject hash, never the raw email |
| **Retention** | Only automation history and face data are purged on a schedule (`automation.run_retention`, `attendance.run_face_cleanup`). Sessions, refresh tokens, notifications, email log/outbox, idempotency records and audit rows grow forever. **F-16, P2** (also a DPDP data-minimisation issue). |
| **Privacy notice / consent / data-subject rights** | None: no `privacy` or `terms` route under `apps/web/src/app`. **F-02, P1** before real employees use it. |

### 5.1 Developer-machine exposure (Confirmed by directory listing only; contents not opened)
- **F-07 (P2).** `backups/hostinger-vps-20261104/` holds `hrms_prod.dump`, `hrms_prod_pre_deploy.dump`, `nginx_certs_systemd.tar.gz`, `opt_hrms_code.tar.gz` and `hirico.dump`, unencrypted (dir mode 700). Git-ignored, so not in the repo, but a lost laptop exposes them.
- **F-08 (P2).** Untracked `scripts/dev-vps-db.sh` (the user's work in progress) tunnels to the VPS Postgres as `root`, copies the VPS API's `PII_MASTER_KEY`, JWT secrets and mail-provider tokens into the local process, and makes the local app **write to the VPS database and send real email**. The script guards against migrations, keeps secrets out of files and keeps them from the web process. The risk is the workflow: a production PII key on a laptop, and a laptop process acting as the production app. If the VPS ever holds real customer data, this must stop or move to a read-only replica.
- A port note (P3): the tunnel uses local port 15432, the same port the CI migration job uses for its disposable database. `tests/isolation_guard.py` strict mode accepts only `hrms_qa_*` database names, so the tests would refuse the production database. This is a collision, not a live hazard.

---

## 6. Application security checks

| Check | Result |
|---|---|
| SQL injection | ORM throughout. Raw `text()` SQL found uses bound parameters (e.g. `set_config(..., :company_id, true)`); f-string SQL is limited to migrations and tests with constant identifiers. Sampled, not exhaustive. |
| CSRF | Access token is a bearer header (not a cookie). The refresh cookie is used only on the refresh endpoint (cookie attributes carried forward from SEC-06). |
| XSS / CSP | Nonce-based CSP set in `apps/web/src/middleware.ts:13-44`, with a CSP e2e suite in `e2e-csp/` (**not in CI**). |
| Security headers / HSTS | `core/security_headers.py` (HSTS trusts the proxy-resolved scheme). The nginx template in `docker-compose.prod.yml` adds no HSTS of its own. **The VPS host proxy config is not in the repo** (unknown). |
| CORS | Required non-empty in production (boot guard) |
| Uploads | Content-sniffed, size-capped, private storage (carried forward from `UPLOAD_BATCH_A/B/C`) |
| Dependencies | `pip-audit` and `npm audit --omit=dev --audit-level=high` are blocking in CI. Dependabot is active (PRs #82–#85). Not re-run here. |
| Secret scanning | gitleaks in CI, but the image is `zricethezav/gitleaks:latest`, unpinned (**F-28, P3**) |
| API docs exposure | `tests/security/test_api_docs_exposure.py` exists; `dev-vps-db.sh` notes there is no `/docs` page in staging mode |
| Audit logging | `AuditService` writes across modules; platform audit log; security events for token rejection, rate-limiting and lockout |

---

## 7. Limitations

- No dynamic testing (no requests to a running API, no fuzzing, no IDOR probing).
- RLS enforcement was not queried in any database. Coverage comes from migration text, and enforcement from CI's security tests.
- Upload validation, CSP and PII crypto were carried forward, not re-tested.
- VPS firewall, TLS, host nginx, SSH hardening and the real environment values are unknown.
