# Mobile integration audit

Phase 1 has no mobile automation builder or history screen (not applicable by design). This audit covers how the mobile app handles the four notifications the templates produce. Source: `apps/mobile/lib/features/notifications/**`, `apps/api/src/hrms/modules/notification/push.py`, `apps/mobile/test/notifications_test.dart`, `push_registration_test.dart`. Evidence is code plus CI at `601b239` (mobile job: `flutter analyze` clean, 1599 tests passed, 2 skipped). **No device, emulator or real FCM message was used at any point.**

## 1. What the server sends

Each automation notification is a normal `notification` row (type `AUTOMATION_MISSING_PUNCH`, `AUTOMATION_ABSENCE_PATTERN`, `AUTOMATION_APPROVAL_PENDING`, `AUTOMATION_PROBATION_ENDING`), delivered to the in-app inbox. A push follow-on is queued after commit only when `PUSH_PROVIDER` is not `disabled` (default `disabled`). The FCM data payload carries `notification_id` and `action_url` as strings (`push.py`).

| Template | `action_url` | Mobile route that exists |
|---|---|---|
| Missing punch, employee | `/app/regularizations` | yes (`/app/regularizations`) |
| Missing punch, manager | `/app/attendance` | yes (the employee's own attendance screen; not a team view) |
| Repeated absence | `/app/attendance` | yes, same caveat |
| Pending leave | `/app/leave-applications/<id>` | yes |
| Pending overtime | `/app/overtime/<id>` | yes |
| Pending regularisation | `/app/regularizations/<id>` | yes |
| Probation ending | `/app/employees/<id>` | **no detail route**; mapped to the existing list `/app/employees` (D1) |

## 2. Route resolution and fallback

`safeNotificationPath` accepts only `/app/...` paths (rejects `//`, any `://`, null, blank), then `mobileRouteFor` maps web-only paths: `/app/rosters/schedule` to `/app/shift-swaps`, and any `/app/employees/<anything>` to `/app/employees`. Anything refused falls back to the notifications list. A path that passes the check but has no route in the router would show the router's default error page: the router has no `errorBuilder`. Only the employee-detail path was found to be in that state for these templates.

Tests (CI): `notifications_test.dart` covers the allow/deny rules, the item paths, the new employee mapping (including `/app/employees/`, `/app/employees/abc/edit`, `/app/employees/../../etc` and lookalikes) and a router-level test that builds a tap exactly as an Android push delivers it (`PushTap.fromData`), pushes the resolved path and asserts the employee list, or the notifications list for null, blank, `javascript:` and foreign URLs.

## 3. Behaviours

| Behaviour | Code | Test | Real device |
|---|---|---|---|
| Notification type to display | one generic icon (only face enrolment has its own); title and body shown as sent | existing inbox tests | no |
| Android push payload read | `PushTap.fromData` trims and ignores blanks | `push_registration_test.dart` ("PushTap reads the notification id and action url") | no |
| Tap while app in background or foreground | `onTap` stream and foreground refresh | none automation-specific | no |
| Tap that launched the app (killed state) | `launchTap()` on start, then `_onPushTap` | none (the test fake returns null) | no |
| Tap before sign-in | stored as `_pendingTap`, opened by `ref.listen(authControllerProvider)` once authenticated | **no test** | no |
| Invalid or hostile `action_url` | falls back to the notifications list | yes | no |
| Marks the notification read on tap | `markRead(id)`, errors recorded, not thrown | none specific | no |
| Push registration and unregistration | register once, rotated token, unregister, no-op when disabled | 7 tests | no |
| Deep link to a record the user cannot open | mobile opens the screen and the API refuses | none | no |

## 4. Findings

| ID | Severity | Finding |
|---|---|---|
| M-01 | P1 | No device verification of any automation notification path (inbox, push, tap in all app states). Required in staging before the first company enables a rule |
| M-02 | P2 | Pending-tap-until-sign-in and killed-state launch have no tests |
| M-03 | P2 | Manager missing-punch and absence notifications open the employee's own attendance screen, not a team view; the message and the destination do not match |
| M-04 | P2 | F-01 interaction: a branch-limited HR can receive a probation notice for an employee they cannot open; the mobile fallback opens a list they may not be able to see in full |
| M-05 | P3 | No automation-specific icon or grouping in the inbox |
| M-06 | note | The dirty mobile file `employee_directory.dart` belongs to the employee list that the D1 fallback opens; any change there affects this fallback, so retest D1 when that work lands |

## 5. Outstanding mobile work

Phase 1 needs: a device pass of the four notifications (in-app and push; foreground, background, killed, signed out); the pending-tap test; a decision on M-03 (a team attendance route). Later phases: a read-only automation history screen for managers and HR (`AUTOMATION.VIEW`), gated by the same visibility tiers; no mobile rule builder.
