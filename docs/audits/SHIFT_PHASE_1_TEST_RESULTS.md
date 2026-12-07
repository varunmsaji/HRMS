# Shift Phase 1 — Test Results (27 Nov 2026)

Companion to `SHIFT_PHASE_1_IMPLEMENTATION_REPORT.md`. Nothing committed or deployed.

## 1. Environment
- API tests ran against a **throwaway database** `hrms_shift_p1` on the project's Postgres container (port 5433), migrated to head (`20261125090000`) with `MIGRATIONS_DATABASE_URL` set explicitly, plan catalogue seeded, Redis index 1. `hrms_dev` was not used by the tests. Disposable DB to be dropped after review (`DROP DATABASE hrms_shift_p1`); not dropped yet.
- Disclosure: my first `alembic upgrade head` ran before I set `MIGRATIONS_DATABASE_URL`, so it used the URL from `apps/api/.env`. It printed no "Running upgrade" lines (the target was already at head), so it changed nothing; later `alembic current` showed the same head.
- The throwaway DB's runtime role (`hrms_app`) has no table grants, which CI provisions separately. Tests that connect as that role fail for that reason only (section 4).
- Flutter is not installed; no mobile tests were run.

## 2. New and updated tests
| Test | Proves | Fails on old code? |
|---|---|---|
| `test_an_employee_on_a_default_shift_appears_in_coverage_with_no_roster` | RW-01: default-assignment people in coverage, headcount and hours | yes |
| `test_a_roster_row_overrides_the_default_shift_and_a_week_off_removes_the_person` | roster precedence; week-off override; person counted once | yes |
| `test_default_shift_people_are_not_counted_on_a_weekly_off_unless_rostered` | calendar weekly off excluded; explicit roster row still counts | yes |
| `test_swap_candidates_and_approval_work_for_employees_on_default_shifts` | candidates, request, consent, approval for default-shift employees; assignments untouched; roster rows created | yes |
| `test_approving_a_swap_is_refused_when_a_draft_roster_row_is_in_the_way` | 409, nothing half-applied | yes |
| `test_weekly_schedule_counts_published_roster_and_targets` (updated, 8.0 → 62.0, reason in the file and report §6) | existing behaviour under the new semantics | n/a |
| `test_a_breaks_only_save_checks_the_token_and_bumps_the_version` | SL-01: stale → 409 `STALE_RESOURCE`, nothing written; version bumps | yes |
| `test_a_duty_blocks_only_save_checks_the_token_and_bumps_the_version` | same for duty blocks | yes |
| `test_a_patch_that_changes_nothing_stays_a_no_op` | empty PATCH does not bump | passes both ways (guard) |
| `test_two_parallel_breaks_only_edits_cannot_both_succeed` (6 rounds, real parallel requests) | exactly one 200 and one 409; winner's breaks survive | yes |
| `test_a_publish_racing_a_breaks_edit_never_publishes_unseen_breaks` (12 rounds) | never both 200; published version has no unseen breaks | yes |
| `test_a_publish_with_a_stale_token_is_refused_after_a_breaks_edit` | sequential form; fresh token publishes the edited breaks | yes |
| `test_the_shift_list_carries_the_published_timing_for_pick_lists` | RW-06 API fields (list and detail) | n/a (new field) |
| web `lib/shift/label.test.ts` (4), `components/employee/assignment-form.test.tsx` (1) | RW-06 labels in the dropdown | n/a (new) |

"Fails on old code": I reverted the `src` changes, ran the new API tests, and 11 of the 20 tests in the two API files failed (5 SL-01 tests; 6 RW-01 tests including the updated one); I then restored the changes. The other 9 passed both ways, as they should (existing behaviour and guards).
Not tested: roster-precedence with a holiday (holiday classification uses the same code path as the weekly-off test); the swap-race unique-index branch (409 on insert collision) was not forced.

## 3. Results
| Suite | Result |
|---|---|
| API: attendance + organisation integration, leave roster days, attendance and organisation unit | **3,295 passed, 18 skipped, 3 failed** (9 deselected for the RLS runtime-role file). 13 min 25 s. |
| API: first attendance pass with fail-fast | 85 passed, then 1 failure in `test_attendance_rls_runtime_role.py` (same cause as below) |
| API lint and types: `ruff check`, `ruff format`, `mypy` on the changed files | clean |
| Web: `tsc --noEmit` | clean |
| Web: full `vitest run` | **178 files, 1,289 tests passed** |
| Web: `eslint` on the changed folders | 13 errors, all `react-hooks/set-state-in-effect` in effects I did not touch (including untouched files such as `banking-panel.tsx`); none in the lines changed. These are existing and would also appear in `npx eslint .`. |
| Web: prettier | not part of CI; the two new files are not prettier-formatted (repo has no prettier config). |
| `next build` | not run |

## 4. The failures, and why I do not count them against Phase 1
The failing tests all raise `InsufficientPrivilegeError: permission denied for table ...` when they connect as the application runtime role to my throwaway DB:
- `test_b13_attendance_tenant_fk.py::test_database_rejects_cross_tenant_attendance_for_owner_and_runtime_roles` (`attendance_day`)
- `test_break_management_schema.py::test_events_are_tenant_isolated` (`attendance_break_event`)
- `test_face_opensource_engine.py::test_embeddings_are_tenant_scoped_at_the_database` (`face_embedding`)
- Also excluded up front: `test_attendance_rls_runtime_role.py`, `test_roster_regularization_rls_runtime_role.py`, `test_shift_tenant_fk_runtime_role.py`.
Evidence they are environmental: `test_attendance_rls_runtime_role.py` fails identically with my source changes reverted. None of the three touches code I changed. **They must be run in CI or against a database provisioned with the CI role grants before release**; I have not shown they pass.

## 5. Not covered
Mobile; load test of the weekly schedule at ~1,000 employees; the RLS runtime-role suites; browser or device click-through of the new dropdown labels; `next build`.

## 6. Updated finding status

| ID | Status | Basis |
|---|---|---|
| **RW-01** | **Fixed in working tree, not committed.** Coverage, weekly schedule, swap candidates, swap creation and approval resolve roster-else-assignment, calendar-aware for default shifts. | tests in §2; limits in implementation report §2 (calendar resolved once per person per week; `_coverage_ok` still roster-only until RW-02) |
| **SL-01** | **Fixed in working tree, not committed.** Breaks and duty-block saves check and bump the version; publish locks and token-checks the draft first. | tests in §2 incl. real parallel races |
| **RW-06** | **Fixed on API and web; mobile open.** Header copy, timing in the assignment and roster dropdowns, night-shift hint. | tests in §2; mobile picker and toggle hint remain (Flutter unavailable) |

Residual: the three runtime-role failures to be cleared in CI; mobile RW-06 part.
