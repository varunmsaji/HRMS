# Test coverage and gaps

Evidence rule: a result counts only if a CI log or a recorded run shows it. In this audit nothing was run against a database; results are from **CI run 46396047514 on `601b239`** (all six jobs pass) or from runs recorded in earlier sessions and labelled so.

## 1. CI at `601b239`

| Job | Result | Detail |
|---|---|---|
| API: lint, typecheck, boundaries, unit, integration | pass, 1h01m | ruff clean (993 files formatted), mypy 312 files clean, import contract 1 kept; harness guard 13 passed; unit 3332 passed, **23 skipped**; integration plus security 2879 passed, **81 skipped**, 1 xfailed |
| API: migration tests | pass, 1m8s | 32 passed (the file `test_attendance_r2_migrations.py` and a guard test; **not** the automation revision) |
| Mobile: analyze, test | pass | 1599 passed, 2 skipped |
| Web: lint, typecheck, vitest, build | pass | 177 files, 1314 tests; `/app/automation` builds |
| Dependency scan, secret scan | pass | |

No job failed or was cancelled. The skip counts are not explained in the logs (the steps do not print skip reasons); the automation test files contain no skip or xfail markers.

## 2. Test inventory for this feature

| Test category | Existing tests | Latest result | Coverage gaps | Additional tests required |
|---|---|---|---|---|
| API unit | `tests/unit/modules/automation/test_tasks.py` (5): task classification, fan-out | pass (CI) | no scheduler behaviour, no key-format tests | key stability and due-predicate unit tests (pure) |
| API integration, engine | `test_engine.py` (31) as `hrms_app` on real Postgres: tick and idempotency, local time, timezone (invalid, blank, once per day, recovery, isolation), independent rules, failing rule, concurrency (`asyncio.gather`), lease, retries, dead, crash mid-delivery, too many subjects, retention, dry run, read-only templates, no email | pass (CI) | no real multi-process runs | staging runs (section 4) |
| API integration, templates | `test_templates.py` (13) | pass (CI) | null probation date, inactive employee, branch scoping, reassigned approver, weekly-off and holiday absence fixtures, locked day | the edge cases in `BACKEND_IMPLEMENTATION_AUDIT.md` |
| API integration, HTTP | `test_api.py` (12): grants, view-only, permissions, library, API shape, lifecycle, listing, isolation, dry run, history and retry | pass (CI) | `IF_MATCH_REQUIRED` and `VERSION_CONFLICT` are tested for `PUT`; a missing `If-Match` header on enable and disable (a framework 422) is not tested | one small test |
| API privacy and tiers | `test_branch_privacy.py` (8 functions, 18 cases, three role personas) | pass (CI) | no real login or browser | staging check |
| Security and RLS | `tests/security/test_automation_rls.py` (16) with the real runtime role | pass (CI) | none found | none |
| Seed | `test_seed_automation_permissions.py` (2) | pass (CI) | | |
| Web | `page.test.tsx` (26), `params.test.ts` (7) | pass (CI) | no phone-width, no keyboard or axe, no real browser | Playwright or a signed-off manual pass |
| Flutter | `notifications_test.dart` (2 automation-relevant tests inside a file of about 20), `push_registration_test.dart` (7) | pass (CI) | pending-tap flow, killed-state launch, real payload | widget tests; device run |
| Migration | CI `alembic upgrade head` on a fresh database in the API job | pass | no downgrade, no backfill, no existing-data test for the revision | `test_automation_migration.py` in the strict migration job |
| Playwright | none for this feature; two unrelated specs exist (`policy-followers`, `work-calendar`); CI has no Playwright step | not run | all workflows | one spec for admin and one for each HR tier |

## 3. Execution evidence for the named items

| Item | Execution evidence | Verdict |
|---|---|---|
| Full API test suite | CI at `601b239`: 3332 unit + 2879 integration and security passed (skips as above) | executed in CI; local clean-environment unit run 3337 passed in an earlier session |
| Full web test suite | CI: 1314 passed (177 files) | executed |
| Full mobile test suite | CI: 1599 passed, 2 skipped | executed |
| Migration upgrade | CI every run; scratch databases | executed |
| Migration downgrade and backfill | by hand on scratch databases, twice, earlier sessions | executed manually, **not automated, not repeated here** |
| Real two-process Beat concurrency | none | **no evidence** |
| Real push delivery (FCM) | none; `PUSH_PROVIDER=disabled` by default | **no evidence** |
| Playwright end-to-end | none exists | **no evidence** |
| View-only or restricted HR in a real browser | none | **no evidence** (API tier tests only) |
| Staging execution | none | **no evidence** |

## 4. Concurrency evidence, classified separately

1. **Unit-level**: policy and fan-out unit tests only (`test_tasks.py`).
2. **Database-level**: `test_concurrent_schedulers_deliver_exactly_once`, `test_concurrent_delivery_of_one_subject_sends_once`, `test_a_live_lease_is_respected_and_an_expired_one_is_taken_over`. These run two coroutines through `asyncio.gather` in one Python process, each on its own database connection, against real Postgres. That does exercise row locks, the unique key and `SKIP LOCKED` at the database, but it is **one process and one event loop**.
3. **Real multi-process worker evidence**: none.
4. **Real two-process Celery Beat evidence**: none.

Simulated concurrency here is evidence about the database claim logic, not about production concurrency.

## 5. The four unit failures seen locally earlier (clean-baseline comparison)

Recorded in `EXECUTION_SEQUENCE.md` (executed in an earlier session; the worktree used was removed, so the logs are summarised there, not re-run now): `test_face_features_default_to_disabled`, `test_development_has_no_explicit_origins_but_a_valid_fallback` and two cases of `test_invalid_combinations_fail_clearly` failed at the clean `ec340fd` baseline in a separate worktree with the same local environment, and all 65 tests in those files passed with a clean process environment; the cause is local `apps/api/.env` values (face provider, comparison and shadow flags, liveness engine, CORS origins) overriding the defaults the tests assert. CI has no `.env` and passed them. Classification: caused by the developer machine's configuration, evidenced by baseline reproduction and a clean-environment pass, not by this feature. Whole unit suite in a clean environment: 3337 passed, 18 skipped, 0 failed (earlier session).

## 6. Test-quality notes

- Strong: tenant isolation tests use the real runtime role; deliberate-break controls were run for the privacy and engine safeguards (earlier sessions); tests assert negative outcomes (no notification, no row, status unchanged).
- Weak: edge cases for templates; no test where two real processes race; no test that a template version bump does not resend (the behaviour is unhandled, F-03); no test of the invalid-stored-rule visibility (F-04).
- Process: the restricted-role tests create real branches and `user_branch_access` rows through helper code; they are the only coverage of tier selection.

## 7. Required additions (prioritised in `REMAINING_WORK_AND_ROADMAP.md`)

P1: migration downgrade and backfill test; probation branch-scoping test with a branch-limited HR; template-version-drift test once a policy exists; staging runs for multi-process Beat, FCM and the three HR tiers in a browser. P2: template edge cases; pending-tap widget test; Playwright spec. P3: key-format and due-predicate pure unit tests.
