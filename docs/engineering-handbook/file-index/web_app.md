# 21f — File Index: Web `src/app` (Next.js routes)

Each `page.tsx` is a URL route; `layout.tsx` wraps its sub-tree.

_Generated from source by AST/regex extraction. 'Purpose' is the first sentence of the file's own module docstring (Python), leading/first-export doc comment (TS), or doc comment on the first class (Dart) — not an interpretation; `—` means none was found. 'Defines' lists top-level names._


## `src/app/accept-invite/[token]/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 180 | — | — |
| `page.tsx` | 221 | — | `AcceptInvitePage` |

## `src/app/app/attendance/[id]/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 285 | — | — |
| `page.tsx` | 461 | — | `AttendanceDayDetailPage` |

## `src/app/app/attendance/calendar/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 48 | — | — |
| `page.tsx` | 211 | Payroll month figures for everyone, a batch of employees per request (the ids ride in the URL). | `AttendanceCalendarPage` |

## `src/app/app/attendance/employee/[employeeId]/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 117 | — | — |
| `page.tsx` | 184 | HR / manager view of one employee's attendance — identity, today's punches, month summary, calendar, issues and regularizations. | `EmployeeAttendanceProfilePage` |

## `src/app/app/attendance/face-setup/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 30 | — | — |
| `page.tsx` | 85 | Landing page for the "Face Enrollment Requested" notification. | `FaceSetupPage` |

## `src/app/app/attendance/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 1405 | — | — |
| `page.tsx` | 927 | — | `AttendanceDashboardPage` |

## `src/app/app/attendance-digests/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 81 | — | — |
| `page.tsx` | 138 | Which attendance emails this company receives. | `AttendanceDigestsPage` |

## `src/app/app/attendance-geofences/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 155 | — | — |
| `page.tsx` | 442 | Workplace geofences for attendance. | `AttendanceGeofencesPage` |

## `src/app/app/attendance-periods/[id]/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 309 | — | — |
| `page.tsx` | 410 | `GET /v1/attendance-periods/{id}` detail (architecture §4.2/§22, decision log WD-30). | `AttendancePeriodDetailPage` |

## `src/app/app/attendance-periods/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 145 | — | — |
| `page.tsx` | 202 | `/v1/attendance-periods` list (architecture §4.2/§22, decision log WD-30). | `AttendancePeriodsPage` |

## `src/app/app/attendance-policies/[id]/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 271 | — | — |
| `page.tsx` | 9 | — | `Page` |

## `src/app/app/attendance-policies/new/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 149 | — | — |
| `page.tsx` | 9 | — | `Page` |

## `src/app/app/attendance-policies/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 9 | — | `Page` |

## `src/app/app/branches/[id]/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 183 | — | — |
| `page.tsx` | 371 | — | `BranchDetailPage` |

## `src/app/app/branches/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 175 | — | — |
| `page.tsx` | 370 | — | `BranchesPage` |

## `src/app/app/company/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 269 | — | — |
| `page.tsx` | 308 | — | `CompanyProfilePage` |

## `src/app/app/dashboard/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 117 | — | — |
| `page.tsx` | 130 | People with an employee record but no company-dashboard permission get their own workday view. | `DashboardPage` |

## `src/app/app/departments/[id]/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 217 | — | — |
| `page.tsx` | 385 | — | `DepartmentDetailPage` |

## `src/app/app/departments/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 174 | — | — |
| `page.tsx` | 275 | — | `DepartmentsPage` |

## `src/app/app/designations/[id]/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 206 | — | — |
| `page.tsx` | 351 | — | `DesignationDetailPage` |

## `src/app/app/designations/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 216 | — | — |
| `page.tsx` | 274 | — | `DesignationsPage` |

## `src/app/app/employees/[id]/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 586 | — | `EmployeeDetailPage` |

## `src/app/app/employees/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 194 | — | — |
| `page.tsx` | 572 | — | `EmployeesPage` |

## `src/app/app/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `error.tsx` | 10 | Error boundary for every authenticated page. | `AppSectionError` |
| `layout.test.tsx` | 65 | — | — |
| `layout.tsx` | 33 | Guards everything under /app — unauthenticated users never see the shell, let alone its content, redirected to /login instead (docs/design/00_UI_Vision.md §4 principle 8: | `AppLayout` |
| `page.tsx` | 6 | — | `AppIndexPage` |

## `src/app/app/grades/[id]/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 166 | — | — |
| `page.tsx` | 344 | — | `GradeDetailPage` |

## `src/app/app/grades/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 168 | — | — |
| `page.tsx` | 240 | — | `GradesPage` |

## `src/app/app/holiday-calendars/[id]/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 771 | — | `HolidayCalendarDetailPage` |

## `src/app/app/holiday-calendars/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 248 | — | `HolidayCalendarsPage` |

## `src/app/app/leave-applications/[id]/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 351 | `GET /v1/leave-applications/{id}` detail (LEAVE_DECISION_LOG.md LD-02/LD-05/LD-12/LD-13). | `LeaveApplicationDetailPage` |

## `src/app/app/leave-applications/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 352 | `/v1/leave-applications` list/filter + create (LEAVE_DECISION_LOG.md LD-02/LD-05). | `LeaveApplicationsPage` |

## `src/app/app/leave-balances/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 214 | — | — |
| `page.tsx` | 453 | `/v1/leave-balances`/`/v1/leave-ledger` (LEAVE_DECISION_LOG.md LD-02/LD-03) — both require a specific `employee_id`, there's no "every employee's balance" list endpoint. | `LeaveBalancesPage` |

## `src/app/app/leave-combination-rules/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 292 | — | `LeaveCombinationRulesPage` |

## `src/app/app/leave-policies/[id]/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 9 | — | `Page` |

## `src/app/app/leave-policies/new/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 9 | — | `Page` |

## `src/app/app/leave-policies/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 9 | — | `Page` |
| `policy-pages.test.tsx` | 185 | — | — |

## `src/app/app/leave-types/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 408 | — | `LeaveTypesPage` |

## `src/app/app/leave-year-setting/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 191 | — | `LeaveYearSettingPage` |

## `src/app/app/legal-entities/[id]/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 193 | — | — |
| `page.tsx` | 352 | — | `LegalEntityDetailPage` |

## `src/app/app/legal-entities/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 156 | — | — |
| `page.tsx` | 245 | — | `LegalEntitiesPage` |

## `src/app/app/me/calendar/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 221 | — | — |
| `page.tsx` | 164 | The signed-in employee's own read-only calendar. | `MyCalendarPage` |

## `src/app/app/me/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 186 | — | `MyProfilePage` |

## `src/app/app/me/payslips/[runId]/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 44 | Payroll Phase 5.4 — one of the signed-in employee's own payslips. | `MyPayslipPage` |

## `src/app/app/me/payslips/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 97 | Payroll Phase 5.4 — the signed-in employee's payslips from finalised pay runs (`/v1/me/payslips`). | `MyPayslipsPage` |

## `src/app/app/notifications/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 94 | — | — |
| `page.tsx` | 143 | — | `NotificationsPage` |

## `src/app/app/onboarding/[id]/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 176 | — | — |
| `page.tsx` | 1095 | — | `OnboardingCaseDetailPage` |

## `src/app/app/onboarding/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.loading.test.tsx` | 142 | — | — |
| `page.test.tsx` | 87 | — | — |
| `page.tsx` | 531 | — | `OnboardingPage` |

## `src/app/app/overtime/[id]/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 304 | — | — |
| `page.tsx` | 237 | `GET /v1/overtime/{id}` detail (architecture §13/§14). | `OvertimeDetailPage` |

## `src/app/app/overtime/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 167 | — | — |
| `page.tsx` | 269 | `/v1/overtime` list/filter (architecture §13/§25). | `OvertimePage` |

## `src/app/app/overtime-policies/[id]/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 9 | — | `Page` |

## `src/app/app/overtime-policies/new/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 9 | — | `Page` |

## `src/app/app/overtime-policies/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 9 | — | `Page` |
| `policy-pages.test.tsx` | 155 | — | — |

## `src/app/app/payroll/pay-runs/[id]/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 200 | — | — |
| `page.tsx` | 916 | Payroll Phase 5.2 — one pay run: | `PayRunDetailPage` |

## `src/app/app/payroll/pay-runs/[id]/payslips/[employeeId]/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 52 | Payroll Phase 5.4 — HR view of one employee's payslip in a pay run (a preview until the run is finalised). | `PayRunPayslipPage` |

## `src/app/app/payroll/pay-runs/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 385 | The month before `today` as `YYYY-MM` — payroll runs in the first week of the next month (decision 18). | `PayRunsPage` |

## `src/app/app/payroll/salary-components/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 339 | Payroll Phase 5.1 — the company's salary component master (`/v1/payroll/salary-components`). | `SalaryComponentsPage` |

## `src/app/app/payroll/salary-structures/[id]/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 442 | Payroll Phase 5.1 — one salary structure: | `SalaryStructureDetailPage` |

## `src/app/app/payroll/salary-structures/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 381 | Payroll Phase 5.1 — salary structures (`/v1/payroll/salary-structures`). | `SalaryStructuresPage` |

## `src/app/app/payroll/statutory-rates/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 217 | Payroll Phase 5.3 — the statutory rate master (`/v1/payroll/statutory-rates`, FR-PAY-005). | `StatutoryRatesPage` |

## `src/app/app/policy-assignments/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 436 | — | — |
| `page.tsx` | 55 | — | `PolicyAssignmentsPage` |

## `src/app/app/policy-resolution/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 6 | — | `PolicyResolutionPage` |

## `src/app/app/regularization-policies/[id]/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 9 | — | `Page` |

## `src/app/app/regularization-policies/new/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 9 | — | `Page` |

## `src/app/app/regularization-policies/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 9 | — | `Page` |
| `policy-pages.test.tsx` | 123 | — | — |

## `src/app/app/regularizations/[id]/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 193 | — | — |
| `page.tsx` | 301 | `GET /v1/regularizations/{id}` detail (architecture §13/§14, WD-28). | `RegularizationDetailPage` |

## `src/app/app/regularizations/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 181 | — | — |
| `page.tsx` | 328 | `/v1/regularizations` list/filter + create (architecture §13/§25, WD-28). | `RegularizationsPage` |

## `src/app/app/rosters/board/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 7 | Old address of the roster day view; | `LegacyBoardRedirect` |

## `src/app/app/rosters/calendar/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 7 | Old address of the roster month view; | `LegacyCalendarRedirect` |

## `src/app/app/rosters/coverage/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 138 | — | — |
| `page.tsx` | 342 | Weekly shift schedule and coverage (`GET /v1/rosters/weekly-schedule`) with the pending shift-swap queue (`/v1/rosters/swap-requests`). | `ShiftSchedulePage` |

## `src/app/app/rosters/grid/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 7 | Old address of the roster week view; | `LegacyGridRedirect` |

## `src/app/app/rosters/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `layout.tsx` | 20 | Wraps every Shift Rosters page. | `RostersLayout` |
| `page.tsx` | 6 | — | `RostersLandingPage` |

## `src/app/app/rosters/schedule/day/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 413 | Column key for employees with no roster entry on the chosen date (their default shift applies). | `RosterBoardPage` |

## `src/app/app/rosters/schedule/list/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 117 | — | — |
| `page.tsx` | 380 | `/v1/rosters` list/filter + create (architecture §4.2/§9.7/§25, WD-27). | `RostersPage` |

## `src/app/app/rosters/schedule/month/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 363 | Builds a 6-row x 7-col month grid (leading/trailing days from neighbouring months included as null so every week row is a full 7 cells), matching a conventional month calendar layout. | `RosterCalendarPage` |

## `src/app/app/rosters/schedule/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 6 | — | `RosterScheduleLandingPage` |

## `src/app/app/rosters/schedule/week/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 163 | — | — |
| `page.tsx` | 595 | Employee rows per server page. | `RosterGridPage` |

## `src/app/app/settings/[module]/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 209 | — | — |
| `page.tsx` | 211 | — | `SettingsModulePage` |

## `src/app/app/settings/guide/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 37 | — | — |
| `page.tsx` | 158 | — | `SettingsGuidePage` |

## `src/app/app/settings/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 85 | — | — |
| `page.tsx` | 175 | — | `SettingsPage` |

## `src/app/app/setup/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 73 | — | — |
| `page.tsx` | 48 | The one place that says what is left to set up. | `CompanySetupPage` |

## `src/app/app/shifts/[id]/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 467 | — | — |
| `page.tsx` | 989 | — | `ShiftDetailPage` |

## `src/app/app/shifts/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 220 | — | — |
| `page.tsx` | 350 | — | `ShiftsPage` |

## `src/app/app/statutory-leave-minimums/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 268 | — | `StatutoryLeaveMinimumsPage` |

## `src/app/app/users/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 487 | — | `UsersPage` |

## `src/app/app/weekly-off-patterns/[id]/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 362 | — | `WeeklyOffPatternDetailPage` |

## `src/app/app/weekly-off-patterns/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 252 | — | `WeeklyOffPatternsPage` |

## `src/app/app/work-calendars/[id]/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 917 | — | `WorkCalendarDetailPage` |

## `src/app/app/work-calendars/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 268 | — | `WorkCalendarsPage` |

## `src/app/app/work-calendars/setup/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 441 | — | `WorkCalendarSetupPage` |

## `src/app/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `error.tsx` | 9 | Error boundary for the public pages (login, registration, invite and onboarding links). | `PublicError` |
| `global-error.tsx` | 47 | Last-resort boundary for a failure in the root layout itself. | `GlobalError` |
| `globals.css` | 292 | — | — |
| `layout.tsx` | 73 | Body/UI font — 01_Design_System.md §2.2: | `generateMetadata`, `RootLayout` |
| `page.tsx` | 19 | — | `metadata`, `HomePage` |

## `src/app/forgot-password/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 86 | — | `ForgotPasswordPage` |

## `src/app/login/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 142 | — | — |
| `page.tsx` | 255 | — | `LoginPage` |

## `src/app/onboarding/[token]/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 1079 | — | `OnboardingWizardPage` |

## `src/app/platform/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `action-dialog.tsx` | 107 | Shared confirm dialog for a lifecycle action (dashboard queue and company detail page). | `DialogAction`, `ACTION_COPY`, `ActionDialog` |
| `layout.tsx` | 99 | Platform console shell. | `PlatformLayout` |
| `page.tsx` | 219 | — | `PlatformDashboardPage` |
| `status-badge.tsx` | 20 | — | `StatusBadge` |

## `src/app/platform/admins/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 250 | — | `PlatformAdminsPage` |

## `src/app/platform/audit/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 128 | — | `PlatformAuditPage` |

## `src/app/platform/companies/[id]/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 209 | — | `CompanyDetailPage` |

## `src/app/platform/companies/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 166 | — | `CompaniesPage` |

## `src/app/platform/emails/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 199 | — | `PlatformEmailsPage` |

## `src/app/platform/login/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 65 | — | `PlatformLoginPage` |

## `src/app/platform/logs/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 287 | — | `PlatformLogsPage` |

## `src/app/register/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 125 | — | — |
| `page.tsx` | 303 | — | `RegisterPage` |

## `src/app/reset-password/[token]/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.tsx` | 134 | — | `ResetPasswordPage` |

## `src/app/verify-email/[token]/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `page.test.tsx` | 59 | — | — |
| `page.tsx` | 83 | — | `VerifyEmailPage` |

**Totals for this document:** 166 files, 39,083 lines.