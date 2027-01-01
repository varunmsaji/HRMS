# Platform console (super admin) — operating guide

A platform super admin approves new companies and manages their lifecycle. Design rationale:
`docs/design/SUPER_ADMIN_PLATFORM_CONSOLE_PLAN.md`. Errors: `docs/development/API_ERROR_CONTRACT.md`.

## Company lifecycle

```
register ─► PENDING_APPROVAL ─approve─► TRIAL ─activate─► ACTIVE ─suspend─► SUSPENDED ─reactivate─► TRIAL/ACTIVE
                 │ reject                                       any non-terminal ─terminate─► TERMINATED
                 ▼
             REJECTED ─approve─► TRIAL
```

| Status | Sign in | Reads | Writes |
| --- | --- | --- | --- |
| `PENDING_APPROVAL` | yes | yes | **no** — 403 `COMPANY_PENDING_APPROVAL` |
| `TRIAL`, `ACTIVE` | yes | yes | yes |
| `SUSPENDED` | yes | yes | **no** — 403 `COMPANY_SUSPENDED` |
| `REJECTED` | no | no | no — 403 `COMPANY_REJECTED` |
| `TERMINATED` | no | no | no — 403 `COMPANY_TERMINATED`; data retained until `retention_until` |

Enforced in `core/auth/company_access.py`, evaluated on **every** request (`get_current_user`), on
sign-in and on token refresh — a status change takes effect on the user's next request, not when
their token expires. `/v1/auth/*` writes (sign-out, refresh) stay allowed in read-only mode.
Public onboarding links (403 `ONBOARDING_UNAVAILABLE`) and account invitation links (403
`ACCOUNT_INVITE_UNAVAILABLE`) are refused, reads included, unless the company is `TRIAL` or `ACTIVE`;
they work again after reactivation, if they have not expired by then.
Scheduled jobs already skip companies that are not `TRIAL`/`ACTIVE`.
The trial clock (14 days) starts at **approval**. `reactivate` returns to `TRIAL` if the trial has
not ended, otherwise `ACTIVE`. `activate` ends the trial and makes the company `ACTIVE`; there is no
way back to a trial, and the company can no longer change its currency.
**Nothing is restricted when a trial ends** (decided 31 December 2026): the company keeps full access
and the console shows it as "Trial ended" until a platform admin makes it active, extends the trial or
suspends it. `reject` / `suspend` / `terminate` require a reason (shown to the
company, kept in the audit log); `terminate` also requires typing the company name.

## Creating a super admin

There is no public endpoint. On the server:

```bash
cd apps/api
uv run python scripts/create_platform_admin.py --username admin --password '<password>'
uv run python scripts/create_platform_admin.py --username admin --password '<new>' --reset   # reset / unlock
```

Usernames are 3–64 chars of `a-z 0-9 . _ -`. The script does not enforce the tenant password policy:
use a strong password anywhere that is not a developer machine. **MFA is not implemented** (deferred);
until it is, restrict `/v1/platform` and `/platform` at the reverse proxy (IP allow-list / VPN).

## Using it

- Web (`/platform`): **Dashboard** (KPIs, 30-day registrations chart, companies by status, approval
  queue with inline Approve/Reject, ended trials with Make active/Suspend, trials ending ≤ 7 days, terminated companies whose retention ends
  within 30 days, recent activity) · **Companies** (filter by status, search, pagination) · company
  detail (lifecycle actions with reasons, plan change, seat override, trial extension, unlock admin,
  resend verification email, per-company history) · **Platform admins** (list, add, disable/enable,
  reset password) · **Audit log** (filter by action) · **Emails** (super admin only: every attempt with
  its company, and **Send again** for a failed one).
- **Failed emails.** The dashboard warns a super admin about emails from the last 7 days whose newest
  attempt failed and that the outbox is not still retrying. *Send again* queues the stored copy; a
  password reset or address verification gets a fresh link instead. The log never stores a working
  link, so a failed **invitation** cannot be sent from here: the company sends a new one. An email is
  recognised by recipient, type and subject (`platform/email_log_service.py`). "Accepted" still
  does not mean delivered: bounces are not tracked. Password reset emails belong to no company.
- API (platform token only): `POST /v1/platform/auth/login`, `GET /dashboard`, `GET /companies`,
  `GET /companies/{id}`, `POST /companies/{id}/{approve|reject|activate|suspend|reactivate|terminate}`,
  `PATCH /companies/{id}/subscription` (`plan_code`, `extend_trial_days`, `seat_limit_override`),
  `POST /companies/{id}/admin/unlock`, `POST /companies/{id}/admin/resend-verification`,
  `GET /plans`, `GET|POST /admins`, `POST /admins/{id}/{disable|enable|reset-password}`, `GET /audit-log`,
  `GET /emails`, `GET /emails/{id}`, `POST /emails/{id}/resend`.
  Disabling or resetting another admin signs them out at once; you cannot disable yourself or the
  last active admin.
- Platform tokens: JWT `type=platform`, `aud=platform`, 30 min (`PLATFORM_ACCESS_TTL_MINUTES`), not
  refreshable, backed by a revocable `platform_session`. Tenant tokens are rejected on `/v1/platform`
  and platform tokens on every tenant route (tested).

## Settings

| Setting | Default | Meaning |
| --- | --- | --- |
| `COMPANY_APPROVAL_REQUIRED` | `true` | New registrations start `PENDING_APPROVAL`; `false` → straight into `TRIAL` (old behaviour). |
| `PLATFORM_ACCESS_TTL_MINUTES` | `30` | Platform token lifetime. |
| `TERMINATED_COMPANY_RETENTION_DAYS` | `90` | Sets `company.retention_until` on terminate. |

Migration `20261019090000` adds the statuses/columns and the `platform_admin`, `platform_session`,
`platform_audit_log` tables. Existing companies are untouched.

## Audit

Every platform action writes `platform_audit_log` (actor, action, company, reason, before/after
status, IP, request id). It is append-only: a trigger rejects UPDATE/DELETE for every role, and the
runtime role has no UPDATE/DELETE/TRUNCATE grant. The Audit log page and a company's history show what
changed: the old and new plan, seat limit and trial end (entries written by older versions have only
the new trial end). The affected platform admin and the type of a resent email are sent to a super admin
only. The company's own `audit_log` also gets a
`COMPANY_STATUS_CHANGED_BY_PLATFORM` row. Logs: `security.platform.*` events. Company admins get a
best-effort email on approve/reject/activate/suspend/reactivate/terminate (a failed email never undoes the change).

## Deviations from the plan, and known gaps

- **No separate `hrms_platform` database role.** The platform API uses the normal app role. RLS is not
  bypassed: for the RLS tables it needs (subscription, employee/user counts) the transaction is scoped
  to the one company being viewed. The platform tables are only reachable from `/v1/platform` code.
  A dedicated least-privilege role remains a hardening option.
- **No session revocation on reject/terminate.** Unnecessary — the per-request gate blocks everything
  at once and gives users the specific `COMPANY_*` message; it also keeps reject → approve reversible.
- **Not built:** MFA; forced password reset for a company admin (only *unlock*); retention **purge**
  (nothing deletes terminated data — `retention_until` is recorded for a future, deliberate job);
  email to platform admins about new registrations (platform admins have no email address — check the
  *awaiting approval* queue); per-plan feature gating beyond what subscription already does.
- Tests that call the tenant API from non-platform suites run with `COMPANY_APPROVAL_REQUIRED=false`
  (set in `tests/conftest.py`); the platform suite turns it on.
