# 25 — Attendance orchestration

The pure engine is [10 §1](10-ADVANCED-MODULES.md) (`calculation.evaluate_day`). This chapter is the other half: who loads the inputs, who writes `attendance_day`, and who is allowed to do it again. ✅ on the methods named below. Overtime recompute, regularization apply, and the period-validation buckets are in [34](34-LEAVE-AND-ATTENDANCE-DECISIONS.md). Summary KPI math, reports, and geofence were not read line by line ⚠️.

`AttendanceDayService` lives in `modules/attendance/service.py`. The class docstring is the contract: no calculation rules here, no database access in `calculation.py`.

## 1. One employee-date (`calculate` → `_calculate`)

`calculate` (line 4212) is the only public entry the route, the punch, the sweep and the range task share.

1. `_ensure_employee_visible`. `scope=None` means an internal caller: the employee must belong to the company, and data-scope is not applied. A route passes the caller's scope. A miss is `NotFoundError` and writes nothing.
2. `bounded_waits` with `attendance_lock_timeout_ms` and `attendance_statement_timeout_ms`. A punch may pass a shorter `lock_timeout_ms` and give up. A timeout rolls the transaction back.
3. `target_date is None` becomes `business_today(company.timezone)`. The method does not call `date.today()`.
4. `_ensure_date_open` refuses a closed attendance period (`ATTENDANCE_PERIOD_CLOSED`), including a date that has no day row yet.
5. `get_by_employee_date_for_update` (`FOR UPDATE`) **before** the input build, so a punch-triggered calculate and the nightly sweep cannot both read a stale row. A locked row raises `AttendanceDayLockedError` (`ATTENDANCE_DAY_LOCKED`). `FOR UPDATE` locks nothing if the row does not exist yet; the insert handles that race below.
6. `_build_calculation_input` then `evaluate_day`.
7. `_resolve_ot_decision` may replace the engine's overtime numbers on the row that is about to be written. On a full-day `LEAVE` (`leave_fraction >= 1`) or an `ON_DUTY` day, a decision that is already frozen is left as decided and the day keeps the engine's zeros, so cancelling the leave can bring the minutes back on the next recompute. What each status does on a recompute is in [34 §2](34-LEAVE-AND-ATTENDANCE-DECISIONS.md).
8. Insert or replace. First insert is inside a savepoint. A unique-constraint loss re-reads the winner `FOR UPDATE` and falls through to the replace branch. A locked winner still raises. Replace increments `calculation_version` and replaces derived fields (not a patch). Then `_sync_overtime_record` ⚠️ and `replace_breaks` for the engine's break list. One audit row: `ATTENDANCE_DAY_CALCULATED` or `ATTENDANCE_DAY_RECOMPUTED`.
9. If this day changed its late flag, its excess-break-day flag, or the minutes it counts toward a weekly/monthly overtime cap, `_recompute_later_days_of_month` recalculates later days. Those later calls pass `recompute_later_days` in a way that does not cascade forever (the flag is the `calculate` parameter defaulting to true; the later-day helper was not read line by line ⚠️). A policy with neither cap skips the cap half of that pass.

Calling calculate again on the same punches and versions is the recompute. It is idempotent in the engine's sense. It is not idempotent across the overtime-cap dimension if sibling days move, which is why step 9 exists (engine docstring, doc 10).

## 2. What `_build_calculation_input` loads ✅ (lines 5037–5437)

Read through the return. Each item is a query or a call, then a plain value on `AttendanceCalculationInput`.

| Input | Source |
|---|---|
| `population_status` | `ACTIVE` if an employment spell covers the date. Otherwise `EXITED` if any spell ended on or before the date, else `NOT_JOINED`. Punches are passed to the engine only when `ACTIVE`. |
| Shift | `WorkScheduleResolver.resolve`: published roster, else the assignment's shift, else none. Break overrides are layered on; shift rows are not edited. |
| Roster flags | week-off override and holiday-working override from that resolution. A week-off roster row has no shift; overtime eligibility then comes from the assignment's usual shift (`off_day_shift_ot_eligible`). |
| Calendar | `CalendarResolutionService.resolve_for_employee`. `config_incomplete` leaves `calendar_day_type` null so the engine fails closed. Weekly-off fraction defaults to `"1.00"`. |
| Attendance policy | `PolicyResolutionService.resolve("ATTENDANCE_POLICY")`. Version fields become `PolicyInputs`; hour, late and early bands are loaded as `BandData`. |
| Prior late / excess-break counts | Only if the version sets `lates_to_half_day_count` or `excess_break_days_to_half_day_count`. Window is the calendar month **before** this date. The window name in schemas is only `MONTH`. |
| Overtime policy | Same resolver, kind `OVERTIME_POLICY`. Remaining weekly minutes: cap minus minutes counted from Monday through yesterday (`target_date.weekday()`, so Monday is 0). Remaining monthly minutes: cap minus the 1st through yesterday. Later days in the week are not counted, so the result does not depend on calculation order. |
| Regularization policy version id | Resolved and stored on the day. It is not an engine input. |
| Punches | `PunchOwnershipService.owned_punches`. Neighbours' claims are compared so one punch has one owner. |
| Break events | `list_for_date`, converted with `to_event_data`. `day_open` is true while `now` is still inside the ownership window (or the schedule load window if there is no claim). |
| Leave | Active `leave_day_projection` rows for this employee-date → `LeaveOverlayEntry`. |
| Early departure / on duty | An **approved** regularization of type `EARLY_DEPARTURE_APPROVAL` or `ON_DUTY` for this date. Read fresh every calculate; not cached on the request row. |

The version ids stored beside the result are shift, shift version, work calendar, attendance policy version, overtime policy version, regularization policy version, and the on-duty request id.

## 3. Recalc queue ✅ (`recalc.py`, module docstring and `request_recalc` / `process_company_requests`)

A shift publish, assignment, roster edit, swap approval, policy change or calendar change used to leave old `attendance_day` rows stale until a punch, the 3-day trailing sweep, or a manual range happened to touch them. Days older than three days could keep the old answer into payroll.

`request_recalc` inserts `attendance_recalc_request` in the **caller's** transaction and, on commit only (`defer_until_commit`), enqueues `attendance.process_recalc_requests` for that company. The kick is at-most-once. Beat's `attendance-run-recalc-requests` (every 5 minutes) picks up a request whose kick was lost.

`date_to` is clamped to the company's `business_today`. A range that starts after today inserts nothing.

The processor (`process_company_requests`):

* `BATCH_SIZE = 50` pending requests, oldest first.
* Recalculates **existing, unlocked** day rows in the range, narrowed by employee and/or the shift the day was calculated against. One employee-date per transaction, via `tasks._calculate_employee_dates`.
* Dates with no row are not created. The sweep, a punch, or calculate-range still do that.
* A locked day or a finalized period is skipped.
* A failure increments `attempts`. At `MAX_ATTEMPTS = 5` the request is closed with the last error and logged at error level. It stays in the table.
* Doing the work twice is safe; it costs time.

`request_calendar_recalc` (read through the date/people rules, not every SQL branch): a dated holiday or exception also calls leave `reconcile_after_calendar_change` in the same transaction (doc 24 §10). A pattern or calendar edit with no single date queues from the oldest unlocked day through today, and does not rewrite approved leave. Employee-scoped assignments queue that employee; a shift-scoped assignment queues that shift's days; a wider scope, or no assignment found, queues the company.

## 4. Period close ✅ (`AttendancePeriodService.finalize`, line 8724)

State is `OPEN` → `CLOSED`. Create opens immediately. `reopen` (docstring only ⚠️) clears `is_locked` on the days this close locked. It does not recompute by itself.

`finalize`, one transaction:

1. Exclusive `lock_attendance_period_close`. Leave approval holds the shared side of the same lock, so a close cannot freeze a summary while an approval is still recalculating days, and an approval cannot start until the close commits.
2. Only an `OPEN` period.
3. `_recalculate_open_days`: every unlocked day the period owns is recalculated (R-09) so a holiday or a back-dated shift/policy/assignment is in the numbers validation reads. Days with no row stay in the `EMPLOYEES_WITHOUT_ATTENDANCE` bucket. If validation then blocks, the recalculation rolls back with the request.
4. `_run_validation` fresh. The close does not trust `last_validation_status`. Anything other than `READY` raises `AttendancePeriodFinalizationBlockedError`. The blocking reasons are not persisted on this path; `POST .../validate` is the call that stores a `BLOCKED` result. The buckets are listed in [34 §4](34-LEAVE-AND-ATTENDANCE-DECISIONS.md).
5. Version-guarded update to `status='CLOSED'` **before** day rows and the summary are written. A losing concurrent close fails here, before those locks. A later failure rolls the status write back too.
6. `_apply_incomplete_lock_resolution` and `_withdraw_overtime_at_lock` ⚠️ (an `INCOMPLETE` day resolved as absent pays no overtime).
7. Aggregate the day rows, `_assert_summary_reconciles` (PAY-003), replace `attendance_period_summary`.
8. `bulk_lock` those days (`is_locked`, `locked_period_id`).
9. Action `CLOSED` and audit `ATTENDANCE_PERIOD_CLOSED`.

Payroll is documented, in `closed_period_for_month`'s docstring, as reading only a `CLOSED` period. That method was not read line by line ⚠️.

## 5. Summary and the manager-stage list

`AttendanceSummaryService.summary` ✅ through the window guards (line 372): `date_from <= date_to`, `date_to` cannot be after the company today, and the window is at most `MAX_SUMMARY_DAYS = 92`. The comparison day defaults to seven days before the focus date. Today's open days need the company timezone; without it nothing is "in progress". The KPI queries under that (`_per_day`, `_kpis`, `_punctuality`) were not read ⚠️.

`pending_approvals.list_pending_manager_stage_ids` ✅ (the whole 69-line module). It returns ids only, for the employment module's "this manager change leaves requests behind" warning. Counted rows are regularization requests in `SUBMITTED` / stage `MANAGER`, and overtime records in `PENDING` / stage `MANAGER`, whose snapshotted manager is not `excluding_manager_id`. `None` means the manager is being removed, so every such request counts. An HR-stage request is not included.

## 6. Where the rest went

Overtime approve, the summary rate, reports, the muster, and geofence are in [35](35-DECISION-SCREENS-AND-REPAIR.md). The decision rules, the regularization apply, and the validation buckets are in doc 34. `_sync_overtime_record` past the decision dict, and the reject method's field list, were not read line by line. The approve rules in doc 35 are the ones an interviewer asks.
