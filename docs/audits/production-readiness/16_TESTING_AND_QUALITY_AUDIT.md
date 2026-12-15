# 16 — Testing and Quality Audit

**Commit:** `325f11a` · **Date:** 2026-12-13

## 1. Tests executed in this audit

Each suite was classified for safety before it was run (see §3).

| Suite | Command (abbrev.) | Targets | Result |
|---|---|---|---|
| API ruff | `.venv/bin/python -m ruff check .` | none | **Pass** (exit 0) |
| API format | `ruff format --check` | none | **Pass**, 1,014 files already formatted (check mode, nothing rewritten) |
| API mypy | `mypy src/hrms` | none | 4 errors in 2 files, all `numpy` import-not-found: the local venv lacks the `liveness` extra that CI installs. **Environmental**, not a code defect |
| API import boundaries | `lint-imports` | none | **1 contract kept, 0 broken** |
| API unit | `pytest tests/unit` with `DATABASE_URL` → unreachable `127.0.0.1:1/hrms_qa_unreachable`, `REDIS_URL` → throwaway `127.0.0.1:16399`, face providers disabled | isolated | **3,385 passed, 32 skipped, 4 failed, 9 errors** (291 s). All 13 traced: 9 errors = `tests/unit/core/test_crypto_keys.py` needs a database (ConnectionRefused at setup); 3 failures = `ModuleNotFoundError: cv2` (liveness/open-source face evaluation, optional extra); 1 failure = readiness test expects the database up. **No product defect indicated** |
| Web typecheck | `tsc --noEmit` | none | **Pass** |
| Web unit | `vitest run` | jsdom | **184 files, 1,383 passed** |
| Web lint | `eslint .` | none | **121 errors, 1 warning** (F-24) |
| Mobile analyze | `flutter analyze --no-pub` | none | **No issues** |
| Mobile tests | `flutter test --no-pub` | none (working tree) | **1,665 passed, 2 skipped** |
| Statutory worked examples | pure-function script | none | **4/4 match hand calculation** (`05` §1.2) |

## 2. Tests NOT run (and why)

| Suite | Reason |
|---|---|
| API integration (293 files), security (10 files) | Need Postgres + Redis + MinIO. The only local instances are the shared dev stack (`hrms_dev` on 5433, Redis 6380, MinIO 9000), which the brief forbids. **Evidence used instead: CI success on `325f11a`** |
| API migration tests | Need a disposable superuser Postgres; CI passed |
| `test_crypto_keys.py` (9) | Needs a database |
| Liveness / face evaluation (3) | Needs OpenCV/numpy extra (installing dependencies is forbidden) |
| Web production build | Writes build output; CI passed |
| Playwright e2e / CSP e2e | Needs a running stack; not in CI |
| Mobile integration / device | None exist; no device used |
| Performance / load | None exist |

## 3. Test classification
| Class | Suites |
|---|---|
| Safe static | ruff, mypy, lint-imports, tsc, eslint, flutter analyze |
| Unit, no external state | web vitest, flutter test, most of `apps/api/tests/unit` |
| Isolated temporary resources | API unit (root conftest clears `ratelimit:*` keys in Redis around every test, so it needs an isolated Redis) |
| Integration, database | `tests/integration`, `tests/security`, `tests/unit/core/test_crypto_keys.py` |
| Infra (Redis/MinIO) | `tests/integration` storage/import/onboarding uploads |
| May alter shared state | Integration suite if pointed at `hrms_dev` (teardown DELETEs). `tests/isolation_guard.py` refuses that unless `CI` or `HRMS_TEST_ALLOW_SHARED_DEV=1` (not used) |

## 4. Coverage of critical risks

| Risk | Coverage | Gap |
|---|---|---|
| Tenant isolation (DB) | Runtime-role RLS tests for employee/automation/geofence; harness self-test; role attribute check | No catalog-wide RLS assertion; no runtime cross-tenant tests for attendance/leave/payroll tables (F-19) |
| Intra-tenant scope | `test_rbac_self_and_reportees_scope_enforced_under_runtime_role`; many module tests | **No payroll branch-scope test (F-09); no legacy salary POST scope test (F-10)** |
| Attendance correctness | 86 int + 59 unit files; punch ownership e2e; timezone in UTC CI | Closed-neighbour case (F-12) |
| Leave correctness | 47 int files | — |
| Payroll correctness | 15 int + 6 unit files | No golden-file payslip comparison against an external payroll for real cases |
| Approval permissions | self-approval and approver mismatch tests (inferred from exceptions) | Approver-deactivated scenario (F-11) |
| Cross-midnight shifts | yes (`test_shift_window.py`, ownership) | — |
| Mobile auth | unit tests | No device test of refresh across app lifecycle |
| Job idempotency | automation and migration tests | Beat restart and duplicate-run tests not found |
| Rate limiting | conftest resets buckets; per-limit tests | **No test that 429 on refresh keeps the session (F-03)** |
| End-to-end | none in CI | F-05 |

## 5. Quality observations
- The test volume is large (API test code exceeds source: 148k vs 121k lines).
- Test isolation design is strong:
  - `isolation_guard.py`;
  - strict QA mode;
  - forced inert providers;
  - separate Celery Redis database.
- CI-local divergence: the "Unit tests (no database)" step includes database tests (F-33).
