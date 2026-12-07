# 20 — Structured Learning Roadmap

Goal: from "can operate it" to "can maintain, debug and extend it independently". Ordered by **dependency and importance**, not folder order. Estimated effort assumes someone comfortable with basic programming; adjust freely. Every stage ends with a **completion checklist** — don't advance until you can tick it without peeking.

```mermaid
flowchart LR
  S1[1 Fundamentals] --> S2[2 Stack] --> S3[3 Architecture] --> S4[4 Programming core]
  S4 --> S6[6 Backend]
  S4 --> S5[5 Frontend]
  S6 --> S7[7 Database]
  S7 --> S8[8 Advanced modules]
  S6 --> S9[9 Security]
  S8 --> S10[10 DevOps]
  S9 --> S10
  S10 --> S11[11 Testing]
  S11 --> S12[12 Independent implementation]
  S5 --> S12
```

## Stage 1 — Application fundamentals (≈½ day)
* **Learn:** what HR/attendance/leave/payroll mean in India (shift, grace, LOP, PF/ESI/PT, TDS).
* **Read:** handbook 00, 01; `docs/business-rules/README.md`, `ATTENDANCE_V1_DAY_IN_THE_LIFE.md`; `documents/ATTENDANCE_ENGINE_GUIDE.md`.
* **Do:** click through the running app as COMPANY_ADMIN, HR_ADMIN, EMPLOYEE (demo seed); register a company; punch in; apply for leave.
* **Questions:** Who approves a leave? What is LOP? What is a regularization? Why does a pay run need a closed attendance period?
* **Checklist:** ☐ list roles and their reach ☐ draw the user journey from memory ☐ explain "paid + LOP = 1 day".

## Stage 2 — Technology stack (≈1 day)
* **Read:** doc 02; `apps/api/pyproject.toml`, `apps/web/package.json`, `apps/mobile/pubspec.yaml`, `docker-compose.yml`.
* **Do:** start the dev stack; open `/docs`; run `psql` via the compose container; open MinIO console (:9001).
* **Questions:** What does each container do? What are ports 5433/6380 for? Why is OpenAPI off in production?
* **Checklist:** ☐ start/stop dev stack ☐ identify each technology's role in one sentence ☐ locate where it appears in the repo.

## Stage 3 — Architecture (≈1 day)
* **Read:** docs 03, 04, 22; `docs/adr/0001, 0002, 0010`; `hrms/app.py` end to end.
* **Do:** put a breakpoint/`print` in `get_current_user`; trace `GET /v1/auth/me` from nginx-less dev to DB.
* **Questions:** Order of middleware? Where is the tenant set? Why 404 for foreign ids?
* **Checklist:** ☐ redraw the request pipeline ☐ explain three layers of tenant protection ☐ explain refresh-token rotation.

## Stage 4 — Programming fundamentals as used here (≈2–3 days)
* **Read:** doc 09 (A, B); Python docs for `asyncio`, `contextvars`, `dataclasses`, `typing.Protocol`.
* **Source to study (in order):** `core/tenancy/context.py` → `core/db/session.py` → `core/db/post_commit.py` → `core/errors/base.py` → `core/observability/operations.py::logged_operation` → `shared/rate_limit.py`.
* **Exercises:** doc 09 §F 1–4.
* **Checklist:** ☐ explain `await`, `yield` dependency, `ContextVar` ☐ write a decorator with `functools.wraps` ☐ explain frozen dataclasses' purpose.

## Stage 5 — Frontend (≈3 days; can run parallel to 6)
* **Read:** doc 05; React docs (hooks, context, effects); Next.js App Router, middleware; Flutter/Riverpod basics for mobile.
* **Source (web):** `lib/api/client.ts` → `lib/auth/*` → `middleware.ts` + `lib/security/csp.ts` → `lib/leave-type/*` → `app/app/leave-types/page.tsx` → `components/leave-type/leave-type-form.tsx`.
* **Source (mobile):** `main.dart` → `core/api/api_client.dart` → `core/router/app_router.dart` → `features/attendance/state/punch_controller.dart` → `features/attendance/presentation/attendance_self_screen.dart`.
* **Exercises:** doc 05 practice; add a column to the leave-type table end to end.
* **Checklist:** ☐ explain refresh flow + Web Lock ☐ explain why pages render per request ☐ add a validated field and test it ☐ locate mobile's `X-Company-Id` header.

## Stage 6 — Backend (≈1 week)
* **Read:** doc 06, doc 08 (skim), doc 18 §3–4, 6; `docs/architecture/02_Module_Standard.md`, `FastAPI_Development_Standards.md`.
* **Source:** `identity/{router,service}.py` → `core/auth/dependencies.py` → `core/rbac/*` → one small module fully (`modules/notification` or `employee_import`) → `core/idempotency.py` → `core/celery_app.py` + `core/task_policy.py`.
* **Exercises:** add a read-only endpoint (§18.3) with permission, schema, test; add a Celery task with classification.
* **Checklist:** ☐ trace any route to SQL ☐ add an endpoint with tests, ruff/mypy/import-linter green ☐ explain `get_session` commit/rollback and `post_commit` ☐ explain idempotency lifecycle.

## Stage 7 — Database (≈3–4 days)
* **Read:** doc 07, 07b; PostgreSQL docs: RLS, indexes (partial/GIN), exclusion constraints, advisory locks, `EXPLAIN`.
* **Source:** `infra/docker/postgres/init/*`, 5–6 migrations spanning styles (`init_schema`, `employee_foundation`, `payroll_pay_run`, `default_roles_backfill`, `company_login_code`), `core/db/locks.py`.
* **Exercises:** run the RLS catalog queries; write a migration for a toy table with RLS and prove isolation as `hrms_app`.
* **Checklist:** ☐ explain ENABLE vs FORCE RLS ☐ explain the two DB roles ☐ read an `EXPLAIN` of a tenant query ☐ write an idempotent migration.

## Stage 8 — Advanced modules (≈2 weeks)
* **Read:** doc 10, 11; `docs/business-rules/attendance/*`, `docs/modules/payroll/00_PAYROLL_IMPLEMENTATION_PLAN.md`, `docs/architecture/WORKFORCE_ATTENDANCE_ARCHITECTURE.md`.
* **Source order — attendance:** `calculation.py` docstring + `ENGINE_VERSION` log → `resolution.py` → `day_classification.py` → `shift_window.py` → `evaluate_day` → `_evaluate_fixed_or_flex` → `service.py::record_punch_outcome` → `recalc.py` → `tasks.py`. **Payroll:** `engine.py` → `statutory.py` → `income_tax.py` → `service.py` (state machine). **Leave:** `leave/service.py` (start with `year.py`, `approval_chain.py`), then ledger tests. **Face:** `face_service.py::punch_self`.
* **Exercises:** hand-compute five punch scenarios and compare with unit tests; write a unit test reproducing a payroll line from `trace`; document leave accrual (fills a gap in this handbook).
* **Checklist:** ☐ predict status for tricky days (overnight, half-day leave, holiday work) ☐ explain every payroll line formula ☐ explain the pay-run state machine and locks ☐ explain the face punch order and why.

## Stage 9 — Security (≈3 days)
* **Read:** doc 12; OWASP ASVS (auth, session, access control); NIST 800-63B password guidance.
* **Source:** `security_headers.py`, `middleware.ts`, `crypto/*`, `uploads.py` + `document_validation.py`, `observability/{security_events,redaction}.py`, `tests/security/*`.
* **Exercises:** doc 12 §15; add a failing test for a hypothetical cross-tenant read.
* **Checklist:** ☐ list every control and its file ☐ list the 14 gaps and propose fixes ☐ explain AAD in AES-GCM.

## Stage 10 — DevOps (≈3 days)
* **Read:** docs 13, 15, 16; `docs/deployment/PRODUCTION_DEPLOYMENT.md`, `OBSERVABILITY_RUNBOOK.md`.
* **Source:** Dockerfiles, `docker-compose.prod.yml`/`vps.yml`, `infra/nginx/*`, `infra/backup/hrms_backup.sh`, `infra/monitoring/*`, `.github/workflows/*`.
* **Exercises:** build the api image locally; run `migrate`; trigger a failing health check and watch the alert path; perform a restore of a backup into a scratch DB.
* **Checklist:** ☐ deploy to a staging stack ☐ explain why `/health/live` ignores dependencies ☐ explain auto-merge rules ☐ restore a dump.

## Stage 11 — Testing (≈1 week, ongoing)
* **Read:** doc 17; pytest-asyncio, Vitest, Flutter test docs.
* **Source:** `tests/conftest.py`, `isolation_guard.py`, `rls_support.py`, `unit/core/scope_guard.py`, `integration/modules/leave/test_adjustment_scope.py`, `tests/security/*`.
* **Exercises:** doc 17 §8; write tests for a bug you fix.
* **Checklist:** ☐ run unit+integration locally with isolation ☐ write an RLS-aware test ☐ explain why integration green ≠ RLS proven.

## Stage 12 — Independent implementation (ongoing)
* **Do:** pick a small real ticket per week: (1) a new read-only report column, (2) a new validation rule, (3) a new setting with migration + permission, (4) a new beat task, (5) a new mobile screen. Follow doc 18; request review; ship via the `test` → PR flow.
* **Checklist:** ☐ shipped one change in each of API, web, mobile ☐ shipped a migration PR (human-merged) ☐ diagnosed a prod-like incident from request id to code line ☐ updated this handbook where reality differed (and `docs/`).

## Suggested calendar
Week 1: stages 1–3 + first half of 4. Week 2: finish 4, stages 5–6. Week 3: 7 and 9. Week 4–5: 8 (attendance, then payroll). Week 6: 10–11. Week 7+: 12 with a mentor reviewing.
