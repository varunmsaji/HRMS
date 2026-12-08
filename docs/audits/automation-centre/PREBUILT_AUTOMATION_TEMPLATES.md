# Prebuilt automation templates

Date: 29 Nov 2026. “Auto” means the runner may send a message with no extra click. “Human” means a person must use an existing screen. Complexity is relative to the engine in `AUTOMATION_ENGINE_ARCHITECTURE.md` already existing: low means the detector is already in the code, high means a new column or a new business write.

V1 candidates are marked. The rest are a catalogue, not a commitment.

## Attendance

### Missing punch reminder — V1

- Problem: an incomplete day becomes absent at period close if nobody fixes it (`reminders.py` cites payroll decision 16).
- Trigger: schedule, company morning, after the daily calculation.
- Conditions: day status `INCOMPLETE`, date before today, employee employed that day. Optional department.
- Actions: in-app and email to the employee. Optional copy to the reporting manager.
- Depends on: calculated `AttendanceDay`. Do not scan punches.
- Permission to configure: `AUTOMATION.MANAGE` (proposed). The existing job uses `ATTENDANCE.LOCK` only as a recipient.
- Auto. Edge: the existing `attendance.run_incomplete_reminders` already emails. V1 must not double-send. Either the template replaces that job’s send for companies that enable it, or v1 only adds the manager in-app notice and leaves the email job as it is. Owner decision D1 in `RISKS_DEPENDENCIES_AND_DECISIONS.md`.
- Complexity: low, with the double-send decision.

### Late arrival notification

- Problem: manager wants a same-day note.
- Trigger: schedule after calculation, or later an event when the day is recalculated.
- Conditions: `is_late` on the calculated day. Threshold in minutes must be the engine’s minutes, not a second grace calculation.
- Actions: notify manager.
- Auto. Edge: a later punch recalculation can clear lateness. Send once per day per employee, and do not send a correction in v1.
- Complexity: low. Not v1, to keep the first release small.

### Consecutive absence alert — V1

- Problem: the examples in the brief. The screen already computes this.
- Trigger: schedule.
- Conditions: `PatternAlertService` kind for frequent absence or repeat weekday, threshold parameter within the service’s existing bounds. **Needs verification** of the exact kind names in `pattern` code before implementation. The router docstring lists repeat lateness, frequent absence, repeat missing punches, and same weekday.
- Actions: notify manager. Do not notify the whole company.
- Auto. Edge: approved leave must already be excluded by the attendance engine’s day status. The template must not subtract leave itself. If the service counts a day the engine called leave, that is an engine bug, not an automation override.
- Complexity: low.

### Attendance correction reminder

- Problem: incomplete day with no open regularisation.
- Trigger: schedule.
- Conditions: incomplete day, no submitted regularisation for that date. The day page already knows how to find open requests (`attendance` day detail on web).
- Actions: notify employee with `action_url` to the day.
- Auto. Overlaps the missing-punch template. Ship one of them first.
- Complexity: low.

### Overtime approval reminder — V1 as part of pending approvals

See Approvals. Do not build a separate overtime counter.

### Repeated anomaly alert

- Same as pattern alerts (late, missing punch, weekday). One template with a kind parameter is enough. Not four implementations.
- Complexity: low once the absence one exists.

## Leave

### Leave approval notification

- Already implemented: `LEAVE_APPROVAL_REQUESTED`.
- Do not add a template. Status: exists.

### Pending leave escalation

- Problem: a request sits.
- Trigger: schedule, age greater than N.
- Actions in v1: notify the current reviewer again, then notify company-wide leave approvers. Do not call `reassign_approver`.
- Human if the product later offers “move this to HR” as a button on the execution, which calls the existing method.
- Edge: the reviewer snapshot on the request is the recipient, not whoever is the manager today, matching how approval already works (`producer.py` comment on snapshotted reviewers).
- Complexity: medium. Included in the V1 pending-approval template together with overtime and regularisation.

### Low leave balance

- Trigger: schedule, weekly is enough.
- Conditions: balance from the leave read service below a parameter.
- Actions: notify employee.
- Auto. Edge: accrual jobs change balances overnight. Run after `leave.run_monthly_accrual`’s window, or accept a one-day lag.
- Complexity: medium. Not v1.

### Leave return reminder

- Needs the application’s end date, which exists on the leave application.
- Auto notify the manager the working day before return.
- Complexity: medium. Not v1. Weekly offs must come from the calendar service, not from “plus one day”.

## Employee lifecycle

### Probation completion reminder — V1

- Problem: `probation_end_date` is stored and the confirmation comment says there is no reminder (`employee/models.py`, `employee/service.py`).
- Trigger: schedule, lead_days default 7, max 90.
- Actions: notify manager and holders of the confirmation permission. **Needs verification** of the exact permission code on `confirm_employee` at implementation. Do not guess in the template until that constant is read.
- Auto for the message. Confirmation stays human. The product must not auto-call `confirm_employee`.
- Edge: null date, date in the past (remind once that it is overdue, then stop), employee already `ACTIVE`.
- Complexity: low.

### Contract expiry

- Not possible. No contract end column was found. Prerequisite is an employee-module field with an owner and a UI. Out of the Centre’s first releases.
- Complexity: high, and it is not an automation problem yet.

### Document expiry

- Onboarding documents exist. An expiry date on employee documents was not confirmed in this audit. **Needs verification** before a template. If the column is missing, same as contract: do not invent it inside the automation schema.

### Incomplete profile reminder

- Possible if “incomplete” is defined as specific null columns the employee service already validates. Not v1. Easy to nag forever. Cap at one message per missing field set per 30 days via the idempotency key.

### Onboarding initiation

- Creating a case is a business write. Not automatic. A button “start onboarding” on an employee row already belongs to the onboarding module. The Centre should not grow a second create path in v1.

### Exit checklist

- Termination sweep only removes access (`employee.run_termination_access_sweep`). A checklist of tasks does not exist. Not a template until that workflow exists.

## Payroll

### Payroll preparation reminder

- Read pay runs and attendance periods. Notify `PAYROLL` process permission holders that a month is open and not finalised. Auto. No amounts in the body.
- Complexity: medium. Not v1.

### Missing payroll input

- “No published salary structure” is a query the payroll module can answer. Notify payroll admins. Do not include the CTC. Auto.
- Complexity: medium. Not v1. Dangerous if the query is wrong and HR thinks pay is blocked.

### Pending payroll approval

- Same shape as other pending reminders, once the pay run status constants are read. Not v1.

### Payslip availability

- Already `PAYSLIP_AVAILABLE` on finalise. Do not duplicate.

Statutory filing reminders: no filing calendar in the code searched. Not a template.

## Approvals — V1 combined

### Pending approval reminder

- One template, parameter `kinds`: leave, overtime, regularisation. Age in days.
- Notify the snapshotted reviewer. Second parameter `also_notify_hr` after a longer age, still notify-only.
- Auto. Never approve.
- Complexity: medium, because three modules. Still one runner and one template code.

## HR operations

### Birthday and work anniversary

- Date of birth and joining date exist on the employee. A schedule on the month-day in the company timezone can notify HR. Privacy: date of birth in a push to the whole company is not acceptable. Recipient default is HR permission, not all employees. Not v1.
- Complexity: low, with a privacy constraint.

### Training completion

- No training module was found in this search. Not a template.

### Mandatory document collection

- Tied to onboarding document requirements that already block activation. A reminder to the candidate is reasonable later. Not v1.

## Summary for sequencing

| Template | V1 | Detector exists | New business write |
|---|---|---|---|
| Missing punch | Yes, if double-send is decided | Yes | No |
| Consecutive absence | Yes | Yes, pattern API | No |
| Pending approval age | Yes | Tables yes, job no | No |
| Probation lead | Yes | Column yes, job no | No |
| Late, low balance, payroll nags, birthdays | Later | Mostly | No |
| Contract, training, exit checklist | Blocked | No | Would be a new product area |
| Approve, confirm, pay, reassign | Never as an unattended action | APIs exist | Those APIs stay human |
