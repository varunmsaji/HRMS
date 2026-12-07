# Attendance digest settings on mobile

Audit date: 29 Nov 2026. No code was changed.

## Web

Page: `apps/web/src/app/app/attendance-digests/page.tsx`.
Client types: `apps/web/src/lib/attendance/digest-settings.ts` (`DIGEST_SETTINGS_PATH = "/attendance/digest-settings"`).
Menu: `SETTINGS_MODULES` attendance section, item "Attendance emails" (`apps/web/src/components/layout/nav-items.ts`).

The page loads `GET`, keeps two checkboxes (manager daily, HR weekly), and `PUT`s both booleans when the admin saves. It shows loading, load error with retry, save error, and "Saved." The comment on the page says a caller without permission sees the API refusal rather than a disabled form. The menu is how most users are kept out.

## API, storage, schedule

`GET` and `PUT /v1/attendance/digest-settings` (`apps/api/src/hrms/modules/attendance/router.py`). Both require `ATTENDANCE.POLICY_MANAGE`.

`DigestSettingsService` (`digest_settings.py`):

- No row means both digests are on.
- `PUT` inserts or updates `attendance_digest_setting` (`models.py`, one row per company: `manager_daily_enabled`, `hr_weekly_enabled`).
- Response includes `deployment_enabled` from `Settings.attendance_digests_enabled`. A company can save switches while the deployment master is off. Nothing is sent in that case.
- `PUT` writes an audit row, action `ATTENDANCE_DIGEST_SETTINGS_CHANGED`.

Delivery is Celery, not the client (`apps/api/src/hrms/modules/attendance/digests.py`, `tasks.py`):

- `attendance.run_manager_daily_digest` — Monday to Friday at 11:00 (`celery_app.py`).
- `attendance.run_hr_weekly_digest` — Monday at 10:30.
- Clock is `settings.app_timezone_default` with `enable_utc=True` (`celery_app.py`). It is not each company's local morning. The digest body uses the company timezone for "today". **UNVERIFIED:** whether 11:00 in the default app timezone is the intended local time for every tenant. Do not change the schedule as part of a mobile screen.

`is_enabled` is consulted by the digest run. The next scheduled run sees the new value. There is no "send now" API. The phone must not schedule anything.

Mobile has no route, no menu entry, and no call. A search of `apps/mobile/lib` finds `digest` only in the work-calendar change-impact screen, which is a different word (impact digest).

## Proposed screen

New route `/app/attendance-digests`, listed under Attendance rules or Closing the month in `nav_entries.dart`, `anyOf: [attendancePolicyManage]`, same permission as attendance policies.

Content, matching the web page:

1. Daily manager note — switch, short description from the API comment (weekday morning note to each manager about their team).
2. Weekly HR summary — switch (Monday summary of last week).
3. If `deployment_enabled` is false, a note that the switches are saved but this installation is not sending the emails. Do not hide the switches. The web still lets an admin save them.
4. Load skeleton, load error with retry, Save enabled only when dirty, snackbar "Saved.", save error inline.

The phone does not choose recipients, the hour, or the weekday. Those stay in `digests.py` and `celery_app.py`.

## Files

- New `apps/mobile/lib/features/attendance/presentation/attendance_digests_screen.dart`
- `apps/mobile/lib/core/router/app_router.dart`
- `apps/mobile/lib/core/nav/nav_entries.dart`
- A widget test for load, dirty save body, and the deployment-off note

No API or database change.

## Effort

About 1.5 engineer-days. The screen is two switches and one PUT.

## Tests

- GET body is rendered.
- PUT sends both booleans, not a partial patch (the schema requires both).
- 403 shows the error state and no save.
- `deployment_enabled: false` shows the note and still allows save.
