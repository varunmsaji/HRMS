# 31 — Platform console

The operator who approves and suspends tenant companies is not a user inside any tenant. `platform_admin`, `platform_session`, and `platform_audit_log` have no row-level security (doc 26). A tenant access token cannot call these routes, and a platform token cannot call tenant routes.

## 1. A different login

`POST` login looks up the username. Unknown and disabled are the same invalid-credentials error. Five bad passwords lock the account for 15 minutes. The failed-count is committed before the error is raised, or the request rollback would erase the lockout.

The JWT is HS256, same secret as tenant access tokens, with `type: "platform"` and `aud: "platform"`. `decode_access_token` rejects that type. Every request reloads the admin (must be `ACTIVE`) and the session row (not revoked, not expired). Logout revokes the session, so the token dies immediately. TTL is `platform_access_ttl_minutes`.

You cannot disable yourself. You cannot disable the last active platform admin. Disabling someone revokes their sessions. Resetting someone else's password revokes their sessions and clears their lock. Resetting your own does not sign you out.

## 2. Company lifecycle

Compare-and-set on `company.status`. A concurrent change returns 409, not a silent overwrite.

| Action | From | To |
|---|---|---|
| approve | `PENDING_APPROVAL`, `REJECTED` | `TRIAL`, and `trial_ends_at` becomes now + 14 days |
| reject | `PENDING_APPROVAL` | `REJECTED` |
| suspend | `TRIAL`, `ACTIVE` | `SUSPENDED` |
| reactivate | `SUSPENDED` | `TRIAL` if the trial clock is still in the future, otherwise `ACTIVE` |
| terminate | any of the above | `TERMINATED`, and `retention_until` is set from `terminated_company_retention_days` |

Terminate requires the operator to type the company name. Suspended companies already refuse ordinary profile writes (doc 29).

Sessions of the company's users are **not** revoked. Login, refresh, and `get_current_user` read company status on every request, so a rejected or terminated company is locked out at once with a specific error, and a later approve does not force everyone to sign in again.

The write is recorded twice: `platform_audit_log` (who the operator was) and the tenant `audit_log` (after `set_rls_company_id`, actor user null). Then the transaction commits. Only then is a status email sent to the registering admin. A send failure is logged and does not undo the status. That is the opposite of the outbox: here a crash after commit can lose the email, and an email is never sent for a change that rolled back.

Subscription patch can change plan, extend trial by 1–365 days, or set a seat-limit override (explicit null clears it). No live subscription is a conflict. Unlocking the company admin clears `failed_login_count` and `locked_until` on the user who created the company.

## 3. What the operator can see

The dashboard is counts by status, 30 days of registrations, the oldest pending company, trials ending within 7 days, retention due within 30 days, and locked company admins. Email log and application log files are read-only and platform-authenticated. Log lines are what was stored, already redacted. Opening the log viewer writes `security.platform.logs_viewed`.

## 4. What to say if asked

* Platform auth is a second principal, not a role inside RBAC.
* Status changes are compare-and-set, dual-audited, and committed before a best-effort email.
* Lockout of a tenant is status checks on each request, not mass session deletion.
* These tables are visible to the database owner and to `hrms_app` without a tenant policy. The application must not expose them on tenant routes.
