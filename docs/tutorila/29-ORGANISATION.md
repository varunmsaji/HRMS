# 29 — Organisation

This module is the company's structure and the rules other modules look up. It does not decide whether someone was present. It answers "which calendar, which shift version, and which policy apply on this date?"

## 1. What gets created when a company registers

`register_company` is public. It checks password strength, refuses an email that already has a user (the unique index is the race backstop), then sets `app.company_id` to the new id **before** any RLS table is written. There is no tenant yet.

The company starts as `TRIAL` for `TRIAL_PERIOD_DAYS = 14`, or `PENDING_APPROVAL` with no trial clock when `company_approval_required` is on. The registering user is the primary membership and gets `COMPANY_ADMIN` only. The same transaction also inserts the other system roles (`HR_ADMIN`, `REPORTING_MANAGER`, `BRANCH_MANAGER`, `EMPLOYEE`) with their grants, unassigned, so a later invite has something to attach (doc 27). Payroll approve stays with company admin (maker ≠ checker).

Currency can change only while status is `TRIAL`. A suspended company rejects profile writes. Timezone can change only while no computed attendance exists for that scope (`TimezoneChangeBlockedError`). A silent zone edit would reinterpret hours that payroll already treated as evidence. A branch timezone change considers everyone ever assigned to that branch, including people who have since transferred.

Nothing here is hard-deleted. Deactivating a legal entity, branch, department, designation, grade, or shift is blocked while something active still points at it. A shift that was never used can be soft-deleted, and the caller must type the shift's name.

Departments nest under a branch, optionally under a parent. The parent walk rejects a cycle and caps depth at `DEPARTMENT_MAX_DEPTH = 5`.

## 2. Shift identity versus shift version

`Shift` is a name. The schedule is a `ShiftVersion`: `DRAFT` or `PUBLISHED`, effective-dated, with breaks and, for `SPLIT`, duty blocks. `create_shift` opens one empty draft. A second open draft is refused by a partial unique index.

`setup_shift` fills that draft and publishes it in one call unless asked not to. Publish locks the draft `FOR UPDATE`, so an in-flight edit either waits and then fails `If-Match`, or is included in what gets frozen. It validates the type:

* `FIXED`: start and end must differ.
* `FLEXIBLE`: a window is required; core hours are both or neither.
* `SPLIT`: at least two duty blocks, sequences `1..n`, no overlap, and they must span the shift. Block count is checked at publish, not while the draft is still being built.

If a published version is already open, the draft's `effective_from` must be after it, and the caller must send that version's token. The old row closes the day before the new one starts. A publish whose start falls in a closed attendance period is refused. Days already calculated against that shift from the new start are queued with reason `SHIFT_VERSION_PUBLISHED` (doc 25). `resolve_shift_version_as_of` is what an assignment checks so a shift with no published version on the start date is not assigned.

## 3. How a calendar day is classified

Pure function `classify_work_calendar_date`. Precedence, first match that decides the day:

1. A calendar exception always wins. `SHUTDOWN` and `SPECIAL_WORKING` and `SUBSTITUTE_HOLIDAY` return immediately. `CANCEL_HOLIDAY` only suppresses the holiday lookup, then weekly-off or working still applies.
2. Holiday calendars attached to the work calendar, in link order. The first list that has that date wins the name. A holiday outside its calendar's `valid_from`/`valid_to` does not count.
3. Weekly-off rules. Weekday is Python's `Monday=0`. `nth_in_month = -1` means the last such weekday of the month. Alternate weeks use the cycle start; a missing parity treats the start week as EVEN. If two rules match, the larger off-fraction wins.
4. Otherwise `WORKING`.

A hard holiday on a weekly off stays `WEEKLY_OFF` with `holiday_on_weekly_off`, and the fraction is left unset (a full day off, including the working half of a half-day weekly off). There is no automatic substitute holiday. Optional and restricted holidays are working days unless `restricted_holidays_are_off_by_default` is set. That flag is the only knob. `is_working` on a holiday row is forced to match `holiday_type == WORKING_HOLIDAY`; resolution reads the type, not the flag.

`working_fraction_of` is what leave consumes: 1.00 on a working or special-working day, `1 - off share` on a weekly off, 0 on a holiday or shutdown.

A range request is at most `MAX_CALENDAR_RANGE_DAYS = 100`. The range path loads holidays, rules, and exceptions a constant number of times and then loops the pure function. It is not a second engine.

## 4. Which calendar applies to this person

`resolve_policy_assignment` walks scopes, most specific first, and returns the first effective `policy_assignment`:

`EMPLOYEE > SHIFT > DESIGNATION > GRADE > DEPARTMENT > BRANCH > LEGAL_ENTITY > COMPANY`

The ids come from the assignment in force on that date. No assignment means only employee, then company. The shift id is the published roster's shift when there is one, otherwise the assignment's shift. A rostered day off has no shift of its own, so the SHIFT scope falls back to the assigned shift. Leave policies pass `leave_type_id`, because one scope can hold one assignment per leave type.

No match, or a match whose work calendar row is gone, is `config_incomplete=True`. The engine then fails closed to `CONFIG_ERROR` (doc 10). It does not assume a working day.

A separate `WEEKLY_OFF` assignment, if one resolves, replaces the pattern stored on the work calendar. The holiday composition still comes from the work calendar.

Assignments themselves are insert-new/close-previous, same version rules as an employee assignment. Overlap at one `(kind, scope, leave type)` is a GiST exclusion. You cannot assign a policy that has no open published version. Ending an open assignment below company level drops that scope so the next level applies.

Changing a holiday, an exception, a pattern, or a work calendar calls `request_calendar_recalc`. A dated change also reconciles approved leave (doc 24). Confirming a change through `CalendarImpactService` recomputes the preview under a company advisory lock and refuses a digest that no longer matches (`CalendarPreviewStaleError`). Locked periods are listed and not recalculated; the caller must acknowledge that.

## 5. What "set up" means

`company_setup_progress` records that registration finished. The live checklist does not. It is computed on each request: a published shift, a company-wide work calendar, a published attendance policy, and at least one active employee are required. Regularization, overtime, leave, and branches are listed and not required. Registration does not create an employee for the admin, so the people item stays open until someone is actually added.

## 6. What to say if asked

* Organisation resolves configuration. Attendance evaluates punches against it.
* Most specific scope wins, and a missing calendar is an error, not a default working day.
* Exception beats holiday beats weekly off beats working.
* A shift publish and a calendar edit do not rewrite closed periods. They queue a recalc of unlocked days.
* The registering admin is company admin only. The other roles exist so invites can grant them.
