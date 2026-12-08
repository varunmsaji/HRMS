# 21j — File Index: Mobile `lib` (Flutter)



_Generated from source by AST/regex extraction. 'Purpose' is the first sentence of the file's own module docstring (Python), leading/first-export doc comment (TS), or doc comment on the first class (Dart) — not an interpretation; `—` means none was found. 'Defines' lists top-level names._


## `lib/core/api/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `api_client.dart` | 388 | Mirrors `apps/web/src/lib/api/client.ts` end to end: | `PageQuery`, `DownloadedFile`, `ApiClient` |
| `api_error.dart` | 92 | Thrown for every non-2xx API response and for network failures. | `ApiError`, `NetworkError` |
| `cookie_storage.dart` | 25 | — | — |
| `envelope.dart` | 125 | A single-resource envelope: | `ResponseMeta`, `PaginationMeta`, `DataEnvelope`, `ListEnvelope`, `ErrorDetail`, `ErrorBody` |

## `lib/core/auth/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `auth_types.dart` | 81 | — | `CompanySummary`, `TokenResponseData`, `UserProfile` |
| `permissions.dart` | 96 | — | — |
| `surface.dart` | 12 | — | — |
| `token_storage.dart` | 95 | Mirrors `apps/web/src/lib/auth/token-storage.ts`. | `StoredSession`, `TokenStorage` |

## `lib/core/diagnostics/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `app_diagnostics.dart` | 172 | LOG-15 — a small, local, in-memory record of recent failures so an employee can copy a "diagnostics" block into a support message even when the network is down. | `DiagnosticEntry`, `AppDiagnostics` |

## `lib/core/export/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `csv_export.dart` | 29 | — | — |
| `file_share.dart` | 19 | — | — |

## `lib/core/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `format.dart` | 96 | — | — |
| `json.dart` | 7 | — | — |
| `providers.dart` | 11 | — | — |
| `status_words.dart` | 29 | — | — |
| `time.dart` | 128 | — | — |
| `validation.dart` | 22 | — | — |

## `lib/core/forms/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `choice_sources.dart` | 119 | Where the options for a `FieldKind.choice` field come from: | `_Source`, `ChoiceUnavailable`, `ChoiceLoad` |
| `form_spec.dart` | 381 | — | `FieldKind`, `FieldSpec`, `FormSpec` |
| `regions.dart` | 150 | — | — |
| `spec_form.dart` | 510 | Renders a [FormSpec] (or one row of a repeatable one), reading from and writing into the shared mutable [values] map. | `SpecForm`, `_SpecFormState` |
| `spec_form_screen.dart` | 248 | A full-screen create/edit form driven by a [FormSpec]. | `SubmitCancelled`, `SpecFormScreen`, `_SpecFormScreenState` |

## `lib/core/nav/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `nav_entries.dart` | 210 | — | `NavEntry`, `NavGroup` |

## `lib/core/requests/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `decision_center_view.dart` | 351 | The frame shared by the approver screens for leave and attendance corrections (web `components/*/decision-center.tsx`): | `DecisionStat`, `DecisionCenterView`, `_DecisionCenterViewState`, `_StatSummary`, `_StatGrid`, `DecisionBlock`, `DecisionCardHeader`, `DecisionCardFooter` … (+1) |
| `request_config.dart` | 112 | A request that goes through approval — leave, regularization, overtime. | `DetailSection`, `RequestFilter`, `RequestConfig` |
| `request_screens.dart` | 536 | A request's status, in the shared words and theme colours (audit MOB-UX-042, 039). | `RequestStatusChip`, `RequestListScreen`, `_RequestListScreenState`, `RequestDetailScreen`, `_RequestDetailScreenState` |

## `lib/core/resource/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `resource_config.dart` | 111 | Describes one CRUD resource so a single pair of screens ([ResourceListScreen] / [ResourceDetailScreen]) can serve branches, departments, calendars, … — list, create, view, edit (PATCH with `If-Match`), and deactivate/reactivate (soft `DELETE`, as on the web). | `ResourceConfig`, `VersionsConfig` |
| `resource_screens.dart` | 408 | Mirrors the web list pages (`apps/web/src/app/app/<resource>/page.tsx`): | `ResourceListScreen`, `_ResourceListScreenState`, `ResourceDetailScreen`, `_ResourceDetailScreenState` |
| `sub_resource_section.dart` | 209 | A list of child records under a parent record — holidays of a calendar, exceptions of a work calendar, … Each child can be added, edited (PATCH with its `version`) and deactivated. | `SubResourceReview`, `SubResourceSection`, `_SubResourceSectionState` |
| `versions_section.dart` | 292 | The versions of a policy/shift, with the draft workflow — mirrors the web `[id]` pages (`apps/web/src/app/app/attendance-policies/[id]/page.tsx` and siblings): | `VersionsSection`, `_VersionsSectionState` |

## `lib/core/router/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `app_router.dart` | 269 | Bridges Riverpod's [authControllerProvider] to go_router's `refreshListenable` so a login/logout re-runs the redirect below without the router itself being rebuilt. | `_AuthRefreshNotifier`, `ReturnPath` |

## `lib/core/theme/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `app_colors.dart` | 147 | HRMS status-state colors that don't map onto Flutter's [ColorScheme] (success/warning/on-leave/holiday/half-day/wfh, each with a `subtle` background pair). | `AppStatusColors` |
| `app_theme.dart` | 521 | Builds the light/dark [ThemeData] from the Stitch "technobeala" design system tokens — the same palette as `apps/web/src/app/globals.css` §9/10, so the mobile app reads as the same product (see `AppStatusColors`'s own doc comment). | `AppRadii`, `AppBrand`, `AppTheme` |
| `employee_theme_scope.dart` | 46 | Gives the three self-service tabs (Attendance, Leave, Profile) the employee design tokens when the signed-in user is an administrator who also has an employee record. | `EmployeeThemeScope` |
| `employee_tokens.dart` | 146 | Design tokens of the employee experience (docs/design/employee-mobile, design system §2-§4). | `EmployeeTokens` |
| `theme_selection.dart` | 18 | — | — |

## `lib/core/widgets/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `async_list_screen.dart` | 158 | Shared list-screen shell (loading / error-with-retry / empty / pull-to- refresh) used by every simple resource list in the app (branches, departments, shifts, leave types, …) so each one only has to supply how to fetch and how to render a row. | `AsyncListScreen`, `AsyncListScreenState`, `_RowShell` |
| `choice_picker.dart` | 159 | Looks like a form field and opens [pickChoice]. | `_ChoicePickerSheet`, `_ChoicePickerSheetState`, `SearchableChoiceField` |
| `dashboard_kit.dart` | 378 | Gradient header with a title, a subtitle line and an optional trailing widget. | `DashHeader`, `CompanyBadge`, `StatTile`, `StatGrid`, `DashPanel`, `DonutSegment`, `DonutChart`, `_DonutPainter` … (+3) |
| `list_filter.dart` | 250 | What a list is narrowed to. | `FilterGroup`, `ListFilter`, `ListFilterBar`, `_ListFilterSheet`, `_ListFilterSheetState` |
| `ui.dart` | 533 | The standard elevated surface: | `Tone`, `AppCard`, `StatusChip`, `IconBadge`, `InitialsAvatar`, `SectionHeader`, `StateMessage`, `ListSkeleton` … (+7) |

## `lib/core/widgets/employee/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `attendance_history.dart` | 96 | "Last 14 days" as one grouped list (T1-06): | `AttendanceHistoryGroup`, `AttendanceHistorySkeleton`, `_DateBlock` |
| `check_in_action.dart` | 116 | What the punch control should do, decided by its owner from the shared `PunchController` state and the face status. | `CheckInAction` |
| `employee_status_chip.dart` | 41 | Pill with the status word and a dot: | `EmployeeStatusChip` |
| `interaction.dart` | 153 | A bar fixed below a screen's scrolling body (punch, submit, cancel). | `StickyActionBar`, `WithStickyBar`, `ProgressTrack`, `EmployeeFormScaffold` |
| `layout.dart` | 343 | Section title: `label` style, optional trailing text button. | `EmployeeSectionHeader`, `EmployeeListGroup`, `EmployeeListRow`, `EmployeeStatusHeader`, `EmployeeEmptyState`, `SkeletonBlock`, `EmployeeFactRow`, `EmployeeCalculationDetails` |
| `leave_balance_strip.dart` | 105 | Up to [maxItems] leave types (largest balance first) and an "All balances" link. | `LeaveBalanceItem`, `LeaveBalanceStrip` |
| `request_row.dart` | 25 | One leave application, correction or overtime record: | `RequestRow` |
| `status_map.dart` | 72 | The kinds of status the employee surface shows. | `StatusKind` |
| `today_status_panel.dart` | 244 | Today's attendance, in one of the states of API matrix §5.3 (T1-05). | `TodayStatusPanel`, `_Fact` |

## `lib/features/approvals/data/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `approvals_repository.dart` | 204 | Reads the waiting requests across leave, attendance corrections, overtime and onboarding review (MOB-UX-001). | `ApprovalKind`, `ApprovalItem`, `ApprovalQueue`, `ApprovalsRepository` |

## `lib/features/approvals/presentation/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `approvals_screen.dart` | 165 | The approvals inbox (MOB-UX-001): | `ApprovalsScreen`, `_ApprovalsScreenState`, `_Section` |

## `lib/features/attendance/data/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `assignment_lookup.dart` | 32 | — | — |
| `attendance_repository.dart` | 648 | One employee's attendance for one day — mirrors `AttendanceDayRead`. | `Shift`, `HolidayCalendar`, `Holiday`, `WeeklyOffPattern`, `WorkCalendar`, `AttendanceDay`, `DaysCoverage`, `Punch` … (+5) |
| `geofence_repository.dart` | 55 | — | `GeofenceRepository` |
| `geolocator_gateway.dart` | 47 | [LocationGateway] backed by `geolocator`. | `GeolocatorGateway` |
| `location_provider.dart` | 8 | — | — |
| `policy_repository.dart` | 98 | One repository per policy kind (Attendance/Overtime/Regularization), sharing this same identity+version shape and route pattern (`/{basePath}`, `/{basePath}/{id}/versions`, `/versions/{id}/publish`). | `PolicyIdentity`, `PolicyVersion`, `PolicyRepository` |
| `roster_repository.dart` | 87 | — | `RosterRepository` |
| `schedule_repository.dart` | 60 | Weekly schedule and shift-swap calls. | `ScheduleRepository` |

## `lib/features/attendance/domain/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `active_liveness.dart` | 586 | All tunables in one place — nothing here is hard-coded in widgets. | `ActiveLivenessConfig`, `LivenessChallenge`, `BlinkDetector`, `_EyePhase`, `HeadTurnDetector`, `LivenessState`, `LivenessHint`, `ActiveLivenessEngine` |
| `attendance_export.dart` | 45 | — | — |
| `attendance_insights.dart` | 346 | — | `InsightsRange`, `TrendMetric`, `TrendPoint`, `_Tally`, `WorkHoursSummary`, `DailyHours`, `OvertimeSummary`, `Severity` … (+3) |
| `attendance_mismatch.dart` | 47 | What is wrong with a day that HR can act on. | `MismatchKind`, `Mismatch` |
| `attendance_pulse.dart` | 171 | Totals of the backend's per-employee period summary (web `sumPeriodSummary`). | `PeriodProgress`, `PeriodTotals` |
| `attendance_reports.dart` | 272 | One column: its heading, how a row shows in it, and what it sorts by. | `ReportColumn`, `ReportDef`, `EmployeeTally` |
| `attendance_setup_configs.dart` | 201 | — | — |
| `attendance_totals.dart` | 296 | One calendar day of the window. | `TotalsDay`, `TotalsKpis`, `TotalsPunctuality`, `WeekdayStat`, `GroupStat`, `AttendanceTotals` |
| `day_explanation.dart` | 57 | Why a day has its result, as the API wrote it (R-C01..C03; | `DayExplanation` |
| `day_timeline.dart` | 108 | `BreakEventRead` from `GET /attendance/breaks/day` — only what the timeline shows. | `TimelineKind`, `TimelineItem`, `BreakEvent` |
| `employee_analytics.dart` | 306 | — | `MonthStats`, `CalendarCell`, `TodayState`, `TodayStatus`, `DailyHoursBar` |
| `employee_attendance_summary.dart` | 75 | One employee's attendance over a range — web `summarizeMonth` in `apps/web/src/lib/attendance/dashboard.ts`. | `AttendanceRangeSummary` |
| `employee_calendar.dart` | 181 | `GET /employee-calendar/me` (`apps/api/.../organisation/employee_calendar.py`), and the same labels as the web's `presentDay` and `presentLeave`. | `EmployeeCalendarLeave`, `CalendarDayKind`, `EmployeeCalendarDay`, `EmployeeCalendar` |
| `face_framing.dart` | 37 | Where the detected face sits in the camera frame, judged against the on-screen oval so the automatic photo is only taken once the face fills it properly (all values are fractions of the upright camera frame, 0..1). | `FaceFraming` |
| `face_liveness_capture.dart` | 121 | One ML Kit reading of the live camera stream. | `FaceFrameReading`, `FaceCaptureHint`, `FaceCaptureGate`, `FaceCaptureOutcome`, `FaceCaptureFrames`, `FaceCaptureCancelled`, `FaceCapturePermissionDenied`, `FaceCaptureExpired` … (+1) |
| `face_pose_tracker.dart` | 120 | — | `FacePoseReading`, `FacePoseStep`, `FacePoseTracker` |
| `geofence_admin.dart` | 121 | The geofence administration surface (`apps/api/.../attendance/geofence_schemas.py`), with the same wording as the web's `lib/geofence/types.ts`. | `GeofenceWorkplace`, `WorkplaceAuthorization`, `GeofenceAttempt` |
| `hr_calendar.dart` | 91 | Every employee's attendance for a month — the same rules as the web's `lib/attendance/hr-calendar.ts`. | `HrCalendarRow` |
| `mark_day.dart` | 132 | The two instants for a day: | `ManualDayResult`, `ManualDayResponse`, `MarkDayInstants` |
| `month_payroll.dart` | 67 | One employee's month as payroll counts it (`GET /attendance/month-summary`, R-B03). | `MonthPayroll` |
| `not_calculated.dart` | 26 | — | — |
| `outside_shift_window.dart` | 54 | The server's refusal of a punch-in that is too early for the employee's shift. | `OutsideShiftWindow` |
| `pattern_alerts.dart` | 76 | `GET /v1/attendance/pattern-alerts`: | `PatternThresholds`, `PatternAlert`, `PatternAlerts` |
| `pay_effect.dart` | 30 | — | — |
| `policy_assignment_form.dart` | 68 | — | — |
| `policy_coverage.dart` | 176 | One row of the coverage: | `CoverageRow`, `PolicyOption`, `CoverageChange` |
| `policy_followers.dart` | 57 | — | — |
| `policy_resources.dart` | 268 | — | — |
| `policy_setup_config.dart` | 87 | Everything that differs between the things created on one page: | `SetupTemplate`, `PolicySetupConfig` |
| `punch_form.dart` | 16 | — | — |
| `punch_location.dart` | 232 | A device-reported position sent with a geofenced punch. | `PunchLocation`, `LocationFailure`, `GeofencePolicyMe`, `GatewayPermission`, `GpsFix`, `LocationGateway`, `LocationCaptureResult`, `LocationCaptured` … (+2) |
| `punch_warning.dart` | 66 | The server's refusal of a punch that repeats the previous one: | `PunchWarningKind`, `PunchWarning` |
| `regularization_decision_center.dart` | 124 | `GET /regularizations/decision-center` (`apps/api/.../attendance/regularization_decision_center.py`). | `RegularizationDecisionItem`, `RegularizationDecisionCenter` |
| `request_resources.dart` | 191 | — | — |
| `roster_form.dart` | 58 | — | — |
| `roster_views.dart` | 132 | Pure helpers for the Shift board and the Workforce roster, with the same rules as the web's `rosters/board`, `rosters/grid` and `lib/shift-roster/coverage.ts`. | `RosterEntry`, `RosterShift`, `CoverageRow` |
| `today_state.dart` | 195 | What "today" looks like for an employee, decided from the two existing reads (their recent punches and today's calculated day, if any). | `TodayStateKind`, `LikelyPunch`, `TodayState`, `PunchDay` |
| `weekly_schedule.dart` | 273 | A colleague the caller could swap with on one day (`GET /rosters/swap-candidates`). | `SchedulePerson`, `ScheduleCell`, `ScheduleShift`, `ScheduleTotals`, `WeeklySchedule`, `SwapParty`, `SwapRequest`, `SwapCandidate` |

## `lib/features/attendance/presentation/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `accent_stat_tile.dart` | 114 | One attendance figure for [AccentStatGrid]. | `AccentStat`, `AccentStatTile`, `AccentStatGrid` |
| `active_liveness_panel.dart` | 139 | What the employee is asked to do, how far along they are, and what to do when it fails. | `ActiveLivenessPanel` |
| `attendance_calendar_screen.dart` | 358 | HR view: every employee's attendance for a month as one calendar — mirrors `apps/web/src/app/app/attendance/calendar/page.tsx`. | `AttendanceCalendarScreen`, `_AttendanceCalendarScreenState`, `_LegendItem` |
| `attendance_day_detail_screen.dart` | 543 | Mirrors `apps/web/src/app/app/attendance/[id]/page.tsx` — one computed attendance day: | `AttendanceDayDetailScreen`, `_AttendanceDayDetailScreenState` |
| `attendance_export_dialog.dart` | 108 | — | `_ExportDialog`, `_ExportDialogState` |
| `attendance_insights_screen.dart` | 864 | Mirrors the organisation view of `apps/web/src/app/app/attendance/page.tsx`, which has three tabs. | `_Loaded`, `AttendanceInsightsScreen`, `_AttendanceInsightsScreenState` |
| `attendance_mismatches_screen.dart` | 123 | Every day in [from]..[to] that does not add up (missing punch, nothing punched, work on approved leave, config error, waiting on approval), each with its one-line reason and the fix to use. | `AttendanceMismatchesScreen`, `_AttendanceMismatchesScreenState` |
| `attendance_month_card.dart` | 370 | "This month" for the signed-in employee — mirrors the web self-view's `EmployeeMonthView`: | `AttendanceMonthCard`, `_AttendanceMonthCardState`, `_Legend`, `_SummaryTiles`, `_LiquidTile`, `_MonthFigures`, `_WavePainter` |
| `attendance_period_detail_screen.dart` | 364 | One attendance period — mirrors `apps/web/src/app/app/attendance-periods/[id]/page.tsx`: | `AttendancePeriodDetailScreen`, `_AttendancePeriodDetailScreenState` |
| `attendance_periods_screen.dart` | 179 | Attendance periods — mirrors `apps/web/src/app/app/attendance-periods/page.tsx`: | `AttendancePeriodsScreen`, `_AttendancePeriodsScreenState` |
| `attendance_reports_screen.dart` | 308 | [AttendanceReportsPanel] as a screen of its own. | `AttendanceReportsPanel`, `_AttendanceReportsPanelState`, `AttendanceReportsScreen` |
| `attendance_self_screen.dart` | 202 | Mirrors the "My Attendance" portion of the Stitch Mobile Dashboard — today's punch status plus the last 14 days, for the signed-in employee. | `AttendanceSelfScreen`, `_AttendanceSelfScreenState` |
| `attendance_summary.dart` | 223 | Counts for the one day's rows the Team attendance list has loaded (the header of that list, like web's "who's in"). | `AttendanceSummary`, `AttendanceSummaryCard` |
| `attendance_widgets.dart` | 95 | Defensive enum-mapping (the backend's `attendance_status` set isn't frozen client-side) — mirrors the web app's `AttendanceStatusBadge`. | `AttendanceStatusBadge`, `AttendanceDayTile` |
| `camera_input_image.dart` | 123 | — | — |
| `context_punch_ui.dart` | 67 | [PunchUi] backed by a widget's `BuildContext`: | `ContextPunchUi` |
| `employee_attendance_panel.dart` | 205 | The Attendance tab of an employee record — mirrors `apps/web/src/components/attendance/employee-attendance-panel.tsx`: | `EmployeeAttendancePanel`, `_EmployeeAttendancePanelState`, `_RangeSummary`, `StatTiles` |
| `employee_attendance_profile_screen.dart` | 295 | HR / manager view of one employee's attendance — mirrors `apps/web/src/app/app/attendance/employee/[employeeId]/page.tsx` and its `EmployeeMonthView`: | `EmployeeAttendanceProfileScreen`, `_EmployeeAttendanceProfileScreenState` |
| `employee_insights.dart` | 632 | Today strip, month tiles, the month calendar and the two charts for one employee, read from the attendance days and punches the API already serves (so the figures match the attendance pages). | `EmployeeInsights`, `_EmployeeInsightsState`, `_RingPainter`, `_DashPainter` |
| `face_enrollment_admin_card.dart` | 282 | — | `FaceEnrollmentAdminCard`, `_FaceEnrollmentAdminCardState` |
| `face_enrollment_policy_card.dart` | 100 | Company setting: is face enrollment a required onboarding step? Mirrors web `components/attendance/face-enrollment-policy-card.tsx`, shown above the Attendance Policies list as on web. | `FaceEnrollmentPolicyCard`, `_Card`, `_CardState` |
| `face_enrollment_screen.dart` | 642 | One-time guided face enrollment inside an HR-opened window: | `_Stage`, `FaceEnrollmentScreen`, `_FaceEnrollmentScreenState`, `_StepChip`, `_OutsideOvalClipper`, `_FaceGuidePainter` |
| `face_liveness_capture_screen.dart` | 343 | Captures the frames for one server-issued liveness challenge: | `FaceLivenessCaptureScreen`, `_FaceLivenessCaptureScreenState`, `_OvalGuidePainter` |
| `face_punch_card.dart` | 207 | Face attendance for the signed-in employee. | `FacePunchCard`, `_FacePunchCardState` |
| `face_setup_screen.dart` | 65 | "Face Attendance Setup" as its own screen - the destination of the "Face Enrollment Requested" notification. | `FaceSetupScreen`, `_FaceSetupScreenState` |
| `geofences_screen.dart` | 466 | Workplace geofences — mirrors `apps/web/src/app/app/attendance-geofences/page.tsx`. | `GeofencesScreen`, `_GeofencesScreenState`, `_ConfirmLocationDialog`, `_ConfirmLocationDialogState` |
| `insight_charts.dart` | 66 | A deliberately simple, horizontally scrollable column chart for phone widths — no chart library. | `ChartBar`, `MiniColumnChart` |
| `mark_attendance_screen.dart` | 370 | HR marks a whole day (an IN and an OUT) for one or more employees. | `_Step`, `MarkAttendanceScreen`, `_MarkAttendanceScreenState` |
| `mismatch_fixes.dart` | 247 | One thing HR can do about a mismatched day. | `RowFix`, `RowMismatch`, `MismatchFixer`, `MismatchFixBlock`, `MismatchBanner` |
| `monthly_summary_card.dart` | 163 | The monthly attendance summary of one period: | `MonthlySummaryCard`, `_MonthlySummaryCardState` |
| `my_calendar_screen.dart` | 297 | The signed-in employee's own read-only calendar — mirrors `apps/web/src/app/app/me/calendar`. | `MyCalendarScreen`, `_MyCalendarScreenState`, `_MonthBar`, `_MonthGrid`, `_DayCell`, `_Legend` |
| `policy_assignments_screen.dart` | 215 | Policy assignments — mirrors `apps/web/src/app/app/policy-assignments/page.tsx`, with web's tabs: | `PolicyAssignmentsScreen`, `_PolicyAssignmentsScreenState` |
| `policy_followers_section.dart` | 283 | "Who follows this" on a policy's own screen — mirrors web `policy-followers-panel.tsx`: | `PolicyFollowersSection`, `_PolicyFollowersSectionState` |
| `policy_resolution_screen.dart` | 175 | Policy resolution preview — mirrors `apps/web/src/app/app/policy-resolution/page.tsx`: | `PolicyResolutionScreen`, `_PolicyResolutionScreenState` |
| `policy_setup_screen.dart` | 270 | Create a policy or shift on one page — mirrors the web "new policy" pages: | `PolicySetupScreen`, `_PolicySetupScreenState` |
| `punch_location_flow.dart` | 214 | What a punch should send about location, decided before the request. | `PunchLocationPlan`, `_PunchDialog`, `_LocationProblemBody`, `_LocationProblemBodyState` |
| `punch_warning_card.dart` | 139 | — | `_PunchWarningCard`, `_PunchWarningCardState`, `_Row` |
| `raise_correction.dart` | 66 | — | — |
| `regularization_decision_center_screen.dart` | 152 | The approver's attendance-correction screen — mirrors the web `regularization/decision-center.tsx`: | `RegularizationDecisionCenterPanel`, `_RegularizationCard` |
| `roster_calendar_screen.dart` | 182 | Month grid of roster entries for one employee — the Month view of Shift Rosters, as web's `app/app/rosters/schedule/month/page.tsx` (`/app/rosters/calendar` redirects there). | `RosterCalendarScreen`, `_RosterCalendarScreenState` |
| `roster_view_switcher.dart` | 78 | The ways to look at Shift Rosters, in web's order (`SCHEDULE_VIEWS` in `components/shift-roster/roster-nav.tsx`): | `RosterView`, `RosterViewSwitcher` |
| `rosters_screen.dart` | 268 | Shift roster entries — the List view of Shift Rosters, as web's `app/app/rosters/schedule/list/page.tsx` (web's `/app/rosters` landing links to it): | `RostersScreen`, `_RostersScreenState` |
| `set_policies_panel.dart` | 457 | "Set policies" — mirrors web `set-policies-panel.tsx`: | `SetPoliciesPanel`, `_SetPoliciesPanelState`, `_ReviewSheet`, `_ReviewSheetState` |
| `shift_board_screen.dart` | 279 | Who is on which shift for one day — the Day view of Shift Rosters, as web's `app/app/rosters/schedule/day/page.tsx` (`/app/rosters/board` redirects there). | `ShiftBoardScreen`, `_ShiftBoardScreenState` |
| `shift_delete_screen.dart` | 201 | Permanent removal with web's layered safeguards. | `ShiftDeleteScreen`, `_ShiftDeleteScreenState` |
| `shift_swaps_screen.dart` | 312 | Shift swaps — mirrors the swap queue on web's Shift Rosters Coverage page (`app/app/rosters/coverage/page.tsx`). | `ShiftSwapsScreen`, `_ShiftSwapsScreenState`, `_SwapCard`, `_Party`, `RequestSwapSheet`, `_RequestSwapSheetState` |
| `team_attendance_screen.dart` | 487 | Mirrors `apps/web/src/app/app/attendance/page.tsx`: | `TeamAttendanceScreen`, `_TeamAttendanceScreenState` |
| `weekly_schedule_screen.dart` | 451 | Weekly shift coverage — the Coverage view of Shift Rosters, as web's `app/app/rosters/coverage/page.tsx`. | `WeeklyScheduleScreen`, `_WeeklyScheduleScreenState`, `_WeekBar`, `_Totals`, `_CoverageExplainer`, `_FilterSelect`, `_Kpi`, `_DayStrip` … (+1) |
| `workforce_roster_screen.dart` | 432 | Who is on which shift, by date — the Week view of Shift Rosters, as web's `app/app/rosters/schedule/week/page.tsx` (`/app/rosters/grid` redirects there): | `WorkforceRosterScreen`, `_WorkforceRosterScreenState` |

## `lib/features/attendance/state/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `active_liveness_config.dart` | 11 | — | — |
| `punch_controller.dart` | 324 | Owns the self-punch flows (plain and face) for the signed-in employee. | `FacePhase`, `PunchState`, `PunchUi`, `PunchController` |
| `today_provider.dart` | 76 | The two existing reads behind "today" (API matrix §5.2/§5.3), each failing on its own: | `TodayData` |

## `lib/features/auth/data/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `auth_repository.dart` | 180 | Every unauthenticated (and the handful of authenticated) `/auth/*` calls, mirroring `apps/web/src/lib/auth/auth-context.tsx` + the `/companies/*` and `/public/account-invites/*` routes it also drives from the login/register screens. | `RegistrationConfig`, `CompanyRegistrationRequest`, `PublicAccountInvite`, `AuthRepository` |
| `login_prefs.dart` | 50 | What the login screen remembers between sign-ins on this device: | `LoginPrefs` |

## `lib/features/auth/presentation/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `accept_invite_screen.dart` | 226 | Mirrors `apps/web/src/app/accept-invite/[token]/page.tsx` — loads the public invite first (SEC-08's `existing_account` flag decides whether the form asks for a *new* password or the invitee's *existing* one), then accepts it. | `AcceptInviteScreen`, `_AcceptInviteScreenState` |
| `confirm_sign_out.dart` | 22 | — | — |
| `forgot_password_screen.dart` | 99 | Mirrors `apps/web/src/app/forgot-password/page.tsx` — always shows the same "check your email" message whether or not the address matches an account (the API deliberately never discloses account existence here). | `ForgotPasswordScreen`, `_ForgotPasswordScreenState` |
| `login_screen.dart` | 336 | Mirrors `apps/web/src/app/login/page.tsx` end to end, including the SEC-09 "unverified email" branch with its resend action. | `LoginScreen`, `_ResendState`, `_LoginScreenState`, `_SessionEndedNote` |
| `register_screen.dart` | 367 | Mirrors `apps/web/src/app/register/page.tsx` (company sign-up + admin account creation in one call, `POST /companies/register`). | `RegisterScreen`, `_RegisterScreenState` |
| `reset_password_screen.dart` | 139 | Mirrors `apps/web/src/app/reset-password/[token]/page.tsx`. | `ResetPasswordScreen`, `_ResetPasswordScreenState` |
| `verify_email_screen.dart` | 86 | Mirrors `apps/web/src/app/verify-email/[token]/page.tsx` — fires the single-use verification call once on entry. | `_Status`, `VerifyEmailScreen`, `_VerifyEmailScreenState` |

## `lib/features/auth/presentation/widgets/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `auth_form_field.dart` | 176 | Mirrors `apps/web/src/components/common/form-field.tsx` — label, optional "required"/description hint, and an inline error line below the field. | `AuthFormField`, `AuthPasswordField`, `_AuthPasswordFieldState`, `InlineAlert`, `PrimaryButton` |
| `auth_scaffold.dart` | 250 | Shared chrome for every public/unauthenticated screen (login, register, forgot/reset password, verify email, accept invite): | `AuthScaffold`, `_BrandHeader`, `_Ring`, `_TrustFooter` |

## `lib/features/auth/state/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `auth_controller.dart` | 117 | Mirrors `apps/web/src/lib/auth/auth-context.tsx`'s `AuthProvider` — loads any persisted session on startup, resolves `/auth/me`, and reacts to `TokenStorage`'s session-expired signal (the mobile equivalent of the web client's `window.dispat | `AuthController` |
| `auth_state.dart` | 35 | Mirrors `apps/web/src/lib/auth/auth-context.tsx`'s `AuthState`. | `AuthStatus`, `AuthState` |

## `lib/features/dashboard/data/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `dashboard_repository.dart` | 359 | `GET /dashboards/company` — mirrors `CompanyDashboardSummary` (organisation/schemas.py). | `DashboardSetupProgress`, `DashboardSubscription`, `CompanyDashboardSummary`, `SubscriptionFeature`, `SubscriptionSummary`, `CompanyProfileSummary`, `AttendanceOverviewSummary`, `PendingItem` … (+5) |

## `lib/features/dashboard/presentation/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `dashboard_screen.dart` | 738 | The company dashboard on mobile: | `_Pending`, `DashboardScreen`, `_DashboardScreenState`, `_PanelRetry`, `_NoCheckIns`, `_DashboardScaffold`, `_Panel`, `_SetupProgressCard` … (+2) |

## `lib/features/employees/domain/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `employee_directory.dart` | 84 | `GET /employees/directory/summary` (API `employee/directory.py` `DirectorySummary`): | `DirectorySummary`, `DirectoryRow`, `RecordState` |
| `employee_forms.dart` | 239 | — | — |

## `lib/features/employees/presentation/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `employee_picker_sheet.dart` | 133 | — | `EmployeePickerSheet`, `_EmployeePickerSheetState` |
| `employees_screen.dart` | 655 | Employee directory — mirrors `apps/web/src/app/app/employees/page.tsx`. | `EmployeesScreen`, `_EmployeesScreenState`, `_TilePairs`, `_FilterMenu`, `EmployeeDetailScreen`, `_EmployeeDetailScreenState` |

## `lib/features/home/presentation/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `dashboard_design.dart` | 266 | Visual building blocks of the employee dashboard design. | `Dd`, `DdCard`, `DdPill`, `DdStatTile`, `DdSegment`, `DdDonut`, `_DonutPainter`, `DdAttentionRow` … (+1) |
| `employee_home_screen.dart` | 1035 | Employee dashboard. Every figure is read from the existing APIs (attendance days and punches, leave balances and applications, corrections, payslips, work profile); | `EmployeeHomeScreen`, `_EmployeeHomeScreenState`, `_TwoColumnGrid`, `_Header`, `_Greeting`, `_Legend`, `_Ticking`, `_TickingState` … (+5) |
| `home_sections.dart` | 265 | A leave decision the employee has not dismissed yet. | `DecisionBanner`, `WorkProfileCards`, `_WorkCard`, `QuickAction`, `QuickActionsGrid`, `LeaveBalanceBars`, `RecentActivityList` |

## `lib/features/home/state/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `home_providers.dart` | 128 | A correction request, reduced to what Home shows. | `HomeCorrection`, `HomeActivity`, `HomeWorkProfile` |
| `home_stats.dart` | 78 | — | `MonthSummary` |

## `lib/features/leave/data/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `leave_repository.dart` | 349 | Covers Leave Types, Combination Rules, Statutory Minimums, Year Setting, Balances and Applications — mirrors `apps/api/src/hrms/modules/leave/{router,schemas}.py`. | `LeaveType`, `LeaveCombinationRule`, `StatutoryLeaveMinimum`, `LeaveYearSetting`, `LeaveBalance`, `LeaveLedgerEntry`, `LeaveApplication`, `LeaveRepository` |

## `lib/features/leave/domain/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `leave_application_form.dart` | 38 | — | — |
| `leave_decision_center.dart` | 134 | `GET /leave-applications/decision-center` (`apps/api/.../leave/decision_center.py`). | `LeaveColleague`, `LeaveDecisionItem`, `LeaveDecisionCenter` |
| `leave_resources.dart` | 131 | — | — |
| `leave_setup_config.dart` | 70 | — | — |

## `lib/features/leave/presentation/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `leave_application_detail_screen.dart` | 354 | One leave application — mirrors `apps/web/src/app/app/leave-applications/[id]/page.tsx`: | `LeaveApplicationDetailScreen`, `_LeaveApplicationDetailScreenState` |
| `leave_applications_screen.dart` | 344 | Leave applications — mirrors `apps/web/src/app/app/leave-applications/page.tsx`. | `LeaveApplicationsScreen`, `_LeaveApplicationsScreenState`, `_StatusChip`, `LeaveStatusChip` |
| `leave_apply_screen.dart` | 404 | The employee's own apply-for-leave form (audit MOB-UX-012). | `LeaveTypeOption`, `LeaveApplyScreen`, `_LeaveApplyScreenState` |
| `leave_balances_screen.dart` | 305 | Mirrors `apps/web/src/app/app/leave-balances/page.tsx`: | `LeaveBalancesScreen`, `_LeaveBalancesScreenState` |
| `leave_decision_center_screen.dart` | 148 | The approver's leave screen — mirrors the web `leave-application/decision-center.tsx`. | `LeaveDecisionCenterPanel`, `_LeaveCard` |
| `leave_year_setting_screen.dart` | 114 | `GET/PUT /leave-year-setting` — a singleton, not a list. | `LeaveYearSettingScreen`, `_LeaveYearSettingScreenState` |

## `lib/features/notifications/data/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `notification_repository.dart` | 37 | Thin wrapper over the same `/notifications` API the web uses; | `NotificationRepository` |

## `lib/features/notifications/domain/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `app_notification.dart` | 79 | One row of `GET /notifications`. | `AppNotification` |

## `lib/features/notifications/presentation/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `notification_bell.dart` | 63 | The app-bar bell with the server's unread badge. | `NotificationBell`, `_NotificationBellState` |
| `notification_popup_host.dart` | 238 | Sits above the app's navigator (via `MaterialApp.router`'s `builder`) and owns the notification check: | `NotificationPopupHost`, `_NotificationPopupHostState`, `_Banner` |
| `notifications_screen.dart` | 229 | The full notification list: | `NotificationsScreen`, `_NotificationsScreenState`, `_NotificationTile` |

## `lib/features/notifications/push/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `push_messaging.dart` | 153 | The app's whole view of push. | `PushTap`, `PushMessaging`, `DisabledPushMessaging`, `FirebasePushMessaging` |
| `push_registration.dart` | 87 | Keeps the server's list of "phones to push to" in step with who is signed in on this one. | `PushRegistration` |

## `lib/features/notifications/state/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `notification_popups.dart` | 107 | The banner currently on screen: | `NotificationPopup`, `NotificationPopupController` |
| `unread_count.dart` | 58 | The bell's unread badge. | `UnreadCountNotifier` |

## `lib/features/onboarding/data/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `onboarding_repository.dart` | 320 | Covers Onboarding Cases, Setup Checklist and Users & Roles — mirrors `apps/api/src/hrms/modules/{onboarding,organisation,account_invite}/router.py`. | `OnboardingCase`, `OnboardingCaseDetail`, `SetupStep`, `SetupProgress`, `SetupChecklistItem`, `SetupChecklist`, `UserSummary`, `OnboardingRepository` |
| `public_onboarding_repository.dart` | 149 | The candidate-facing, token-authenticated wizard API (`/public/onboarding/{token}`) — no session, so every call is `authenticated: | `SectionReview`, `PublicOnboardingCase`, `OnboardingDocument`, `PublicOnboardingRepository` |

## `lib/features/onboarding/domain/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `onboarding_form_spec.dart` | 218 | — | — |
| `onboarding_invitation.dart` | 126 | The HR-editable invitation (`apps/api/.../onboarding/invitation_schemas.py`), with the same wording as the web's `lib/onboarding/invitation.ts`. | `InvitationTemplate`, `InvitationCompose`, `OnboardingMessage` |

## `lib/features/onboarding/presentation/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `invitation_composer_screen.dart` | 231 | — | `InvitationComposerScreen`, `_InvitationComposerScreenState` |
| `invitation_history.dart` | 96 | The emails sent for a case and what became of them — mirrors the web `invitation-history.tsx`. | `InvitationHistory`, `_InvitationHistoryState` |
| `onboarding_case_detail_screen.dart` | 602 | Mirrors the web `apps/web/src/app/app/onboarding/[id]/page.tsx`: | `OnboardingCaseDetailScreen`, `_OnboardingCaseDetailScreenState` |
| `onboarding_case_route_screen.dart` | 62 | `/app/onboarding/:id`: | `OnboardingCaseRouteScreen`, `_OnboardingCaseRouteScreenState` |
| `onboarding_cases_screen.dart` | 118 | Mirrors "Mobile Onboarding Cases" — list + entry into the wizard (create) and case review. | `OnboardingCasesScreen`, `_OnboardingCasesScreenState` |
| `public_onboarding_screen.dart` | 496 | Candidate-facing onboarding wizard — mirrors `apps/web/src/app/onboarding/[token]/page.tsx`: | `_Row`, `PublicOnboardingScreen`, `_PublicOnboardingScreenState`, `_Banner`, `_Terminal`, `_DocumentsStep`, `_DocumentsStepState` |
| `setup_screen.dart` | 165 | Company setup — `GET /companies/current/setup-progress`: | `SetupScreen`, `_SetupScreenState` |
| `users_screen.dart` | 200 | Checkbox list of active branches; | `_BranchPicker`, `UsersScreen`, `_UsersScreenState` |

## `lib/features/organisation/data/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `organisation_repository.dart` | 305 | — | `LegalEntity`, `Branch`, `Department`, `Designation`, `Grade`, `CompanyContact`, `CompanyAddress`, `OrganisationRepository` |

## `lib/features/organisation/domain/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `calendar_views.dart` | 98 | How one day of a work calendar is shown (web `presentDay`). | `DayPresentation` |
| `company_profile_form.dart` | 122 | — | — |
| `org_resources.dart` | 309 | — | — |

## `lib/features/organisation/presentation/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `change_impact_screen.dart` | 291 | Mirrors the web `change-impact-dialog.tsx`: | `ChangeImpactScreen`, `_ChangeImpactScreenState`, `_Notice`, `_PreviewBody` |
| `company_profile_screen.dart` | 165 | Mirrors `apps/web/src/app/app/company/page.tsx` — the whole company profile (basic info, contact, address, localisation, working days, business hours, branding, metadata), viewable by everyone and editable with `SETTINGS.COMPANY.MANAGE`. | `CompanyProfileScreen`, `_CompanyProfileScreenState`, `_Field`, `_Section` |
| `day_type_lookup.dart` | 94 | "Day-type lookup" for a work calendar — mirrors the web work-calendar page's tab (`GET /work-calendars/{id}/day-type?date=`). | `DayTypeLookup`, `_DayTypeLookupState` |
| `holiday_year_view.dart` | 241 | Twelve months of one year with holidays highlighted — mirrors web `components/holiday-calendar/holiday-year-calendar.tsx` and its year switcher (`GET /holiday-calendars/{id}/holidays?year=`). | `HolidaysPanel`, `_HolidaysPanelState`, `HolidayYearView`, `_HolidayYearViewState` |
| `work_calendar_month_view.dart` | 233 | A work calendar's month of day types — mirrors the Calendar tab of web `work-calendars/[id]/page.tsx` (`GET /work-calendars/{id}/days`, whole weeks, one request). | `WorkCalendarMonthView`, `_WorkCalendarMonthViewState`, `DayLegend`, `WorkCalendarDayGrid` |
| `work_calendar_setup_screen.dart` | 366 | Guided work calendar setup — mirrors web `work-calendars/setup/page.tsx`: | `WorkCalendarSetupScreen`, `_WorkCalendarSetupScreenState`, `_ActivateDialog`, `_ActivateDialogState` |

## `lib/features/payroll/data/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `payroll_repository.dart` | 554 | Mirrors `apps/api/src/hrms/modules/payroll/{router,schemas}.py`. | `PayRun`, `PayRunIssue`, `PayRunEmployee`, `PayRunLine`, `PayRunEmployeeDetail`, `PayslipLine`, `Payslip`, `PayAdjustment` … (+6) |

## `lib/features/payroll/domain/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `payroll_resources.dart` | 236 | — | — |

## `lib/features/payroll/presentation/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `bulk_assign_salary_dialog.dart` | 95 | — | `BulkAssignSalaryDialog`, `_BulkAssignSalaryDialogState` |
| `employee_salary_panel.dart` | 188 | The Salary tab of an employee record — mirrors `apps/web/src/components/payroll/salary-panel.tsx`: | `EmployeeSalaryPanel`, `_EmployeeSalaryPanelState` |
| `my_payslips_screen.dart` | 44 | The signed-in employee's finalised payslips — `GET /me/payslips`, each opening the full payslip (`/me/payslips/{run_id}`) with PDF share/print. | `MyPayslipsScreen` |
| `pay_run_detail_screen.dart` | 508 | Mirrors `apps/web/src/app/app/payroll/pay-runs/[id]/page.tsx` — one pay run: | `PayRunDetailScreen`, `_Filter`, `_PayRunDetailScreenState` |
| `pay_run_employee_screen.dart` | 121 | One employee's pay in a run, line by line with the formula behind each amount — mirrors `apps/web/src/components/payroll/pay-run-employee-dialog.tsx`. | `PayRunEmployeeScreen`, `_PayRunEmployeeScreenState` |
| `pay_runs_screen.dart` | 266 | Mirrors `apps/web/src/app/app/payroll/pay-runs/page.tsx`: | `PayRunsScreen`, `_PayRunsScreenState` |
| `payslip_pdf.dart` | 116 | — | — |
| `payslip_screen.dart` | 246 | A payslip rendered natively — mirrors `apps/web/src/components/payroll/payslip-view.tsx`, with "Share / save as PDF" and "Print" in place of the browser print dialog. | `PayslipScreen`, `_PayslipScreenState`, `PayslipView` |
| `salary_breakup_view.dart` | 66 | Monthly and annual amount per component, with gross, employer contributions and CTC totals (payroll Phase 5.1, D2: | `SalaryBreakupView` |
| `salary_setup_screen.dart` | 546 | The "Save as new structure" dialog: | `SalarySetupScreen`, `_SalarySetupScreenState`, `_NewStructureDialog`, `_NewStructureDialogState` |
| `salary_structure_versions_section.dart` | 362 | The versions of a salary structure — mirrors `apps/web/src/app/app/payroll/salary-structures/[id]/page.tsx`: | `SalaryStructureVersionsSection`, `_SalaryStructureVersionsSectionState` |
| `statutory_rates_screen.dart` | 222 | Statutory rates (PF, ESI, PT, LWF, TDS) — mirrors `apps/web/src/app/app/payroll/statutory-rates/page.tsx` and `statutory-rate-dialog.tsx`. | `StatutoryRatesScreen`, `_StatutoryRatesScreenState` |
| `structure_lines_editor.dart` | 363 | One structure line as an editor holds it — amounts in rupees, as typed (mirrors web `LineRow`). | `StructureLine`, `StructureLinesEditor`, `_StructureLinesEditorState` |

## `lib/features/profile/data/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `employee_repository.dart` | 287 | `GET /employees/{id}` — mirrors `EmployeeRead` (employee/schemas.py). | `Employee`, `EmployeeRepository`, `EmployeeWorkSummary`, `EmployeeDocumentRow` |

## `lib/features/profile/presentation/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `employee_documents_panel.dart` | 295 | The Documents tab of an employee record — mirrors `apps/web/src/components/employee/document-panel.tsx`: | `EmployeeDocument`, `EmployeeDocumentsPanel`, `_EmployeeDocumentsPanelState` |
| `employee_overview.dart` | 604 | The Overview of an employee record — shared by My Profile and the manager view. | `OverviewActions`, `EmployeeOverview`, `_EmployeeOverviewState`, `_HeroPill`, `_OverviewField`, `_OverviewSection` |
| `employee_record_sections.dart` | 717 | One read-only tab of the employee record. | `RecordFormat`, `RecordField`, `RecordSection`, `RecordAction`, `RecordRowAction`, `EmployeeRecordPanel`, `_EmployeeRecordPanelState`, `_RecordCard` |
| `profile_screen.dart` | 121 | Basic personal-record view — the mobile counterpart of `apps/web/src/app/app/me/page.tsx`'s "Overview" tab only (identity, personal contact, present address, emergency contact). | `ProfileScreen`, `_ProfileScreenState` |

## `lib/features/shell/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `app_shell.dart` | 124 | Bottom navigation chrome for the authenticated app — mirrors the Stitch "Mobile Dashboard" screen's tab bar (Dashboard / Attendance / Leave / Profile). | `AppShell`, `CompanyReadOnlyBanner` |
| `more_action.dart` | 68 | The entry point into [SettingsHubScreen] from every bottom-nav tab's app bar — everything that doesn't fit the 4-tab bottom nav lives behind it, including everyday employee tasks (leave balances, corrections, payslips). | `MoreAction` |
| `settings_hub_screen.dart` | 251 | The folded "Company setup" row. | `SettingsHubScreen`, `_SettingsHubScreenState`, `_SetupToggle`, `_QuickTile`, `_GroupCard` |

## `lib/features/splash/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `splash_screen.dart` | 29 | Shown only while [AuthController] is resolving a persisted session; | `SplashScreen` |

## `lib/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `main.dart` | 100 | — | `HrmsApp` |

**Totals for this document:** 241 files, 50,470 lines.