# 21h — File Index: Web `src/lib`, `src/hooks`, middleware

API client, auth, per-domain types/validation, security (CSP).

_Generated from source by AST/regex extraction. 'Purpose' is the first sentence of the file's own module docstring (Python), leading/first-export doc comment (TS), or doc comment on the first class (Dart) — not an interpretation; `—` means none was found. 'Defines' lists top-level names._


## `src/lib/api/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `client-cross-tab.test.ts` | 127 | — | — |
| `client.test.ts` | 264 | — | — |
| `client.ts` | 318 | Without a client timeout a hung request spins forever (`fetch` has none). | `DEFAULT_TIMEOUT_MS`, `TRANSFER_TIMEOUT_MS`, `DownloadedFile`, `PageQuery`, `newIdempotencyKey`, `apiClient` |
| `errors.test.ts` | 113 | — | — |
| `errors.ts` | 179 | Thrown for every non-2xx API response and for network failures (status 0). | `ApiError`, `NetworkError`, `offlineError`, `timeoutError`, `getNestedFieldError`, `getFieldError`, `getStaleResourceCurrent`, `isApiError` … (+5) |
| `types.ts` | 49 | Shared response envelope shapes — mirrors `apps/api/src/hrms/shared/pagination.py` and `core/errors/envelope.py`. | `ResponseMeta`, `DataEnvelope`, `PaginationMeta`, `ListEnvelope`, `ErrorDetail`, `ErrorBody`, `ErrorEnvelope` |

## `src/lib/attendance/__fixtures__/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `day.ts` | 86 | A complete, valid `AttendanceDay` (PRESENT, on time, 9h) — override only what a test needs. | `makeDay`, `makeAbsentDay` |
| `fake-summary.ts` | 226 | A stand-in for `GET /v1/attendance/summary` in page tests: | `FakeOrg`, `fakeSummary` |
| `summary.ts` | 87 | `GET /v1/attendance/summary` payloads for tests: | `makeKpis`, `makeSummaryDay`, `makeWeekdays`, `makeSummary` |

## `src/lib/attendance/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `dashboard.test.ts` | 665 | — | — |
| `dashboard.ts` | 1276 | Pure view-model logic for the Attendance command-center dashboard. | `isIsoDate`, `addDays`, `dayDiff`, `eachDate`, `weekStart`, `monthStart`, `formatShortDate`, `formatPct` … (+88) |
| `day-detail.test.ts` | 187 | — | — |
| `day-detail.ts` | 226 | Where the record came from, e.g. | `BreakEventLite`, `TimelineItem`, `sourceLabel`, `ownedPunchIds`, `punchesForDay`, `buildTimeline`, `DaySummary`, `isDayInProgress` … (+6) |
| `day-display.test.ts` | 42 | — | — |
| `digest-settings.ts` | 17 | `GET/PUT /v1/attendance/digest-settings`: | `DigestSettings`, `DigestSettingsInput`, `DIGEST_SETTINGS_PATH` |
| `employee-analytics.test.ts` | 215 | — | — |
| `employee-analytics.ts` | 304 | Pure view-model logic for the employee profile's attendance analytics: | `MonthStats`, `monthStats`, `formatDayCount`, `CalendarCell`, `monthWeeks`, `monthRange`, `TodayState`, `TodayStatus` … (+6) |
| `export.test.ts` | 81 | — | — |
| `export.ts` | 96 | A cell that starts with one of these is read as a formula by Excel and Sheets. | `CsvCell`, `csvCell`, `toCsv`, `exportFileName`, `downloadCsv`, `musterRegisterPath`, `ExportFormat`, `EXPORT_FORMAT_LABELS` … (+8) |
| `format.test.ts` | 185 | — | — |
| `format.ts` | 162 | Formatting and business-date helpers shared by the attendance dashboard, employee panel, and day detail page. | `formatMinutes`, `zoneLabel`, `formatClockTime`, `formatDateTime`, `businessToday`, `wallTimeToUtcIso`, `nowInZoneForDatetimeLocal`, `isoToDatetimeLocal` |
| `hr-calendar.test.ts` | 52 | — | — |
| `hr-calendar.ts` | 103 | Who can open the HR calendar. | `CalendarRow`, `HR_CALENDAR_PERMISSIONS`, `monthDates`, `shiftMonth`, `buildHrCalendar`, `withPayrollTotals`, `filterRows` |
| `insights.test.ts` | 97 | — | — |
| `insights.ts` | 172 | Types and small pure helpers behind the attendance dashboard's insight panels (pulse, punctuality, weekday pattern, payroll readiness, department / branch breakdown). | `weekdayIndex`, `weekdayShort`, `RatePoint`, `RateComparison`, `compareRates`, `sameWeekdayLastWeek`, `PunctualitySummary`, `FrequentLate` … (+8) |
| `metrics-parity.test.ts` | 47 | — | — |
| `mismatch.test.ts` | 59 | — | — |
| `mismatch.ts` | 40 | What is wrong with a day that HR can act on. | `MismatchKind`, `Mismatch`, `mismatchOf` |
| `month-summary.test.ts` | 69 | — | — |
| `month-summary.ts` | 48 | `GET /v1/attendance/month-summary`: | `MonthSummaryRow`, `MonthSummaryResponse`, `monthSummaryPath`, `formatPayrollDays`, `approvedOvertimeMinutes` |
| `patterns.ts` | 53 | `GET /v1/attendance/pattern-alerts`: | `PatternKind`, `PatternThresholds`, `PatternAlert`, `PatternAlerts`, `PATTERN_KIND_LABELS`, `describePattern` |
| `punch-errors.ts` | 22 | Server codes for a self-service punch the web cannot satisfy: | `describeWebPunchRefusal` |
| `report-basis.test.ts` | 31 | — | — |
| `report-basis.ts` | 81 | What each report counts, in one sentence (R-F01). | `REPORT_BASIS`, `OvertimeTotals`, `overtimePending`, `overtimeTotals`, `EmployeeTally`, `tallyByEmployee` |
| `summary.test.ts` | 72 | — | — |
| `summary.ts` | 177 | `GET /v1/attendance/summary`: | `SummaryDay`, `SummaryKpis`, `SummaryGroup`, `AttendanceSummary`, `groupKey`, `summaryQuery`, `toKpiSet`, `toDistribution` … (+4) |
| `types.ts` | 294 | Mirrors `hrms.modules.attendance.schemas` (W4) — Punch and AttendanceDay shapes only. | `PUNCH_DIRECTIONS`, `PunchDirection`, `PUNCH_SOURCES`, `PunchSource`, `Punch`, `MANUAL_DAY_MAX_EMPLOYEES`, `MANUAL_DAY_MAX_SPAN_HOURS`, `ManualDayEntryInput` … (+20) |

## `src/lib/attendance-period/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `types.ts` | 164 | Mirrors `apps/api/src/hrms/modules/attendance/schemas.py` `AttendancePeriod*` (W8 — architecture §4.2/§22, decision log WD-30). | `ATTENDANCE_PERIOD_STATUSES`, `AttendancePeriodStatus`, `ATTENDANCE_PERIOD_VALIDATION_STATUSES`, `AttendancePeriodValidationStatus`, `AttendancePeriodActionEntry`, `AttendancePeriod`, `AttendancePeriodCreatePayload`, `AttendancePeriodReopenPayload` … (+8) |

## `src/lib/attendance-policy/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `labels.ts` | 65 | Plain-language names for the stored rule values, shared by the form and the read-only summary. | `MISSING_PUNCH_LABELS`, `MISSING_SHIFT_LABELS`, `MULTI_PUNCH_LABELS`, `CORE_HOURS_LABELS`, `SPLIT_MISSED_BLOCK_LABELS`, `INCOMPLETE_AT_LOCK_LABELS`, `BAND_RESULT_LABELS`, `labelOf` … (+1) |
| `templates.ts` | 100 | — | `AttendancePolicyTemplate`, `ATTENDANCE_POLICY_TEMPLATES` |
| `types.ts` | 166 | Mirrors `hrms.modules.attendance.schemas` (W3). | `AttendancePolicy`, `HOUR_BAND_STATUSES`, `HourBandStatus`, `LATE_CLASSIFICATIONS`, `LateClassification`, `EARLY_CLASSIFICATIONS`, `EarlyClassification`, `AttendancePolicyHourBand` … (+23) |
| `validate-attendance-policy.test.ts` | 139 | — | — |
| `validate-attendance-policy.ts` | 401 | Builds the `POST/PATCH .../attendance-policies/{id}/versions*` body. | `AttendancePolicyFormValues`, `EMPTY_ATTENDANCE_POLICY_FORM_VALUES`, `AttendancePolicyFormErrors`, `validateAttendancePolicyForm`, `buildAttendancePolicyCreatePayload`, `buildAttendancePolicyUpdatePatch`, `PolicyBandFormRow`, `emptyBandRow` … (+9) |

## `src/lib/auth/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `auth-context.test.tsx` | 124 | — | — |
| `auth-context.tsx` | 122 | — | `AuthProvider`, `useAuth` |
| `landing.ts` | 14 | Where to send a user right after login/registration/invite-acceptance. | `landingPathFor` |
| `token-storage.ts` | 64 | SEC-06 (RELEASE_HARDENING_PHASE_3A_SECURITY_REMEDIATION.md) — the refresh token no longer passes through this module, or through `localStorage`, at all: | `StoredSession`, `SESSION_EXPIRED_EVENT`, `sessionFromTokenResponse`, `loadSession`, `saveSession`, `clearSession`, `notifySessionExpired` |
| `types.ts` | 42 | Mirrors `apps/api/src/hrms/modules/identity/schemas.py` — the actual token/session contract. | `CompanySummary`, `TokenResponseData`, `LoginRequest`, `UserProfile`, `MeResponseData` |
| `use-employee-mode.ts` | 13 | True for people with an employee record but no company-dashboard access — they get the personal workday layout (same rule the dashboard page uses to pick its view). | `useEmployeeMode` |
| `use-permissions.ts` | 28 | The backend is the sole authority on permissions and data scope (`docs/product/19_RBAC_and_ Permission_Matrix.md`) — this hook only reads the flat `permissions: | `usePermissions` |
| `validate-login.test.ts` | 50 | — | — |
| `validate-login.ts` | 43 | An email address, or an employee ID (e.g. | `LoginFormValues`, `LoginFormErrors`, `isEmailIdentifier`, `validateLoginForm`, `toLoginRequest` |

## `src/lib/branch/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `types.ts` | 37 | Mirrors `apps/api/src/hrms/modules/organisation/schemas.py::BranchRead`. | `Branch`, `BranchWritableFields` |
| `validate-branch.test.ts` | 181 | — | — |
| `validate-branch.ts` | 188 | Full payload for `POST /branches` — every field the form collects. | `BranchFormValues`, `BranchFormErrors`, `INDIA_STATE_CODES`, `EMPTY_BRANCH_FORM_VALUES`, `branchToFormValues`, `buildCreatePayload`, `buildUpdatePatch`, `validateBranchForm` |

## `src/lib/company/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `setup-checklist.ts` | 18 | Mirrors `GET /v1/companies/current/setup-checklist`: | `SetupChecklistItem`, `SetupChecklist` |
| `types.ts` | 106 | Mirrors `apps/api/src/hrms/modules/organisation/schemas.py::CompanyRegistrationRequest`. | `CompanyRegistrationRequest`, `COMPANY_SIZE_BANDS`, `CompanyDetail`, `CompanyProfile`, `SetupStep`, `CompanySetupProgressSummary`, `SubscriptionSummary`, `CompanyDashboardSummary` |
| `validate-company-profile.test.ts` | 75 | — | — |
| `validate-company-profile.ts` | 226 | — | `CompanyProfileFormValues`, `CompanyProfileFormErrors`, `profileToFormValues`, `buildProfilePatch`, `validateCompanyProfileForm` |
| `validate-registration.test.ts` | 87 | — | — |
| `validate-registration.ts` | 94 | Client-side mirror of `CompanyRegistrationRequest`'s Pydantic validators — a fast first pass only. | `RegistrationFormValues`, `emptyRegistrationForm`, `RegistrationFormErrors`, `validateRegistrationForm`, `buildRegistrationPayload` |

## `src/lib/dashboard/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `employee.ts` | 114 | Pure helpers for the employee self-service dashboard. | `MonthBucket`, `MonthSummary`, `summariseMonth`, `WeekBar`, `weekBars`, `PunchState`, `punchState`, `clock` … (+6) |
| `insights.test.ts` | 64 | — | — |
| `insights.ts` | 123 | Types and pure helpers for `GET /dashboards/company/insights`. | `HeadcountPoint`, `LeaveTypeStat`, `LeaveStatistics`, `UpcomingBirthday`, `RecentActivity`, `KpiComparison`, `CompanyDashboardInsights`, `insightsPath` … (+7) |
| `overview.test.ts` | 64 | — | — |
| `overview.ts` | 111 | Types and pure helpers for the company dashboard's workforce overview (`GET /dashboards/company/attendance-overview`). | `AttendanceBuckets`, `AttendanceDepartmentRow`, `AttendanceOverview`, `DISTRIBUTION_BUCKETS`, `DistributionKey`, `attendanceHref`, `share`, `ONBOARDING_HR_STATUSES` … (+3) |

## `src/lib/dates/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `company-date.test.ts` | 75 | — | — |
| `company-date.ts` | 88 | Display-only company dates. | `DEFAULT_COMPANY_DATE_FORMAT`, `formatCompanyDate`, `formatCompanyDateInZone` |
| `use-company-date.ts` | 35 | — | `rememberCompanyDateFormat`, `useCompanyDatePattern` |

## `src/lib/department/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `types.ts` | 24 | Mirrors `apps/api/src/hrms/modules/organisation/schemas.py::DepartmentRead`. | `Department`, `DepartmentWritableFields` |
| `validate-department.test.ts` | 118 | — | — |
| `validate-department.ts` | 102 | Full payload for `POST /departments` — every field the form collects. | `DepartmentFormValues`, `DepartmentFormErrors`, `EMPTY_DEPARTMENT_FORM_VALUES`, `departmentToFormValues`, `buildCreatePayload`, `buildUpdatePatch`, `validateDepartmentForm`, `descendantIds` |

## `src/lib/designation/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `types.ts` | 21 | Mirrors `apps/api/src/hrms/modules/organisation/schemas.py::DesignationRead`. | `Designation`, `DesignationWritableFields` |
| `validate-designation.test.ts` | 111 | — | — |
| `validate-designation.ts` | 62 | Full payload for `POST /designations` — every field the form collects. | `DesignationFormValues`, `DesignationFormErrors`, `EMPTY_DESIGNATION_FORM_VALUES`, `designationToFormValues`, `buildCreatePayload`, `buildUpdatePatch`, `validateDesignationForm` |

## `src/lib/employee/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `directory.test.ts` | 17 | — | — |
| `directory.ts` | 55 | Types and pure helpers for `GET /employees/directory/{summary,rows}`. | `DirectorySummary`, `DirectoryRow`, `directoryRowsPath`, `CsvEmployee`, `employeesToCsv` |
| `names.test.ts` | 29 | — | — |
| `names.ts` | 29 | The name fields every employee read model carries. | `EmployeeNameParts`, `employeeFullName`, `employeeNameSearchText` |
| `record-sections.test.ts` | 88 | — | — |
| `record-sections.ts` | 280 | The employee-record sections mobile already has and web lacked: | `RecordFieldKind`, `RecordFormField`, `RecordDisplayField`, `RecordRow`, `ListSectionConfig`, `UPDATE_SENSITIVE`, `EXPERIENCE_SECTION`, `EDUCATION_SECTION` … (+12) |
| `types.ts` | 275 | Mirrors `apps/api/src/hrms/modules/employee/schemas.py`. | `EMPLOYEE_STATUS_VALUES`, `EmployeeStatus`, `Employee`, `EmployeeWritableFields`, `EMPLOYMENT_STATUS_VALUES`, `EmploymentStatus`, `PAY_BASIS_VALUES`, `PayBasis` … (+22) |
| `use-employee-directory.test.tsx` | 134 | — | — |
| `use-employee-directory.ts` | 121 | The few `Employee` fields a picker or a name column needs. | `EmployeeOption`, `employeeOptionName`, `EMPLOYEE_DIRECTORY_PAGE_SIZE`, `EmployeeDirectory`, `useEmployeeDirectory` |
| `use-employee-names.test.tsx` | 45 | — | — |
| `use-employee-names.ts` | 70 | — | `useEmployeeNames` |
| `use-employee-work-summary.ts` | 115 | The employee's current employment and assignment, with every id resolved to a display name. | `EmployeeWorkSummary`, `useEmployeeWorkSummary` |
| `validate-assignment.test.ts` | 30 | — | — |
| `validate-assignment.ts` | 107 | SH-13 — the "No shift" choice. | `AssignmentFormValues`, `NO_SHIFT`, `AssignmentFormErrors`, `emptyAssignmentFormValues`, `buildAssignmentCreatePayload`, `validateAssignmentForm`, `CHANGE_TYPE_LABELS`, `WORK_LOCATION_LABELS` |
| `validate-bank.ts` | 61 | Full payload for `POST /employees/{id}/bank`. | `BankFormValues`, `BankFormErrors`, `EMPTY_BANK_FORM_VALUES`, `buildBankCreatePayload`, `validateBankForm`, `PAYMENT_MODE_LABELS`, `maskAccountNumber` |
| `validate-compensation.ts` | 70 | `annual_ctc_minor` is integer minor units on the wire (e.g. | `CompensationFormValues`, `CompensationFormErrors`, `EMPTY_COMPENSATION_FORM_VALUES`, `minorToUnits`, `buildCompensationCreatePayload`, `validateCompensationForm`, `REVISION_TYPE_LABELS` |
| `validate-employee.ts` | 116 | Full payload for `POST /employees` — every field the form collects. | `EmployeeFormValues`, `EmployeeFormErrors`, `EMPTY_EMPLOYEE_FORM_VALUES`, `GENDER_OPTIONS`, `BLOOD_GROUP_OPTIONS`, `MARITAL_STATUS_OPTIONS`, `employeeToFormValues`, `buildCreatePayload` … (+2) |
| `validate-employment.ts` | 76 | Full payload for `POST /employees/{id}/employments` — covers both first hire and rehire. | `EmploymentFormValues`, `EmploymentFormErrors`, `EMPTY_EMPLOYMENT_FORM_VALUES`, `buildEmploymentCreatePayload`, `validateEmploymentForm`, `TerminateFormValues`, `EMPTY_TERMINATE_FORM_VALUES`, `validateTerminateForm` … (+2) |
| `validate-statutory.ts` | 82 | Full payload for `POST /employees/{id}/statutory` — no carry-forward, mirrors Compensation. | `StatutoryFormValues`, `StatutoryFormErrors`, `EMPTY_STATUTORY_FORM_VALUES`, `buildStatutoryCreatePayload`, `validateStatutoryForm` |

## `src/lib/employee-calendar/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `month.test.ts` | 66 | — | — |
| `month.ts` | 73 | Date-only helpers for the employee calendar. | `monthKeyOf`, `shiftMonth`, `gridRangeForMonth`, `weeksBetween`, `formatMonthLabel`, `formatLongDate` |
| `types.ts` | 37 | Mirrors `apps/api/src/hrms/modules/organisation/employee_calendar.py::EmployeeCalendarLeave`. | `EmployeeCalendarLeave`, `EmployeeCalendarDay`, `EmployeeCalendar` |

## `src/lib/geofence/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `types.test.ts` | 47 | — | — |
| `types.ts` | 75 | Plain-language reading of an attempt outcome for HR reviewers. | `GeofenceWorkplace`, `WorkplaceAuthorization`, `GeofenceAttempt`, `OUTCOME_LABELS`, `outcomeLabel`, `isUsableGeofence`, `mapLink`, `formatMetres` |

## `src/lib/grade/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `types.ts` | 31 | Mirrors `apps/api/src/hrms/modules/organisation/schemas.py::GradeRead`. | `Grade`, `GradeWritableFields` |
| `validate-grade.test.ts` | 116 | — | — |
| `validate-grade.ts` | 115 | Money fields are integer minor units (paise) on the wire, per ADR-0006 — the form works in whole rupees and converts at the boundary. | `GradeFormValues`, `GradeFormErrors`, `EMPTY_GRADE_FORM_VALUES`, `gradeToFormValues`, `buildCreatePayload`, `buildUpdatePatch`, `validateGradeForm` |

## `src/lib/holiday-calendar/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `types.ts` | 45 | Mirrors `apps/api/src/hrms/modules/organisation/schemas.py::HolidayCalendarRead`. | `HolidayCalendar`, `HOLIDAY_CALENDAR_KINDS`, `Holiday`, `HOLIDAY_TYPES` |
| `validate-holiday-calendar.test.ts` | 80 | — | — |
| `validate-holiday-calendar.ts` | 72 | — | `HolidayCalendarFormValues`, `HolidayCalendarFormErrors`, `EMPTY_HOLIDAY_CALENDAR_FORM_VALUES`, `holidayCalendarToFormValues`, `buildCreatePayload`, `buildUpdatePatch`, `validateHolidayCalendarForm` |
| `validate-holiday.test.ts` | 102 | — | — |
| `validate-holiday.ts` | 78 | `date` and `calendar_id` are immutable after creation (architecture §25 — "no PATCH of used dates"; | `HolidayFormValues`, `HolidayFormErrors`, `EMPTY_HOLIDAY_FORM_VALUES`, `buildHolidayCreatePayload`, `validateHolidayForm`, `holidayToFormValues`, `buildHolidayUpdatePayload` |

## `src/lib/leave-application/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `decision-center.test.ts` | 28 | — | — |
| `decision-center.ts` | 80 | Types and pure helpers for `GET /leave-applications/decision-center`. | `DecisionTab`, `DecisionSummary`, `Colleague`, `DecisionItem`, `DecisionCenterData`, `decisionCenterPath`, `days`, `clashSummary` |
| `types.ts` | 113 | Mirrors `apps/api/src/hrms/modules/leave/schemas.py` `LeaveApplication*` (L4, decision log LD-02/LD-05/LD-12/LD-13). | `LEAVE_APPLICATION_STATUSES`, `LeaveApplicationStatus`, `LEAVE_APPROVAL_STAGES`, `LeaveApprovalStage`, `LEAVE_HALF_DAY_VALUES`, `LeaveHalfDay`, `LEAVE_APPLICATION_ACTIONS`, `LeaveApplicationActionType` … (+6) |
| `validate-leave-application.ts` | 69 | Client-side checks only cover what's true regardless of policy config — `reason_required`/`attachment_required`/`half_day_allowed`/balance sufficiency are `LeavePolicyVersion` fields an ordinary employee's browser cannot read before submitting. | `LeaveApplicationFormValues`, `LeaveApplicationFormErrors`, `emptyLeaveApplicationFormValues`, `validateLeaveApplicationForm`, `buildLeaveApplicationCreatePayload` |

## `src/lib/leave-combination-rule/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `types.ts` | 22 | Mirrors `apps/api/src/hrms/modules/leave/schemas.py` `LeaveCombinationRule*` (LD-16). | `LeaveCombinationRule`, `LeaveCombinationRuleCreatePayload` |
| `validate-leave-combination-rule.ts` | 44 | — | `LeaveCombinationRuleFormValues`, `EMPTY_LEAVE_COMBINATION_RULE_FORM_VALUES`, `LeaveCombinationRuleFormErrors`, `validateLeaveCombinationRuleForm`, `buildLeaveCombinationRuleCreatePayload` |

## `src/lib/leave-ledger/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `matrix.test.ts` | 106 | — | — |
| `matrix.ts` | 70 | One column of the team balance matrix. | `LeaveTypeColumn`, `collectLeaveTypes`, `formatDays`, `BalanceTone`, `balanceTone`, `hasAmount`, `filterEmployees`, `PageSlice` … (+1) |
| `types.ts` | 53 | Mirrors `apps/api/src/hrms/modules/leave/schemas.py` `LeaveLedger*`/`LeaveBalanceRead` (L2). | `LEDGER_ENTRY_TYPES`, `LedgerEntryType`, `LeaveLedgerEntry`, `LeaveBalance`, `LeaveLedgerAdjustmentPayload`, `LeaveLedgerEncashmentPayload` |
| `use-team-balances.test.tsx` | 96 | — | — |
| `use-team-balances.ts` | 101 | The current state for an employee; | `TeamBalanceRow`, `TeamBalances`, `useTeamBalances` |

## `src/lib/leave-policy/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `labels.ts` | 16 | — | `LEAVE_APPROVAL_LABELS`, `ACCRUAL_LABELS` |
| `templates.ts` | 56 | Common starting points. | `LEAVE_POLICY_TEMPLATES` |
| `types.ts` | 94 | Mirrors `apps/api/src/hrms/modules/leave/schemas.py` `LeavePolicy*` (L1/L3/L6). | `APPROVAL_CHAINS`, `ApprovalChain`, `ACCRUAL_FREQUENCIES`, `AccrualFrequency`, `YEAR_END_ACTIONS`, `YearEndAction`, `YEAR_END_ACTION_LABELS`, `LeavePolicy` … (+3) |
| `validate-leave-policy.ts` | 193 | Builds the `POST/PATCH .../leave-policies/{id}/versions*` body. | `LeavePolicyVersionFormValues`, `EMPTY_LEAVE_POLICY_VERSION_FORM_VALUES`, `LeavePolicyVersionFormErrors`, `leavePolicyVersionToFormValues`, `buildLeavePolicyVersionPayload`, `validateLeavePolicyVersionForm`, `mapLeavePolicyVersionApiErrors` |

## `src/lib/leave-projection/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `types.ts` | 38 | Mirrors `apps/api/src/hrms/modules/attendance/schemas.py` `LeaveDayProjection*` (W9 — architecture §21, decision log WD-31). | `LEAVE_PROJECTION_STATUSES`, `LeaveProjectionStatus`, `LEAVE_PROJECTION_HALVES`, `LeaveProjectionHalf`, `LeaveDayProjection`, `LEAVE_PROJECTION_STATUS_LABELS` |

## `src/lib/leave-type/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `types.ts` | 47 | Mirrors `apps/api/src/hrms/modules/leave/schemas.py` `LeaveType*` (L1). | `STATUTORY_LEAVE_CATEGORIES`, `StatutoryLeaveCategory`, `LeaveType`, `LeaveTypeCreatePayload`, `LeaveTypeUpdatePayload` |
| `use-leave-types.ts` | 27 | The company's leave types, or an empty list until they load (or when the user may not read them). | `useLeaveTypes` |
| `validate-leave-type.ts` | 78 | `code` is immutable after creation (no field for it in `LeaveTypeUpdate`) — only name and the remaining flags/category can change. | `LeaveTypeFormValues`, `EMPTY_LEAVE_TYPE_FORM_VALUES`, `LeaveTypeFormErrors`, `validateLeaveTypeForm`, `buildLeaveTypeCreatePayload`, `leaveTypeToFormValues`, `buildLeaveTypeUpdatePatch` |

## `src/lib/leave-year/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `types.ts` | 23 | Mirrors `apps/api/src/hrms/modules/leave/schemas.py` `LeaveYearSetting*` (LD-20). | `LEAVE_YEAR_TYPES`, `LeaveYearType`, `LeaveYearSetting`, `LeaveYearSettingUpsertPayload` |
| `validate-leave-year.ts` | 53 | — | `LeaveYearFormValues`, `EMPTY_LEAVE_YEAR_FORM_VALUES`, `LeaveYearFormErrors`, `validateLeaveYearForm`, `leaveYearSettingToFormValues`, `buildLeaveYearSettingPayload` |

## `src/lib/legal-entity/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `types.ts` | 38 | Mirrors `apps/api/src/hrms/modules/organisation/schemas.py::LegalEntityRead`. | `LegalEntity`, `LegalEntityWritableFields` |
| `validate-legal-entity.test.ts` | 122 | — | — |
| `validate-legal-entity.ts` | 125 | Full payload for `POST /legal-entities` — every field the form collects. | `LegalEntityFormValues`, `LegalEntityFormErrors`, `EMPTY_LEGAL_ENTITY_FORM_VALUES`, `legalEntityToFormValues`, `buildCreatePayload`, `buildUpdatePatch`, `validateLegalEntityForm` |

## `src/lib/notifications/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `api.ts` | 25 | — | `listNotifications`, `fetchUnreadCount`, `markNotificationRead`, `markAllNotificationsRead` |
| `format.test.ts` | 24 | — | — |
| `format.ts` | 21 | "just now", "5m ago", "3h ago", "2d ago", then a short date. | `relativeTime`, `safeActionPath` |
| `types.ts` | 19 | `GET /v1/notifications` rows. | `AppNotification` |

## `src/lib/observability/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `error-exposure-guard.test.ts` | 128 | @vitest-environment node | — |
| `report-client-error.test.ts` | 59 | — | — |
| `report-client-error.ts` | 113 | EH-W-02 — sends a *scrubbed* description of a browser-side failure to the API so a developer can find it by the reference the user was shown. | `ClientErrorReport`, `topFrames`, `buildReport`, `isReportable`, `reportClientError`, `reportHandledError`, `reportedFallback`, `resetReportedErrors` |
| `report-handled.test.tsx` | 124 | — | — |

## `src/lib/onboarding/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `invitation.test.ts` | 37 | — | — |
| `invitation.ts` | 44 | Inserts `{{key}}` at the caret (or over the selection) and returns the new text + caret. | `insertPlaceholder`, `MessageStatusInfo`, `describeMessageStatus` |
| `public-wizard.ts` | 904 | Form-value shapes for the candidate-facing wizard (O4) — one interface per section, each mirroring `apps/api/src/hrms/modules/onboarding/schemas.py`'s section schemas field-for-field (`PersonalInfoSection`/`AddressInfoSection`/`EmergencyCon | `GENDER_VALUES`, `Gender`, `GENDER_LABELS`, `BLOOD_GROUP_VALUES`, `MARITAL_STATUS_VALUES`, `MaritalStatus`, `MARITAL_STATUS_LABELS`, `RELATIONSHIP_VALUES` … (+63) |
| `types.ts` | 280 | Mirrors `apps/api/src/hrms/modules/onboarding/schemas.py` — O1 (case create/list/detail) only. | `ONBOARDING_CASE_STATUS_VALUES`, `OnboardingCaseStatus`, `OnboardingCase`, `OnboardingInvite`, `InvitationPlaceholder`, `InvitationTemplate`, `InvitationCompose`, `InvitationPreview` … (+16) |
| `validate-onboarding.ts` | 60 | Full payload for `POST /onboarding-cases`. | `OnboardingCaseFormValues`, `OnboardingCaseFormErrors`, `EMPTY_ONBOARDING_CASE_FORM_VALUES`, `validateOnboardingCaseForm`, `buildCreatePayload` |

## `src/lib/overtime/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `types.ts` | 101 | Mirrors `apps/api/src/hrms/modules/attendance/schemas.py` `OvertimeRecord*` (W7 — architecture §13/§14). | `OVERTIME_STATUSES`, `OvertimeStatus`, `OVERTIME_APPROVAL_STAGES`, `OvertimeApprovalStage`, `OVERTIME_APPROVAL_CHAINS`, `OvertimeApprovalChain`, `OVERTIME_DAY_CLASSES`, `OvertimeDayClass` … (+8) |

## `src/lib/overtime-policy/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `labels.ts` | 27 | — | `ELIGIBILITY_LABELS`, `ROUNDING_LABELS`, `NIGHT_MODE_LABELS`, `DAY_CLASS_LABELS` |
| `templates.ts` | 45 | — | `OVERTIME_POLICY_TEMPLATES` |
| `types.ts` | 72 | Mirrors `hrms.modules.attendance.schemas` OvertimePolicy* shapes (W3). | `OvertimePolicy`, `OT_ELIGIBILITY_OPTIONS`, `OT_ROUNDING_MODES`, `NIGHT_OT_MODES`, `APPROVAL_CHAINS`, `DAY_CLASSES`, `OvertimePolicyRateRow`, `OvertimePolicyVersion` |
| `validate-overtime-policy.ts` | 192 | Light client-side pre-check — the backend is authoritative. | `OvertimePolicyFormValues`, `EMPTY_OVERTIME_POLICY_FORM_VALUES`, `OvertimePolicyFormErrors`, `validateOvertimePolicyForm`, `buildOvertimePolicyCreatePayload`, `buildOvertimePolicyUpdatePatch`, `OvertimeRateRowFormValue`, `EMPTY_RATE_ROW` … (+7) |

## `src/lib/payroll/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `checklist.test.ts` | 35 | — | — |
| `checklist.ts` | 28 | The pre-disbursal checks, each read straight off the run's own recorded state. | `ChecklistItem`, `preDisbursalChecklist` |
| `types.test.ts` | 43 | — | — |
| `types.ts` | 518 | Mirrors `apps/api/src/hrms/modules/payroll/schemas.py` (payroll Phase 5.1 — salary setup; | `COMPONENT_TYPES`, `ComponentType`, `COMPONENT_TYPE_LABELS`, `CALCULATION_TYPES`, `CalculationType`, `CALCULATION_TYPE_LABELS`, `APPLIES_WHEN`, `AppliesWhen` … (+40) |

## `src/lib/platform/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `api.test.ts` | 81 | — | — |
| `api.ts` | 291 | Client for the platform console (`/v1/platform/*`). | `CompanyStatus`, `CompanyListItem`, `CompanyDetail`, `EmailLogItem`, `EmailLogDetail`, `AuditEntry`, `Dashboard`, `PlanItem` … (+8) |

## `src/lib/policy/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `approval-labels.ts` | 8 | Who approves, in words. | `APPROVAL_CHAIN_LABELS` |

## `src/lib/policy-assignment/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `types.ts` | 159 | Mirrors `hrms.modules.organisation.schemas.PolicyAssignment*` — widened by W3 to also carry `ATTENDANCE_POLICY`/`OVERTIME_POLICY`/`REGULARIZATION_POLICY` (WD-24), and by Leave L1/LD-11 to carry `LEAVE_POLICY`, which uniquely also needs `lea | `POLICY_KINDS`, `PolicyKind`, `SCOPE_TYPES`, `ScopeType`, `SCOPE_TYPE_LABELS`, `PolicyAssignment`, `POLICY_KIND_LABELS`, `POLICY_KIND_LIST_PATH` … (+11) |
| `use-policy-followers.ts` | 174 | Assignments of this policy that apply today or start later, widest scope first. | `PolicyFollowers`, `usePolicyFollowers` |

## `src/lib/regularization/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `decision-center.test.ts` | 24 | — | — |
| `decision-center.ts` | 68 | Types and pure helpers for `GET /regularizations/decision-center`. | `RegularizationTab`, `RegularizationSummary`, `RequestedPunch`, `RegularizationItem`, `RegularizationDecisionData`, `regularizationDecisionPath`, `stageLabel`, `requestedTime` |
| `types.ts` | 138 | Mirrors `apps/api/src/hrms/modules/attendance/schemas.py` `RegularizationRequest*` (W6 — architecture §13/§14, decision log WD-28). | `REGULARIZATION_TYPES`, `RegularizationType`, `SELECTABLE_REGULARIZATION_TYPES`, `REGULARIZATION_TYPE_LABELS`, `REGULARIZATION_STATUSES`, `RegularizationStatus`, `APPROVAL_STAGES`, `ApprovalStage` … (+9) |
| `validate-regularization.test.ts` | 130 | — | — |
| `validate-regularization.ts` | 105 | Form state for the "raise a regularization" dialog. | `RegularizationCorrectionKind`, `RegularizationFormValues`, `RegularizationFormErrors`, `emptyRegularizationFormValues`, `validateRegularizationForm`, `buildRegularizationCreatePayload` |

## `src/lib/regularization-policy/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `labels.ts` | 11 | — | `REGULARIZATION_TYPE_LABELS` |
| `templates.ts` | 42 | — | `REGULARIZATION_POLICY_TEMPLATES` |
| `types.ts` | 65 | Mirrors `hrms.modules.attendance.schemas` RegularizationPolicy* shapes (W3). | `RegularizationPolicy`, `APPROVAL_CHAINS`, `REGULARIZATION_TYPES`, `RegularizationPolicyAllowedType`, `RegularizationPolicyVersion` |
| `validate-regularization-policy.ts` | 162 | Light client-side pre-check — the backend is authoritative. | `RegularizationPolicyFormValues`, `EMPTY_REGULARIZATION_POLICY_FORM_VALUES`, `RegularizationPolicyFormErrors`, `validateRegularizationPolicyForm`, `buildRegularizationPolicyCreatePayload`, `buildRegularizationPolicyUpdatePatch`, `RegularizationPolicyVersionFormValues`, `EMPTY_REGULARIZATION_POLICY_VERSION_FORM_VALUES` … (+6) |

## `src/lib/security/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `csp.test.ts` | 128 | @vitest-environment node | — |
| `csp.ts` | 82 | Pure construction of the response security headers, kept separate from `middleware.ts` so the exact policy can be unit-tested. | `SecurityHeaderOptions`, `generateNonce`, `resolveApiOrigin`, `buildContentSecurityPolicy`, `isForwardedHttps`, `responseSecurityHeaders` |

## `src/lib/settings/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `item-status.ts` | 115 | Counts the active rows of a list; | `ItemStatusTone`, `ItemStatus`, `hasItemStatus`, `useItemStatus` |

## `src/lib/settings-guide/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `types.ts` | 52 | Plain-English help for each setting. | `GuideItem`, `GuidePart`, `GuideSection`, `GuideOverview`, `SettingsGuide`, `SETTINGS_GUIDE`, `guideGroups` |

## `src/lib/shift/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `label.test.ts` | 29 | — | — |
| `label.ts` | 35 | What a shift looks like in a pick-list: | `ShiftLabelFields`, `shiftHoursLabel`, `shiftOptionLabel` |
| `templates.ts` | 70 | Everything except the start date, which is chosen in the form. | `ShiftTemplate`, `SHIFT_TEMPLATES` |
| `types.ts` | 148 | Mirrors `apps/api/src/hrms/modules/organisation/schemas.py::ShiftRead`. | `Shift`, `ShiftWritableFields`, `SHIFT_VERSION_TYPES`, `ShiftVersionType`, `SELECTABLE_SHIFT_VERSION_TYPES`, `SHIFT_BREAK_KINDS`, `ShiftBreakKind`, `ShiftBreak` … (+4) |
| `validate-shift-version.test.ts` | 291 | — | — |
| `validate-shift-version.ts` | 393 | Builds the `PATCH /shifts/{shift_id}/versions/{version_id}` body. | `ShiftBreakFormValue`, `ShiftDutyBlockFormValue`, `ShiftVersionFormValues`, `EMPTY_BREAK_FORM_VALUE`, `EMPTY_DUTY_BLOCK_FORM_VALUE`, `EMPTY_SHIFT_VERSION_FORM_VALUES`, `ShiftBreakFormErrors`, `ShiftVersionFormErrors` … (+4) |
| `validate-shift.test.ts` | 71 | — | — |
| `validate-shift.ts` | 47 | W2 — `Shift` is identity-only (name/code/active); | `ShiftFormValues`, `ShiftFormErrors`, `EMPTY_SHIFT_FORM_VALUES`, `shiftToFormValues`, `buildCreatePayload`, `buildUpdatePatch`, `validateShiftForm` |

## `src/lib/shift-roster/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `coverage.test.ts` | 56 | — | — |
| `coverage.ts` | 62 | Shift id, or "OFF" for week-off overrides. | `CoverageRow`, `Coverage`, `buildCoverage` |
| `schedule.test.ts` | 36 | — | — |
| `schedule.ts` | 141 | Mirrors `apps/api/src/hrms/modules/attendance/schedule_service.py` — the weekly operational schedule and shift-swap requests. | `SchedulePerson`, `ScheduleCell`, `ScheduleShift`, `ScheduleTotals`, `WeeklySchedule`, `SwapParty`, `SwapCandidate`, `SwapResponse` … (+9) |
| `types.ts` | 54 | Mirrors `apps/api/src/hrms/modules/attendance/schemas.py::ShiftRosterRead` (W5 — architecture §4.2/§9.7, decision log WD-27). | `ShiftRoster`, `ROSTER_STATUSES`, `RosterStatus`, `ShiftRosterCreatePayload`, `ShiftRosterUpdatePayload`, `ShiftRosterBulkCreatePayload` |
| `validate-shift-roster.test.ts` | 133 | — | — |
| `validate-shift-roster.ts` | 83 | Form state for the create/edit roster-entry dialog. | `RosterDayKind`, `RosterFormValues`, `RosterFormErrors`, `emptyRosterFormValues`, `rosterToFormValues`, `validateRosterForm`, `buildCreatePayload`, `buildUpdatePatch` |

## `src/lib/statutory-leave-minimum/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `types.ts` | 26 | Mirrors `apps/api/src/hrms/modules/leave/schemas.py` `StatutoryLeaveMinimum*` (LD-22). | `StatutoryLeaveMinimum`, `StatutoryLeaveMinimumCreatePayload` |
| `validate-statutory-leave-minimum.ts` | 48 | — | `StatutoryLeaveMinimumFormValues`, `EMPTY_STATUTORY_LEAVE_MINIMUM_FORM_VALUES`, `StatutoryLeaveMinimumFormErrors`, `validateStatutoryLeaveMinimumForm`, `buildStatutoryLeaveMinimumCreatePayload` |

## `src/lib/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `timezones.ts` | 43 | Default zone for this product (India-first) — always offered, and always listed first. | `DEFAULT_TIMEZONE`, `fetchAllowedCompanyTimezones`, `useAllowedTimezones` |
| `use-initial-tab.ts` | 18 | Opens the tab named in `?tab=` once the page has mounted, so a link such as `/app/attendance-policies/<id>?tab=followers` lands on that tab. | `useInitialTab` |
| `utils.ts` | 7 | — | `cn` |
| `validation.ts` | 22 | Mirrors `apps/api/src/hrms/core/auth/passwords.py::is_password_strong_enough` so the client can reject an obviously-too-weak password before a round trip, without redefining the policy — the backend remains the source of truth and re-validates regardless. | `PASSWORD_MIN_LENGTH`, `isPasswordStrongEnough`, `passwordRequirementMessage`, `isValidEmail` |

## `src/lib/weekly-off-pattern/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `types.ts` | 36 | Mirrors `apps/api/src/hrms/modules/organisation/schemas.py::WeeklyOffRuleRead`. | `WeeklyOffRule`, `WeeklyOffPattern`, `WEEKDAY_LABELS`, `PATTERN_KINDS` |
| `validate-weekly-off-pattern.test.ts` | 67 | — | — |
| `validate-weekly-off-pattern.ts` | 110 | Always sends `rules` when present (atomic replace-all on the server), plus any changed identity fields — mirrors `WeeklyOffPatternUpdate`'s "rules, when present, replaces the entire set" contract. | `WeeklyOffRuleFormValues`, `WeeklyOffPatternFormValues`, `WeeklyOffPatternFormErrors`, `EMPTY_RULE`, `EMPTY_WEEKLY_OFF_PATTERN_FORM_VALUES`, `weeklyOffPatternToFormValues`, `buildCreatePayload`, `buildUpdatePatch` … (+1) |

## `src/lib/work-calendar/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `change-impact.ts` | 155 | Mirrors `apps/api/src/hrms/modules/organisation/calendar_impact.py`. | `ProposedChange`, `DaySnapshot`, `ImpactRow`, `ImpactWarning`, `LeaveImpactItem`, `ProtectedPeriod`, `ImpactPreview`, `ImpactConfirmed` … (+3) |
| `deactivation.test.ts` | 46 | — | — |
| `deactivation.ts` | 37 | Explains a 409 from deactivating a work calendar or weekly-off pattern that is still in use, using only what the API returned (counts and the next action). | `describeDeactivationBlocked` |
| `types.ts` | 125 | Mirrors `apps/api/src/hrms/modules/organisation/schemas.py::WorkCalendarRead`. | `WorkCalendar`, `CalendarException`, `DayType`, `WorkCalendarDays`, `WorkCalendarSetupStatus`, `WorkCalendarSetupPreview`, `WorkCalendarSetupConfirmed`, `EXCEPTION_TYPES` … (+1) |
| `validate-calendar-exception.ts` | 46 | — | `CalendarExceptionFormValues`, `CalendarExceptionFormErrors`, `EMPTY_CALENDAR_EXCEPTION_FORM_VALUES`, `buildCalendarExceptionCreatePayload`, `validateCalendarExceptionForm` |
| `validate-work-calendar.test.ts` | 64 | — | — |
| `validate-work-calendar.ts` | 74 | — | `WorkCalendarFormValues`, `WorkCalendarFormErrors`, `EMPTY_WORK_CALENDAR_FORM_VALUES`, `workCalendarToFormValues`, `buildCreatePayload`, `buildUpdatePatch`, `validateWorkCalendarForm` |

## `src/hooks/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `use-api-resource.ts` | 61 | Distinct from a genuine runtime error when a route returns 404. | `useApiResource` |
| `use-latest-request.test.ts` | 31 | — | — |
| `use-latest-request.ts` | 41 | True for the rejection `apiClient` produces when a request is cancelled through `signal`. | `isAbortError`, `LatestRequest`, `useLatestRequest` |

## `src/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `middleware.test.ts` | 99 | @vitest-environment node | — |
| `middleware.ts` | 60 | SEC-05 (PLATFORM_READINESS_SECURITY_AUDIT_2026-09-17 §5) — security headers for every page this app serves. | `middleware`, `config` |

**Totals for this document:** 207 files, 22,009 lines.