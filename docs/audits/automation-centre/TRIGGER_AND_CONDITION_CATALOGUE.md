# Trigger and condition catalogue

Date: 29 Nov 2026. “Available now” means the data or the event already exists in code. “Needs work” means a publisher or a column is missing. V1 uses only schedule triggers.

## Event triggers

| Event | Available now? | Where a publisher would hook | V1? |
|---|---|---|---|
| Employee created | Data yes, event no | End of employee create, after commit | No |
| Employee confirmed | Data yes (`confirm_employee`), event no | That method already states it sends no reminder | No. Do not auto-confirm |
| Leave submitted / decided | Notification yes, bus no | `notification/approvals.py` already notifies the current reviewer and the employee | No. Do not send a second notice for the same fact |
| Attendance day calculated | Job yes, event no | After `attendance.run_daily_calculation` company task | Indirectly. Sweeps read the day table |
| Attendance exception | Read API | `PatternAlertService`, incomplete days | Schedule, not a punch event |
| Overtime detected or decided | Notification on decide only | Approval notify | Schedule for “still pending” |
| Payroll period or pay run status change | Tables yes, event no | Payroll service status transitions | Later, notify-only |
| Onboarding submitted | `ONBOARDING_SUBMITTED` | `onboarding/service.py` | No second notice |
| Shift swap requested | `notify` in `schedule_service.py` | Already | No |

Punch events are a poor trigger. Retries are idempotent on `idempotency_key` (`attendance/service.py`), but a rule on every punch would still be noisy and would race the calculator. Trigger on the calculated day.

## Schedule triggers (v1)

Evaluated inside the company task, using the company timezone from the company profile (the same timezone `business_today` uses). Beat only wakes the worker.

| Template need | Due when | Source of truth |
|---|---|---|
| Missing punch | Company’s local time is past the configured hour, and the day is a previous complete working day still `INCOMPLETE` | `AttendanceDay` after the 09:30 calculation. Do not run this sweep before that job has had a chance to finish. Default hour 10:00 local, matching the spirit of the existing 10:00 reminder |
| Consecutive absence | Once per local morning | `PatternAlertService` with the company’s threshold, not a new counter |
| Pending approval age | Once per local morning | Leave applications, overtime records, regularisation requests in `SUBMITTED` (or the module’s actual pending status) older than N days |
| Probation lead | Once, when `today >= probation_end_date - lead_days` | `employment.probation_end_date`. Null date means no match |

“Every Monday” and “start of payroll period” are the same mechanism with a different due predicate. They are not extra infrastructure. They are not in the first four templates.

## Condition fields that are safe to allow

All of these already exist as columns or service filters. The template declares which ones it accepts. The runner does not offer a generic field list in v1.

| Field | Source | Notes |
|---|---|---|
| Employee status | `employee.status` | Confirmation comment lists the enum. Read it, do not invent values |
| Department, branch | Assignment in force on the date for attendance, current assignment for probation | The attendance insights audit documented this split. Do not mix them inside one template |
| Designation, grade | Current assignment | Optional filter, ids checked against the company |
| Reporting manager | Assignment | Missing manager skips, it does not fall through to “all HR” unless the template says so |
| Attendance status | `AttendanceDay.attendance_status` | Includes `INCOMPLETE`. Late and early are engine outputs (`is_late` and related). Do not recompute grace |
| Leave type, balance | Leave services | A threshold alert must call the balance read, not sum the ledger in the runner |
| Approval status and age | The request row’s status and submitted timestamp | Age is calendar days in the company timezone, not the device |
| Payroll run status | Pay run row | Remind only |
| Probation end | `probation_end_date` | Compared as a date, not a timestamp |

Not allowlisted, because they are not a single reliable column or they are sensitive:

- Arbitrary SQL, Python expressions, Jinja in the condition.
- Biometric fields. `notification/types.py` already forbids those keys in metadata.
- Salary amounts inside a condition. A payroll template may say “no salary structure” as a boolean from the payroll service. It must not put the amount in the notification body.

## Operators in v1

Equality on an id, numeric `>=` on a parameter the template owns, and date `on or before`. No OR groups. No nested groups. Adding OR is a schema change to the parameter model, still not an expression string.

## Working days

Consecutive absence must use the pattern service, which already knows holidays and weekly offs. A runner that counts `ABSENT` rows in a date range will treat a weekly off wrong. That bug is why the template is forbidden from counting rows itself.

## Timezone

`celery_app.py` sets `timezone=settings.app_timezone_default` and `enable_utc=True`. The 09:30 attendance job is placed against that clock on purpose (`DEC-TZ-07`). Company-local rule times are interpreted only after the company task loads the profile. A company in another zone can have its “morning” reminder fall on the next UTC date. Tests must cover a company whose timezone is not the app default.

## Unresolved

The exact pending status strings for overtime and regularisation were not copied out of their enums in this pass. The implementer must use the constants those modules already use for “awaiting a decision”, not a guessed string. Marked needs verification at implementation time, not a reason to invent a status.
