# 35 — Decision screens, calendar repair, the rate, and the fence

These are the remaining paths an interviewer asks after docs 24, 25, 33 and 34. Each function below was read.

## 1. The leave decision center does not decide

`build_decision_center` is a read model for the approver screen. Approving and rejecting stay on the existing application routes. Nothing here writes.

Today is the company's timezone, not the server's date. Pending is `SUBMITTED`. Declined is `REJECTED` and `CANCELLED` together. The headline is how many are pending, the oldest pending time, who is on approved leave today, what share of active staff that is, and the busiest day in the next seven days. Active staff is `ACTIVE` or `PROBATION`, not deleted, `is_active`. Available percent is null when there is no such staff. It is never a made-up zero.

Each row shows the ledger balance for that leave type. The post-approval figure is that balance minus paid days (`total_days` minus `lop_days`). A type that does not require a balance shows neither. Colleagues away are other people in the same current department whose submitted or approved leave overlaps this request. An employee with no department has no clash list. The list is limited, and pending is oldest first.

A manager's scope is applied as `employee_id = ANY(...)`. The screen never shows people the caller cannot see.

## 2. Repairing leave after the calendar moves

Approved leave keeps the day breakdown it had at submit. A later holiday, weekly off, or roster change does not rewrite it by itself. That is how a day becomes over-charged (a holiday landed inside the leave, and the balance is still debited) or under-charged (a holiday was removed, and attendance now sees an unexplained absence).

`find_discrepancies` only compares. It rebuilds the breakdown with the same function submit used. Cross-application sandwich days are left alone. They are not treated as over-charges.

`reconcile` locks the employees' leave dates, re-reads each application, and skips anything that is no longer approved. A date inside a closed attendance period is counted as protected and not touched. That is how a finalised payroll stays still.

An over-charge cancels the projection, deletes the day when the expected fraction is zero, and refunds with a new `ADJUSTMENT`. The refund cannot exceed what the ledger still shows as owed for that application. Loss-of-pay days and types that do not use a balance refund nothing. A closed leave year runs the refund through the year-end rule.

An under-charge debits a new `APPLICATION` entry and adds the day, but only when the balance plus the policy's negative floor covers it. If it does not, nothing is written for that day and a `leave_balance_shortfall` is opened. The day is not turned into loss of pay. Period close stays blocked until HR grants balance or cancels the leave.

A repeated run over the same state writes nothing. The original application row, its approval, and every earlier ledger entry stay as they were.

A dated calendar change calls `reconcile_after_calendar_change` inside a savepoint. If that repair fails, the calendar change still commits, the repair is rolled back, and the mismatch stays visible so period close blocks on `LEAVE_CALENDAR_MISMATCH`. A pattern-wide edit does not call this.

A person reviewing a repair uses `preview`, then `apply_reviewed` with that preview's digest. The apply takes the locks, builds the preview again, and returns 409 if the digest moved. A run that has nothing left to do is a no-op even if the digest is old. One failure rolls back balance, days, projections, and the audit row together.

## 3. The attendance rate

The summary window is at most 92 days, cannot end in the future, and compares with seven days before the focus date unless the caller picks another day. The rate's numerator is 1 for present, remote, and on duty, and 0.5 for a half day. Absent, leave, and incomplete add nothing. Holiday, weekly off, non-working, and not-employed are not in the denominator. No expected people means the rate is null, not 0%.

`CONFIG_ERROR` is counted with incomplete, so a day the engine could not calculate does not vanish. A person with no calculated row on the focus date is `no_record` and is added to the headcount. On a past date that is a day that was never run. On today it is "not calculated yet".

Punctuality ignores a day that has a check-in and no check-out. The engine only judges lateness on a complete pair. Late bands are 1–15, 16–30, 31–60, and over an hour. A late day with no minutes stored still counts, in the smallest band. Frequent late is people late on at least two days in the window, top five.

Reports, the muster, and the one-employee statement read the same population, filters, and buckets as this summary, so a file cannot disagree with the dashboard. A muster cell with no stored day is blank, not absent. A statement is attendance, not pay: payroll splits a half day into paid and unpaid, and the file says the counts can differ. Downloads are audited. A report over 200,000 rows is refused. A muster over a million cells is refused. Payroll's own month summary is a different query, on the closed period.

## 4. Geofence

`decide` is the only decision. Three modes. `DISABLED` allows the punch and records nothing. `OPTIONAL` records a miss and still allows the punch. `REQUIRED` allows only `INSIDE`.

No policy, or an incomplete policy, is treated as disabled, so a half-configured company punches as before. Workplaces are the branch on the assignment that day, plus branches an administrator has authorised. The client does not choose the list. A branch without coordinates or a radius is not a workplace.

The fix must be finite, on the earth, timezone-aware, not older than the policy's max age, and not more than a few seconds in the future. Accuracy worse than the policy's max is `LOCATION_TOO_INACCURATE`. Distance is haversine, compared at centimetres. The nearest workplace wins. A tie breaks on the smaller branch id. Inside the radius is `INSIDE`. Inside the radius once the phone's accuracy is subtracted is `OUTSIDE_GEOFENCE_UNCERTAIN`, which does not count as inside. A required punch that is not allowed is rejected in its own transaction: the attempt and the audit commit, the punch request rolls back, and no punch row is created. Stored coordinates are rounded to four decimal places, about 11 metres, enough to review a dispute and coarser than the raw fix.

## 5. Approving overtime

The day row is locked before the overtime row, because calculate locks them in that order. The other order deadlocks. Self-approval is refused, with no policy switch. The manager stage must be the resolved manager on the record. The HR stage needs a company-wide overtime grant, or the employee's branch among the caller's branches. A manager-then-HR chain only moves the stage to HR. Minutes can be reduced only at the final stage, never raised above what was detected, and a reduction needs a comment. Comp-off minutes become the approved minutes, not the detected ones. The period must still be open. This path writes the day's approved minutes itself, so the day's own lock check never runs. The period check here is the only guard.

## 6. What a pay run freezes

`_build_snapshots` keeps one row per employee who has a spell in this legal entity during the month. The span is clipped to the run's dates. Another legal entity's days are not in this run. The row carries the closed attendance summary, overtime minutes already on that closed period, and leave encashments whose effective date falls in this entity. Arrears look back at earlier finalised months of the same entity. A month is included when salary inputs changed after it was finalised, or a day correction is still pending. Applied corrections stay in the "what was paid" side so a recompute does not reverse them. The engine then pays the difference. The attendance numbers of that old month stay frozen. Current salary is what is re-snapshotted over them.

## 7. What to say if asked

* The decision center is a screen. The approve route is the decision.
* A calendar change does not silently rewrite approved leave. Repair posts new ledger rows, skips closed periods, and refuses to invent loss of pay when the balance is short.
* The attendance percentage ignores holidays and weekly offs, counts a half day as half, and is blank when nobody was expected.
* A required geofence rejects the punch without leaving a punch row. An optional one records the miss and lets the punch through.
* Overtime minutes can go down at the last step, never up, and the person cannot approve their own.
* Arrears reprice an old month with today's salary over that month's frozen attendance. They do not reopen the month.
