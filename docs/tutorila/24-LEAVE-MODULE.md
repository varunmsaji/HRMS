# 24 — Leave module

Follow-up to [10 §4](10-ADVANCED-MODULES.md), which stopped at structure. This chapter is the formulas and the write path. ✅ means the cited function was read. ⚠️ means the surrounding method was not read line by line.

Files: `modules/leave/service.py` (4,503 lines), `year.py` (78), `approval_chain.py` (70), `policy_setup.py` (86), `reconciliation.py` (1,124). Router, repository, schemas and `decision_center.py` were not read through ⚠️.

The model docstring on `LeaveLedgerEntry` (`models.py` around the `entry_type` comment) still says only `ADJUSTMENT` is written and that accrual, application, encashment, carry-forward and comp-off "nothing writes them yet". That comment is **stale**. `service.py` writes all six types. Trust the service, not that paragraph.

## 1. What the balance is

`leave_ledger` is append-only (ADR-0004). The balance is `SUM(amount)` for `(company, employee, leave type)`. A correction is a new row. `amount` is signed `Numeric(6, 2)` and the migration forbids zero.

| `entry_type` (`schemas.py` `_LEDGER_ENTRY_TYPES`) | Sign in the writers I read | Who writes it |
|---|---|---|
| `ACCRUAL` | positive | monthly job, or yearly job on the leave-year start |
| `APPLICATION` | negative (`-(total_days − lop_days)`) | final approval; also an under-charge repair |
| `ADJUSTMENT` | either | HR manual adjust; comp-off reverse/restore/expire; cancel refund; over-charge refund |
| `ENCASHMENT` | negative | HR encashment, and year-end `ENCASH_EXCESS` |
| `CARRY_FORWARD` | negative (the lapsed days) | year-end lapse / cap |
| `COMP_OFF_CREDIT` | positive | hourly comp-off sweep |

System rows set `created_by_user_id` to null. Idempotency is `exists_for_cycle` / `insert_if_absent` / a claimed `leave_year_end_run` row, not an update.

## 2. Leave year ✅ (`year.py`, read in full)

Pure functions. Types: `CALENDAR`, `FINANCIAL`, `ANNIVERSARY`, `CUSTOM`.

| Type | Anchor |
|---|---|
| `CALENDAR` | 1 January. Not configurable. |
| `FINANCIAL` | 1 April (India). Not configurable. |
| `ANNIVERSARY` | the employee's `joining_date` month and day. Missing joining date raises. |
| `CUSTOM` | `start_month` / `start_day` on the company setting. Missing either raises. |

`leave_year_start_for` builds that month/day in `as_of`'s year. If `as_of` is before that date, the start is the previous year. `_safe_date` steps the day backward until the date exists, so a 29 February anchor in a non-leap year becomes 28 February.

`is_leave_year_start` is true only when `as_of` itself is that clamped anchor. The year-end sweep uses it. One company setting applies to everyone except `ANNIVERSARY`, which is per joining date.

`LeaveYearSettingService` is a singleton per company (`get_effective`, `peek_effective`, `upsert`). The body of those methods was not read ⚠️.

## 3. Policy setup and the statutory floor

`LeavePolicySetupService.setup` (`policy_setup.py`, read in full) does create policy → create version → optional publish → optional assignment, in one transaction, by calling the same service methods as the step-by-step routes. Assigning without `publish=True` raises `POLICY_NOT_PUBLISHED`. Assignment goes through `organisation.PolicyCoverageService.save_batch` with `policy_kind="LEAVE_POLICY"`.

`_annual_entitlement_days` ✅: `MONTHLY` rate × 12, `YEARLY` rate as-is, anything else (including a null rate) is 0 and does not trip the statutory floor. `_enforce_statutory_minimum` is called from publish ⚠️ (the comparison body was not read; the helper above is what it compares).

`_negative_floor` ✅: `negative_balance_floor` when `allow_negative_balance` is on, else 0. A null floor reads as 0.

## 4. Monthly accrual ✅ (`LeaveAccrualService`)

Beat calls this. It is not an HTTP route. One failing employee is a savepoint (`begin_nested`); the rest of the company continues. `SoftTimeLimitExceeded` is not swallowed.

The period is the **calendar month before** `as_of` (`_previous_month_bounds`). `as_of=2026-09-01` accrues 1–31 August, effective-dated on 31 August.

`run_due_months` looks back at most `ACCRUAL_CATCH_UP_MONTHS = 3`. During the first `window_days` of the month it also runs the month just ended. Older gaps need an operator.

Per employee, per balance-tracked active leave type:

1. Resolve `LEAVE_POLICY` as of the period end. No assignment, no version, or frequency other than `MONTHLY` → skip.
2. Rate must be present and `> 0`.
3. Worked days = calendar days of the period covered by employment spells (`_worked_days_in_period`). Spells do not overlap. A rehire in the same month adds both spells. **Unpaid leave does not reduce accrual** (comment: decision 20; a future LOP reduction has to be an explicit policy, not a silent deduction).
4. If `accrue_during_probation` is false and `employee.status == "PROBATION"`, skip the type. If they were confirmed during the month, subtract probation days (`_probation_days_in_period`, R-11) from worked days.
5. Skip if an `ACCRUAL` row already exists for this employee, type, and `effective_date=period_end`.

Formula (`_prorate_accrual_days`):

```
if worked_days >= days_in_month: amount = rate quantized to 0.01
else: amount = (rate * worked_days / days_in_month) quantized HALF_UP to 0.01
```

Amount `<= 0` is not inserted.

**Example (arithmetic of the function, not a captured fixture).** August has 31 days, rate 1.50, employed the whole month → 1.50. Joined 16 August → 16 days → `1.50 × 16 / 31 = 0.77419…` → **0.77**.

`YEARLY` accrual is not done here. It is credited on the leave-year start (§5), as the full `accrual_rate_per_cycle`, not prorated by the function above.

## 5. Year-end ✅ (`run_year_end_for_company`, `_year_end_for_employee`, `_year_end_split`)

Runs for each employee whose leave-year start is `as_of` or in the previous `catchup_days − 1` days (setting `leave_year_end_catchup_days`, default mentioned in the docstring as 5). The employee must have been employed on that start date. Ledger rows are dated on the **year start**, not on the catch-up day.

Order, inside one savepoint per employee:

1. Claim `leave_year_end_run`. A lost claim (already processed, or another runner holds it) returns 0. The claim rolls back if the employee fails, so the next day retries.
2. Accrue the previous calendar month first, if it was not accrued. An accrual that landed after the lapse would escape the cap.
3. For each balance-tracked type with a policy version effective on the year start: lock the balance, read `SUM`, then `_year_end_split`.

`_year_end_split(version, balance) -> (lapse, encash)` ✅. A balance `<= 0` is left alone (comment: recovered in full-and-final, not lapsed).

| `year_end_action` | Result |
|---|---|
| `LAPSE` | lapse = whole positive balance, encash = 0 |
| `CARRY_FORWARD`, no `max_carry_forward_days` | keep everything (0, 0) |
| `CARRY_FORWARD`, cap set | lapse = `max(0, balance − cap)`, encash = 0 |
| `ENCASH_EXCESS`, cap set | excess = `max(0, balance − cap)`; encash = excess, or `min(excess, max_encashment_days)` when that cap is set; lapse = excess − encash |

Lapse is a `CARRY_FORWARD` row of `−lapse`. Encash is an `ENCASHMENT` row of `−encash` with `reference_id` set to the policy version (payroll pays system encashments that have a reference). Then, if frequency is `YEARLY` and the rate is `> 0`, one `ACCRUAL` of the full rate, skipped if that cycle already exists.

**Example.** Balance 12, cap 10, `ENCASH_EXCESS`, `max_encashment_days` 1 → excess 2, encash 1, lapse 1. The ledger loses 2 and payroll is told about 1. Balance 12 with `CARRY_FORWARD` and cap 10 → lapse 2, encash 0.

## 6. Comp-off ✅ (`LeaveCompOffService.credit_company` and `expire_company`)

Leave never writes attendance tables. It reads terminal comp-off overtime facts.

No designated comp-off leave type → the sweep returns 0. A fact with no `comp_off_day_length_minutes` (or `<= 0`) is skipped. The code does not invent a day length.

```
amount = (comp_off_minutes / comp_off_day_length_minutes) quantized HALF_UP to 0.01
```

One `COMP_OFF_CREDIT` per overtime record (`reference_id = overtime_record_id`). Spending it is an ordinary leave application against that leave type.

If the overtime day is later a full-day leave or an on-duty day, `_reverse_credit_for_leave` writes an `ADJUSTMENT` of `−credited`, but only when the current balance still covers the whole credit. It will not drive the balance negative; the next sweep retries. Cancelling that leave restores the same amount. If the expiry date has already passed, the restore and the expiry adjustment are written together so the restored credit is not spendable.

`expire_company` is not FIFO. For each credit whose overtime `comp_off_expiry_date` is on or before `as_of`, and which has no expiry adjustment yet (`reference_id = credit.id`), it writes `−credit.amount` only if the **current pooled balance** is at least that amount. Spending a newer credit first can leave an older credit unexpired. That generosity is stated in the docstring.

## 7. Applying for leave ✅ (`LeaveApplicationService.submit`)

Validation order, after the employee is in scope and in this company:

1. Advisory lock `lock_employee_leave_dates` (held to commit). Taken before the other checks so it orders against a concurrent submit and against termination.
2. Every date in the range must fall inside employment (`_ensure_within_employment`).
3. The attendance period covering those dates must still be open.
4. Combination rules: an overlapping active application of another type is blocked only when a pairwise rule says `allowed=False`. No rule means allowed.
5. A published `LEAVE_POLICY` must resolve as of `start_date`.
6. Calendar span `(end − start) + 1` must be `<= policy.max_consecutive_days` (schema cap `MAX_LEAVE_REQUEST_DAYS = 90` is a separate, earlier bound).
7. Probation block only when `allowed_during_probation` is false.
8. On-behalf vs self-service flags, half-day flag, `max_backdated_days` against the **company-local** business date, reason, attachment, `max_requests_per_month` counted from the company-local month start.
9. Day breakdown (§8). Cross-application sandwich days can widen the range; employment and period are checked again on the widened range.
10. Same leave type on one date cannot exceed that day's cap (existing active fraction + this fraction).
11. If the type `requires_balance`: balance, minus still-`SUBMITTED` days when `reserve_balance_on_submission` is true, plus `_negative_floor`, must cover `total_days`.

Approver snapshot is taken from the assignment **as of `start_date`**, not from today's org chart. `AUTO` has no stage and calls `_approve_internal` in the same request. `HR` starts at HR. Otherwise `effective_stage_sequence` (`approval_chain.py`, read in full):

| Chain | Nominal stages |
|---|---|
| `MANAGER` | MANAGER |
| `MANAGER_THEN_HR` | MANAGER, HR |
| `MANAGER_THEN_HOD_THEN_HR` | MANAGER, HOD, HR |
| `HR` | HR |
| `AUTO` / unknown | empty; callers branch before this |

A stage whose person did not resolve is dropped. HR needs no person, so it stays. If every identity stage drops, the sequence becomes `("HR",)` even for a plain `MANAGER` chain. A department head who is the applicant is treated as unresolved so the request cannot stick on self-approval. `next_approval_stage` recomputes that same sequence from the two ids stored on the row. It does not re-read the org chart.

## 8. Sandwich rule ✅ (`_compute_day_breakdown`)

Working share comes from the work calendar, and a published roster outranks it: a rostered day off consumes nothing; a rostered working day on an off day consumes a day. An unresolved calendar fails closed.

With the sandwich flag on, a run of non-consuming days **between two consuming days of this same application** becomes consuming. Those generated days are fraction `1.00`. Other consuming days keep their working share. A half-day request is only legal when start and end are the same date; the fraction is then `min(share, 0.50)` and is not a sandwich day.

Weekends that sit between two different applications of the same type are `_cross_application_bridges` (R-02), charged to the later application. That method's pairing loop was not read line by line ⚠️; submit calls it only when the sandwich flag is on.

## 9. Final approval and the debit ✅ (`_cover_from_balance`, `_apply_approval`)

`_get_reviewable`: status must be `SUBMITTED`. The caller cannot be the applicant. `MANAGER` / `HOD` must be the snapshotted person. HR needs a company-wide approve grant, or the employee's branch in the caller's branches (`_hr_stage_allowed` body ⚠️).

On the approving write, in the same transaction:

1. Lock the employee's leave dates, then take the **shared** attendance-period-close lock (submit-with-AUTO and approve use this order so they cannot deadlock with an exclusive period finalize).
2. If the type tracks balance, re-read it under `lock_balance`. Available = balance + negative floor. If `total_days` fits, nothing is LOP. If it does not fit and `excess_as_lop` is false, raise. If it is true, walk days in order and cover whole days until the remainder cannot cover the next day. That day and every later day are LOP. A partial remainder is not spent.
3. Sync one `LeaveProjectionService` row per day. If any day is in a closed period, the whole approval rolls back.
4. Insert one `APPLICATION` row of `−(total_days − lop_days)` when that quantity is positive. LOP days are not debited.

Cancel of a still-`SUBMITTED` application has no ledger effect. Cancel of an `APPROVED` one is in [34 §1](34-LEAVE-AND-ATTENDANCE-DECISIONS.md): who may do it, the offsetting `ADJUSTMENT`, and the sandwich days that get released.

## 10. Calendar reconciliation ✅ (module docstring and the repair rules; the apply loop was not read line by line)

`reconciliation.py` exists because an approved breakdown is frozen at submit, while the calendar can change afterwards.

* Over-charge (a holiday added inside the leave): cancel that day's projection, remove the day row, refund with a new `ADJUSTMENT`. The original application row is not edited.
* Under-charge (a holiday removed): debit with a new `APPLICATION` and add the day, if balance plus the negative floor covers it. Otherwise open a `leave_balance_shortfall` and do **not** convert the day to LOP. Period close stays blocked.
* Dates inside a closed attendance period are counted as protected and are not rewritten.
* Cross-application sandwich days are not treated as over-charges.
* A repeated run that finds no difference writes nothing.

`request_calendar_recalc` calls `reconcile_after_calendar_change` only for a **dated** change. A calendar-wide pattern edit does not rewrite approved leave.

## 11. Still unread in this module

Router bodies, repository SQL, `create_adjustment` / `create_encashment` field checks, and the body of `_apply_closed_year_rule` past its docstring. The decision center and the reconciliation apply loop are in [35](35-DECISION-SCREENS-AND-REPAIR.md). Cancel and `_reverse_approval` are in [34 §1](34-LEAVE-AND-ATTENDANCE-DECISIONS.md).
