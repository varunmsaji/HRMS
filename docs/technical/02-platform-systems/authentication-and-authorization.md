# Authentication and Authorization

**Purpose:** teach how a person proves who they are, how the API decides what they may do, and where the frontend's checks stop and the backend's begin.
**Scope:** tenant users (email or employee-ID login), tokens, refresh rotation, lockout, rate limits, roles, permissions, data scope, company lifecycle gate, and the separate platform-admin identity. Company registration and invites are only touched on where they issue tokens.
**Prerequisites:** [System architecture §2](../01-overview/system-architecture.md#2-request-lifecycle-inside-the-api).
**Last verified:** 2026-12-08. Source read directly; **no test executed**.
**Related:** [Multi-tenancy](multi-tenancy.md) · [Handbook 12 Security](../../engineering-handbook/12-SECURITY-ARCHITECTURE.md) · `docs/security/Auth_Architecture.md`, `docs/architecture/RBAC_DATA_SCOPE_DECISIONS.md` (design docs, not re-verified here)

---

## 1. The model in one picture

```mermaid
flowchart TB
  subgraph Proof["Authentication: who are you?"]
    L[POST /v1/auth/login] --> T["access token JWT (15 min)<br/>+ refresh token (opaque, 30 days)<br/>in HttpOnly cookie"]
    T --> GU[get_current_user<br/>checks DB on EVERY request]
  end
  subgraph Perm["Authorization: what may you do?"]
    GU --> RP["require_permission('ATTENDANCE.VIEW')"]
    RP --> DS["DataScope<br/>SELF / REPORTEES / REPORTEE_TREE /<br/>BRANCH / ASSIGNED_BRANCHES / COMPANY"]
    DS --> SVC[Service filters rows to the scope]
  end
  GU --> RLS["Postgres RLS variable app.company_id<br/>(tenant wall)"]
```

Three separate layers protect data: (1) the token and per-request database checks say *who* and *which company*; (2) role permissions and data scope say *which actions and which rows*; (3) Postgres row-level security stops a query from crossing companies even if (2) has a bug (see [Multi-tenancy](multi-tenancy.md)).

## 2. Login

### 2.1 Endpoint and request

`POST /v1/auth/login` — `modules/identity/router.py:60` `login()`, calling `IdentityService.login` (`modules/identity/service.py:62`).

`LoginRequest` (`modules/identity/schemas.py:10`): `password` (1–128 chars, `PASSWORD_MAX_LENGTH`) plus **exactly one** identifier style, enforced by a model validator:

| Style | Fields | Notes |
|---|---|---|
| Email | `email` | Lower-cased before lookup (`service.py:~76`). |
| Employee ID | `company_code` (≤12) + `employee_code` (≤30) | Resolves via `IdentityRepository.find_employee_login`, which also fixes the company. |
| Optional | `company_id` | Chooses the company when the user has several memberships (email style). |

### 2.2 Step-by-step (what `IdentityService.login` does)

1. **Look up the user** by email or by company code + employee code. No user or no `password_hash` → log `unknown_account`, raise `InvalidCredentialsError("Invalid email or password")` (same message as a wrong password, so the response does not reveal whether the account exists).
2. **Lockout check:** if `user.locked_until` is in the future → `AccountLockedError`.
3. **Verify password** (`verify_password`, argon2). On failure: `increment_failed_login` (`core/db/repositories/identity.py:386`) adds 1 to `failed_login_count`; at **5 or more** failures it sets `locked_until = now + 15 minutes`. The service then **commits immediately** (`service.py:~103`) because the request session would otherwise roll back on the exception and erase the counter. A `security_event("account.locked")` is logged when the lock is active. Then `InvalidCredentialsError`.
4. **On success:** `reset_failed_login` (count → 0, `locked_until` → NULL).
5. **Status checks, after the password is confirmed** so they cannot be used to discover accounts: `user.status != "ACTIVE"` → same `InvalidCredentialsError`; `email_verified_at is None` → `EmailNotVerifiedError` (an intentionally *different* message, safe because the password was correct).
6. Choose the company (membership), check company status with `assert_can_sign_in` (blocked statuses only), then `issue_tokens_for(...)`. (Steps after line ~135 were skimmed, not fully read: **Inferred** from the helper calls seen.)

Rate limits on the route (`router.py:36-58`, built by `shared/rate_limit.py`, Redis counters): login 10 requests/60 s keyed separately by client IP and by identity; refresh 10/60 s per IP; password endpoints and e-mail verification 10/60 s in their own buckets. If Redis is down the limiter **fails closed** (`RateLimiterUnavailableError`, a 503-class error) rather than letting requests through (`rate_limit.py:119-122`).

### 2.3 What is issued: `issue_tokens_for` (`service.py:376`)

```python
# service.py:376-441, condensed
session_id = existing_session_id or (await repo.create_session(...)).id      # row in table `session`
raw_refresh = generate_refresh_token()                                        # secrets.token_urlsafe(48)
await repo.create_refresh_token(..., token_hash=hash_token(raw_refresh),      # SHA-256 hex stored, not the token
                                token_family_id=family_id, expires_at=now+30d)
employee_id = await self._resolve_employee_id(user_id=..., company_id=...)    # may be None (e.g. COMPANY_ADMIN with no Employee row)
access = create_access_token(user_id, company_id, session_id, employee_id)    # core/auth/jwt.py
await self._audit.record(..., action=audit_action, entity_type="session")
```

| Artefact | Form | Lifetime | Where it lives |
|---|---|---|---|
| **Access token** | JWT, HS256, signed with `jwt_access_secret`. Claims: `sub` (user id), `company_id`, `session_id`, `employee_id` (nullable), `iat`, `exp`, `type="access"` (`core/auth/jwt.py:26-34`). | `jwt_access_ttl_minutes` = **15** | Client only. Web: `localStorage["hrms.session"]`. Mobile: secure storage. |
| **Refresh token** | Opaque random string. Only its SHA-256 is stored (`refresh_token.token_hash`). Belongs to a `token_family_id` and a `session`. | `jwt_refresh_ttl_days` = **30** | Browser: HttpOnly cookie `hrms_refresh`, `Path=/v1/auth`, `SameSite=Lax`, `Secure` when the request is HTTPS (`core/auth/refresh_cookie.py`). The JSON body no longer carries it: `to_public_token_response` (`schemas.py:95`) copies only access token, type, expiry, company and companies. |
| **Session** | Row in table `session` (user, company, IP, user agent, `expires_at`, `revoked_at`). | 30 days | Database. Revoking it kills the access token too (§3). |

The `employee_id` claim links the login to the person's employment record; many "my own data" features read it from the token.

## 3. Using the access token: `get_current_user`

`core/auth/dependencies.py:19-79`. Every authenticated route depends on it, directly or through `require_permission`.

1. Missing bearer token → `UnauthorizedError` (401).
2. `decode_access_token`: signature + expiry + `type == "access"`, else `InvalidTokenError`.
3. Parse `sub`, `company_id`, `session_id` as UUIDs (a validly signed token with bad claims is a 401 plus a `malformed_claims` security event, not a 500).
4. **`set_rls_company_id(session, company_id)`** — sets the tenant for the database *before* the first tenant-table read, because the membership table is force-RLS.
5. Load the user: missing, `status != "ACTIVE"` or `deleted_at` set → 401.
6. Load the `session` row: missing or `revoked_at` set → 401.
7. Load the `user_company` membership for `(user, company)`: missing or not `ACTIVE` → 401.
8. Load the company; `assert_request_allowed(company.status, method, path)` (§5).
9. Return `AuthenticatedUser(user_id, company_id, session_id, employee_id)` (`core/auth/types.py`, a frozen dataclass).

Why the extra database work on every request instead of trusting the JWT: a comment in the code states it — logout, deactivation, membership removal and company suspension must take effect on the *next* request, not when the 15-minute token expires. Each rejection emits a `security_event("access_token.rejected", reason=...)`.

The tenant comes from the **signed claim**, never from a header. `X-Company-Id`, if sent, is only compared: `get_tenant_context` (`core/tenancy/dependencies.py:26`) returns 404 `NotFoundError` if it names a different company (a mismatch is not revealed as 403 on purpose, and the supplied value is not logged).

## 4. Refresh, rotation and reuse detection

`POST /v1/auth/token/refresh` → `IdentityService.refresh` (`service.py:213`). The raw token comes from the request body (`RefreshRequest`, kept for non-browser callers and tests) or the `hrms_refresh` cookie.

```mermaid
flowchart TD
  A[Present refresh token] --> B{hash found?}
  B -- no --> X1[401 unknown_token]
  B -- yes --> C{already revoked?}
  C -- yes --> R[revoke WHOLE family, REUSE_DETECTED, 401]
  C -- no --> D{expired?}
  D -- yes --> X2[401 expired]
  D -- no --> E{session not revoked,<br/>user ACTIVE,<br/>membership exists?}
  E -- no --> X3[401]
  E -- yes --> F[assert_can_sign_in on company]
  F --> G{rotate_refresh_token succeeds?<br/>atomic}
  G -- no, someone else rotated it --> R
  G -- yes --> H[issue_tokens_for: new refresh token, same family and session,<br/>new access token]
```

Facts, all from `service.py:213-283`:

- Every use **rotates** the token (old one marked revoked, a new one issued in the same `token_family_id`, same `session_id`).
- Presenting an already-revoked token is treated as theft: `_revoke_family_on_reuse` revokes the entire family with reason `REUSE_DETECTED`, commits before raising (so the revocation persists), and logs `security.refresh_token_reuse_detected`.
- The race case is handled: if `rotate_refresh_token` returns false (another request got there first), that is also treated as reuse.
- The web client therefore serialises refresh calls: in-page single-flight (`refreshInFlight`) plus a cross-tab Web Locks lock named `hrms-session-refresh` (`apps/web/src/lib/api/client.ts:202-262`), because two tabs sending the same cookie at once would look like reuse.

**Logout** (`POST /v1/auth/logout`, 204): revokes the `session` row and its refresh tokens with reason `LOGOUT` (`service.py:314-316`), so the existing access token stops working on its next use.
**Password reset** revokes *all* of the user's sessions (`reset_password`, `service.py:493+`, SEC-07).

## 5. Company lifecycle gate

`core/auth/company_access.py`. One function set shared by sign-in, refresh and every request:

| Company status | Sign in / refresh | Reads (GET/HEAD/OPTIONS) | Writes |
|---|---|---|---|
| `TRIAL`, `ACTIVE` | yes | yes | yes |
| `PENDING_APPROVAL`, `SUSPENDED` | yes | yes | **No**, except paths starting `/v1/auth/` (so users can still sign out and refresh) |
| `REJECTED`, `TERMINATED` | **no** | **no** | **no** |

Each refused case raises its own error class (`core/errors/company.py`). The web app shows a banner (`components/layout/company-status-banner.tsx`) — not read in detail.

## 6. Platform console authentication

A different identity system for the SaaS operator, in `modules/platform/security.py` (**uncommitted modifications on 2026-12-08**; this section describes the working tree and may change).

- Separate tables: `platform_admin`, `platform_session` (no RLS, no company).
- Token: HS256 JWT with `type="platform"`, `aud="platform"`, signed with the **same** `jwt_access_secret` as tenant tokens (`security.py:42-53`). The two cannot be confused because tenant decoding requires `type == "access"` and platform decoding requires `type == "platform"` and the audience. **Inferred as safe from reading both decoders**, not tested.
- `get_current_platform_admin` checks the admin is `ACTIVE`, then that the `platform_session` row matches the admin, is not revoked and has not expired. The **role is read from the database row, not the token**, so demotion is immediate (comment at `security.py:~105`).
- `require_super_admin` restricts routes to role `SUPER_ADMIN`. A role column and migration `20261208090000_platform_admin_role.py` are part of the uncommitted work; their full behaviour is documented when the platform feature page is written.

## 7. Authorization: permissions and data scope

### 7.1 Data model

Tables (`core/db/models/identity.py`): `permission` (global catalogue: `code`, domain, description), `role` (per company, `company_id` nullable, `code`, `is_system`), `role_permission` (role ↔ permission, with a `data_scope` string), `user_role` (links a `user_company` membership to a role), `user_branch_access` (admin-assigned branches for a user).

Permission codes are strings like `ATTENDANCE.VIEW`, `EMPLOYEE.VIEW`, `SETTINGS.ROLE.MANAGE`, defined as constants in each module's `permissions.py` together with a list used at registration. They are **inserted into the global `permission` table and granted to roles when a company registers** (`OrganisationService.register_company`, `organisation/service.py:317` onward), so adding a new permission code needs a migration or backfill for existing companies (see the migrations named `approval_authority_backfill`, `leave_cancel_after_start` that mention `COMPANY_ADMIN`; to be examined in the feature guide).

### 7.2 Enforcing a permission on a route

```python
# core/rbac/dependencies.py:48-55
def require_permission(code: str):
    async def dependency(user = Depends(get_current_user), rbac = Depends(get_rbac_service)) -> DataScope:
        return await _check_permission(code, user, rbac)
    return dependency
```

A route declares `scope: Annotated[DataScope, Depends(require_permission(ATTENDANCE_VIEW))]`. `_check_permission` makes **one query** (`resolve_data_scope`): if it returns no scope levels the permission is not held, so it logs `authorization.denied` (INFO, "a UI probing is routine") and raises `PermissionDeniedError(code="PERMISSION_DENIED")` (403). Otherwise it returns the `DataScope` to the handler. A test, `tests/integration/test_route_authorization_matrix.py`, exists to check route protection; it was **not run** and not read.

### 7.3 Data scope

`DataScopeLevel` (`core/rbac/types.py:6`): `SELF`, `REPORTEES`, `REPORTEE_TREE`, `BRANCH`, `ASSIGNED_BRANCHES`, `COMPANY`.

A `DataScope` carries a set of levels (never concrete employee IDs, because `core` cannot import module data), the live `branch_ids`, and a flag `company_grant_restricted`. **Empty levels fails closed**: it never means "everything" (docstring `types.py:35-44`). The consuming module turns levels into visible employees (the code comment names `EmployeeService.resolve_visible_employee_ids`).

`RbacService.resolve_data_scope` (`core/rbac/service.py:172`):

- For permissions **not** starting with `EMPLOYEE.`, `ATTENDANCE.`, `LEAVE.`, `ONBOARDING.` (`BRANCH_SCOPED_PERMISSION_PREFIXES`), the scope is simply the distinct `data_scope` values of the user's roles for that code. Payroll, settings and organisation codes are therefore **not** branch-narrowed (comment: payroll is deferred to a later change).
- For the four prefixes above: if none of the grants comes from `HR_ADMIN` or `BRANCH_MANAGER` with scope `COMPANY` or `BRANCH`, return the grants as-is. Otherwise:
  - If the user also holds `COMPANY_ADMIN`, return the grants unchanged (company-wide wins).
  - Else every `HR_ADMIN`/`BRANCH_MANAGER` `COMPANY`/`BRANCH` grant becomes `ASSIGNED_BRANCHES`, and `branch_ids` is loaded from `user_branch_access` (live, non-deleted rows). Whether each branch is itself still active is checked by the consuming module (`core` doesn't know the branch table). An HR_ADMIN's narrowed `COMPANY` grant sets `company_grant_restricted = True`, which lets HR-stage approvals accept the caller for employees in those branches.
  - A user with no `user_branch_access` rows gets `ASSIGNED_BRANCHES` with an empty `branch_ids`: sees nobody (fails closed).
- `DataScope.union` combines scopes for routes that accept either of two permissions, preserving `branch_ids` (building the union by hand would drop them, per the docstring).

### 7.4 Default roles and what they hold

Created per company in `register_company`; all `is_system=True`. Only verified portions are listed; the complete grant matrix will come from the Phase 4 feature pages.

| Role | Verified grants |
|---|---|
| `COMPANY_ADMIN` | Organisation, branch, department, designation, grade, shift management, dashboard view, employee view, all permission codes from the module lists iterated at registration (employee, attendance, leave, payroll, ...) at company scope. Assigned to the registering user. |
| `HR_ADMIN` | `EMPLOYEE.*` codes, attendance and leave approvals and company-wide attendance read, leave administration, payroll setup and run preparation (not `PAYROLL.RUN_APPROVE`, per comment). |
| `BRANCH_MANAGER` | `EMPLOYEE.VIEW_ALL`, `ATTENDANCE.VIEW` at `BRANCH` scope. Intentionally no approve permissions (see comment at `organisation/service.py:262-273`). |
| `REPORTING_MANAGER`, `EMPLOYEE` | Role rows exist; grants not yet read. |

"Approver" checks are **not** purely permission-based: the code comment says the manager stage of regularization/overtime/leave approval requires an exact identity match with the resolved approver (manager or department head), and the HR stage requires `COMPANY` scope. A permission alone does not let someone approve another person's request. Details in the approval-workflow pages (Phase 4–5).

## 8. Frontend checks versus backend enforcement

| | Frontend | Backend |
|---|---|---|
| Source of permission list | `GET /v1/auth/me` returns `permissions` (all codes of the user's roles, sorted), plus `company_timezone`, `company_status`, `employee_id` (`service.py:332-352`) | `require_permission` queries the database on each request |
| Use | `usePermissions()` (`apps/web/src/lib/auth/use-permissions.ts`): `can(code)` / `canAny(codes)` to show or hide buttons and menu entries. The hook's own comment: it "never blocks a request itself". | Raises 403 `PERMISSION_DENIED`; applies data scope |
| Data scope | Not known to the UI | Applied by services |
| If they disagree | UI may show an action that 403s, or hide one the user could do | The backend answer wins |

Because the UI list is a snapshot loaded from `/auth/me`, a role change does not alter the UI until it reloads, while the backend sees the change immediately. Handle a 403 wherever a request is made. The web `AuthProvider` (`lib/auth/auth-context.tsx`) and mobile `permissions.dart` mirror this; not read in detail yet.

## 9. Passwords

`core/auth/passwords.py`: hashed with argon2 (library defaults). `is_password_strong_enough`: 8–128 characters, at least one letter and one digit, and not in a common-password blocklist (`core/auth/common_passwords.py`). No forced rotation or special-character rule (stated as intentional, citing NIST 800-63B). Where this check is applied (registration, reset, invite accept) was not traced.

## 10. Code navigation

| File | Responsibility | Look here when |
|---|---|---|
| `apps/api/src/hrms/modules/identity/router.py` | Auth endpoints and rate-limit buckets | Changing endpoints or limits |
| `.../identity/service.py` | `login`, `refresh`, `logout`, `issue_tokens_for`, reset/verify flows | Login/refresh behaviour, lockout |
| `.../identity/schemas.py` | `LoginRequest`, token and `/me` payloads | Request shape, what the client receives |
| `apps/api/src/hrms/core/auth/dependencies.py` | `get_current_user` | A valid-looking token gets 401 |
| `.../core/auth/jwt.py`, `tokens.py`, `passwords.py`, `refresh_cookie.py`, `company_access.py` | Token/cookie/password/company gate helpers | — |
| `.../core/db/repositories/identity.py` | Auth SQL, `increment_failed_login` | Lockout rules (threshold 5 / 15 min live here, not in settings) |
| `.../core/db/models/identity.py` | `Company`, `User`, `UserCompany`, `Role`, `Permission`, `RolePermission`, `UserRole`, `UserBranchAccess`, `Session`, `RefreshToken`, reset/verify tokens | Schema questions |
| `.../core/rbac/service.py`, `types.py`, `dependencies.py` | Permission and data-scope resolution | 403s, wrong rows visible |
| `.../core/tenancy/dependencies.py` | `get_tenant_context` header check | 404 on valid requests with a stale `X-Company-Id` |
| `.../modules/platform/security.py` | Platform tokens and super-admin gate | Operator console auth (uncommitted) |
| `apps/web/src/lib/api/client.ts`, `lib/auth/*` | Token storage, refresh queue, permission hook | Web 401 loops, hidden buttons |
| `apps/mobile/lib/core/api/api_client.dart`, `core/auth/*` | Mobile equivalents | Not yet read |

## 11. Known limitations, risks and unverified areas

- **Access token in `localStorage` (web).** Readable by any script on the page; mitigated by a 15-minute lifetime and a strict CSP with nonces (`middleware.ts`), but an XSS bug could still steal it. The refresh token is not exposed (HttpOnly cookie). Verified from `token-storage.ts` and `refresh_cookie.py`.
- **Lockout configuration is hard-coded** (5 attempts, 15 minutes) in the repository, not in `Settings` (`identity.py:391-392` of the repository file).
- **Lockout is per user**, so a deliberate attacker can lock a known user out repeatedly (inherent to the design; the per-IP/identity rate limit slows it).
- **Role/permission names in registration vs. migrations:** adding a permission needs a way to grant it to existing companies; the mechanism used historically (backfill migrations) was only spotted by file name.
- `jwt_refresh_secret` appears unused (README drift D2).
- Not read yet: registration (`/companies/register`), invite acceptance token issuance, `AuthProvider`, mobile auth, the `me` consumers, and `tests/integration/auth/*`, `tests/security/*` (named, **not executed**).
