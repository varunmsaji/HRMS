# 21g — File Index: Web `src/components`



_Generated from source by AST/regex extraction. 'Purpose' is the first sentence of the file's own module docstring (Python), leading/first-export doc comment (TS), or doc comment on the first class (Dart) — not an interpretation; `—` means none was found. 'Defines' lists top-level names._


## `src/components/attendance/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `attendance-status-badge.tsx` | 64 | Badge look per backend display code (the day's bucket). | `AttendanceStatusBadge` |
| `employee-attendance-panel.tsx` | 282 | Employee-scoped attendance history — architecture §26 "Employee attendance view": | `EmployeeAttendancePanel` |
| `employee-insights-charts.tsx` | 197 | Shades of the brand blue for days that count as attendance, quieter tones for the rest. | `StatusBreakdown`, `DailyHoursChart` |
| `employee-insights.test.tsx` | 112 | — | — |
| `employee-insights.tsx` | 620 | Today strip, month tiles and the month calendar for one employee, read from the attendance days and punches the API already serves (so the figures match the attendance pages). | `EmployeeInsights` |
| `face-enrollment-card.test.tsx` | 223 | — | — |
| `face-enrollment-card.tsx` | 348 | The three captures the employee submits, in the order they take them. | `FaceEnrollmentCard` |
| `face-enrollment-policy-card.test.tsx` | 52 | — | — |
| `face-enrollment-policy-card.tsx` | 83 | Company setting: is face enrollment a required onboarding step? Policy only: | `FaceEnrollmentPolicyCard` |
| `keep-leave-dialog.tsx` | 103 | `POST /v1/attendance/days/{id}/work-on-leave/keep-leave` (`ATTENDANCE.RECOMPUTE`, BUS-012) — HR confirms an approved full-day leave stands over punches on the same day. | `KeepLeaveDialog` |
| `mark-day-dialog.test.tsx` | 141 | — | — |
| `mark-day-dialog.tsx` | 558 | Pre-selected employees, e.g. | `MarkDayEmployee`, `MarkDayDialog` |
| `punch-entry-dialog.test.tsx` | 180 | — | — |
| `punch-entry-dialog.tsx` | 212 | Pre-selects and locks the employee — used from the employee-scoped Attendance tab. | `PunchEntryDialog` |
| `stat-tile.tsx` | 91 | One attendance figure (employee month view, employee insights): | `TileAccent`, `StatTileProps`, `StatTile` |
| `statement-download.test.tsx` | 54 | — | — |
| `statement-download.tsx` | 77 | The latest month that can be asked for, `YYYY-MM` (the current month). | `StatementDownload` |

## `src/components/attendance/dashboard/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `absence-insights.tsx` | 61 | Operational absence picture only — leave balances, policies and approvals stay in Leave. | `AbsenceInsights` |
| `breakdown-panel.tsx` | 121 | The department / branch filter currently applied (an id or "unassigned"), if any. | `BreakdownPanel` |
| `charts.test.tsx` | 155 | — | — |
| `charts.tsx` | 331 | Small dependency-free SVG/CSS charts. | `LinePoint`, `LineChart`, `ColumnDatum`, `ColumnChart`, `ProportionBar`, `Sparkline` |
| `dashboard-skeleton.tsx` | 59 | What the attendance dashboard looks like while its first data loads: | `AttendanceDashboardSkeleton` |
| `delta-chip.tsx` | 46 | Which direction is good news: | `DeltaGood`, `DeltaChip` |
| `employee-month-view.tsx` | 132 | When given, the month also shows how payroll counts it (loaded from the API). | `EmployeeMonthView` |
| `employee-picker.test.tsx` | 72 | — | — |
| `employee-picker.tsx` | 141 | The chosen employee's id, or "" for everyone. | `EmployeePicker` |
| `insight-components.test.tsx` | 322 | — | — |
| `insight-panels.tsx` | 222 | Opens the late arrivals in one band; | `PunctualityPanel`, `WeekdayPanel` |
| `kpi-grid.test.ts` | 25 | — | — |
| `kpi-grid.tsx` | 425 | Drill target — omitted when the card has no meaningful list behind it. | `KpiComparison`, `buildKpis`, `KpiGrid` |
| `month-calendar.tsx` | 72 | One employee's month. | `MonthCalendar` |
| `monthly-summary.tsx` | 161 | Icon + colour per stat. | `MonthlySummary` |
| `muster-heatmap.test.tsx` | 63 | — | — |
| `muster-heatmap.tsx` | 150 | Organisation heatmap / muster: | `MusterHeatmap` |
| `needs-attention.tsx` | 94 | Sources that could not be loaded — shown so a missing count is never read as "zero". | `NeedsAttention` |
| `not-calculated-notice.test.tsx` | 55 | — | — |
| `not-calculated-notice.tsx` | 75 | The API takes at most this many employees in one range request. | `RECALCULATE_MAX_EMPLOYEES`, `NotCalculatedNotice` |
| `overtime-panel.tsx` | 67 | Overtime as the backend detected and approved it (`OvertimeRecord`) — no OT arithmetic here beyond summing the records' own minutes. | `OvertimePanel` |
| `pattern-alerts.tsx` | 38 | People whose attendance shows a repeating pattern. | `PatternAlertsPanel` |
| `payroll-month-card.tsx` | 55 | The month as payroll will count it, from the backend. | `PayrollMonthCard` |
| `payroll-readiness.tsx` | 158 | Items from Needs attention that must be cleared before payroll — critical and high only. | `payrollNeedsAttention`, `PayrollReadiness` |
| `reports-panel.tsx` | 502 | A table cell that opens the employee's own attendance, so a row leads to the person. | `ReportsPanel` |
| `section-card.tsx` | 84 | Shown instead of the children when the section loaded but has nothing to show. | `SectionCard` |
| `self-view.tsx` | 177 | The employee's own dashboard — never the organisation view. | `SelfView` |
| `today-pulse.tsx` | 66 | Daily attendance rate over the trend window, oldest first. | `TodayPulse` |
| `toolbar.tsx` | 379 | Filter values (id or "unassigned") with their names; | `FilterLookups`, `AttendanceToolbar` |
| `trend-chart.tsx` | 95 | The summary's per-day counts for `range`. | `formatTrendValue`, `TrendChart` |
| `use-dashboard-data.ts` | 296 | `Date.now()` when the data last arrived; | `Section`, `toApiError`, `useSection`, `EmployeeDirectory`, `DaysCoverage`, `loadDays`, `DashboardDataInput`, `DashboardData` … (+4) |
| `use-team-size.ts` | 48 | `idle` when nobody asked (the caller sees everyone, or has no employee record). | `TeamSize`, `useTeamSize` |
| `whos-in-panel.test.tsx` | 152 | — | — |
| `whos-in-panel.tsx` | 467 | `null` = in scope but the daily calculation has produced no record yet. | `WhosInRow`, `RowFix`, `RowMismatch`, `WhosInPanel` |
| `work-hours-panel.tsx` | 62 | Hours as the backend calculated them (`worked_minutes`, `scheduled_minutes`, `ot_minutes_*`). | `WorkHoursPanel` |

## `src/components/attendance/day/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `day-explanation.test.tsx` | 51 | — | — |
| `day-explanation.tsx` | 50 | "Why this result": the API's own explanation of the day, shown as written. | `DayExplanationCard` |
| `day-regularization.tsx` | 57 | Requests for this employee and date; | `DayRegularization` |
| `day-summary.tsx` | 99 | Neighbouring day ids for this employee (null = none recorded / not loaded). | `DaySummaryCard` |
| `day-timeline.tsx` | 52 | Punches and break events in order, with where each came from. | `DayTimeline` |

## `src/components/attendance/hr-calendar/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `calendar-grid.test.tsx` | 54 | — | — |
| `calendar-grid.tsx` | 135 | Every employee for a month: | `CalendarGrid` |
| `detail-drawer.tsx` | 107 | Side panel: one day's details when a box was clicked, or the person's whole month when a name was. | `Selection`, `DetailDrawer` |

## `src/components/attendance-period/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `attendance-period-status-badge.tsx` | 26 | Mirrors `OvertimeStatusBadge` — falls back to a plain outline badge for any value outside the known set rather than throwing. | `AttendancePeriodStatusBadge` |
| `create-period-dialog.test.tsx` | 98 | — | — |
| `create-period-dialog.tsx` | 195 | `POST /v1/attendance-periods` (architecture §4.2/§22, decision log WD-30). | `CreatePeriodDialog` |
| `finalize-period-dialog.tsx` | 142 | `POST /v1/attendance-periods/{id}/finalize` (architecture §4.2/§5, decision log WD-30). | `FinalizePeriodDialog` |
| `reopen-period-dialog.tsx` | 118 | `POST /v1/attendance-periods/{id}/reopen` (`ATTENDANCE.UNLOCK` — architecture §13.4/§23.2, a materially higher-risk action than finalize, gated by its own permission). | `ReopenPeriodDialog` |

## `src/components/attendance-policy/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `attendance-policy-summary.tsx` | 74 | The live rules in words, so reading a policy does not mean opening its editor. | `AttendancePolicySummary` |
| `attendance-policy-version-form.tsx` | 419 | Types of the company's live shifts. | `AttendancePolicyVersionForm` |
| `policy-bands-editor.tsx` | 164 | Shared editor for hour bands / late bands / early-departure bands (architecture §9/§11.1) — one typed child-table shape reused three times rather than three near-duplicate components, since the row shape (min/max minutes + a status classification) is identical. | `PolicyBandsEditor` |
| `policy-config.tsx` | 83 | — | `attendancePolicyConfig` |

## `src/components/branch/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `branch-form.tsx` | 150 | — | `BranchForm` |

## `src/components/brand/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `logo.tsx` | 48 | — | `Logo` |

## `src/components/common/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `back-button.test.tsx` | 22 | — | — |
| `back-button.tsx` | 24 | Visible text, e.g. "Back to onboarding". | `BackButton` |
| `backend-pending-notice.tsx` | 26 | Honest "not built yet" state for screens wired to a real, documented API contract whose backend endpoint hasn't shipped (see docs/modules/company/07_Implementation_Backlog.md) — never fabricated data, never a silent success. | `BackendPendingNotice` |
| `busy-region.tsx` | 41 | Announced to assistive technology while refreshing. | `BusyRegion` |
| `client-error-listener.test.tsx` | 36 | — | — |
| `client-error-listener.tsx` | 24 | Reports uncaught errors and unhandled promise rejections that no error boundary sees. | `ClientErrorListener` |
| `collapse.test.tsx` | 58 | — | — |
| `collapse.tsx` | 30 | Expands and collapses its content smoothly, whatever its height, without measuring anything in JavaScript: | `Collapse` |
| `company-date.tsx` | 11 | Renders one date-only value in the company format. | `CompanyDate` |
| `design-system-primitives.test.tsx` | 291 | — | — |
| `empty-state.tsx` | 37 | — | `EmptyState` |
| `error-state.tsx` | 60 | — | `ErrorState` |
| `form-field.tsx` | 87 | Wires label/description/error to the single input child via id + aria-describedby, so every form in the app gets the same accessible field structure without repeating the plumbing. | `FormField`, `FormSection` |
| `loading-state.test.tsx` | 19 | — | — |
| `loading-state.tsx` | 27 | — | `LoadingState` |
| `page-header.tsx` | 63 | — | `PageHeader` |
| `pagination-controls.tsx` | 65 | API-01 pagination footer — "Showing X–Y of Z" + Previous/Next, driven by the backend's `PaginationMeta` (`page`/`per_page`/`total`/`total_pages`). | `PaginationControls` |
| `password-input.tsx` | 33 | — | `PasswordInput` |
| `policy-version-publish-dialog.tsx` | 115 | e.g. `/attendance-policies/{policyId}/versions` */ versionsPath: | `PolicyVersionPublishDialog` |
| `route-error.test.tsx` | 36 | — | — |
| `route-error.tsx` | 52 | Re-fetches and re-renders the segment (preferred). | `RouteErrorProps`, `routeErrorMessage`, `routeErrorReference`, `RouteError` |
| `scope-tabs.test.tsx` | 62 | — | — |
| `scope-tabs.tsx` | 47 | False leaves the option out (the caller's permission or record decides). | `ScopeOption`, `ScopeTabs` |
| `toast.tsx` | 114 | For components that may render outside a `ToastProvider` (e.g. | `ToastProvider`, `useToast`, `useOptionalToast` |

## `src/components/company/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `company-code-card.tsx` | 47 | The company code, up front. | `CompanyCodeCard` |
| `company-profile-form.tsx` | 253 | — | `CompanyProfileForm` |
| `company-profile-view.tsx` | 132 | — | `CompanyProfileView` |
| `company-summary.tsx` | 17 | — | `CompanySummary` |
| `setup-checklist-card.tsx` | 152 | Loads the checklist. `checklist` is `null` while it loads or when the user may not see it; | `useSetupChecklistState`, `useSetupChecklist`, `SetupChecklistBanner`, `SetupChecklistList` |
| `setup-progress.tsx` | 26 | — | `SetupProgress` |
| `welcome-setup-dialog.test.tsx` | 98 | — | — |
| `welcome-setup-dialog.tsx` | 185 | First-login welcome for a new company's administrator: | `WelcomeSetupDialog` |

## `src/components/dashboard/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `dashboard-cards.test.tsx` | 76 | — | — |
| `dashboard-cards.tsx` | 308 | Donut + legend. Class names are passed in as literals so Tailwind keeps them. | `CARD`, `Panel`, `ViewAll`, `Empty`, `Avatar`, `DonutSegment`, `DonutChart`, `GrowthChart` … (+2) |
| `dashboard-empty-day.test.tsx` | 88 | — | — |
| `dashboard-overview.test.tsx` | 143 | — | — |
| `dashboard-overview.tsx` | 553 | True when none of the tracked statuses has anyone in it, so a donut would be one grey ring. | `DashboardOverview` |
| `dashboard-sections.test.tsx` | 172 | — | — |
| `employee-dashboard.test.tsx` | 80 | — | — |
| `employee-dashboard.tsx` | 589 | — | `EmployeeDashboard` |
| `pending-approvals.tsx` | 482 | — | `PendingApprovals` |
| `quick-actions.tsx` | 65 | — | `QuickActions` |
| `use-pending-approvals.ts` | 124 | Rows shown per category; | `PENDING_PREVIEW_SIZE`, `PendingCategory`, `PendingApprovals`, `usePendingApprovals` |
| `use-workforce-overview.ts` | 75 | ISO date; empty string means "today" (the server resolves it in the company timezone). | `useWorkforceOverview` |
| `workforce-overview.tsx` | 265 | Loads the department/branch filter options, then the overview. | `WorkforceOverview`, `WorkforceSection` |

## `src/components/department/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `department-form.tsx` | 110 | — | `DepartmentForm` |

## `src/components/designation/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `designation-form.tsx` | 78 | — | `DesignationForm` |

## `src/components/employee/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `assignment-change-dialog.test.tsx` | 150 | — | — |
| `assignment-change-dialog.tsx` | 347 | Called after a change was saved, so the caller can refresh what it shows. | `AssignmentChangeDialog` |
| `assignment-form.test.tsx` | 41 | — | — |
| `assignment-form.tsx` | 215 | — | `AssignmentForm` |
| `assignment-panel.manager-change.test.tsx` | 224 | — | — |
| `assignment-panel.tsx` | 249 | — | `AssignmentPanel` |
| `bank-form.tsx` | 69 | — | `BankForm` |
| `banking-panel.tsx` | 296 | — | `BankingPanel` |
| `compensation-form.tsx` | 78 | — | `CompensationForm` |
| `compensation-panel.tsx` | 282 | — | `CompensationPanel` |
| `concurrency-conflict-banner.tsx` | 34 | Shared `409 STALE_RESOURCE` banner — mirrors the pattern already proven in `app/app/legal-entities/[id]/page.tsx`, extracted here since every effective-dated Employee sub-resource (Assignment/Compensation/Statutory/Bank) plus the Employee i | `ConcurrencyConflictBanner` |
| `directory-summary.test.tsx` | 25 | — | — |
| `directory-summary.tsx` | 59 | The four headline counts above the directory. | `DirectorySummaryCards` |
| `document-panel.tsx` | 312 | — | `DocumentPanel` |
| `document-reject-dialog.tsx` | 95 | `POST /employees/{employeeId}/documents/{id}/review` with `status: | `DocumentRejectDialog` |
| `effective-date-badge.tsx` | 16 | Marks a single effective-dated row as the current one or a closed historical one — used across Assignment/Compensation/Statutory/Bank history lists so "current vs history" reads the same way everywhere. | `EffectiveDateBadge` |
| `employee-form.tsx` | 111 | — | `EmployeeForm` |
| `employee-identity.test.tsx` | 60 | — | — |
| `employee-identity.tsx` | 124 | "Imran Shetty (EMP-0030)" → name + code. | `computeInitials`, `splitEmployeeLabel`, `EmployeeAvatar`, `EmployeeIdentityCell` |
| `employee-overview.test.tsx` | 161 | — | — |
| `employee-overview.tsx` | 382 | What the Overview lets you change from where you are. | `OverviewActions`, `EmployeeOverview` |
| `employee-profile-hero.test.tsx` | 98 | — | — |
| `employee-profile-hero.tsx` | 227 | One tint per person, picked from the employee code so it never changes between visits. | `tenureLabel`, `EmployeeProfileHero` |
| `employee-section-nav.tsx` | 142 | A grouped side menu on wide screens; | `EmployeeSectionKey`, `EMPLOYEE_SECTION_GROUPS`, `isEmployeeSection`, `EmployeeSectionNav` |
| `employee-select.test.tsx` | 96 | — | — |
| `employee-select.tsx` | 132 | Label of the empty option, e.g. | `EmployeeSelect` |
| `employee-side-cards.tsx` | 156 | Leave balances, the next approved leave, and document status — beside the overview cards. | `EmployeeSideCards` |
| `employee-status-badge.tsx` | 45 | `Employee.status` is FR-EMP-014's fixed 10-value enum (`lib/employee/types.ts`) — falls back to a plain outline badge for any value outside that set rather than throwing, since the frontend must not assume the backend's own set can never grow. | `EmployeeStatusBadge` |
| `employment-panel.tsx` | 582 | — | `EmploymentPanel` |
| `identity-panel.tsx` | 179 | The employee's identity documents (PAN, Aadhaar, UAN, father's / husband's name) — mirrors the mobile Identity section. | `IdentityPanel` |
| `manager-change-impact-dialog.tsx` | 97 | — | `ManagerChangeImpactDialog` |
| `record-form-fields.tsx` | 78 | The inputs for one employee-record section, driven by its field list. | `RecordFormFields` |
| `record-list-panel.tsx` | 224 | One list section of the employee record (experience, education, dependents) — mirrors the mobile app's section: | `RecordListPanel` |
| `record-panels.test.tsx` | 159 | — | — |
| `statutory-form.tsx` | 157 | — | `StatutoryForm` |
| `statutory-panel.tsx` | 300 | — | `StatutoryPanel` |

## `src/components/employee-calendar/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `employee-calendar-view.tsx` | 202 | The classifier output the admin calendar screens already render; | `LeavePresentation`, `presentLeave`, `EMPLOYEE_LEGEND`, `EmployeeCalendarLegend`, `EmployeeCalendarMonth`, `summariseMonth` |

## `src/components/grade/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `grade-form.tsx` | 94 | — | `GradeForm` |

## `src/components/holiday-calendar/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `holiday-calendar-form.tsx` | 89 | — | `HolidayCalendarForm` |
| `holiday-year-calendar.tsx` | 101 | When provided, empty days are clickable (used to add a holiday on that date). | `HolidayYearCalendar` |

## `src/components/landing/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `hero-dashboard.tsx` | 289 | Ring of slices, revealed by a mask that sweeps round once. | `HeroDashboard` |
| `landing.css` | 536 | — | — |
| `landing.tsx` | 542 | — | `Landing` |
| `motion.tsx` | 83 | Stagger position for a `data-rv` element: | `rv`, `useReveal`, `CountUp`, `spotlight` |
| `tilt.tsx` | 43 | Leans its contents towards the mouse, and moves a soft sheen with it. | `Tilt` |

## `src/components/layout/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `app-shell.test.tsx` | 40 | — | — |
| `app-shell.tsx` | 169 | Always-visible sign out for every signed-in user (company admins and staff alike). | `AppShell` |
| `auth-layout.tsx` | 113 | Split-screen chrome for the public auth flows (no sidebar/top bar) — the "public surfaces" pattern in docs/design/03_Navigation_System.md §13. | `AuthLayout` |
| `breadcrumbs.test.tsx` | 45 | — | — |
| `breadcrumbs.tsx` | 122 | — | `AppBreadcrumbs` |
| `company-context.tsx` | 48 | Uses `GET /v1/auth/companies/{id}` for a lightweight top-bar name/status lookup. | `CompanyContext` |
| `company-search.tsx` | 35 | Top-bar search for the company view. | `CompanySearch` |
| `company-status-banner.tsx` | 37 | Read-only notice for companies the platform has not (yet) cleared for writes. | `CompanyStatusBanner` |
| `employee-top-bar.tsx` | 126 | Personal-view top bar: | `EmployeeTopBar` |
| `nav-items.ts` | 343 | Only shown when true — currently just "does this user have a linked Employee record" (`My Profile`, doc 41 Phase 4). | `NavItem`, `PrimaryNavGroup`, `PRIMARY_NAV_GROUPS`, `EMPLOYEE_NAV_ITEMS`, `NAV_ITEMS`, `SettingsNavGroup`, `SettingsModuleSlug`, `SettingsPolicyKind` … (+7) |
| `sidebar-nav.test.tsx` | 95 | — | — |
| `sidebar-nav.tsx` | 150 | The single nav item that owns `pathname`: | `findActiveHref`, `SidebarNav` |
| `user-menu.tsx` | 139 | — | `UserMenu` |

## `src/components/leave-application/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `decision-center.test.tsx` | 73 | — | — |
| `decision-center.tsx` | 302 | The approver's decision center. | `LeaveDecisionCenter` |
| `leave-application-dialog.tsx` | 284 | `"SELF"` never shows an employee field — the backend defaults to the caller's own linked employee record. | `LeaveApplicationDialog` |
| `leave-application-review-dialog.test.tsx` | 73 | — | — |
| `leave-application-review-dialog.tsx` | 196 | `approve` clears the current stage — for `MANAGER_THEN_HR` a manager's approval only moves the application to the `HR` stage; | `LeaveApplicationReviewDialog` |
| `leave-application-status-badge.tsx` | 28 | Mirrors `RegularizationStatusBadge` — falls back to a plain outline badge for any value outside the known set rather than throwing. | `LeaveApplicationStatusBadge` |

## `src/components/leave-balances/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `team-balance-matrix.test.tsx` | 132 | — | — |
| `team-balance-matrix.tsx` | 273 | Everyone's leave balances at a glance: | `MATRIX_PAGE_SIZE`, `TeamBalanceMatrix` |

## `src/components/leave-combination-rule/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `leave-combination-rule-form.tsx` | 101 | Client spec §7 (LEAVE_DECISION_LOG.md LD-16) — an unordered pair of leave types plus whether they may be applied for on overlapping dates. | `LeaveCombinationRuleForm` |

## `src/components/leave-policy/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `leave-policy-summary.tsx` | 75 | The live rules in words, so reading a policy does not mean opening its editor. | `LeavePolicySummary` |
| `leave-policy-version-form.tsx` | 340 | Who can apply, who approves, how days are credited and what happens at year end come first. | `LeavePolicyVersionForm` |
| `policy-config.tsx` | 68 | — | `leavePolicyConfig` |

## `src/components/leave-type/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `leave-type-form.tsx` | 117 | `code` is immutable after creation — omitted from the edit form. | `LeaveTypeForm` |

## `src/components/legal-entity/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `legal-entity-form.tsx` | 113 | — | `LegalEntityForm` |

## `src/components/notifications/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `notification-bell.test.tsx` | 125 | — | — |
| `notification-bell.tsx` | 144 | — | `NotificationBell` |
| `notification-row.tsx` | 69 | One notification: unread rows carry a dot, a stronger title and a tinted background. | `NotificationRow` |
| `notifications-provider.test.tsx` | 91 | — | — |
| `notifications-provider.tsx` | 117 | Re-reads the unread count from the server (the count is never computed client-side). | `POLL_INTERVAL_MS`, `NotificationsProvider`, `useNotifications` |
| `use-open-notification.ts` | 37 | Click behaviour shared by the bell and the notification centre: | `useOpenNotification` |

## `src/components/onboarding/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `cancel-onboarding-dialog.tsx` | 124 | Statuses the server accepts for cancel (mirrors `ONBOARDING_CASE_CANCELLABLE_STATUSES`). | `ONBOARDING_CANCELLABLE_STATUSES`, `CANCEL_REASON_MAX_LENGTH`, `CancelOnboardingDialog` |
| `document-review-dialog.tsx` | 95 | `POST /onboarding-cases/{caseId}/documents/{id}/review` with `status: | `DocumentRejectDialog` |
| `invitation-composer.test.tsx` | 139 | — | — |
| `invitation-composer.tsx` | 312 | True when opened straight after the case was created; | `InvitationComposer` |
| `invitation-history.test.tsx` | 68 | — | — |
| `invitation-history.tsx` | 102 | — | `InvitationHistory` |
| `onboarding-case-form.tsx` | 143 | — | `OnboardingCaseForm` |
| `onboarding-status-badge.tsx` | 44 | Falls back to a plain outline badge for any value outside the known set rather than throwing, mirroring `EmployeeStatusBadge`'s own convention. | `OnboardingStatusBadge` |
| `section-review-dialog.tsx` | 97 | `POST /onboarding-cases/{caseId}/sections/{section}/review` with `status: | `SectionRejectDialog` |

## `src/components/onboarding/wizard/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `address-info-step.tsx` | 134 | — | `AddressInfoStep` |
| `bank-info-step.tsx` | 72 | — | `BankInfoStep` |
| `compensation-info-step.tsx` | 51 | — | `CompensationInfoStep` |
| `document-upload-step.tsx` | 155 | — | `DocumentUploadStep` |
| `education-info-step.tsx` | 95 | Repeatable-rows pattern, same as `PreviousEmploymentStep` — a candidate may hold any number of qualifications, all concurrently valid, so this is an in-form array edited and saved together as one section PATCH, not append-only history. | `EducationInfoStep` |
| `emergency-contact-step.tsx` | 48 | — | `EmergencyContactStep` |
| `nominee-info-step.tsx` | 260 | Repeatable-rows pattern, same as `PreviousEmploymentStep`/`EducationInfoStep` — an employee may declare any number of PF/Gratuity nominees and ESI family members, all concurrently valid, so this is an in-form array edited and saved together | `NomineeInfoStep` |
| `personal-info-step.tsx` | 106 | — | `PersonalInfoStep` |
| `previous-employment-step.tsx` | 145 | Repeatable-rows pattern, same as `OvertimePolicyRateRowsEditor` — a candidate may have any number of past employers (including zero, for a fresher), all concurrently valid, so this is an in-form array edited and saved together as one sectio | `PreviousEmploymentStep` |
| `statutory-info-step.tsx` | 167 | — | `StatutoryInfoStep` |

## `src/components/overtime/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `overtime-review-dialog.tsx` | 210 | `POST /v1/overtime/{id}/approve\|reject` (architecture §14). | `OvertimeReviewDialog` |
| `overtime-status-badge.tsx` | 25 | Mirrors `RegularizationStatusBadge` — falls back to a plain outline badge for any value outside the known set rather than throwing. | `OvertimeStatusBadge` |

## `src/components/overtime-policy/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `overtime-policy-rate-rows-editor.tsx` | 89 | `day_class` must be unique within a version (backend `INVALID_POLICY_RATE_ROW`) — not re-validated client-side, since the `NativeSelect` doesn't prevent picking the same class twice across rows; | `OvertimePolicyRateRowsEditor` |
| `overtime-policy-summary.tsx` | 78 | The live rules in words, so reading a policy does not mean opening its editor. | `OvertimePolicySummary` |
| `overtime-policy-version-form.tsx` | 280 | Who earns overtime, approval, limits and comp-off come first; | `OvertimePolicyVersionForm` |
| `policy-config.tsx` | 63 | — | `overtimePolicyConfig` |

## `src/components/payroll/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `pay-run-employee-dialog.tsx` | 139 | One employee's pay in a run: | `PayRunEmployeeDialog` |
| `pay-run-overview.tsx` | 124 | The four headline totals for a pay run. | `PayRunStatCards`, `PreDisbursalChecklist` |
| `pay-run-status-badge.tsx` | 20 | — | `PayRunStatusBadge` |
| `payslip-view.test.tsx` | 70 | — | — |
| `payslip-view.tsx` | 180 | A printable payslip (FR-PAY-017). | `PayslipView` |
| `salary-breakup-table.tsx` | 56 | Monthly and annual amount per component, with gross, employer contributions and CTC totals (payroll Phase 5.1 — D2: | `SalaryBreakupTable` |
| `salary-panel.test.tsx` | 126 | — | — |
| `salary-panel.tsx` | 388 | Payroll Phase 5.1 — the employee's salary: | `SalaryPanel` |
| `salary-setup-editor.test.tsx` | 366 | — | — |
| `salary-setup-editor.tsx` | 608 | A company template applies to every date, like the ones every company starts with. | `joinList`, `SalarySetupEditor` |
| `statutory-rate-dialog.test.tsx` | 111 | — | — |
| `statutory-rate-dialog.tsx` | 432 | Creates a rate (from a date, closing the current one) or corrects one in place. | `StatutoryRateDialog` |
| `structure-lines-editor.tsx` | 451 | One structure line as the editor holds it — amounts in rupees, as typed. | `LineRow`, `EMPTY_LINE_ROW`, `toRow`, `toInput`, `StructureLinesEditor` |

## `src/components/policy/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `advanced-settings.test.tsx` | 39 | — | — |
| `advanced-settings.tsx` | 45 | How many of `fields` differ from `defaults`. | `countChanged`, `AdvancedSettings` |
| `new-policy-page.tsx` | 246 | — | `NewPolicyPage` |
| `policy-checkbox.tsx` | 29 | — | `PolicyCheckbox` |
| `policy-detail-page.tsx` | 696 | — | `PolicyDetailPage` |
| `policy-kind-config.ts` | 82 | Only leave policies: the leave type they cover. | `PolicyBase`, `PolicyVersionBase`, `PolicyTemplate`, `PolicyKindConfig` |
| `policy-list-page.tsx` | 212 | — | `PolicyListPage` |

## `src/components/policy-assignment/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `assign-policy-dialog.tsx` | 228 | Make one more group follow a policy, from the policy's own screen. | `AssignPolicyDialog` |
| `assignment-history-panel.tsx` | 329 | Every assignment, past and present, grouped by who it applies to within the page. | `AssignmentHistoryPanel` |
| `check-employee-panel.tsx` | 127 | For one employee on one date: | `CheckEmployeePanel` |
| `end-assignment-dialog.tsx` | 100 | Mount with a `key` per target so the date starts fresh each time. | `EndTarget`, `EndAssignmentDialog` |
| `policy-followers-panel.test.tsx` | 192 | — | — |
| `policy-followers-panel.tsx` | 229 | "Who follows this": the groups and people a policy applies to, managed from the policy's own screen. | `PolicyFollowersPanel` |
| `publish-assign-dialog.tsx` | 223 | The last step of making a policy live: | `PublishAssignment`, `PublishChoice`, `PublishAssignDialog` |
| `scope-target.tsx` | 150 | Where each named scope's records are listed. | `SCOPE_LIST_PATH`, `NamedOption`, `optionLabel`, `useActiveScopeOptions`, `useCoverageRow`, `ScopeTargetField` |
| `set-policies-panel.tsx` | 595 | — | `SetPoliciesPanel` |

## `src/components/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `providers.tsx` | 17 | — | `Providers` |

## `src/components/regularization/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `decision-center.test.tsx` | 71 | — | — |
| `decision-center.tsx` | 273 | The approver's regularization decision center. | `RegularizationDecisionCenter` |
| `regularization-request-dialog.tsx` | 295 | `"SELF"` never shows an employee field — the backend defaults to the caller's own linked employee record. | `RegularizationRequestDialog` |
| `regularization-review-dialog.tsx` | 157 | `approve` clears the current stage — for `MANAGER_THEN_HR` a manager's approval only moves the request to the `HR` stage, it does not itself apply the correction (architecture §14). | `RegularizationReviewDialog` |
| `regularization-status-badge.tsx` | 25 | Mirrors `AttendanceStatusBadge` — falls back to a plain outline badge for any value outside the known set rather than throwing. | `RegularizationStatusBadge` |

## `src/components/regularization-policy/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `policy-config.tsx` | 66 | — | `regularizationPolicyConfig` |
| `regularization-policy-summary.tsx` | 54 | The live rules in words, so reading a policy does not mean opening its editor. | `RegularizationPolicySummary` |
| `regularization-policy-version-form.tsx` | 174 | Who can ask, what can be corrected and who approves come first; | `RegularizationPolicyVersionForm` |

## `src/components/settings/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `company-follows-summary.tsx` | 195 | The web screen for one policy, opened where you choose who follows it. | `policyFollowersHref`, `CompanyFollowsSummary` |
| `item-descriptions.ts` | 32 | One line under each Settings screen's name, on the Settings and module pages. | `SETTINGS_ITEM_DESCRIPTIONS` |
| `settings-item-card.tsx` | 53 | A link card to one Settings screen. | `SettingsItemCard` |

## `src/components/shift/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `shift-breaks-editor.tsx` | 233 | Full-replace nested editor — mirrors the backend's own posture (breaks have no independent lifecycle, replaced wholesale on every draft PATCH). | `ShiftBreaksEditor` |
| `shift-delete-dialog.test.tsx` | 116 | — | — |
| `shift-delete-dialog.tsx` | 247 | Permanent-removal flow with layered safeguards. | `ShiftDeleteDialog` |
| `shift-duty-blocks-editor.tsx` | 102 | SPLIT shift type only. | `ShiftDutyBlocksEditor` |
| `shift-form.tsx` | 36 | Hide the code field (create flow — the server assigns one). | `ShiftForm` |
| `shift-publish-dialog.tsx` | 113 | The currently open PUBLISHED version, if any — its `version` becomes `expected_previous_version`, the second concurrency token in the insert-new/close-previous flow (mirrors `create_policy_assignment`, just with two rows mutated instead of one). | `ShiftPublishDialog` |
| `shift-version-form.test.tsx` | 45 | — | — |
| `shift-version-form.tsx` | 326 | Draft-only editor for a `ShiftVersion` — the actual schedule (type, timing, breaks, duty blocks). | `ShiftVersionForm` |

## `src/components/shift-roster/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `coverage-grid.tsx` | 143 | Employees in the company, for "N of M rostered"; | `CoverageGrid` |
| `range-pill.tsx` | 36 | The rounded "‹ 12 Jan – 18 Jan 2026 ›" control every roster view uses to move through time. | `RangePill` |
| `request-swap-dialog.tsx` | 136 | An employee asks a colleague to swap shifts on one day (`POST /v1/rosters/swap-requests/mine`). | `RequestSwapDialog` |
| `roster-context.tsx` | 84 | State shared by every Shift Rosters view (the layout stays mounted while you switch views): | `RosterProvider`, `useRosterAnchor`, `useRosterSwapBadge` |
| `roster-entry-dialog.tsx` | 291 | Present to edit/publish an existing roster row; | `RosterEntryDialog` |
| `roster-header.tsx` | 24 | Title row shared by every roster view: | `RosterHeader` |
| `roster-landing.test.tsx` | 53 | — | — |
| `roster-landing.tsx` | 32 | Where the roster addresses lead to. | `RosterLanding` |
| `roster-nav.test.tsx` | 69 | — | — |
| `roster-nav.tsx` | 125 | Where "Shift Rosters" and "Schedule" lead: | `SCHEDULE_VIEWS`, `ScheduleViewKey`, `COVERAGE_HREF`, `readLastView`, `lastViewHref`, `RosterNav` |
| `shift-style.tsx` | 204 | Shared look for shift cards across the roster views (grid, schedule, board, calendar): | `NIGHT_TONE`, `OFF_TONE`, `shiftTone`, `initialsOf`, `hhmm`, `clock12`, `ShiftSchedule`, `minutesBetween` … (+4) |
| `swap-requests.test.tsx` | 73 | — | — |
| `swap-requests.tsx` | 185 | — | `SwapRequests` |
| `weekly-operational-schedule.tsx` | 352 | — | `WeeklyOperationalSchedule` |

## `src/components/statutory-leave-minimum/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `statutory-leave-minimum-form.tsx` | 114 | Client spec §16 (LEAVE_DECISION_LOG.md LD-22) — a flat identity row, no edit. | `StatutoryLeaveMinimumForm` |

## `src/components/ui/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `badge.tsx` | 64 | — | `BadgeProps` |
| `button.tsx` | 80 | — | `ButtonProps` |
| `card.tsx` | 77 | — | — |
| `checkbox.tsx` | 22 | — | — |
| `dialog.tsx` | 123 | — | — |
| `dropdown-menu.tsx` | 202 | — | — |
| `input.tsx` | 23 | — | — |
| `label.tsx` | 27 | — | — |
| `native-select.tsx` | 26 | — | — |
| `progress.tsx` | 34 | — | — |
| `scroll-area.tsx` | 49 | — | — |
| `separator.tsx` | 32 | — | — |
| `sheet.tsx` | 141 | — | — |
| `skeleton.tsx` | 47 | — | — |
| `tab-bar.tsx` | 76 | The one tab strip used across the app: | `TabBarItem`, `TabBar` |
| `table.tsx` | 338 | True when the table is wider than the scrollport, with a 1px tolerance for borders. | `tableNeedsHorizontalScroll`, `HorizontalScroll` |
| `textarea.tsx` | 23 | — | — |
| `tooltip.tsx` | 33 | — | — |

## `src/components/weekly-off-pattern/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `weekly-off-pattern-form.tsx` | 184 | — | `WeeklyOffPatternForm` |

## `src/components/work-calendar/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `change-impact-dialog.test.tsx` | 250 | — | — |
| `change-impact-dialog.tsx` | 399 | The edit the administrator has made, not yet saved. | `ChangeImpactDialog` |
| `day-grid.tsx` | 210 | Derives how one resolver result is shown. | `DayPresentation`, `presentDay`, `LEGEND`, `DayGrid`, `DayGridLegend` |
| `work-calendar-form.tsx` | 135 | — | `WorkCalendarForm` |

**Totals for this document:** 308 files, 45,487 lines.