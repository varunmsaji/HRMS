# Mobile feature inventory

Source: `apps/mobile/lib/core/router/app_router.dart` (routes), `lib/core/nav/nav_entries.dart` (menu and route guard), `lib/features/*` (screens and repositories). Commit `341fe9d`.

## 1. Architecture

```mermaid
flowchart LR
  UI[Screens<br/>features/*/presentation] --> ST[Riverpod providers<br/>and controllers]
  ST --> RP[Repositories<br/>features/*/data]
  RP --> AC[ApiClient<br/>core/api/api_client.dart]
  AC -->|Bearer + X-Company-Id + X-Request-Id| API[(FastAPI /v1)]
  AC -->|hrms_refresh cookie| CJ[PersistCookieJar<br/>Application Support]
  AC --> TS[TokenStorage<br/>Keychain / Keystore]
  R[GoRouter + appRedirect] --> UI
  AUTH[AuthController] --> R
  PUSH[FCM PushMessaging] --> HOST[NotificationPopupHost]
  HOST --> R
```

- **State:** Riverpod 2. Most data providers are `autoDispose`, or local `State`. Only auth, the unread count and the notification pop-up are long-lived, and each is keyed on the signed-in user.
- **Surfaces:** `usesEmployeeSurface(user)` gives the "employee" experience to anyone with an employee record and no `DASHBOARD.COMPANY.VIEW`. Everyone else gets the administrator surface. Both share four tabs: Home, Attendance, Leave and Profile. Everything else opens from More (`/app/more`).

## 2. Size by feature

| Feature | Dart files | Screens | Lines | Test files importing it |
|---|---|---|---|---|
| attendance | 102 | 28 | 20,724 | 79 |
| payroll | 15 | 7 | 3,918 | 9 |
| onboarding | 12 | 7 | 2,771 | 9 |
| leave | 11 | 6 | 2,380 | 13 |
| organisation | 10 | 3 | 2,266 | 8 |
| auth | 13 | 6 | 2,070 | 9 |
| profile | 5 | 1 (+ sections) | 2,019 | 12 |
| home | 5 | 1 | 1,767 | 3 |
| employees | 4 | 1 | 1,113 | 4 |
| dashboard | 2 | 1 | 1,095 | 3 |
| notifications | 9 | 1 | 1,051 | 5 |
| shell | 3 | 1 | 440 | 5 |
| approvals | 2 | 1 | 367 | 2 |
| splash | 1 | 1 | 28 | 0 |
| `core/` (API, auth, forms, resource and request scaffolds, theme) | 60+ | n/a | about 9,000 | many |

## 3. Screens, roles and APIs

"Guard" is the client-side route guard (`guardRedirect`). It is UX only; the API enforces every permission. "Open" means any signed-in user can navigate there.

### Authentication (signed-out)

| Route | Screen | API |
|---|---|---|
| `/splash` | Splash | (none; waits on `AuthController`) |
| `/login` | Email, or company code + employee code | `POST /auth/login`, `GET /auth/me` |
| `/register` | Company registration | `GET /companies/registration-config`, `POST /companies/register` |
| `/forgot-password` | Request reset | `POST /auth/password/forgot` |
| `/reset-password/:token` | Reset (deep link) | `POST /auth/password/reset` |
| `/verify-email/:token` | Verify (deep link) | `POST /auth/email/verify`, `POST /auth/email/resend-verification` |
| `/accept-invite/:token` | Accept invite (deep link) | `GET/POST /public/account-invites/{token}[/accept]` |
| `/onboarding/:token` | Candidate self-onboarding (deep link) | `/public/onboarding/*` |

These do **not** exist on mobile, and do not exist on web either:

- Google or other single sign-on.
- Company switching for users in several companies: `companies` is stored, but `X-Company-Id` is fixed at sign-in.
- In-app password change.

### Employee (four tabs plus More)

| Route | Screen | Guard | Main API |
|---|---|---|---|
| `/app/home` | Workday Home: punch, today, balances, latest payslip, approvals card | employee surface | `/attendance/days`, `/attendance/punches/me`, `/leave-balances`, `/me/payslips`, `/attendance/face-enrollment/me` |
| `/app/attendance` | Punch (plain, GPS, face), 14 days, month card, statement | Open | `POST /attendance/punches/me`, `POST /attendance/face-punches/me/liveness-sessions`, `POST /attendance/face-punches/me`, `GET /attendance/geofence-policy/me`, `GET /attendance/employees/{id}/statement` |
| `/app/attendance/face-setup` | Face enrollment with liveness | Open | `/attendance/face-enrollment/me[/window]`, `/attendance/face-enrollment-policy` |
| `/app/me/calendar` | My calendar | `ATTENDANCE.VIEW` + employee | `/calendar-resolution` |
| `/app/regularizations`, `/:id` | Corrections list and detail | Open | `/regularizations` |
| `/app/overtime`, `/:id` | Overtime list and detail | Open | `/overtime` |
| `/app/shift-swaps` | Shift swaps | Open | `/rosters/swap-requests[/mine]`, `/rosters/swap-candidates` |
| `/app/leave-applications`, `/:id` | Leave list, apply, detail, cancel | Open | `/leave-applications`, `/leave-types`, `/leave-balances` |
| `/app/leave-balances` | Balances | Open | `/leave-balances` |
| `/app/me/payslips`, `/:runId` | Payslips, PDF and print | Open (payroll route) | `/me/payslips` |
| `/app/me` | Profile, documents, record | Open | `/employees/{id}`, documents |
| `/app/notifications` | Notification centre | Open | `/notifications`, `/notifications/unread-count`, `/notifications/read-all` |

### Manager (employee surface plus permissions)

| Route | Screen | Guard |
|---|---|---|
| `/app/approvals` | Consolidated inbox: leave, corrections, overtime, onboarding | any approve permission |
| `/app/team-attendance` | Team day with quick chips and drill-down query parameters | team view |
| `/app/attendance-insights` | Insights: today, pattern alerts, late band, weekday drill-downs, filters, export | team view |
| `/app/schedule`, `/app/rosters*`, `/app/roster-calendar` | Weekly schedule (`GET /rosters/weekly-schedule`), roster list, board, grid, calendar | roster manage or team view, plus `ATTENDANCE.VIEW` |
| `/app/attendance-periods` | Period close | lock, unlock or team view |

### HR and company administrator

| Group | Routes | Guard |
|---|---|---|
| Company | `/app/company`, `/app/setup`, `/app/users`, `/app/legal-entities`, `/app/branches`, `/app/departments`, `/app/designations`, `/app/grades` | `ORG.*.MANAGE`, `SETTINGS.*` |
| People | `/app/employees` (list, create, record sections), `/app/onboarding`, `/:id` | `EMPLOYEE.VIEW_ALL`, `ONBOARDING.*` |
| Time | `/app/shifts`, `/app/work-calendars[/setup]`, `/app/holiday-calendars`, `/app/weekly-off-patterns`, `/app/attendance-geofences`, `/app/attendance/calendar` | `ORG.*`, `ATTENDANCE.*` |
| Policies | `/app/attendance-policies`, `/app/overtime-policies`, `/app/regularization-policies`, `/app/policy-assignments`, `/app/policy-resolution` | `ATTENDANCE.POLICY.MANAGE`, `ORG.CALENDAR.MANAGE` |
| Leave setup | `/app/leave-types`, `/app/leave-policies`, `/app/leave-year-setting`, `/app/leave-combination-rules`, `/app/statutory-leave-minimums` | `LEAVE.*.MANAGE` |
| Payroll | `/app/payroll/pay-runs` (detail, bank advice, adjustments), `/salary-components`, `/salary-structures`, `/statutory-rates` | `PAYROLL.*` |
| Dashboard | `/app/dashboard` | administrator surface |

### Background and platform features

| Feature | Code | Notes |
|---|---|---|
| Push | `notifications/push/*` | FCM. A no-op without the Firebase config, which is missing today (MOB-001, MOB-004) |
| In-app notification banner | `notification_popup_host.dart` | Polls every 30 s while in the foreground and stops when paused |
| Deep links | `hrms://app/...` | Token flows only (MOB-013) |
| Client error reports | `app_diagnostics.dart` → `POST /client-errors` | Dart errors only (MOB-011) |
| Exports | `core/export/*` | Share sheet, via the temporary directory (MOB-010) |

## 4. Permission coherence

- `permission_matrix_test.dart`, `surface_and_permissions_test.dart` and `router_navigation_test.dart` exercise the menu and guard table for each role.
- Routes marked "Open" rely on the API answering 403 with a readable message.
- The guard does nothing while `user == null` (MOB-003).

Client visibility and backend permission were compared by reading only. No request was sent to check that the API refuses what the menu hides.
