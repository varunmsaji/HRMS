# Shift Phase 1 — Implementation Report (27 Nov 2026)

Scope (as instructed): **RW-01**, **SL-01**, **RW-06** from `SHIFT_REAL_WORLD_USAGE_AUDIT.md`. Nothing else was changed.
Branch `test`, base `87ccdf9`. **Nothing is committed, staged or deployed.** The one pre-existing uncommitted file
(`apps/api/scripts/sql/seed_company_mock_notifications.sql`) is untouched. Test evidence is in `SHIFT_PHASE_1_TEST_RESULTS.md`.

## 1. Verification before changing anything

| Finding | Still present at HEAD? | How verified |
|---|---|---|
| RW-01 | Yes | `schedule_service.py`: coverage built from published roster rows only; swap candidates and creation required the caller's own published roster row. Confirmed again by the new tests failing on the old code. |
| SL-01 | Yes | `update_shift_version`: token check and version bump ran only `if values:`; breaks and duty blocks were replaced afterwards with no check. Publish read children before locking. Confirmed again by the new tests failing on the old code. |
| RW-06 | Yes | Header said "grace periods"; assignment and roster dropdowns showed names only; the shift list API carried no timing. |

No commit since the audit touched these areas (`git log --since=2026-11-17` on the files involved).

## 2. RW-01 — default assignments in coverage, weekly schedule and swaps

**File:** `apps/api/src/hrms/modules/attendance/schedule_service.py`. No schema, migration or API-shape change.

What changed:
- New `_effective_shifts(company, employees, dates)`: resolves "which shift does each person work on each date" for many people and dates in **two queries** (assignments covering the range, published roster rows in the range). The precedence is **the existing `work_schedule.shift_id_for`**, not a copy: published roster row, else assignment shift, else none. A roster row with no shift, or a week-off override, means not working.
- `weekly_schedule` now builds each shift's cells from it, so people on a default shift appear without any roster row. `rostered_staff` counts distinct people scheduled on a shift.
- **Calendar awareness.** Counting a default-shift person on every day would put everyone on the shift on Sundays and holidays. For default-shift people only, the schedule now drops weekly-off and holiday dates of their work calendar unless the shift "operates on" that kind of day, which is how the engine reads it. It uses the existing `CalendarResolutionService` (`resolve_calendar_choice` + `classify_range_for_work_calendar`, the same pair the change-impact preview uses), with a constant number of queries per distinct calendar. A person with a published roster row is working exactly as rostered, whatever the calendar says. Half weekly-offs count as working (`working_fraction_of > 0`).
- **Swaps.** `candidates` and `_create` use the effective shift, so employees on a default shift can be offered and can request swaps. `decide` (approval) re-checks the effective shift of both people under the same locks. If a person has no published roster row, approval inserts a **published roster row for that one date** with the swapped shift (audited as `SHIFT_ROSTER_CREATED`); their assignment is never touched. A draft roster row in the way makes approval fail with 409 and nothing is applied. A unique-index race on that row also returns 409.

Preserved: roster precedence, week-off overrides, tenant isolation (every query filters by `company_id`), historical attendance (no attendance code changed), closed-period check on approval (unchanged).

Known limits (deliberate, documented in code):
- The work calendar is resolved once per person for the first date of the range, so a calendar assignment that changes mid-week is not followed in this display. The engine resolves per date and remains the authority for attendance.
- Shift flags (operates on holiday/weekly off) are read from the version covering the first date of the range.
- `_coverage_ok` (the "below minimum" check on a swap) still counts roster rows only. It is inert today because `min_staff` cannot be set (RW-02, not in Phase 1); it must be made default-aware when RW-02 is done.
- The swap-candidate query reads up to 2,000 colleagues (same department when the caller has one) before filtering to 200.
- Inactive shifts are still not listed in the schedule (unchanged behaviour; deactivation is blocked while people hold the shift as default).
- Cost: for the weekly schedule, calendar resolution is per employee. Not load-tested at thousands of employees; listed in the results report as untested.

## 3. SL-01 — optimistic concurrency for breaks and duty blocks

**Files:** `organisation/service.py` (`update_shift_version`, `publish_shift_version`), `organisation/repository.py` (`ShiftVersionRepository.get(for_update=)`). No schema or migration.

- **Edit:** every change to a draft, including one that sends only `breaks` or only `duty_blocks`, now goes through the same single guarded `UPDATE ... WHERE version = <If-Match>` that bumps `version`. It runs **before** the children are replaced, so a stale token returns **409 `STALE_RESOURCE`** (with the current draft in the body, as for other fields) and writes nothing. The row lock taken by that UPDATE also serialises two simultaneous edits: the second sees the bumped version and gets the 409. A PATCH that changes nothing stays a no-op and does not bump the version.
- **Publish:** the draft is now `SELECT ... FOR UPDATE` (re-read from the database) first; its token is checked against the caller's `If-Match` before the breaks and duty blocks are read and validated. A concurrent edit therefore either committed first (publish gets 409) or is still in flight (publish waits, then gets 409 because the version moved); in the other order the edit gets 409 because the draft is no longer at the token it sent. The two can never both succeed, so no published version can contain breaks nobody validated.
- Clients: web and mobile already send `If-Match` on every draft save and handle 409; no client change was needed.

## 4. RW-06 — copy, timing in dropdowns, night-shift setting

- **API (additive, read-only, no schema change):** `GET /v1/shifts` and `GET /v1/shifts/{id}` now also return `current_shift_type`, `current_start_time`, `current_end_time`, `current_window_start`, `current_window_end` (null when nothing is published). The list already loaded the open published versions, so there is no extra query. Audit snapshots of shift edits are unaffected (they are built without a version).
- **Web:**
  - `lib/shift/label.ts` (`shiftOptionLabel`): "Evening · 14:00–22:00", "Flex · starts 08:00–11:00", "New · no published schedule" (a shift that cannot be assigned yet), or just the name if the API gave no schedule data.
  - Used by the assignment form's shift dropdown and the roster entry dialog's shift dropdown.
  - Shifts page header: "Shift timings and breaks your company can assign to employees. Lateness and grace are set in the attendance policy." (grace is not a shift setting).
  - Night-shift setting: a hint under the flags: *Night shift only marks overtime worked on this shift as night overtime, where the overtime policy uses the shift flag. It does not change when the shift runs: a shift that crosses midnight is detected from its start and end times.* (Wording checked against `calculation.resolve_is_night_ot`.)
- **Not done:** the mobile app. Flutter is not installed here, so a Dart change could not be compiled or tested. The mobile shift picker (`choice_sources.dart`) still shows names only, and the mobile Night shift toggle has no hint. The new API fields are already available to it.

## 5. Files changed

| Area | File |
|---|---|
| API | `attendance/schedule_service.py`, `organisation/service.py`, `organisation/repository.py`, `organisation/schemas.py` |
| API tests | `tests/integration/modules/attendance/test_weekly_schedule.py` (6 new, 1 updated), `tests/integration/modules/organisation/test_shift_draft_concurrency.py` (new, 6), `tests/integration/modules/organisation/test_shift.py` (1 new) |
| Web | `app/app/shifts/page.tsx`, `components/shift/shift-version-form.tsx`, `components/employee/assignment-form.tsx`, `components/shift-roster/roster-entry-dialog.tsx`, `lib/shift/types.ts`, new `lib/shift/label.ts` |
| Web tests | new `lib/shift/label.test.ts`, new `components/employee/assignment-form.test.tsx` |

## 6. One existing test was changed, and why
`test_weekly_schedule_counts_published_roster_and_targets` asserted `allocated_hours == 8.0`, which only held because the old schedule ignored the employee's default 09:00–18:00 shift. The fixture's calendar has no weekly off, so the correct figure is 6 × 9 h (default shift) + 8 h (rostered night on Wednesday) = **62.0**, now asserted with that explanation. It is the intended semantic change of RW-01, not a weakened check; the cell counts it also asserts are unchanged.

## 7. Compatibility and risk
- API responses: additive fields only. Coverage figures change for any company that has default assignments (they now include those people), which is the point.
- Swap approval can now create a roster row; behaviour for people who already had one is identical.
- A breaks-only save with a wrong or stale `If-Match` now returns 409 instead of 200. Any API client that relied on that was relying on the defect.
- No migration, so nothing for the owner-merge rule (`apps/api/alembic/`); no `.github/` change.

## 8. Not done / follow-ups
Mobile label and hint (needs a Flutter toolchain); `_coverage_ok` default-awareness with RW-02; load check of the weekly schedule at ~1,000 employees; everything in Phase 2 of `SHIFT_UX_IMPROVEMENT_PLAN.md`. **Stopped after Phase 1 as instructed.**
