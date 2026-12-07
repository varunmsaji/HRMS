# 34 — Decisions an interviewer asks next

These are the paths docs 24 and 25 named and then left unread. The functions below were read. Decision center, the reconciliation apply loop, summary KPI math, reports, and geofence were not.

## 1. Cancelling leave

`SUBMITTED` can be withdrawn by the person who submitted it or by the employee it is for. There is no ledger row and no projection.

`APPROVED` is different. The employee may cancel their own leave only while it has not started, in the company timezone. After the start date, only someone with `LEAVE.APPLICATION_CANCEL_APPROVED` may, and they must give a reason if it has started. A manager cannot cancel someone else's approved leave. A closed attendance period overlapping those dates refuses the cancel.

The employee's leave dates are locked before the status write, so a concurrent sandwich that was bridging onto this application either commits first and is found, or waits and then sees this application as cancelled.

The original `APPLICATION` debit is never edited. `_reverse_approval` sums what that application actually debited, subtracts refunds already posted (sandwich days released earlier), and writes one positive `ADJUSTMENT` for the remainder. If the leave year has already closed, that refund is run through the year-end rule again so it cannot sneak past a lapse or a carry cap. Each synced day projection is cancelled. Then `_release_bridged_days` gives back sandwich days on other applications of the same type that existed only because this one was there.

## 2. What a recompute does to overtime

`_resolve_ot_decision` is the only place that decides this.

* `PENDING` is replaced. Nothing was decided.
* `AUTO_APPROVED` is derived again. Identical numbers leave the row alone.
* A human `APPROVED` stays only while the new detection still supports it. More minutes, or a different day class, reopens it as `PENDING`. Fewer minutes cap the approved minutes at the new detection. The old decision stays on the timeline as superseded.
* A human `REJECTED` stays rejected unless detection grows or the class changes. It never turns into an approval by itself.
* A rejection that came from locking an absent day is not a human decision. If the period is reopened, it is derived again.
* Full-day leave or on-duty passes `preserve_existing`. The decision is left exactly as it was, so cancelling the leave can bring the minutes back on the next recompute.

## 3. Applying a regularization

Approval and the correction are one transaction. If `calculate` refuses a locked day, the `APPROVED` write rolls back with it. A request is never approved without the correction landing.

The two mechanisms are synthetic punches, and for a wrong shift a `PUBLISHED` roster row for that date. Break corrections go through the break service. A concurrent roster edit can lose the race. The comment in the service says the roster then keeps the newer state and the punch correction still runs. That is a real gap, not a lock.

## 4. What blocks closing attendance

`_run_validation` is fail-closed. Any non-empty bucket blocks. It returns the same day rows finalize will lock, so the close does not re-query and race itself. Only dates this legal entity owns count.

The buckets, in the order the function checks them:

* Missing calculated days for an employed date (`EMPLOYEES_WITHOUT_ATTENDANCE`). Compared as a set of dates, not a row count.
* `CONFIG_ERROR`. No automatic fix at lock.
* Punches on approved leave with no HR resolution (`WORK_ON_LEAVE_UNRESOLVED`).
* Paid fraction plus loss-of-pay plus unpaid-off not equal to 1.00 (`PAID_LOP_MISMATCH`). Incomplete days are exempt because finalize itself resolves them.
* `INCOMPLETE` only when the policy says keep it incomplete. Treat-as-absent and treat-as-present are resolved by finalize, and held overtime on a day that will become absent is not a blocker.
* Pending leave, pending regularization, pending overtime approval.
* Overtime rows that do not match the day (`OVERTIME_INTEGRITY`).
* Leave balance shortfall after a calendar change, and leave days that no longer match the calendar.
* An unpublished roster, and punches that belong to nobody (`ORPHAN_PUNCHES`).

## 5. What to say if asked

* Cancel does not delete the debit. It posts the opposite amount, and only for what the ledger still shows as owed.
* A human overtime rejection survives a recompute. A bigger detection does not.
* You cannot close a month while leave, regularization, or overtime is still waiting, or while a day does not add up to one.
* Approving a correction that the locked period refuses does not stick. The approval rolls back with the calculation.
