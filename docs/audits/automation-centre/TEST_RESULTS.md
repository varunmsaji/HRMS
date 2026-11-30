# Phase 1.1 test results

Everything below was run in this session on a developer machine and the output read. Nothing here is staging or production evidence, and a result is listed only if it was run. Test databases were disposable: a scratch database on the local Docker Postgres (never `hrms_dev`) and throwaway Postgres, Redis and MinIO containers.

## Backend

| Check | Command shape | Result |
|---|---|---|
| Lint, format, types, import contract | `ruff check src tests`; `ruff format --check`; `mypy src/hrms`; import-linter | clean; 827 files formatted; 313 source files; 1 contract kept, 0 broken |
| Unit tests, clean environment (no `.env`, no provider settings) | `pytest tests/unit` | **3352 passed, 18 skipped, 0 failed** |
| **Whole integration and security suite**, as CI runs it (clean environment, disposable database as the owner role, throwaway Redis and MinIO) | `pytest tests/integration tests/security -rs` | **2951 passed, 89 skipped, 1 xfailed, 0 failed**, 33 min 54 s |
| Strict migration tests, as the CI job runs them | `HRMS_QA_STRICT=1 HRMS_REQUIRE_MIGRATION_TESTS=1`, attendance r2 file + new file + guard unit tests | **40 passed** |
| New migration file alone, strict | | 8 passed; plain run: 8 skipped |
| Guard negative control | the same run without the new file | fails the required run ("only 0 automation migration tests passed; at least 8 are required") |
| Prometheus rules | `promtool check rules` | SUCCESS, 49 rules (13 new) |
| Prometheus rule tests | `promtool test rules` | SUCCESS (15 new cases; a wrong series made it FAIL) |
| Heartbeat stages against a real Redis | script against a local Redis 7 | each stage fails, then passes, one by one; a tick that queued 0 fails; TTL 86 400 s |

Compared with the last CI run (601b239): integration and security 2879 passed, 81 skipped, 1 xfailed; unit 3332 passed, 23 skipped. The 72 additional passes are the new tests; the 8 additional skips are the new migration file, skipped outside the strict sandbox like its siblings.

**Skips in the integration run, explained from `-rs`:** 88 are tests that need the strict QA sandbox (the migration files and three worker-process concurrency files), 1 is a destructive storage test that needs an explicit opt-in. No skip is in an Automation file other than the sandbox-only migration file. **Not explained before:** the same reasons almost certainly account for CI's 81, but I did not read CI's skip reasons (its step does not print them).

**One xfail** is pre-existing and not in an Automation file.

**Failures seen and resolved during the work (not outstanding):**
- 4 unit tests failed in the first clean-environment run because `job_health` now also reports the Automation heartbeats and four tests' Redis fakes did not have them; the fakes were extended (`test_task_hardening.py`).
- 1 unit test failed because three new metric label names were not on the repository's label allow-list; the three were added deliberately (`template`, `status`, `reason`: each a closed, code-defined set).
- 2 `test_storage.py` tests failed in a smaller run that had no MinIO; they pass in the full run, which provided one.

## New tests, by file (all executed)

| File | Tests | Covers |
|---|---|---|
| `test_probation_scoping.py` | 11 | F-01 branch-aware recipients, links opened through the real API; 8 fail against the pre-fix code |
| `test_automation_migration.py` | 8 | F-02 upgrade, backfill, downgrade, re-upgrade, RLS, runtime role, composite keys |
| `test_versioning_and_invalid_rules.py` | 21 | F-03 version change never resends, gate and audit; F-04 five marker reasons (seven shapes), correction, isolation; F-09 unusable timezone never replaced by UTC |
| `test_pending_approval_reassignment.py` | 8 | F-06 reassignment, several reassignments, next week, lapsed approver, requester; F-10 batched reviewers equal the per-request helper; query count |
| `test_template_edge_cases.py` | 10 | F-07 and F-11 null probation date, inactive, locked day, weekly off, holiday, approved leave, manager change, no manager, repeated versus consecutive, daily repetition |
| `test_lease_renewal.py` | 3 | F-12 a live slow sweep keeps its lease; a worker that lost its lease stops and the owner finishes exactly once; and the takeover that renewal prevents, reproduced with renewal off |
| `test_monitoring_signals.py` | 6 | F-05 metrics move, DEAD counted once, a log event with only company-safe fields, no personal data in the exposition |
| `test_monitoring.py` (unit) | 11 | F-05 `job_health` stages, heartbeats, tasks, retention failure surfaces |
| `test_branch_privacy.py` | 18 | the history probes now include the date filters (valid, future and malformed) |
| Updated | | `test_api.py` (date range), `test_engine.py`, `test_host_monitor.py`, `test_task_hardening.py`, `test_migration_test_guards.py` |

**Benchmark (F-10), measured on 40 overtime requests at the HR stage with three HR users and a company-wide approver:** the per-request helper took **680 queries and about 230 ms**; the batched helper **18 queries and about 19 ms**. The batched answer equals the old one on an 18-request fixture mixing manager and HR stages, with and without logins, and branch-limited, unassigned and company-wide approvers.

## Web

| Check | Result |
|---|---|
| `vitest run` | 181 files, **1334 tests passed** (includes three test files from the unrelated uncommitted shift work) |
| `tsc --noEmit` | clean |
| ESLint on the files this phase touched | clean |
| ESLint on the whole app | 121 errors in 88 files, none in a file this phase touched; CI runs this step as non-blocking (documented backlog), so it is not a gate |
| `next build --webpack` | succeeded |

New and changed web tests cover: the three visibility screens, the marker reasons, "Needs review", nav gating by permission (three cases), history date range with clearing, retry confirmation and cancel, a keyboard-reachable scroll region for the table.

## Mobile

| Check | Result |
|---|---|
| `flutter analyze` | no issues |
| `flutter test` | **1664 passed, 2 skipped** (includes unrelated uncommitted attendance tests) |
| New: `notification_tap_flow_test.dart` | 11 passed: a tap while signed out waits and opens after sign-in and marks read; a tap is used once; the push that launched the app opens once signed in; already signed in opens at once; probation opens the employee list; five unusable destinations fall back to the notifications list; no notification id marks nothing |

These run in the widget-test harness. **No device or emulator was used.**

## Not run

- **Playwright, any role:** skipped by decision. The repository's harness cannot run on this machine (it hard-codes a QA root under `/media/varun/varun13/...`); a local replacement stack was started and abandoned, and its scaffolding removed.
- **Real multi-process concurrency:** the concurrency evidence is database-level (several connections in one process) and in-process lease tests. No real Beat, no real worker pool.
- **Real FCM, a device or emulator, staging, production.**
- **Concurrency tests that need worker processes** (three sandbox-only files) were skipped, as in CI.
- **No negative control** was run for the F-03 key-stability test (argued by construction) or the monitoring metric tests.

One more note: running the web build once modified the tracked file `apps/web/tsconfig.json` (Next appended an output folder). It was not part of the earlier dirty tree, so it was restored with `git checkout` of that file only.
