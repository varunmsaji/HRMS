# 17 — Testing Architecture and Debugging

Counts are 🧮 (`def test_` / `async def test_` lines; parametrised cases multiply at run time): API **unit 162 files / 1,844 tests**, **integration 274 files / 2,407 tests**, **security 9 files / 52 tests**; web **178 test files** (Vitest) + 2 Playwright e2e specs + CSP e2e; mobile test directory ≈131 Dart files (incl. tooling). I did **not run** any suite for this handbook (read-only audit), so pass/fail status is unknown ❓.

## 1. Layers

| Layer | Location | Needs | Purpose |
|---|---|---|---|
| API unit | `apps/api/tests/unit/**` (`core/`, `modules/`, `ops/`) | nothing external (marked "no database" in CI) | pure logic: calculation engine, payroll engine, crypto, error contract, settings, rate-limit math, log redaction, Celery metrics |
| API integration | `tests/integration/**` (`modules/<domain>/`, `core/`, `auth/`, `migrations/`) | Postgres :5433, Redis :6380, MinIO | full HTTP → service → DB through `httpx.ASGITransport(app=app)`; no network port |
| API security | `tests/security/**` | two DB roles | RLS harness, runtime-role isolation, API docs exposure, security headers, token isolation |
| Route matrices | `tests/integration/test_route_authorization_matrix.py`, `test_route_robustness.py`, `test_api_contract_core.py` | DB | every route's authN/authZ and malformed-input behaviour |
| Static guards | `tests/unit/core/scope_guard.py` (+ `scope_guard_exceptions.toml`) | none | AST scan: every permission-gated handler must **use** the `DataScope` it was granted |
| Migration tests | `tests/integration/migrations/**` | disposable PG (`HRMS_QA_STRICT=1` sandbox) | run Alembic revisions on scratch DBs; skipped locally, **failing if skipped in CI** |
| Web unit/component | `apps/web/src/**/*.test.ts(x)` | none (jsdom) | validators, API client (refresh, cross-tab), auth context, CSP builder, components |
| Web e2e | `apps/web/e2e/*.e2e.ts`, `e2e-csp/` (Playwright) | running stack | `policy-followers`, `work-calendar`; CSP behaviour |
| Mobile | `apps/mobile/test/**` (+ `test/live` opt-in) | none (live needs `HRMS_LIVE_API`) | domain logic, widgets, **API contract fixtures** |
| Parity fixtures | `apps/api/tests/fixtures/{attendance_metrics_parity,day_display_table}.json` | | keep web and mobile attendance numbers identical |

## 2. Test infrastructure you must understand ✅ (`apps/api/tests/conftest.py`)

* **Env forced at import** (`os.environ[...] =` not `setdefault`) for side-effect isolation: `EMAIL_PROVIDER=logging`, `FACE_VERIFICATION_PROVIDER=disabled`, `EMAIL_OUTBOX_DISPATCH=inline`, `LOG_TO_FILES=false`, `COMPANY_APPROVAL_REQUIRED=false`, Celery broker on **Redis DB 15**, punch gap/order checks off, allowed timezones widened. A developer's `.env` must not be able to send real e-mail or touch a real broker backlog.
* **`isolation_guard.check`**: the suite **refuses to run** against the shared dev DB name `hrms_dev` / dev Redis index 0 unless `CI` is truthy or `HRMS_TEST_ALLOW_SHARED_DEV=1` — because integration teardown issues real `DELETE`s and an autouse fixture SCAN-deletes `ratelimit:*` keys. Use `run_full_tests.py` (creates `hrms_test` and a separate Redis namespace) for local full runs.
* **`client` fixture**: `AsyncClient(transport=ASGITransport(app=app))`; the subclass `_AutoIdempotencyClient` injects a fresh `Idempotency-Key` on POSTs to endpoints that require one (`/v1/leave-ledger/adjustments`, `/encashments`, `/v1/leave-applications`, `/v1/payroll/adjustments`) so unrelated tests aren't about idempotency. `httpx` with ASGITransport does **not** run `lifespan`, so boot guards (`encryption_keys` check) don't run in tests (comment in `app.py`).
* **Autouse fixtures:** `reset_db_engine` (dispose engine, close rate limiter, clear `get_settings` cache after each test), `_reset_credential_rate_limits` (clear login/refresh/verification buckets before/after each test so shared IPs/emails don't trip 429s).
* **Two-role harness** (`tests/rls_support.py`; fixtures `admin_engine`, `runtime_engine`, `app_as_runtime_role`). ⚠️ **Key limitation stated in the module itself:** *the suite's default `DATABASE_URL` is the schema owner `hrms` (SUPERUSER + BYPASSRLS), so RLS-dependent bugs pass* (audit V-1). Only tests that explicitly switch to `hrms_app` (found in **15 test files** via `app_as_runtime_role`, plus `tests/security`) exercise real RLS. Treat a green integration run as *not* proof of tenant isolation.
* **Test data style:** tests build their own world through helper functions (`_register_tenant`, `_create_employee`, `_setup_full`, `_teardown`, `_cleanup`…) that call real endpoints or SQL, then **tear down** explicitly (no per-test DB rollback). Consequences: tests are order-independent but leave residue if they crash mid-way — hence the isolation guard and the separate `hrms_test` DB.
* **Markers/skips:** `pytestmark = pytest.mark.asyncio` per module (and `asyncio_mode = "auto"` in `pyproject`); `pytest_collection_modifyitems` skips the QA-sandbox-only files unless `HRMS_QA_STRICT=1`.

## 3. What important tests prove (examples read)

| Test file | Property |
|---|---|
| `integration/modules/leave/test_adjustment_scope.py` (DEF-B10-01) | `POST /v1/leave-ledger/adjustments` applies the grant's `DataScope` to the **target employee before any mutation**; a denied request is indistinguishable from an unknown employee (404), writes no ledger row, changes no balance, leaves **no idempotency record** — for first attempts *and* replays |
| `unit/core/scope_guard.py` | AST-level guarantee that a handler which binds a `DataScope` parameter actually reads it (catches DEF-B6-02/B10-01 defect class: scope silently ignored ⇒ SELF grant becomes company-wide) |
| `unit/core/test_task_retry_policy.py` | every Celery task is classified retry / no-retry (doc 06 §12) |
| `security/test_rls_runtime_role.py`, `test_rls_harness.py` | runtime role is unprivileged and RLS filters/blocks |
| `integration/test_proxy_aware_rate_limiting.py` | rate limit keyed on real client IP behind trusted proxy |
| `unit/core/test_error_exposure_guard.py`, web `error-exposure-guard.test.ts`, script `scripts/check_error_exposure.py` | internal error text never reaches clients |

## 4. How to write a new test

**Pure engine function (preferred):** put it in `tests/unit/modules/<module>/`; build the frozen dataclass inputs, call the function, assert on the result. No fixtures, no DB:
```python
def test_late_inside_grace_is_present():
    inputs = make_inputs(punches=[in_(9,7), out(18,5)], grace=10)   # your local factory
    result = evaluate_day(inputs)
    assert result.attendance_status == "PRESENT"
```
**HTTP behaviour:** `tests/integration/modules/<module>/test_<topic>.py`, `pytestmark = pytest.mark.asyncio`, take the `client` fixture, register a tenant with the module's helper, log in (helpers return `{"Authorization": f"Bearer …", "X-Company-Id": …}` headers — see neighbouring tests), call the endpoint, assert **status code, envelope shape, and DB side-effects** (query with `get_session_factory()` + `set_rls_company_id`), then tear down.
**RLS-sensitive behaviour:** add `app_as_runtime_role` and assert cross-tenant reads return nothing.
**New route:** the authorization matrix test should pick it up automatically ❓ (verify how it enumerates routes); add a scope test if it takes an employee id.
**Web:** colocate `foo.test.ts` next to `foo.ts`; test validators and pure payload builders without rendering; use Testing Library for components; mock `apiClient`.
**Mobile:** put under `test/<feature>_test.dart`; if you changed a Pydantic schema, regenerate contract fixtures.

## 5. Running tests
```bash
# API (needs docker compose up postgres redis minio minio-init)
cd apps/api
uv run pytest tests/unit -q
CI=1 uv run pytest tests/integration/modules/leave -q        # or HRMS_TEST_ALLOW_SHARED_DEV=1 (careful!)
uv run pytest tests/security -q
# one file / one test
uv run pytest tests/integration/modules/leave/test_adjustment_scope.py::test_name -x -vv
# whole thing, isolated DB:
python run_full_tests.py --quick      # flags: --unit --static --integration --security --backend --frontend --keep-services
# web
cd apps/web && npx vitest run && npx playwright test -c playwright.config.ts
# mobile
cd apps/mobile && flutter test
```

## 6. Debugging failing tests — checklist
1. **`UsageError: refuse to run against shared dev stack`** → set `CI=1`, use `run_full_tests.py`, or export `HRMS_TEST_ALLOW_SHARED_DEV=1` knowingly.
2. **429 in a test** → rate-limit keys not reset (new bucket name not added to `_reset_credential_rate_limits`) — add the pattern.
3. **`connection refused :5433/:6380`** → compose services down; ports are hard-coded.
4. **Passes alone, fails in suite** → leftover rows from a crashed earlier test (no auto-rollback): clean via the file's `_cleanup`, or recreate `hrms_test`.
5. **Passes locally, fails in CI** → timezone (CI is `TZ=UTC`), role (CI applies `hrms_app` grants), or migration drift (`alembic upgrade head` vs your dirty DB).
6. **Mobile contract fixture job fails** → run `uv run python ../mobile/tool/export_contract_fixtures.py` and commit.
7. **mypy/ruff fail** → `mypy --strict` for `hrms`: add types; `ruff format` then `ruff check --fix`.
8. **Async/event-loop errors in Celery-related tests** → see `run_task` docstring; tests such as `test_celery_task_event_loop.py` encode the bug.
9. Add `-x --pdb`, or `LOG_LEVEL=DEBUG` to see SQL (`echo` only in development).

## 7. Coverage
No coverage tool/threshold is configured in `pyproject.toml` (no `pytest-cov`, no `--cov` found in CI) ❓ → **coverage percentage is unknown**; the strategy is breadth via matrices and regression-named tests (`DEF-*`, `SEC-*`, `PAY-*`) rather than a numeric gate.

## 8. Practice
1. Read `scope_guard.py`; write a deliberately bad handler (binds `scope` but ignores it) and predict the failure.
2. Write a unit test for `is_password_strong_enough` boundary lengths 7, 8, 128, 129.
3. Using `app_as_runtime_role`, write a test that selects from `employee` with no `app.company_id` set and expects zero rows.
