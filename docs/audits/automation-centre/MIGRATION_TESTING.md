# Migration testing (F-02)

Revision `20261126090000` (Automation Centre) now has an automated upgrade, downgrade, backfill and security test that runs in the strict migration job. All runs below were executed in this session against throwaway containers on the QA ports the strict tests require (Postgres 16 on 127.0.0.1:15432, Redis 7 on 16379), never the shared development database.

## What was added

`apps/api/tests/integration/migrations/test_automation_migration.py` follows the existing conventions (`test_user_branch_access_migration.py`): a template database migrated to `20261125090000`, a scratch copy per test, dropped afterwards, synthetic rows.

| Case | Proves |
|---|---|
| U1 clean upgrade | the three tables exist with row-level security enabled **and forced**, a `tenant_isolation` policy each, both composite tenant keys, an action CHECK that accepts only `notify_in_app` (no e-mail), and the two permissions |
| U2 backfill | existing companies: system, non-deleted `COMPANY_ADMIN` gets view and manage, `HR_ADMIN` gets view only, all at COMPANY scope, in every company including a global role; branch managers, employees, a custom role that reuses an admin code and a deleted system role get nothing |
| U3 nothing existing changes | every pre-existing company, role, non-Automation permission and non-Automation grant is byte-identical after the upgrade; no RLS policy elsewhere was added, removed or weakened; RLS flags elsewhere unchanged |
| U4 downgrade | the revision is restored, the three tables, both permissions and every grant of them are gone (including a custom role's, which is documented), and every unrelated row and policy is exactly as before |
| U5 re-upgrade and idempotency | same grants as the first upgrade; a pre-existing permission row and a pre-existing grant do not duplicate |
| U6 runtime role | `hrms_app` is not a superuser and cannot bypass RLS or create roles or databases; no tenant means no rows; it sees only its own company; it cannot write another company's rows, cannot delete a rule, cannot truncate; it can delete its own executions (retention) |
| U7 composite keys | an execution of company A cannot point at company B's rule and an action of B cannot point at A's execution even for the owner role (which bypasses RLS); an `email` action is refused by the CHECK |
| U8 empty database | upgrades and downgrades with no company or role |

## Guards so it cannot silently stop running

- `tests/conftest.py`: the file is listed as sandbox-only, so it is skipped in a plain run (like its siblings) and the API job does not need a QA server.
- `tests/integration/migrations/conftest.py`: a second floor (`MIN_REQUIRED_AUTOMATION_PASSES = 8`). With `HRMS_REQUIRE_MIGRATION_TESTS=1`, a skipped test, or fewer than eight passes, fails the run, so dropping the file from the command fails the job. The existing attendance floor (19) is unchanged. `test_migration_test_guards.py` tests the new floor (four cases).
- `.github/workflows/ci.yml`: one line added to the strict migration step. No existing check was changed, removed or relaxed.

## Results executed

| Run | Result |
|---|---|
| New file alone, strict | 8 passed |
| The CI combination (attendance r2 file, the new file, the guard unit tests) | 40 passed (19 + 8 + 13) |
| Same with the new file left out of the command | the required run fails: "only 0 automation migration tests passed; at least 8 are required" |
| Plain run (no strict sandbox) | 8 skipped, as for the other migration files |
| ruff and ruff format on `tests` | clean |

The workflow edit itself has not run on GitHub Actions (nothing was pushed); the same command was run locally with the CI environment values.

## Found while doing this (outside scope, reported only)

The migration job runs only `test_attendance_r2_migrations.py`. Four other migration test files (`test_b13_migrations.py`, `test_shift_tenant_fk_migrations.py`, `test_shift_name_unique_migration.py`, `test_user_branch_access_migration.py`) are sandbox-only and are in no CI command, so they are skipped in CI. Run locally in strict mode in this session: 36 passed and 1 failed (`test_shift_tenant_fk_migrations.py::test_m7_role_subject_to_rls_is_refused`, an `OperationalError`; not investigated). This is part of the 81 unexplained integration skips.

## Not covered

Upgrade and downgrade on a copy of real data, on staging, and the order of the three PR revisions together on a production-shaped database are staging work (`STAGING_VERIFICATION.md`).
