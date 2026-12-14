# 03 — Architecture and Dependency Map

**Commit:** `325f11a` · **Date:** 2026-12-13

## 1. Runtime architecture

```
                 ┌────────────── Browser (Next.js app, CSP nonce) ──────────────┐
                 │   access token in memory · refresh in HttpOnly cookie        │
                 └───────────────┬──────────────────────────────────────────────┘
 Flutter app ────────────────────┤  HTTPS (host nginx on VPS — config NOT in repo)
 (Dio + cookie jar file,         │
  secure storage, FCM*)          ▼
                     ┌───────────────────────────┐        ┌───────────────────┐
                     │ api  (gunicorn ×2 uvicorn)│◄──────►│ redis (AOF)       │ rate limits, broker,
                     │ FastAPI · 439 routes      │        │                   │ results (db 0 / 15 test)
                     │ Tenancy → Auth → RBAC     │        └─────────▲─────────┘
                     └─────┬───────────┬─────────┘                  │
            SET LOCAL       │           │ S3 API                     │
            app.company_id  ▼           ▼                            │
                     ┌───────────┐  ┌──────────┐     ┌───────────────┴──────┐
                     │ postgres  │  │ minio    │     │ worker (celery ×2)   │
                     │ 16, RLS   │  │ (silo)   │◄────│ beat (single, /tmp)  │
                     │ hrms_app  │  └──────────┘     └──────────────────────┘
                     └───────────┘        ▲  optional: compreface-* (face net)
  * FCM not configured (no google-services.json)
```

## 2. Request pipeline (API)

`ProxyHeadersMiddleware` (trusted proxies only) → security headers → request context (request id, trace) → tenancy middleware → route → `get_current_user` (decode JWT, set GUC, user/session/membership/company checks) → `require_permission(code)` → `RbacService.resolve_data_scope` → service → repository → Postgres (RLS) → commit → post-commit hooks (outbox and notification dispatch) → error handlers (envelope with `request_id` and a `reference` on 5xx).

## 3. Module dependency rules

- `import-linter` contract "Modules depend on shared and core only": **KEPT** (run in this audit).
- Cross-module calls happen through service classes imported lazily inside functions (e.g. payroll → `EmployeeService`, `AttendancePeriodService`, `OrganisationService`), which keeps the contract satisfied while modules still use each other at runtime.

### Cross-module business dependencies

```
organisation ──► employee ──► attendance ──► payroll
      │              │            ▲   │          ▲
      │              ▼            │   ▼          │
      └────────► leave ───────────┘ (period open check, leave-on-day)
employee ──► notification ◄── leave / attendance (approvals)
automation ──► reads attendance / leave / employee, writes notifications only
onboarding ──► employee (activation), email outbox
platform ──► company / user (cross-tenant, super-admin only)
```

| Producer → Consumer | Contract | Evidence |
|---|---|---|
| attendance period (closed, version) → payroll | `closed_period_for_month` required to lock inputs | `payroll/service.py:2924-2953` |
| payroll finalised → attendance | period reopen refused (Decision 15) | `payroll/service.py` `has_finalised_run_for_period` |
| leave → attendance | leave changes need an open period; take a shared period-close lock | `leave/service.py:3484`; lock ordering in handbook 06 |
| employee manager change → leave/attendance approvals | impact preview plus re-routing token | `employee/service.py:2455-2490` |
| attendance policy publish → attendance days | recalculates unlocked days | settings audit F-04 (carried forward) |

## 4. Documented versus actual differences

| Documented | Actual |
|---|---|
| `scripts/sql/002_row_level_security.sql` header: "add a new block here whenever a migration adds a table" | Not run by any migration; RLS lives inline in migrations (`20260813170000_shift_rules.py:16-18`) |
| `docker-compose.prod.yml` with nginx and certbot | VPS runs `docker-compose.vps.yml` without them; the host proxy is outside the repo |
| Alertmanager config | The only receiver is a local test stub (`alertmanager.yml:5-8`) |
| CI step "Unit tests (no database)" | `tests/unit/core/test_crypto_keys.py` needs a database (F-33) |
| Engineering handbook: HR branch scope for "HR" | Payroll excluded from branch narrowing (F-09) |
| 21 Nov review: "tracked stray files mavericks-kit.zip, shirt.png, shorts.png, pending task.md" | Removed; `landing-page-code.md` and `work done/` remain |

## 5. External dependency versions (key)
See `00` §3. Notable risks:
- Node 20 end of life (F-18).
- Unpinned `gitleaks:latest` (F-28).
- Lower-bound-only Python pins in `pyproject.toml` (mitigated by `uv.lock --frozen` in Docker).
- Flutter pinned 3.29.2 in CI. The local SDK version was not compared.
