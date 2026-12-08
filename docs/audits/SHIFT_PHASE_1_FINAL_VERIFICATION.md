# Shift Phase 1 — Final Independent Verification (27 Nov 2026)

Scope: RW-01, SL-01, RW-06 as implemented in the uncommitted working tree on `test` (base `87ccdf9`).
Method: read the full diff and both Phase 1 reports, re-ran tests in a CI-provisioned database, wrote
extra probes, and ran the CI gates the first pass skipped. **No application code, schema, migration,
staging, commit, production or VPS configuration was changed.** Statuses: PASS / FAIL / PARTIAL / NOT VERIFIED.

## 1. Result summary

| # | Item | Status |
|---|---|---|
| 1 | RW-01 resolved (default shifts in coverage, weekly schedule, swaps) | **PARTIAL** |
| 2 | SL-01 resolved (draft concurrency) | **PASS** |
| 3 | RW-06 resolved (copy, timing in pick-lists, night-shift hint) | **PARTIAL** (web PASS, mobile not done) |
| 4 | No regression in shift / attendance / overtime / leave / payroll | **PASS** (see §4) |
| 5 | The six runtime-role / tenant-isolation tests | **PASS** once provisioned like CI (§3) |
| 6 | API backward compatibility | **PASS** for HTTP; **FAIL** for the mobile contract-fixture CI gate (§5) |
| 7 | 8.0 → 62.0 allocated-hours assertion | **PASS** (legitimate) |
| 8 | Remaining mobile work | identified (§7) |
| 9a | Weekly-schedule performance | **FAIL** (per-employee N+1, §6) |
| 9b | Calendar-resolution correctness | **PARTIAL** (§6) |
| 10 | Migration CI job (sandbox Postgres) | **NOT VERIFIED** (not run here; no migration was added) |
| 11 | Mobile (`flutter analyze` / `flutter test`) | **NOT VERIFIED** (Flutter not installed) |

## 2. Findings that the implementation report does not state

**F-1 (blocker) — CI "Mobile contract fixtures match the API schemas" will fail.** `ShiftRead` gained five
fields. `apps/mobile/tool/export_contract_fixtures.py` regenerates fixtures; run in an isolated copy it
differs from the committed files in four: `organisation.ShiftRead.{full,sparse}.json` and
`organisation.ShiftSetupRead.{full,sparse}.json`. CI fails if `git status` shows any change there. The
change set touches no `apps/mobile` file. Fix: run the exporter and commit the four files.

**F-2 (high) — the weekly schedule now costs a query per employee.** Statements per
`GET /v1/rosters/weekly-schedule`, measured with a SQLAlchemy event counter, same fixtures, HEAD source
imported explicitly (a first attempt silently imported the working tree because `pyproject.toml` sets
`pythonpath = [".", "src"]`; the numbers below are from the verified HEAD run):

| Employees on a default shift | HEAD | Phase 1 |
|---|---|---|
| 2 | 13 | 48 |
| 3 | 13 | 56 |
| 5 | 13 | 72 |

That is 13 constant at HEAD against about `32 + 8 × employees` now. The source is
`_drop_non_working_default_days`, which calls `resolve_calendar_choice` once per employee. Extrapolated
(not measured; the trial plan caps a test company at 5 seats): about 8,000 statements per request at
1,000 employees, roughly 2 s on a local database and several seconds with network latency. The swap
candidate path uses the same code on up to 2,000 colleagues, so about 16,000 statements per call. The
implementation report listed load testing as untested; it did not say the cost is linear.

**F-3 (medium) — a plain roster row on a holiday or weekly off is counted as working, but the engine
disagrees.** Probe, same company, holiday on Wed 2026-08-12 and weekly off on Sun 2026-08-16:

| Case | Schedule count | Engine status (no punches) |
|---|---|---|
| Default shift, shift does not operate on holiday | 0 (correct) | NOT_EXPECTED |
| Default shift, `operates_on_holiday` | 1 (correct) | INCOMPLETE (work expected) |
| Default shift, `operates_on_weekly_off` on Sunday | 1 (correct) | INCOMPLETE |
| Roster row on the holiday, no holiday-working override | **1** | **NOT_EXPECTED** |
| Roster row on the weekly off, no override | **1** | **NOT_EXPECTED** |

`calculation._work_not_expected` treats an off day as expected only when the shift operates on it or the
row carries `is_holiday_working_override`. The schedule's "a roster row is working exactly as rostered,
whatever the calendar says" is therefore wrong for those rows. HEAD counted roster rows the same way, so
this is not a regression, but the report's claim that the schedule follows "how the engine reads it" holds
only for default-shift people.

**F-4 (low) — swap creation and approval are not calendar-aware.** `candidates` filters colleagues
calendar-aware but uses the caller's own shift calendar-unaware, and `_create` / `decide` use
`calendar_aware=False`. Via the API, two default-shift people can be swapped on a day their calendar says
is off; approval then writes plain roster rows that the engine treats as NOT_EXPECTED (F-3). Read from code,
not exercised.

## 3. The six runtime-role tests

Cause of the earlier failures: the throwaway database `hrms_shift_p1` had been migrated without the
`hrms_app` grants (12 table grants versus 520 in `hrms_dev`). CI applies `infra/docker/postgres/init/*`
**before** `alembic upgrade head`.

What I did, honouring "do not execute migrations / change schemas": `hrms_shift_p1` was left untouched. I
cloned it with `CREATE DATABASE hrms_shift_p1_ci TEMPLATE hrms_shift_p1` and applied
`002_app_role.sh` to the clone. That re-granted write privileges the migrations had revoked (the
docstring of `test_runtime_role_grants.py` documents exactly this trap), giving nine failures in three
files. I then revoked UPDATE/DELETE/TRUNCATE on the six append-only tables and DELETE/TRUNCATE on
`idempotency_key` on the clone, which is the end state CI reaches. This is a privilege change by hand on a
throwaway clone, not a migration; it should be confirmed by the real CI run.

Results on the clone, CI environment variables, `TZ=UTC`:

| Set | Result |
|---|---|
| RLS harness guard (`test_rls_support`, `test_rls_harness`) + the six runtime-role files | **54 passed** |
| `test_runtime_role_grants`, `test_leave_hardening`, `test_leave_rls_runtime_role` | **32 passed** |

None of these files touch code changed in Phase 1; they pass identically to what CI requires. Treat as
verified here, and re-confirm in the real pipeline.

## 4. Regression evidence

- Full `pytest tests/integration tests/security` on the clone: **2,788 passed, 81 skipped, 1 xfailed, 9
  failed in 26 min 56 s**. All 9 failures were the grant-ordering artefact above and pass after
  correcting the clone (net **2,797 passed, 0 failed**). The earlier report's 3,295-test run covered
  attendance + organisation + leave + unit; this run is the CI step as written.
- The 81 skips include the migration suite, which needs the sandbox Postgres of the CI `migrations` job;
  not run, hence item 10.
- `ruff check .`, `ruff format --check .` (972 files), `mypy src/hrms` (301 files), `lint-imports` (1
  contract kept): all clean (console-script shebangs in `.venv` are broken; run via `python -m`).
- Web: full `vitest` previously 1,289 passed; the shift/roster/assignment subset re-run, 17 files / 99
  tests passed. `next build --webpack` on a copy of `apps/web`: **success** (the first pass had not run it).
  ESLint is non-blocking in CI.
- Overtime and payroll: no code in those modules changed; the full run covers them.

## 5. API backward compatibility

- `GET /v1/shifts` and `/v1/shifts/{id}`: five additive nullable fields. No existing field changed.
- Weekly-schedule response shape unchanged; its **numbers** change for any company with default
  assignments (more people, more hours). Web and mobile consumers read the same fields.
- Breaks-only or duty-blocks-only PATCH with a stale `If-Match` now returns 409 instead of 200. Web sends
  the full form each save; mobile sends the draft's current `version` as `If-Match`. No in-repo client
  relied on the old behaviour (mobile not run).
- Swap approval may now insert a PUBLISHED roster row (`SHIFT_ROSTER_CREATED`).
- Mobile contract fixtures: see F-1.

## 6. RW-01 detail

- Precedence uses the engine's own `work_schedule.shift_id_for`: roster row (a week-off override or null
  shift means not working) over assignment over none. Probes and the new tests confirm a roster row
  overrides the default, a week-off removes the person, and a person is counted once.
- Weekly offs, holidays and shift-specific holiday/weekly-off working for default-shift people: **PASS**
  (table in F-3; counts `[1,1,0,1,1,1,0]`, `[1,1,1,1,1,1,0]`, `[1,1,0,1,1,1,1]` for the three shifts).
- Not covered by the implementation: calendar and shift flags resolved once per person/week (documented
  limit), so a mid-week calendar change is not followed in the display.
- The `_coverage_ok` roster-only count is inert: `min_staff` is a model column with no create/update
  schema, so it can only be set by SQL (verified by search). Make it default-aware with RW-02.

## 7. The 8.0 → 62.0 assertion

Legitimate. The fixture has no weekly off, the default shift is 09:00–18:00 (9 h), and Wednesday is
rostered to the 8 h night shift: 6 × 9 + 8 = 62. A separate new test asserts 7 × 9 = 63.0 with no roster.
The cell counts in the old test are unchanged. It is a semantic change, not a weakened check.

## 8. SL-01 detail

Existing tests plus new probes (all passed): field edit vs breaks edit with one token (15 rounds, always
one 200 and one 409); six parallel breaks edits (8 rounds, always 1 winner, version 3); two parallel
publishes (10 rounds, one 200, exactly one published version); edit vs discard (20 rounds, never both
succeed); publish vs edit (30 rounds, publish always won, never both 200). Because the race tests rarely
reach "edit first", I forced it deterministically: a raw transaction held the draft row after bumping its
version, the publish waited on the lock for over a second and then returned 409 with the draft left
DRAFT. Publish and discard both go through the same guarded UPDATE that bumps `version`, so the token
covers every mutation path. Residual: the audit "before" snapshot is read before the lock.

## 9. Remaining mobile work (RW-06)

1. `apps/mobile/lib/core/forms/choice_sources.dart`: the `shifts` source uses `_name`; show hours using
   the new `current_*` fields (assignment and roster pickers).
2. `attendance_setup_configs.dart`: add the night-shift hint next to `is_night_shift`.
3. Regenerate the four contract fixtures (F-1) and run `flutter analyze` / `flutter test`.
The old "grace periods" copy exists only on web; mobile has nothing to correct.

## 10. State left behind

- `hrms_shift_p1` (original throwaway): untouched, not dropped. Reviewed: 130 tables, at head
  `20261125090000`, no open connections, leftover test rows (87 companies and so on), independent of
  `hrms_dev`. Safe to drop after you are satisfied.
- `hrms_shift_p1_ci` (my clone) holds the audit-run data and the hand-set grants; drop it with the above.
- `hrms_dev` and the running dev stack were not used by any test.
- Temporary probe files were removed from the repo; copies are in the scratchpad `probes/` folder.
- Working tree: the Phase 1 files plus the earlier unrelated `seed_company_mock_notifications.sql`
  edit (three `ON CONFLICT` lines). Nothing staged or committed.
