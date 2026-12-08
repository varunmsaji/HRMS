# 10 — Advanced Modules

Chapters: §1 Attendance calculation engine · §2 Punch ownership & shifts (summary) · §3 Payroll engine · §4 Leave (structure only) · §5 Background jobs (complete beat schedule) · §6 Not-yet-deep-dived modules.

Depth legend: ✅ read and explained; ⚠️ read at signature/docstring level; ❓ not read.

---

## 1. Attendance calculation engine ✅ (`modules/attendance/calculation.py`, 3,716 lines)

### 1.1 Architecture
* **Pure functions + frozen dataclasses**, "no DB access, directly unit-testable" (module docstring). The DB-touching orchestration (load punches, policies, shift, calendar, leave; write `attendance_day`) is in `attendance/service.py` (9,256 lines — the largest file in the repo) which builds an `AttendanceCalculationInput` and calls **`evaluate_day(inputs) -> AttendanceCalculationResult`** (line 1884).
* **`ENGINE_VERSION = 16`** (line ≈108). Stored in `attendance_day.engine_version` and in `computation_snapshot`. Rule: *bump it whenever a change alters any output for unchanged inputs.* The docstring above it is a changelog from engine 1 → 16 (e.g. 4 = flex-shift lateness from end of start window; 10 = same-instant OUT/IN pair OUT first so results don't depend on load order; 12 = checked-in-not-yet-out counts as present; 14 = grace credited to hour-band lookup only; 16 = owner decisions D-01…D-04). **Read this changelog first when a status surprises you** — it is the most compact statement of the business rules.
* Known documented simplifications (module docstring): SPLIT shifts judged per duty block, not by sub-minute partial coverage; no auto-deduction of a scheduled break with zero punched gap (only detected gaps); overtime depends on sibling-day state (`remaining_weekly/monthly_minutes`) so recomputation is not strictly idempotent across that dimension; half-day leave handled with block-level, not minute-level, rules (later engines refine this).

### 1.2 Inputs (`AttendanceCalculationInput`, line 271) 
Employee id, `attendance_date`, **IANA timezone name**, `population_status` (ACTIVE / NOT_JOINED / EXITED), `calendar_day_type` (WORKING / WEEKLY_OFF / HOLIDAY / …), `policy` (`PolicyInputs`: bands, grace, duplicate-punch window, missing-shift/punch behaviour, mark-credit ceiling …), `ot_policy`, `shift` (`ShiftInputs`: type FIXED/FLEXIBLE/SPLIT, times, breaks, duty blocks), `punches` (`PunchData`), `break_events`, `leave_entries` (`LeaveOverlayEntry` fractions/half/paid), roster overrides (week-off / holiday-working), `prior_day_window_end` (ownership of overnight punches), `on_duty_approved`, cumulative counters (`prior_late_days_in_window`, `prior_excess_break_days_in_window`), pay basis & holiday info for daily-wage staff.

### 1.3 Pipeline inside `evaluate_day` (lines 1884–2052)
```mermaid
flowchart TD
  A[start: build snapshot of inputs + derived_inputs] --> B{population_status ACTIVE?}
  B -- no --> T1[NOT_JOINED / EXITED — terminal]
  B -- yes --> C{timezone resolvable?}
  C -- no --> T2[CONFIG_ERROR unresolvable_timezone]
  C -- yes --> D[no shift & prior-day overnight window? drop punches the previous day already owns]
  D --> E{roster week-off override and no punches?}
  E -- yes --> T3[NOT_EXPECTED, then overlays]
  E -- no --> F{calendar_day_type is None?}
  F -- yes --> T4[CONFIG_ERROR no_calendar_resolved]
  F -- no --> G{policy is None?}
  G -- yes --> T5[CONFIG_ERROR no_policy_resolved]
  G -- no --> H{shift is None?}
  H -- yes --> H1[no punches: NOT_EXPECTED on off-day else ABSENT/INCOMPLETE per missing_shift_behaviour; punches: _evaluate_no_schedule]
  H -- no --> I[day_type: half weekly-off counts as WORKING]
  I --> J[collapse duplicate punches within window; drop stray same-direction punches]
  J --> K{not_expected and no punches?}
  K -- yes --> T6[NOT_EXPECTED]
  K -- no --> L[pair_punches IN→OUT, orphans]
  L --> M{shift SPLIT with duty blocks?}
  M -- yes --> N1[_evaluate_split]
  M -- no --> N2[_evaluate_fixed_or_flex]
  N1 & N2 --> O[_apply_overlays: leave, on-duty, half weekly off]
  O --> R[AttendanceCalculationResult]
```
Notes:
* **Fail closed** at three places (timezone, calendar, policy) → `CONFIG_ERROR`, never a guessed status. `_paid_lop_fraction("CONFIG_ERROR")` returns paid 0 / LOP 0 and the comment says such days are *not sent to payroll*.
* **Timezones:** `resolve_timezone`, `punch_window_utc`, `local_time_to_utc`, `calendar_day_window_utc` convert local shift times to UTC instants using `zoneinfo`; business dates come from the **resolved IANA zone** — never from the host clock. Overnight shifts place the punch window across midnight; `punch_ownership.assign_owners` (module) decides which date owns an ambiguous punch.
* **Duplicate collapsing** (`collapse_duplicate_punches`, line 656) is the "load-bearing dedup" — punches are append-only facts, duplicates are tolerated at write time and neutralised at calculation time.
* **Pairing** (`pair_punches`, 710): sorts, pairs IN with next OUT; same-instant OUT-before-IN (engine 10); leftover = `orphans` → `missing_punch`.
* **Breaks** (`compute_breaks`, 1221; `match_breaks`, 876; `pair_break_events`, 1055): matches punched gaps and break events to the shift's break rules by *overlap*; automatic deduction when configured; `excess_break_minutes`, unresolved/active break flags.
* **Hour bands / classification:** `lookup_band`, `scale_hour_bands` (scale to the net scheduled minutes), `grace_band_credit` (grace credited to band lookup only, bounded by *both* the grace and the minutes actually missed), `mark_credit_snapshot` (late/early marks credit ≤ `mark_credit_ceiling_minutes`, default 59).
* **Status resolution** (`_resolve_primary_status`, 3642): `worked_minutes == 0` → NOT_EXPECTED / INCOMPLETE / ABSENT (ABSENT only if policy says so — "ABSENT is harsh and must be an explicit policy choice"); missing punch → INCOMPLETE unless policy `ABSENT`/`AUTO_CLOSE`; hour band gives PRESENT/HALF_DAY/ABSENT; **no band covering the worked minutes → `CONFIG_ERROR`** (H-01, never silently PRESENT); then *the harshest verdict wins* among hour band, late band, early band, core-hours override, cumulative-late override (`severity = PRESENT 0 < HALF_DAY 1 < ABSENT 2`, AR-05).
* **Paid/LOP fractions** (`_paid_lop_fraction`): PRESENT → paid 1.00 / LOP 0; HALF_DAY → 0.50 / 0.50; ABSENT → 0 / 1.00; NOT_EXPECTED → 1.00 / 0; INCOMPLETE & CONFIG_ERROR → 0/0. Invariant stated in the result docs: **paid + lop + unpaid_off = 1.00 for every employed day.** Fractions are `Decimal`-as-string, converted by the service.
* **Overlays** (`_apply_overlays` 2089): half weekly-off credit (PAY-012), approved **leave** (`_apply_leave_overlay` 2138; precedence per architecture §19.4; "work on leave" policy `PRESENT_CANCEL_LEAVE_HINT` keeps the punch outcome and sets `work_on_leave_flagged` — attendance **never writes the leave ledger**), **on-duty** (`_apply_on_duty_overlay` 2273).
* **Overtime** (`detect_overtime` 1827; `classify_ot_day` 1737 → NORMAL/WEEKLY_OFF/HOLIDAY/NIGHT; `resolve_is_night_ot` 1773): minutes detected vs approved (`ot_pending`), rounding (`round_minutes`, `apply_rounding` — NEAREST rounds midpoints up), comp-off minutes earned, weekly/monthly caps via `remaining_*_minutes`.
* **Regularization** is *not* a status branch in the engine: it is applied upstream by writing synthetic punches (WD-28 decision 1).

### 1.4 Orchestration ✅ — full write-up in [25-ATTENDANCE-ORCHESTRATION](25-ATTENDANCE-ORCHESTRATION.md)
`AttendanceDayService.calculate()` is the single entry (route, punch, sweep, range). It checks visibility, bounds lock and statement waits, refuses a closed period and a locked day, takes `FOR UPDATE` before building inputs, calls `evaluate_day`, and inserts or replaces derived fields. A first-insert unique-constraint race retries as a recompute inside the same call. `recalc.py` queues `attendance_recalc_request` in the writer's transaction and kicks a worker after commit; Beat every 5 minutes picks up a lost kick. The queue repairs existing unlocked rows only. `finalize` recalculates unlocked days, validates, then closes and freezes the summary. `tasks.py::TRAILING_DAYS = 3` recalculates the last 3 days nightly.

### 1.5 Worked example
Shift 09:00–18:00 (9 h), 1 h unpaid lunch, policy grace 10 min, hour bands: ≥8 h PRESENT, ≥4 h HALF_DAY, else ABSENT. Employee punches IN 09:07, OUT 18:05, lunch gap 60 min matched to the break rule.
* gross span = 8 h 58 m; unpaid break 60 m → worked 7 h 58 m = 478 min.
* Arrival 7 min after start is inside the 10-min grace ⇒ no late *mark*. Net worked is 2 min short of the 480-min net schedule, which on its own would miss a ≥480 band. Per engine 14 (`grace_band_credit_detail`, line 2849) the grace credit given to the **hour-band lookup only** is *at most the grace and no more than the minutes actually missed* — here that lifts the lookup value to ≥480 ⇒ PRESENT. The exact "minutes missed" definition (late+early minutes vs. shortfall) is in `grace_band_credit_detail` ❓ — read it before relying on edge cases.
* `worked_minutes` stays 478 and raw `late_minutes` stays 7 (stated in the engine-14 changelog: "Worked minutes, overtime and the raw late/early figures are unchanged").
* Result: `attendance_status=PRESENT`, paid 1.00, LOP 0.00, `is_late` False.
(Numbers are an illustration of the documented rules, not a captured test fixture; the real fixtures are `tests/fixtures/day_display_table.json` and `tests/unit/modules/attendance/*` ❓ names.)

### 1.6 Failure scenarios & debugging
| Symptom | Cause | Where to look |
|---|---|---|
| `CONFIG_ERROR` | no policy/calendar resolved, unresolvable timezone, hour bands with a gap | `snapshot.reason` in `attendance_day.computation_snapshot`; policy assignment (`policy_assignment`, `/policy-resolution` page) |
| `INCOMPLETE` | orphan punch / zero punches with default missing-punch behaviour | punches list; regularization |
| Status differs after deploy | engine version bump | compare `engine_version` rows; read the changelog |
| Day will not recalc | period locked | `attendance_period.status`, `locked_period_id` |
| Mobile and web metrics differ | parity fixture drift | `tests/fixtures/attendance_metrics_parity.json` (commit "align attendance metrics between web and mobile") |

**Testing strategy:** pure functions ⇒ table-driven unit tests in `tests/unit/modules/attendance/`; DB behaviour in integration tests; contract fixtures consumed by mobile tests. 

---

## 2. Shifts, rosters and punch ownership ⚠️
`work_schedule.py` (`WorkScheduleResolver`), `shift_window.py`, `punch_ownership.py`, `schedule_service.py`, `organisation/shift_setup.py`, tables `shift`, `shift_version`, `shift_break`, `shift_duty_block`, `shift_roster`, `shift_swap_request`, `employee_workplace_authorization`. Resolution order (from `service.py` comment): a **published roster entry** for the date, else the assignment's default shift. Shift versions are immutable once published; an uncommitted working-tree change adds draft-concurrency handling (`test_shift_draft_concurrency.py` is untracked — someone else's in-progress work, not documented here). Types FIXED / FLEXIBLE / SPLIT. ❓ Details of publish/draft rules not read.

---

## 3. Payroll engine ✅ (`modules/payroll/engine.py`, 701 lines; `statutory.py`, `income_tax.py`)

The engine is pure. The run that calls it, the closed-attendance gate, maker-checker, and finalise locks are in [33-PAYROLL-ORCHESTRATION](33-PAYROLL-ORCHESTRATION.md).

### 3.1 Pay-run state machine ✅
`DRAFT → INPUTS_LOCKED → COMPUTED → APPROVED → FINALISED → PAID` (`payroll/models.py:180`, `schemas.py:493 PAY_RUN_STATUSES`); rollback to DRAFT/INPUTS_LOCKED allowed before FINALISED; FINALISED/PAID never change (DB-level protection migration `20261013090000_payroll_finalised_immutable`). Permissions: `PAYROLL.RUN_PROCESS` (create, lock, compute, acknowledge variances, rollback) vs `PAYROLL.RUN_APPROVE` (approve, finalise, mark paid); **D9: whoever last computed cannot approve**. `payroll-finalise` advisory lock per legal entity prevents two runs consuming the same arrears.

### 3.2 Principle: pure function of a snapshot
"one employee's pay for one month is a function of the inputs snapshotted when the run's inputs were locked (ADR-0005), so recomputing a run always gives the same answer and every figure carries its trace (FR-PAY-024)". `employee_input_from_snapshot` (line 606) rebuilds `EmployeeInput` from the stored JSON; `compute_employee(inputs) -> EmployeeResult` (line 232).

### 3.3 Algorithm (`compute_employee`)
1. **Gates** (return issues, no lines): no attendance summary; paid_days None; zero employed days; **paid days > employed days** (PAY-B02 — otherwise silent overpay); structure component codes colliding with computed-line codes (PAY-B03).
2. **Segments:** the month is split where any input changes (CTC revision, new structure version, legal-entity transfer). `weight = employed_days / total_employed`; `paid_segment = paid_days × weight`.
3. **Per component line:** if `is_prorated`: `amount += monthly × paid / days_in_month`; else `amount += monthly × weight`. Statutory CTC-split lines `EMPLOYER_PF`, `EMPLOYER_ESI` are skipped (the run computes employer contributions from statute). Track `basic_full`, `gross_full`, PF-wage and ESI-wage flags.
   *Decision 17:* LOP is therefore already excluded from every prorated earning — there is no separate LOP deduction line (it would count LOP twice).
4. **Rates:** monthly staff: `hourly = Basic_full ÷ (days_in_month × 8)`, `day_rate = Basic_full ÷ days_in_month` (falls back to gross with a `BASIC_MISSING` warning). Daily-wage: `hourly = daily_rate ÷ 8`; wages = `daily_rate × paid_days`.
5. **Overtime:** per OT item `minutes ÷ 60 × hourly × multiplier` (multiplier from the OT policy version for that day class; **missing multiplier = ERROR line, never guessed**). Overtime is ESI wage but not PF wage.
6. **Leave encashment:** `days × day_rate`.
7. **Statutory** (`compute_statutory`): PF (employee, employer split EPS/EPF, EDLI, admin; wage ceiling; VPF), ESI (rounded *up* to the next rupee; exemption by average daily wage), Professional Tax (state slabs, month overrides, gender), LWF (state, listed months). All rates come from effective-dated **data** snapshotted with the run (BR-10: never hard-coded; seeded defaults "marked unverified until compliance signs them off").
8. **Arrears:** each earlier finalised month is recomputed in full; difference becomes `ARR_<component>` lines.
9. **TDS** (`compute_tds`, new regime only, cash-basis on this month's gross incl. arrears, YTD from the snapshot).
10. **Totals:** `gross = Σ EARNING`, `deductions = Σ DEDUCTION`, `employer = Σ EMPLOYER_CONTRIBUTION`, **`net = gross − deductions` with no rounding** (D8). Checks: NEGATIVE_NET (error), ZERO_NET (warning), BANK_MISSING / BANK_ACCOUNT_MISSING (errors when net > 0).
11. Lines sorted by `(display_order, component_code)`, each with a `trace` dict (`formula`, `days_in_month`, `paid_days`, `parts` per segment).

### 3.4 Rounding / money rules
Integer paise throughout; `Decimal` intermediates; `_paise()` rounds `ROUND_HALF_UP`; statutory amounts round to rupee (half-up, or *up* for ESI); **no net-pay rounding to the rupee**. 

### 3.5 Worked example (illustrative arithmetic, not a fixture)
Month 30 days, paid_days 27, one segment employed 30 days. Structure: BASIC ₹20,000 prorated, HRA ₹8,000 prorated, a non-prorated allowance ₹1,000.
* BASIC = 20,000 × 27/30 = ₹18,000.00; HRA = 8,000 × 27/30 = ₹7,200.00; allowance = ₹1,000.00 (weight 1).
* gross = ₹26,200.00. OT 120 approved minutes at multiplier 1.5: hourly = 20,000/(30×8) = ₹83.3333…; OT = 120/60 × 83.3333 × 1.5 = ₹250.00.
* PF wages = BASIC earned 18,000 (flag `is_pf_wage`) → employee 12 % = ₹2,160 (if rate data says so and ceiling opt-out applies; the actual % comes from `statutory_rate` rows, not code).
* net = gross + OT − deductions, shown to the paisa.

### 3.6 Debugging & tests
Issues list on `pay_run_employee` shows `code`, `severity` (ERROR blocks, WARNING doesn't). Reproduce a figure by loading the snapshot and calling `compute_employee` in a unit test; trace lines tell you which segment/part produced it. Tests: `tests/unit/modules/payroll/*`, integration payroll suites ❓.

---

## 4. Leave ✅ formulas — full write-up in [24-LEAVE-MODULE](24-LEAVE-MODULE.md)
Tables: `leave_type`, `leave_policy[_version]`, `leave_application[_day|_action]`, `leave_ledger`, `leave_year_setting`, `leave_year_end_run`, `leave_combination_rule`, `statutory_leave_minimum`, `leave_balance_shortfall`. The ledger is append-only (ADR-0004). Monthly accrual prorates `rate × worked_days / days_in_month` (half-up, 0.01) and does not deduct LOP. Year-end uses `_year_end_split` (lapse / carry-forward cap / encash the excess) and then credits `YEARLY` accrual. Comp-off days are `minutes / comp_off_day_length_minutes`, never a guessed length. Approval re-checks the balance under a lock and debits `-(total_days − lop_days)`. The `LeaveLedgerEntry` docstring that says those entry types are not written yet is stale.

---

## 5. Background jobs — complete Beat schedule ✅ (`core/celery_app.py:77-162`)

| Entry | Task | Schedule (Celery `crontab`; timezone per app config ❓) |
|---|---|---|
| leave-run-monthly-accrual | `leave.run_monthly_accrual` | daily 01:00 (acts in first `leave_accrual_run_window_days` days of month; later only catches up) |
| leave-run-comp-off-credit-sweep | `leave.run_comp_off_credit_sweep` | hourly :00 |
| leave-run-comp-off-expiry-sweep | `leave.run_comp_off_expiry_sweep` | daily 01:30 |
| leave-run-year-end-sweep | `leave.run_year_end_sweep` | daily 02:00 |
| attendance-run-daily-calculation | `attendance.run_daily_calculation` | daily 09:30 (trailing 3 days) — chosen to be past a night shift's punch window and the UTC-date skew boundary |
| attendance-run-recalc-requests | `attendance.run_recalc_requests` | every 5 min |
| employee-run-termination-access-sweep | `employee.run_termination_access_sweep` | hourly :15 (ends login after last working day; per-company "today") |
| attendance-run-incomplete-reminders | `attendance.run_incomplete_reminders` | daily 10:00 |
| attendance-run-manager-daily-digest | `…run_manager_daily_digest` | Mon–Fri 11:00 (no-op unless `ATTENDANCE_DIGESTS_ENABLED`) |
| attendance-run-hr-weekly-digest | `…run_hr_weekly_digest` | Mon 10:30 |
| attendance-run-face-cleanup | `…run_face_cleanup` | daily 03:15 (no-op until retention configured; dry-run default) |
| attendance-run-face-deletions | `…run_face_deletions` | every 2 min |
| email-outbox-sweep | `email_outbox.sweep` | every 60 s |
| health-scheduler-heartbeat | `health.scheduler_heartbeat` | every 60 s |

Patterns: **fan-out** tasks enqueue one task per company via `dispatch_per_company` (one failing enqueue is logged and doesn't stop the rest; a short fan-out is an ERROR); per-company limits `soft_time_limit=1500, time_limit=1800`; fan-out limits 120/180 s; idempotent tasks use `acks_late`, `reject_on_worker_lost`, `autoretry_for=(OperationalError, InterfaceError)`, backoff 30→600 s with jitter, `max_retries=3`. Every write is designed to be **idempotent** so a missed or duplicated firing is harmless.

## 6. Modules not yet deep-dived (❓) — see doc 99
onboarding (token flow, sections, activation to employee), employee (assignments, termination, directory, imports), organisation (calendar resolution/overlay, policy assignment, plans/features, setup checklist, dashboard insights), notification (types, producers, FCM), platform console internals, regularization decision center, overtime approval workflow, attendance periods/lock/summary, reports/exports (`documents.py`, `report_export.py`, `muster_export.py`, `statement.py`), geofence rules.
