# Phase 1.2 test results

Only what was executed. Environment: scratch database `hrms_p12_scratch` and a throwaway Redis (see `PHASE_1_2_EXECUTION_LOG.md`), provider secrets blanked, Python 3.12 venv of `apps/api`. Numbers are from this machine and are **not** a prediction for any other.

## Gate 1

| Check | Command shape | Result |
|---|---|---|
| Baseline before any change | `pytest tests/integration/modules/automation tests/security/test_automation_rls.py tests/unit/modules/automation` | 168 passed |
| After the change, whole automation set | the same | **190 passed, 4 skipped** (the 4 are the real-size runs, off without `HRMS_AUTOMATION_SCALE_TESTS=1`) |
| New file `test_batching.py` | | 23 passed (+ the 4 gated) |
| Negative control | progress-based attempt accounting forced off in memory, then restored | 4 tests failed (continuation, starvation, crash-after-progress, two workers); restored byte for byte |
| Real-size runs (`HRMS_AUTOMATION_SCALE_TESTS=1`, default page size, one run, fake template, push disabled) | `-k at_scale` | n = 2000, 2001, 5000: all complete, one notification per subject, `SUCCEEDED`. Then 25000, 25001, 30000, 60000: all passed, **4 passed in 594 s** |
| 1,000 pending approvals x 3 reviewers (3,000 subjects, above the old cap) | `-k thousand` | passed: 1000 reminders to each reviewer, a second tick sends nothing |
| Unit, whole suite | `pytest tests/unit` | 3352 passed, 18 skipped (the same figures as Phase 1.1) |
| Web | `vitest run src/lib/automation src/app/app/automation`; `tsc --noEmit`; `eslint` on the automation folders | 46 passed; typecheck and eslint clean |
| Lint, format, types | `ruff check src tests/integration/modules/automation`, `ruff format`, `mypy src/hrms` | clean; 313 source files |
| Neighbouring regression | notification and leave-notification tests, route authorization matrix | 29 passed, **1 failed**: `test_in_app_notifications.py::test_notification_failure_never_undoes_the_window`. Its log shows an S3 `ClientError` from face enrolment (no MinIO bucket and blank AWS keys in this environment); it does not touch automation. Not re-run with MinIO, so unconfirmed as environmental |

**Measured throughput (single process, local database, fake template, no push):** between about 180 and 285 subjects per second (2000: 273/s; 5000: 282/s; 25000: 257/s; 30000: 269/s; 60000: 248/s; 25001 ran at 179/s while other test suites were running at the same time). This is one data point, not a capacity figure: real templates read more per subject, real recipients are many, push was disabled, and a production worker shares the database with the application.

**Not run:** Playwright, a real Celery worker or Beat, two processes, real FCM, any device, the migration tests (no migration was changed), the full integration and security suites beyond the automation files and the neighbours above, MinIO-backed tests.

## Gate 1 remediation (executed 1 Dec 2026, serial, scratch database `hrms_p12_scratch`)

| Check | Result |
|---|---|
| Automation suites, serial (`tests/integration/modules/automation`, `tests/security/test_automation_rls.py`, `tests/unit/modules/automation`, `test_attendance_patterns.py`) | **232 passed, 6 skipped** (the gated real-size and timing runs) |
| New files | `test_template_paging.py` 13, `test_sweep_lifecycle.py` 12, `test_bounded_lookup.py` 8, `test_absence_paging.py` 6 + 2 gated; web `labels.test.ts` (the web automation set: 56 passed) |
| Gated runs, executed | absence alert timing, 6,000 flagged people over 120 managers (0.5-0.6 s, 4 pages); every earlier 2,000 to 60,000 batching run still stands |
| Mutation checks (each caught, then restored) | probation tie-break dropped; missing-punch phase skipped; approval kind skipped; `_close_sweep_if_clear` guard removed; absence cursor `>=`; absence team cap applied inside a team |
| Alert computation, same machine and data, old vs fixed loop | 1,000 / 2,000 / 4,000 / 8,000 flagged people: **0.86 / 3.4 / 12.9 / 50.4 s** old, **0.09 / 0.20 / 0.26 / 0.38 s** fixed |
| The unresolved S3 test `test_notification_failure_never_undoes_the_window` | **passed** with a throwaway MinIO container (it had failed with an S3 `ClientError` earlier) |
| Regression, serial: leave + organisation | 806 passed |
| Regression, serial: attendance (86 files, six groups) | 785 passed (94 + 81 + 182 + 190 + 101 + 137) |
| Regression: route authorization matrix; whole `tests/security`; whole `tests/unit` | 6 passed; 88 passed; **3352 passed, 18 skipped** (same as Phase 1.1) |
| Web: whole suite, `tsc`, eslint (automation folders) | 182 files, **1348 tests passed**; typecheck and eslint clean |
| `ruff check`, `ruff format --check`, `mypy src/hrms` | clean; 330 files formatted; 313 source files |
| Query plans | `QUERY_PLAN_EVIDENCE.md` (disposable database, synthetic 2M-row tables) |

**Failures seen and explained (not outstanding):**
- A first combined run failed 6 tests and a second regression run was unreliable because two pytest processes were running against the same scratch database at once; this suite shares global role and permission data and does not support that. Every one of those tests passed when run alone, repeatedly, and in the serial runs above. Everything since was run serially.
- One of those failures was a real defect in my paged absence code: a stubbed service returned an alert for someone outside the page's teams and the code raised `KeyError`. Fixed (people outside the page's teams are ignored, as the old "no manager" rule did) and covered.
- 18 face-enrolment and shadow-comparison tests failed once with `XMinioStorageFull`: the machine's root disk was at 100% because the 3.5 GB plans database sat on it. After dropping that disposable database they all passed (groups rerun: 182 and 190 passed). They do not touch automation.

**Not run:** the rest of `tests/integration` (auth, employee, employee_import, onboarding, payroll, platform, account_invite, core, migrations), Playwright, a real Celery worker or Beat, two processes, real FCM, any device. No migration was changed or run for the remediation, so the migration tests were not repeated.


## Gate 1 remediation, second pass (executed 1-2 Dec 2026, serial, scratch database `hrms_p12_scratch`; target printed before each run)

| Check | Result |
|---|---|
| Automation integration + RLS + automation unit + attendance patterns + whole `tests/unit/modules/attendance` | **2062 passed, 25 skipped** (7 are the gated real-size/timing runs; the rest are skips that already existed in the attendance unit tests, not examined one by one) |
| New this pass | suspended-company housekeeping (5 integration + 1 unit), chunked large team (2 + 1 gated), `patterns.py` equivalence vs the verbatim original (28 unit), History weekly-reminder test (1), web `labels.test.ts` additions |
| Mutation checks this pass (caught, then restored) | housekeeping no longer expiring; alert chunking disabled |
| Gated, executed | 40,000 reports under one manager: **1 passed, 62 s** (one page, one note) |
| Attendance regression, serial, six groups | 94 + 81 + 182 + 190 + 101 + 137 = **785 passed** |
| Route authorization matrix / `tests/security` | 6 passed / 88 passed |
| S3 test `test_notification_failure_never_undoes_the_window` (throwaway MinIO) | **passed** |
| Whole unit suite | **3381 passed, 18 skipped** (3352 before plus the 29 new) |
| Web: whole suite, `tsc`, eslint (automation) | 182 files, **1350 passed**; clean |
| `ruff check`, `ruff format --check`, `mypy src/hrms` | clean; 449 files formatted; 313 source files |
| Query plans, 100k then 1M rows in the scratch database | `QUERY_PLAN_EVIDENCE.md`; synthetic rows deleted and tables vacuumed afterwards |

**Not re-run this pass:** leave and organisation integration (806 passed earlier; neither module imports the changed code), the rest of `tests/integration` (auth, employee, employee_import, onboarding, payroll, platform, account_invite, core, migrations), Playwright, a real Celery worker or Beat, two-process tests, real FCM, devices. No migration was added or run.


## Gate 2 (executed 2 Dec 2026, serial, scratch database `hrms_p12_scratch` and a throwaway Redis; target printed before each run)

| Check | Result |
|---|---|
| Automation integration + RLS + automation unit + attendance patterns | **269 passed, 7 skipped** (the gated real-size and timing runs) |
| New this gate | `test_rule_observability.py` unit 12 + integration 16; `test_alert_pipeline.py` 9 + 1 gated; 2 host-monitor signal cases and 1 negative case; 15 promtool cases |
| Whole unit suite | **3405 passed, 19 skipped** (3381 before; the 19th skip is the gated end-to-end test) |
| `tests/security` (RLS) / route authorization matrix | 88 passed / 6 passed |
| promtool | `check rules` 60 rules SUCCESS; `test rules` all 38 cases SUCCESS (15 new); `check config --syntax-only` SUCCESS |
| amtool `check-config` | SUCCESS (5 inhibit rules, 1 receiver); the operator example also validates |
| Loopback end-to-end (real Prometheus + real Alertmanager, stub receiver), through pytest with `HRMS_MONITORING_E2E=1` | **1 passed (10 scenarios)**, 67 s; no containers or processes left |
| Mutation and control checks (each caught, then restored) | rule errors not counted; continuation miscounted as a retry; marker never cleared; a loosened stalled threshold; a removed tick condition; a real-looking webhook URL added; an inhibit rule naming a missing alert |
| `ruff check`, `ruff format --check`, `mypy src/hrms` | clean; 513 files formatted; 313 source files |
| Dashboard generator | reproducible; operations dashboard 32 panels (18 before) |

**Not run:** the web suite (no web file changed), leave, organisation and the rest of attendance integration (not touched since their last green run), the whole `tests/integration`, a docker compose start of the monitoring stack, a real Celery worker or Beat, any staging or production system, any real alert destination. Alert delivery is proven to a local stub only.
