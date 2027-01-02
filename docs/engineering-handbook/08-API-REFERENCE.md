# 08 — API Reference (generated from source) 🧮

> **How this was produced.** Every row below was extracted by parsing the router modules in `apps/api/src/hrms/` with Python's `ast` module (decorators `@router.get/post/put/patch/delete`, function parameters and return annotations). Nothing is hand-typed, so route paths, handler names and line numbers are exactly what the code declares. All paths are mounted under `/v1` except the health and metrics routers (see `app.py:231-252`).
> **Limits.** *Permission* is read from `Depends(require_permission(...))` in the handler's own parameters. A blank permission means the handler declares none itself: it may be public, may rely only on `get_current_user`/`get_tenant_context` (any logged-in member), or may check permissions inside the service layer. The *Auth* column says which of these applies. Validation rules and response fields live in the Pydantic schema named in *Body*/*Returns*; see §Reading a schema below.

**Total declared routes: 430** across 23 router files.

## Summary by router file

| Router file | Routes |
|---|---|
| `core/observability/client_errors_router.py` | 1 |
| `core/observability/metrics_router.py` | 1 |
| `ingestion/routes.py` | 1 |
| `modules/account_invite/public_router.py` | 2 |
| `modules/account_invite/router.py` | 5 |
| `modules/attendance/break_router.py` | 10 |
| `modules/attendance/geofence_router.py` | 6 |
| `modules/attendance/router.py` | 104 |
| `modules/attendance/schedule_router.py` | 9 |
| `modules/employee/router.py` | 45 |
| `modules/employee_import/router.py` | 5 |
| `modules/health/router.py` | 3 |
| `modules/identity/router.py` | 10 |
| `modules/leave/router.py` | 38 |
| `modules/notification/router.py` | 7 |
| `modules/onboarding/public_router.py` | 6 |
| `modules/onboarding/router.py` | 14 |
| `modules/organisation/router.py` | 86 |
| `modules/payroll/router.py` | 46 |
| `modules/platform/email_log_router.py` | 2 |
| `modules/platform/face_comparison_router.py` | 4 |
| `modules/platform/log_router.py` | 2 |
| `modules/platform/router.py` | 21 |

**Auth column legend:** `perm` = handler declares `require_permission(CODE)`; `tenant` = requires login + verified tenant (`get_tenant_context`) but no named permission; `user` = requires a valid access token only; `platform-admin` = requires the separate platform-operator login (`get_current_platform_admin`); `public` = no auth dependency declared in the handler signature (check router-level dependencies and the middleware for this file before concluding it is open).


## `core/observability/client_errors_router.py`

| Method | Path | Handler (line) | Auth | Permission | Body model | Returns | Status |
|---|---|---|---|---|---|---|---|
| POST | `/client-errors` | `report_client_error` (60) | public | — | `ClientErrorReport` | `Response` | 204_NO_CONTENT |

## `core/observability/metrics_router.py`

| Method | Path | Handler (line) | Auth | Permission | Body model | Returns | Status |
|---|---|---|---|---|---|---|---|
| GET | `/metrics` | `metrics` (29) | public | — | — | `Response` | 200 |

## `ingestion/routes.py`

| Method | Path | Handler (line) | Auth | Permission | Body model | Returns | Status |
|---|---|---|---|---|---|---|---|
| GET | `/ingestion/health` | `ingestion_health` (7) | public | — | — | `dict[str, str]` | 200 |

## `modules/account_invite/public_router.py`

| Method | Path | Handler (line) | Auth | Permission | Body model | Returns | Status |
|---|---|---|---|---|---|---|---|
| GET | `/public/account-invites/{token}` | `get_public_account_invite` (31) | public | — | — | `DataEnvelope[PublicAccountInviteRead]` | 200_OK |
| POST | `/public/account-invites/{token}/accept` | `accept_account_invite` (40) | public | — | `AcceptInviteRequest` | `DataEnvelope[PublicTokenResponseData]` | 201_CREATED |

## `modules/account_invite/router.py`

| Method | Path | Handler (line) | Auth | Permission | Body model | Returns | Status |
|---|---|---|---|---|---|---|---|
| POST | `/employees/{employee_id}/invite` | `invite_employee` (40) | perm | `EMPLOYEE.INVITE` | — | `DataEnvelope[AccountInviteRead]` | 201_CREATED |
| GET | `/users` | `list_users` (61) | perm | `SETTINGS.USER.MANAGE` | — | `ListEnvelope[UserSummary]` | 200_OK |
| POST | `/users/invite` | `invite_user` (76) | perm | `SETTINGS.USER.MANAGE` | `UserInviteRequest` | `DataEnvelope[AccountInviteRead]` | 201_CREATED |
| PATCH | `/users/{user_id}/roles` | `assign_user_roles` (94) | perm | `SETTINGS.ROLE.MANAGE` | `RoleAssignmentRequest` | `DataEnvelope[dict[str, list[str]]]` | 200_OK |
| PUT | `/users/{user_id}/branches` | `set_user_branches` (116) | perm | `SETTINGS.USER.MANAGE` | `BranchAccessRequest` | `DataEnvelope[dict[str, list[UUID]]]` | 200_OK |

## `modules/attendance/break_router.py`

| Method | Path | Handler (line) | Auth | Permission | Body model | Returns | Status |
|---|---|---|---|---|---|---|---|
| GET | `/attendance/breaks/me/state` | `get_my_break_state` (80) | perm | `ATTENDANCE.PUNCH` | — | `DataEnvelope[BreakStateRead]` | 200_OK |
| POST | `/attendance/breaks/me/start` | `start_my_break` (112) | perm | `ATTENDANCE.PUNCH` | `BreakActionSelf` | `DataEnvelope[BreakStateRead]` | 200_OK |
| POST | `/attendance/breaks/me/end` | `end_my_break` (139) | perm | `ATTENDANCE.PUNCH` | `BreakActionSelf` | `DataEnvelope[BreakStateRead]` | 200_OK |
| GET | `/attendance/breaks/events` | `list_break_events` (162) | perm | `ATTENDANCE.VIEW` | — | `DataEnvelope[list[BreakEventRead]]` | 200_OK |
| GET | `/attendance/breaks/day` | `get_break_day` (185) | perm | `ATTENDANCE.VIEW` | — | `DataEnvelope[BreakDayRead]` | 200_OK |
| GET | `/attendance/breaks/resolved-rules` | `get_resolved_break_rules` (204) | perm | `ATTENDANCE.VIEW` | — | `DataEnvelope[ResolvedBreakRulesRead]` | 200_OK |
| POST | `/attendance/breaks/resolve` | `resolve_break` (223) | perm | `ATTENDANCE.REGULARIZATION_APPROVE` | `BreakResolveInput` | `DataEnvelope[BreakDayRead]` | 200_OK |
| POST | `/attendance/break-overrides` | `create_break_override` (254) | perm | `ATTENDANCE.ROSTER_MANAGE` | `EmployeeBreakOverrideCreate` | `DataEnvelope[EmployeeBreakOverrideRead]` | 201_CREATED |
| GET | `/attendance/break-overrides` | `list_break_overrides` (276) | perm | `ATTENDANCE.VIEW` | — | `DataEnvelope[list[EmployeeBreakOverrideRead]]` | 200_OK |
| POST | `/attendance/break-overrides/{override_id}/revoke` | `revoke_break_override` (295) | perm | `ATTENDANCE.ROSTER_MANAGE` | `EmployeeBreakOverrideRevoke` | `DataEnvelope[EmployeeBreakOverrideRead]` | 200_OK |

## `modules/attendance/geofence_router.py`

| Method | Path | Handler (line) | Auth | Permission | Body model | Returns | Status |
|---|---|---|---|---|---|---|---|
| GET | `/attendance/geofence-policy/me` | `get_my_geofence_policy` (63) | perm | `ATTENDANCE.PUNCH` | — | `DataEnvelope[GeofencePolicyMeRead]` | 200_OK |
| GET | `/attendance/geofences` | `list_geofences` (85) | perm | `ATTENDANCE.WORKPLACE_ASSIGN` | — | `ListEnvelope[GeofenceWorkplaceRead]` | 200_OK |
| GET | `/attendance/workplace-authorizations` | `list_workplace_authorizations` (95) | perm | `ATTENDANCE.WORKPLACE_ASSIGN` | — | `ListEnvelope[WorkplaceAuthorizationRead]` | 200_OK |
| POST | `/attendance/workplace-authorizations` | `add_workplace_authorization` (118) | perm | `ATTENDANCE.WORKPLACE_ASSIGN` | `WorkplaceAuthorizationCreate` | `DataEnvelope[WorkplaceAuthorizationRead]` | 201_CREATED |
| DELETE | `/attendance/workplace-authorizations/{authorization_id}` | `remove_workplace_authorization` (142) | perm | `ATTENDANCE.WORKPLACE_ASSIGN` | — | `Response` | 204_NO_CONTENT |
| GET | `/attendance/geofence-attempts` | `list_geofence_attempts` (160) | perm | `ATTENDANCE.VIEW_ALL` | — | `ListEnvelope[GeofenceAttemptRead]` | 200_OK |

## `modules/attendance/router.py`

| Method | Path | Handler (line) | Auth | Permission | Body model | Returns | Status |
|---|---|---|---|---|---|---|---|
| GET | `/attendance-policies` | `list_attendance_policies` (213) | perm | `ATTENDANCE.POLICY_MANAGE` | — | `ListEnvelope[AttendancePolicyRead]` | 200_OK |
| GET | `/attendance-policies/form-context` | `get_attendance_policy_form_context` (226) | perm | `ATTENDANCE.POLICY_MANAGE` | — | `DataEnvelope[AttendancePolicyFormContext]` | 200_OK |
| POST | `/attendance-policies/setup` | `setup_attendance_policy` (236) | perm | `ATTENDANCE.POLICY_MANAGE` | `AttendancePolicySetup` | `DataEnvelope[AttendancePolicySetupRead]` | 201_CREATED |
| POST | `/attendance-policies` | `create_attendance_policy` (255) | perm | `ATTENDANCE.POLICY_MANAGE` | `AttendancePolicyCreate` | `DataEnvelope[AttendancePolicyRead]` | 201_CREATED |
| GET | `/attendance-policies/{policy_id}` | `get_attendance_policy` (273) | perm | `ATTENDANCE.POLICY_MANAGE` | — | `DataEnvelope[AttendancePolicyRead]` | 200_OK |
| PATCH | `/attendance-policies/{policy_id}` | `update_attendance_policy` (284) | perm | `ATTENDANCE.POLICY_MANAGE` | `AttendancePolicyUpdate` | `DataEnvelope[AttendancePolicyRead]` | 200_OK |
| GET | `/attendance-policies/{policy_id}/versions` | `list_attendance_policy_versions` (306) | perm | `ATTENDANCE.POLICY_MANAGE` | — | `ListEnvelope[AttendancePolicyVersionRead]` | 200_OK |
| POST | `/attendance-policies/{policy_id}/versions` | `create_attendance_policy_version` (317) | perm | `ATTENDANCE.POLICY_MANAGE` | `AttendancePolicyVersionCreate` | `DataEnvelope[AttendancePolicyVersionRead]` | 201_CREATED |
| GET | `/attendance-policies/{policy_id}/versions/resolve` | `resolve_attendance_policy_version` (337) | perm | `ATTENDANCE.POLICY_MANAGE` | — | `DataEnvelope[AttendancePolicyVersionRead]` | 200_OK |
| GET | `/attendance-policies/{policy_id}/versions/{version_id}` | `get_attendance_policy_version` (355) | perm | `ATTENDANCE.POLICY_MANAGE` | — | `DataEnvelope[AttendancePolicyVersionRead]` | 200_OK |
| PATCH | `/attendance-policies/{policy_id}/versions/{version_id}` | `update_attendance_policy_version` (369) | perm | `ATTENDANCE.POLICY_MANAGE` | `AttendancePolicyVersionUpdate` | `DataEnvelope[AttendancePolicyVersionRead]` | 200_OK |
| DELETE | `/attendance-policies/{policy_id}/versions/{version_id}` | `discard_attendance_policy_version` (395) | perm | `ATTENDANCE.POLICY_MANAGE` | — | `DataEnvelope[AttendancePolicyVersionRead]` | 200_OK |
| POST | `/attendance-policies/{policy_id}/versions/{version_id}/publish` | `publish_attendance_policy_version` (420) | perm | `ATTENDANCE.POLICY_MANAGE` | `AttendancePolicyVersionPublishRequest` | `DataEnvelope[AttendancePolicyVersionRead]` | 200_OK |
| GET | `/overtime-policies` | `list_overtime_policies` (449) | perm | `ATTENDANCE.POLICY_MANAGE` | — | `ListEnvelope[OvertimePolicyRead]` | 200_OK |
| POST | `/overtime-policies/setup` | `setup_overtime_policy` (462) | perm | `ATTENDANCE.POLICY_MANAGE` | `OvertimePolicySetup` | `DataEnvelope[OvertimePolicySetupRead]` | 201_CREATED |
| POST | `/overtime-policies` | `create_overtime_policy` (481) | perm | `ATTENDANCE.POLICY_MANAGE` | `OvertimePolicyCreate` | `DataEnvelope[OvertimePolicyRead]` | 201_CREATED |
| GET | `/overtime-policies/{policy_id}` | `get_overtime_policy` (499) | perm | `ATTENDANCE.POLICY_MANAGE` | — | `DataEnvelope[OvertimePolicyRead]` | 200_OK |
| PATCH | `/overtime-policies/{policy_id}` | `update_overtime_policy` (510) | perm | `ATTENDANCE.POLICY_MANAGE` | `OvertimePolicyUpdate` | `DataEnvelope[OvertimePolicyRead]` | 200_OK |
| GET | `/overtime-policies/{policy_id}/versions` | `list_overtime_policy_versions` (532) | perm | `ATTENDANCE.POLICY_MANAGE` | — | `ListEnvelope[OvertimePolicyVersionRead]` | 200_OK |
| POST | `/overtime-policies/{policy_id}/versions` | `create_overtime_policy_version` (543) | perm | `ATTENDANCE.POLICY_MANAGE` | `OvertimePolicyVersionCreate` | `DataEnvelope[OvertimePolicyVersionRead]` | 201_CREATED |
| GET | `/overtime-policies/{policy_id}/versions/resolve` | `resolve_overtime_policy_version` (563) | perm | `ATTENDANCE.POLICY_MANAGE` | — | `DataEnvelope[OvertimePolicyVersionRead]` | 200_OK |
| GET | `/overtime-policies/{policy_id}/versions/{version_id}` | `get_overtime_policy_version` (575) | perm | `ATTENDANCE.POLICY_MANAGE` | — | `DataEnvelope[OvertimePolicyVersionRead]` | 200_OK |
| PATCH | `/overtime-policies/{policy_id}/versions/{version_id}` | `update_overtime_policy_version` (589) | perm | `ATTENDANCE.POLICY_MANAGE` | `OvertimePolicyVersionUpdate` | `DataEnvelope[OvertimePolicyVersionRead]` | 200_OK |
| DELETE | `/overtime-policies/{policy_id}/versions/{version_id}` | `discard_overtime_policy_version` (615) | perm | `ATTENDANCE.POLICY_MANAGE` | — | `DataEnvelope[OvertimePolicyVersionRead]` | 200_OK |
| POST | `/overtime-policies/{policy_id}/versions/{version_id}/publish` | `publish_overtime_policy_version` (639) | perm | `ATTENDANCE.POLICY_MANAGE` | `OvertimePolicyVersionPublishRequest` | `DataEnvelope[OvertimePolicyVersionRead]` | 200_OK |
| GET | `/regularization-policies` | `list_regularization_policies` (668) | perm | `ATTENDANCE.POLICY_MANAGE` | — | `ListEnvelope[RegularizationPolicyRead]` | 200_OK |
| POST | `/regularization-policies/setup` | `setup_regularization_policy` (681) | perm | `ATTENDANCE.POLICY_MANAGE` | `RegularizationPolicySetup` | `DataEnvelope[RegularizationPolicySetupRead]` | 201_CREATED |
| POST | `/regularization-policies` | `create_regularization_policy` (700) | perm | `ATTENDANCE.POLICY_MANAGE` | `RegularizationPolicyCreate` | `DataEnvelope[RegularizationPolicyRead]` | 201_CREATED |
| GET | `/regularization-policies/{policy_id}` | `get_regularization_policy` (718) | perm | `ATTENDANCE.POLICY_MANAGE` | — | `DataEnvelope[RegularizationPolicyRead]` | 200_OK |
| PATCH | `/regularization-policies/{policy_id}` | `update_regularization_policy` (729) | perm | `ATTENDANCE.POLICY_MANAGE` | `RegularizationPolicyUpdate` | `DataEnvelope[RegularizationPolicyRead]` | 200_OK |
| GET | `/regularization-policies/{policy_id}/versions` | `list_regularization_policy_versions` (751) | perm | `ATTENDANCE.POLICY_MANAGE` | — | `ListEnvelope[RegularizationPolicyVersionRead]` | 200_OK |
| POST | `/regularization-policies/{policy_id}/versions` | `create_regularization_policy_version` (762) | perm | `ATTENDANCE.POLICY_MANAGE` | `RegularizationPolicyVersionCreate` | `DataEnvelope[RegularizationPolicyVersionRead]` | 201_CREATED |
| GET | `/regularization-policies/{policy_id}/versions/resolve` | `resolve_regularization_policy_version` (782) | perm | `ATTENDANCE.POLICY_MANAGE` | — | `DataEnvelope[RegularizationPolicyVersionRead]` | 200_OK |
| GET | `/regularization-policies/{policy_id}/versions/{version_id}` | `get_regularization_policy_version` (798) | perm | `ATTENDANCE.POLICY_MANAGE` | — | `DataEnvelope[RegularizationPolicyVersionRead]` | 200_OK |
| PATCH | `/regularization-policies/{policy_id}/versions/{version_id}` | `update_regularization_policy_version` (812) | perm | `ATTENDANCE.POLICY_MANAGE` | `RegularizationPolicyVersionUpdate` | `DataEnvelope[RegularizationPolicyVersionRead]` | 200_OK |
| DELETE | `/regularization-policies/{policy_id}/versions/{version_id}` | `discard_regularization_policy_version` (838) | perm | `ATTENDANCE.POLICY_MANAGE` | — | `DataEnvelope[RegularizationPolicyVersionRead]` | 200_OK |
| POST | `/regularization-policies/{policy_id}/versions/{version_id}/publish` | `publish_regularization_policy_version` (863) | perm | `ATTENDANCE.POLICY_MANAGE` | `RegularizationPolicyVersionPublishRequest` | `DataEnvelope[RegularizationPolicyVersionRead]` | 200_OK |
| GET | `/attendance-policy-resolution` | `get_policy_resolution` (894) | perm | `ATTENDANCE.POLICY_MANAGE` | — | `DataEnvelope[PolicyResolutionRead]` | 200_OK |
| POST | `/attendance/punches/me` | `create_self_punch` (920) | perm | `ATTENDANCE.PUNCH` | `PunchCreateSelf` | `DataEnvelope[PunchRead]` | 201_CREATED |
| POST | `/attendance/punches` | `create_punch_on_behalf` (964) | perm | `ATTENDANCE.PUNCH_ON_BEHALF` | `PunchCreateOnBehalf` | `DataEnvelope[PunchRead]` | 201_CREATED |
| POST | `/attendance/punches/day-entries/preview` | `preview_manual_day_entries` (1005) | perm | `ATTENDANCE.PUNCH_ON_BEHALF` | `ManualDayEntryRequest` | `DataEnvelope[ManualDayEntryResponse]` | 200_OK |
| POST | `/attendance/punches/day-entries` | `record_manual_day_entries` (1021) | perm | `ATTENDANCE.PUNCH_ON_BEHALF` | `ManualDayEntryRequest` | `DataEnvelope[ManualDayEntryResponse]` | 200_OK |
| GET | `/attendance/punches` | `list_punches` (1046) | perm | `ATTENDANCE.VIEW` | — | `ListEnvelope[PunchRead]` | 200_OK |
| GET | `/dashboards/company/attendance-overview` | `get_company_attendance_overview` (1073) | perm | `ATTENDANCE.VIEW`, `DASHBOARD.COMPANY.VIEW` | — | `DataEnvelope[AttendanceOverviewRead]` | 200_OK |
| GET | `/attendance/days` | `list_attendance_days` (1110) | perm | `ATTENDANCE.VIEW` | — | `ListEnvelope[AttendanceDayRead]` | 200_OK |
| GET | `/attendance/summary` | `get_attendance_summary` (1145) | perm | `ATTENDANCE.VIEW` | — | `DataEnvelope[AttendanceSummaryRead]` | 200_OK |
| GET | `/attendance/export/muster` | `export_muster_register` (1198) | perm | `ATTENDANCE.VIEW` | — | `Response` | 200_OK |
| GET | `/attendance/reports/{report}/export` | `export_attendance_report` (1254) | perm | `ATTENDANCE.VIEW` | `ReportName` | `Response` | 200_OK |
| GET | `/attendance/employees/{employee_id}/statement` | `download_attendance_statement` (1313) | perm | `ATTENDANCE.VIEW` | — | `Response` | 200_OK |
| GET | `/attendance/pattern-alerts` | `get_attendance_pattern_alerts` (1358) | perm | `ATTENDANCE.VIEW` | — | `DataEnvelope[PatternAlertsRead]` | 200_OK |
| GET | `/attendance/digest-settings` | `get_digest_settings` (1404) | perm | `ATTENDANCE.POLICY_MANAGE` | — | `DataEnvelope[DigestSettingsRead]` | 200_OK |
| PUT | `/attendance/digest-settings` | `update_digest_settings` (1423) | perm | `ATTENDANCE.POLICY_MANAGE` | `DigestSettingsUpdate` | `DataEnvelope[DigestSettingsRead]` | 200_OK |
| GET | `/attendance/days/{attendance_day_id}` | `get_attendance_day` (1442) | perm | `ATTENDANCE.VIEW` | — | `DataEnvelope[AttendanceDayRead]` | 200_OK |
| POST | `/attendance/days/calculate` | `calculate_attendance_day` (1459) | perm | `ATTENDANCE.VIEW_ALL` | — | `DataEnvelope[AttendanceDayRead]` | 200_OK |
| POST | `/attendance/days/{attendance_day_id}/recompute` | `recompute_attendance_day` (1492) | perm | `ATTENDANCE.RECOMPUTE` | — | `DataEnvelope[AttendanceDayRead]` | 200_OK |
| GET | `/attendance/orphaned-punches` | `list_orphaned_punches` (1518) | perm | `ATTENDANCE.LOCK` | — | `DataEnvelope[list[PunchRead]]` | 200_OK |
| POST | `/attendance/orphaned-punches/{punch_id}/dismiss` | `dismiss_orphaned_punch` (1537) | perm | `ATTENDANCE.LOCK` | `OrphanPunchDismissInput` | `DataEnvelope[PunchRead]` | 200_OK |
| POST | `/attendance/days/calculate-range` | `calculate_attendance_range` (1559) | perm | `ATTENDANCE.RECOMPUTE` | `AttendanceRangeCalculateInput` | `DataEnvelope[AttendanceRangeCalculateQueued]` | 202_ACCEPTED |
| POST | `/attendance/days/{attendance_day_id}/work-on-leave/keep-leave` | `keep_leave_over_punches` (1587) | perm | `ATTENDANCE.RECOMPUTE` | `WorkOnLeaveKeepLeaveInput` | `DataEnvelope[AttendanceDayRead]` | 200_OK |
| POST | `/rosters` | `create_roster_entry` (1619) | perm | `ATTENDANCE.ROSTER_MANAGE` | `ShiftRosterCreate` | `DataEnvelope[ShiftRosterRead]` | 201_CREATED |
| POST | `/rosters/bulk` | `bulk_create_roster_entries` (1640) | perm | `ATTENDANCE.ROSTER_MANAGE` | `ShiftRosterBulkCreate` | `ListEnvelope[ShiftRosterRead]` | 201_CREATED |
| GET | `/rosters` | `list_roster_entries` (1663) | perm | `ATTENDANCE.VIEW` | — | `ListEnvelope[ShiftRosterRead]` | 200_OK |
| GET | `/rosters/{roster_id}` | `get_roster_entry` (1692) | perm | `ATTENDANCE.VIEW` | — | `DataEnvelope[ShiftRosterRead]` | 200_OK |
| PATCH | `/rosters/{roster_id}` | `update_roster_entry` (1706) | perm | `ATTENDANCE.ROSTER_MANAGE` | `ShiftRosterUpdate` | `DataEnvelope[ShiftRosterRead]` | 200_OK |
| POST | `/rosters/{roster_id}/publish` | `publish_roster_entry` (1731) | perm | `ATTENDANCE.ROSTER_MANAGE` | — | `DataEnvelope[ShiftRosterRead]` | 200_OK |
| DELETE | `/rosters/{roster_id}` | `delete_roster_entry` (1754) | perm | `ATTENDANCE.ROSTER_MANAGE` | — | `DataEnvelope[ShiftRosterRead]` | 200_OK |
| POST | `/regularizations` | `create_regularization_request` (1782) | tenant | — | `RegularizationRequestCreate` | `DataEnvelope[RegularizationRequestRead]` | 201_CREATED |
| GET | `/regularizations` | `list_regularization_requests` (1825) | perm | `ATTENDANCE.VIEW` | — | `ListEnvelope[RegularizationRequestRead]` | 200_OK |
| GET | `/regularizations/decision-center` | `get_regularization_decision_center` (1856) | perm | `ATTENDANCE.REGULARIZATION_APPROVE` | `RegularizationTab` | `DataEnvelope[RegularizationDecisionCenter]` | 200_OK |
| GET | `/regularizations/{request_id}` | `get_regularization_request` (1874) | perm | `ATTENDANCE.VIEW` | — | `DataEnvelope[RegularizationRequestRead]` | 200_OK |
| POST | `/regularizations/{request_id}/cancel` | `cancel_regularization_request` (1888) | tenant | — | — | `DataEnvelope[RegularizationRequestRead]` | 200_OK |
| POST | `/regularizations/{request_id}/approve` | `approve_regularization_request` (1927) | perm | `ATTENDANCE.REGULARIZATION_APPROVE` | `RegularizationReviewInput` | `DataEnvelope[RegularizationRequestRead]` | 200_OK |
| POST | `/regularizations/{request_id}/reject` | `reject_regularization_request` (1956) | perm | `ATTENDANCE.REGULARIZATION_APPROVE` | `RegularizationReviewInput` | `DataEnvelope[RegularizationRequestRead]` | 200_OK |
| GET | `/overtime` | `list_overtime_records` (1986) | perm | `ATTENDANCE.VIEW` | — | `ListEnvelope[OvertimeRecordRead]` | 200_OK |
| GET | `/overtime/{record_id}` | `get_overtime_record` (2015) | perm | `ATTENDANCE.VIEW` | — | `DataEnvelope[OvertimeRecordRead]` | 200_OK |
| POST | `/overtime/{record_id}/approve` | `approve_overtime_record` (2029) | perm | `ATTENDANCE.OVERTIME_APPROVE` | `OvertimeReviewInput` | `DataEnvelope[OvertimeRecordRead]` | 200_OK |
| POST | `/overtime/{record_id}/reject` | `reject_overtime_record` (2057) | perm | `ATTENDANCE.OVERTIME_APPROVE` | `OvertimeReviewInput` | `DataEnvelope[OvertimeRecordRead]` | 200_OK |
| POST | `/attendance-periods` | `create_attendance_period` (2087) | perm | `ATTENDANCE.LOCK` | `AttendancePeriodCreate` | `DataEnvelope[AttendancePeriodRead]` | 201_CREATED |
| GET | `/attendance-periods` | `list_attendance_periods` (2107) | perm | `ATTENDANCE.VIEW` | — | `ListEnvelope[AttendancePeriodRead]` | 200_OK |
| GET | `/attendance-periods/{period_id}` | `get_attendance_period` (2126) | perm | `ATTENDANCE.VIEW` | — | `DataEnvelope[AttendancePeriodRead]` | 200_OK |
| GET | `/attendance-periods/{period_id}/summary` | `get_attendance_period_summary` (2154) | tenant | — | — | `ListEnvelope[AttendancePeriodSummaryRead]` | 200_OK |
| GET | `/attendance/month-summary` | `get_attendance_month_summary` (2171) | perm | `ATTENDANCE.VIEW` | — | `DataEnvelope[AttendanceMonthSummaryRead]` | 200_OK |
| POST | `/attendance-periods/{period_id}/validate` | `validate_attendance_period` (2199) | perm | `ATTENDANCE.LOCK` | — | `DataEnvelope[AttendancePeriodValidationRead]` | 200_OK |
| POST | `/attendance-periods/{period_id}/finalize` | `finalize_attendance_period` (2214) | perm | `ATTENDANCE.LOCK` | — | `DataEnvelope[AttendancePeriodRead]` | 200_OK |
| POST | `/attendance-periods/{period_id}/reopen` | `reopen_attendance_period` (2237) | perm | `ATTENDANCE.UNLOCK` | `AttendancePeriodReopenInput` | `DataEnvelope[AttendancePeriodRead]` | 200_OK |
| POST | `/leave-projections` | `sync_leave_projection` (2270) | perm | `ATTENDANCE.LEAVE_PROJECTION_SYNC` | `LeaveProjectionSync` | `DataEnvelope[LeaveDayProjectionRead]` | 201_CREATED |
| GET | `/leave-projections` | `list_leave_projections` (2294) | perm | `ATTENDANCE.VIEW` | — | `ListEnvelope[LeaveDayProjectionRead]` | 200_OK |
| GET | `/leave-projections/{projection_id}` | `get_leave_projection` (2323) | perm | `ATTENDANCE.VIEW` | — | `DataEnvelope[LeaveDayProjectionRead]` | 200_OK |
| POST | `/leave-projections/{projection_id}/cancel` | `cancel_leave_projection` (2337) | perm | `ATTENDANCE.LEAVE_PROJECTION_SYNC` | `LeaveProjectionCancelInput` | `DataEnvelope[LeaveDayProjectionRead]` | 200_OK |
| GET | `/attendance/face-enrollment-policy` | `get_face_enrollment_policy` (2378) | perm | `ATTENDANCE.FACE_ENROLLMENT_MANAGE` | — | `DataEnvelope[FaceEnrollmentPolicyRead]` | 200_OK |
| PUT | `/attendance/face-enrollment-policy` | `update_face_enrollment_policy` (2388) | perm | `ATTENDANCE.FACE_ENROLLMENT_MANAGE` | `FaceEnrollmentPolicyUpdate` | `DataEnvelope[FaceEnrollmentPolicyRead]` | 200_OK |
| GET | `/attendance/face-profiles` | `list_face_profiles` (2404) | perm | `ATTENDANCE.FACE_ENROLLMENT_MANAGE` | — | `ListEnvelope[FaceProfileRead]` | 200_OK |
| GET | `/attendance/face-scans` | `list_face_scans` | perm | `ATTENDANCE.FACE_ENROLLMENT_MANAGE` | — | `ListEnvelope[FaceScanRead]` | 200_OK |
| GET | `/attendance/face-profiles/{employee_id}/enrollment` | `get_face_enrollment_status` (2422) | perm | `ATTENDANCE.FACE_ENROLLMENT_MANAGE` | — | `DataEnvelope[FaceEnrollmentStatusRead]` | 200_OK |
| POST | `/attendance/face-profiles/{employee_id}/enrollment-window` | `open_face_enrollment_window` (2439) | perm | `ATTENDANCE.FACE_ENROLLMENT_MANAGE` | — | `DataEnvelope[FaceEnrollmentWindowRead]` | 201_CREATED |
| DELETE | `/attendance/face-profiles/{employee_id}/enrollment-window` | `cancel_face_enrollment_window` (2464) | perm | `ATTENDANCE.FACE_ENROLLMENT_MANAGE` | — | `None` | 204_NO_CONTENT |
| GET | `/attendance/face-profiles/{employee_id}/review-photo` | `get_face_review_photo` (2483) | perm | `ATTENDANCE.FACE_ENROLLMENT_MANAGE` | `FaceEnrollmentAngle` | `Response` | 200 |
| POST | `/attendance/face-profiles/{employee_id}/approve` | `approve_face_profile` (2510) | perm | `ATTENDANCE.FACE_ENROLLMENT_MANAGE` | — | `DataEnvelope[FaceProfileRead]` | 200_OK |
| POST | `/attendance/face-profiles/{employee_id}/reject` | `reject_face_profile` (2530) | perm | `ATTENDANCE.FACE_ENROLLMENT_MANAGE` | `FaceProfileRejectInput` | `DataEnvelope[FaceProfileRead]` | 200_OK |
| DELETE | `/attendance/face-profiles/{employee_id}` | `revoke_face_profile` (2552) | perm | `ATTENDANCE.FACE_ENROLLMENT_MANAGE` | — | `DataEnvelope[FaceProfileRead]` | 200_OK |
| GET | `/attendance/face-enrollment/me` | `get_my_face_enrollment` (2579) | perm | `ATTENDANCE.PUNCH` | — | `DataEnvelope[FaceEnrollmentStatusRead]` | 200_OK |
| POST | `/attendance/face-enrollment/me/window` | `start_my_face_enrollment` (2594) | perm | `ATTENDANCE.PUNCH` | — | `DataEnvelope[FaceEnrollmentWindowRead]` | 201_CREATED |
| POST | `/attendance/face-enrollment/me` | `submit_my_face_enrollment` (2612) | perm | `ATTENDANCE.PUNCH` | — | `DataEnvelope[FaceProfileRead]` | 201_CREATED |
| POST | `/attendance/face-punches/me/liveness-sessions` | `create_face_liveness_session` (2652) | perm | `ATTENDANCE.PUNCH` | `FaceLivenessSessionCreate` | `DataEnvelope[FaceLivenessSessionRead]` | 201_CREATED |
| POST | `/attendance/face-punches/me` | `create_face_punch` (2675) | perm | `ATTENDANCE.PUNCH` | — | `DataEnvelope[FacePunchRead]` | 201_CREATED |

## `modules/attendance/schedule_router.py`

| Method | Path | Handler (line) | Auth | Permission | Body model | Returns | Status |
|---|---|---|---|---|---|---|---|
| GET | `/rosters/weekly-schedule` | `weekly_schedule` (45) | perm | `ATTENDANCE.VIEW` | — | `DataEnvelope[WeeklySchedule]` | 200 |
| GET | `/rosters/swap-requests` | `list_swap_requests` (72) | perm | `ATTENDANCE.VIEW` | — | `ListEnvelope[SwapRequestRead]` | 200 |
| POST | `/rosters/swap-requests` | `create_swap_request` (95) | perm | `ATTENDANCE.ROSTER_MANAGE` | `SwapRequestCreate` | `DataEnvelope[SwapRequestRead]` | 201 |
| GET | `/rosters/swap-candidates` | `swap_candidates` (113) | perm | `ATTENDANCE.VIEW` | — | `ListEnvelope[SwapCandidate]` | 200 |
| POST | `/rosters/swap-requests/mine` | `create_my_swap_request` (128) | perm | `ATTENDANCE.VIEW` | `SwapRequestMine` | `DataEnvelope[SwapRequestRead]` | 201 |
| POST | `/rosters/swap-requests/{swap_id}/consent` | `consent_swap_request` (145) | perm | `ATTENDANCE.VIEW` | — | `DataEnvelope[SwapRequestRead]` | 200 |
| POST | `/rosters/swap-requests/{swap_id}/withdraw` | `withdraw_swap_request` (162) | perm | `ATTENDANCE.VIEW` | — | `DataEnvelope[SwapRequestRead]` | 200 |
| POST | `/rosters/swap-requests/{swap_id}/approve` | `approve_swap_request` (201) | perm | `ATTENDANCE.ROSTER_MANAGE` | `SwapDecision | None` | `DataEnvelope[SwapRequestRead]` | 200 |
| POST | `/rosters/swap-requests/{swap_id}/decline` | `decline_swap_request` (213) | perm | `ATTENDANCE.ROSTER_MANAGE` | `SwapDecision | None` | `DataEnvelope[SwapRequestRead]` | 200 |

## `modules/employee/router.py`

| Method | Path | Handler (line) | Auth | Permission | Body model | Returns | Status |
|---|---|---|---|---|---|---|---|
| GET | `/employees/directory/summary` | `get_directory_summary` (157) | perm | `EMPLOYEE.VIEW_ALL` | — | `DataEnvelope[DirectorySummary]` | 200_OK |
| GET | `/employees/directory/rows` | `get_directory_rows` (169) | perm | `EMPLOYEE.VIEW_ALL` | — | `ListEnvelope[DirectoryRow]` | 200_OK |
| GET | `/employees` | `list_employees` (185) | perm | `EMPLOYEE.VIEW_ALL` | — | `ListEnvelope[EmployeeRead]` | 200_OK |
| POST | `/employees` | `create_employee` (210) | perm | `EMPLOYEE.CREATE` | `EmployeeCreateRequest` | `DataEnvelope[EmployeeRead]` | 201_CREATED |
| GET | `/employees/id-sequence` | `get_employee_id_sequence` | perm | `ORG.COMPANY.MANAGE` or `EMPLOYEE.CREATE` | — | `DataEnvelope[EmployeeIdSequenceRead]` | 200_OK |
| PUT | `/employees/id-sequence` | `update_employee_id_sequence` | perm | `ORG.COMPANY.MANAGE` | `EmployeeIdSequenceUpdate` | `DataEnvelope[EmployeeIdSequenceRead]` | 200_OK |
| GET | `/employees/id-sequence/preview` | `preview_employee_id_sequence` | perm | `ORG.COMPANY.MANAGE` or `EMPLOYEE.CREATE` | — | `DataEnvelope[EmployeeIdSequenceRead]` | 200_OK |
| GET | `/employees/id-sequence/check` | `check_employee_id` | perm | `ORG.COMPANY.MANAGE` or `EMPLOYEE.CREATE` | — | `DataEnvelope[EmployeeIdCheckRead]` | 200_OK |
| GET | `/employees/{employee_id}` | `get_employee` (261) | perm | `EMPLOYEE.VIEW` | — | `DataEnvelope[EmployeeRead]` | 200_OK |
| PATCH | `/employees/{employee_id}` | `update_employee` (275) | perm | `EMPLOYEE.UPDATE` | `EmployeeUpdate` | `DataEnvelope[EmployeeRead]` | 200_OK |
| DELETE | `/employees/{employee_id}` | `deactivate_employee` (300) | perm | `EMPLOYEE.DEACTIVATE` | — | `DataEnvelope[EmployeeRead]` | 200_OK |
| POST | `/employees/{employee_id}/confirm` | `confirm_employee` (325) | perm | `EMPLOYEE.CONFIRM` | `EmployeeConfirmInput` | `DataEnvelope[EmployeeRead]` | 200_OK |
| GET | `/employees/{employee_id}/identity` | `get_identity` (365) | perm | `EMPLOYEE.VIEW_SENSITIVE` | — | `DataEnvelope[EmployeeIdentityRead]` | 200_OK |
| PATCH | `/employees/{employee_id}/identity` | `update_identity` (385) | perm | `EMPLOYEE.UPDATE_SENSITIVE` | `EmployeeIdentityUpdate` | `DataEnvelope[EmployeeIdentityRead]` | 200_OK |
| POST | `/employees/{employee_id}/employments` | `create_employment` (416) | perm | `EMPLOYEE.CREATE` | `EmploymentCreate` | `DataEnvelope[EmploymentRead]` | 201_CREATED |
| GET | `/employees/{employee_id}/employments` | `list_employments` (445) | perm | `EMPLOYEE.VIEW` | — | `ListEnvelope[EmploymentRead]` | 200_OK |
| GET | `/employees/{employee_id}/employments/{employment_id}` | `get_employment` (469) | perm | `EMPLOYEE.VIEW` | — | `DataEnvelope[EmploymentRead]` | 200_OK |
| PATCH | `/employees/{employee_id}/employments/{employment_id}` | `update_employment` (491) | perm | `EMPLOYEE.UPDATE` | `EmploymentUpdate` | `DataEnvelope[EmploymentRead]` | 200_OK |
| POST | `/employees/{employee_id}/employments/{employment_id}/terminate` | `terminate_employment` (521) | perm | `EMPLOYEE.TERMINATE` | `EmploymentTerminate` | `DataEnvelope[EmploymentRead]` | 200_OK |
| GET | `/employees/{employee_id}/assignments` | `list_assignments` (564) | perm | `EMPLOYEE.VIEW` | — | `ListEnvelope[AssignmentRead]` | 200_OK |
| GET | `/employees/{employee_id}/direct-reports` | `list_direct_reports` (588) | perm | `EMPLOYEE.VIEW` | — | `ListEnvelope[DirectReportRead]` | 200_OK |
| GET | `/employees/{employee_id}/manager-change-impact` | `get_manager_change_impact` (621) | perm | `EMPLOYEE.TRANSFER` | — | `DataEnvelope[ManagerChangeImpactRead]` | 200_OK |
| GET | `/employees/{employee_id}/assignments/{assignment_id}` | `get_assignment` (657) | perm | `EMPLOYEE.VIEW` | — | `DataEnvelope[AssignmentRead]` | 200_OK |
| POST | `/employees/{employee_id}/assignments` | `create_assignment` (679) | tenant | — | `AssignmentCreate` | `DataEnvelope[AssignmentRead]` | 201_CREATED |
| GET | `/employees/{employee_id}/compensation` | `list_compensations` (740) | perm | `EMPLOYEE.VIEW_COMPENSATION` | — | `ListEnvelope[CompensationRead]` | 200_OK |
| GET | `/employees/{employee_id}/compensation/{compensation_id}` | `get_compensation` (765) | perm | `EMPLOYEE.VIEW_COMPENSATION` | — | `DataEnvelope[CompensationRead]` | 200_OK |
| POST | `/employees/{employee_id}/compensation` | `create_compensation` (787) | perm | `EMPLOYEE.UPDATE_COMPENSATION` | `CompensationCreate` | `DataEnvelope[CompensationRead]` | 201_CREATED |
| GET | `/employees/{employee_id}/statutory` | `list_statutories` (834) | perm | `EMPLOYEE.VIEW_STATUTORY` | — | `ListEnvelope[StatutoryRead]` | 200_OK |
| GET | `/employees/{employee_id}/statutory/{statutory_id}` | `get_statutory` (858) | perm | `EMPLOYEE.VIEW_STATUTORY` | — | `DataEnvelope[StatutoryRead]` | 200_OK |
| POST | `/employees/{employee_id}/statutory` | `create_statutory` (880) | perm | `EMPLOYEE.UPDATE_SENSITIVE` | `StatutoryCreate` | `DataEnvelope[StatutoryRead]` | 201_CREATED |
| GET | `/employees/{employee_id}/bank` | `list_banks` (923) | perm | `EMPLOYEE.VIEW_BANKING` | — | `ListEnvelope[BankRead]` | 200_OK |
| GET | `/employees/{employee_id}/bank/{bank_id}` | `get_bank` (947) | perm | `EMPLOYEE.VIEW_BANKING` | — | `DataEnvelope[BankRead]` | 200_OK |
| POST | `/employees/{employee_id}/bank` | `create_bank` (969) | perm | `EMPLOYEE.UPDATE_SENSITIVE` | `BankCreate` | `DataEnvelope[BankRead]` | 201_CREATED |
| GET | `/employees/{employee_id}/experience` | `list_experiences` (1011) | perm | `EMPLOYEE.VIEW_EXPERIENCE` | — | `ListEnvelope[EmployeeExperienceRead]` | 200_OK |
| GET | `/employees/{employee_id}/experience/{experience_id}` | `get_experience` (1031) | perm | `EMPLOYEE.VIEW_EXPERIENCE` | — | `DataEnvelope[EmployeeExperienceRead]` | 200_OK |
| POST | `/employees/{employee_id}/experience` | `create_experience` (1053) | perm | `EMPLOYEE.UPDATE_SENSITIVE` | `EmployeeExperienceCreate` | `DataEnvelope[EmployeeExperienceRead]` | 201_CREATED |
| DELETE | `/employees/{employee_id}/experience/{experience_id}` | `delete_experience` (1082) | perm | `EMPLOYEE.UPDATE_SENSITIVE` | — | `None` | 204_NO_CONTENT |
| GET | `/employees/{employee_id}/education` | `list_educations` (1117) | perm | `EMPLOYEE.VIEW_EXPERIENCE` | — | `ListEnvelope[EmployeeEducationRead]` | 200_OK |
| GET | `/employees/{employee_id}/education/{education_id}` | `get_education` (1137) | perm | `EMPLOYEE.VIEW_EXPERIENCE` | — | `DataEnvelope[EmployeeEducationRead]` | 200_OK |
| POST | `/employees/{employee_id}/education` | `create_education` (1159) | perm | `EMPLOYEE.UPDATE_SENSITIVE` | `EmployeeEducationCreate` | `DataEnvelope[EmployeeEducationRead]` | 201_CREATED |
| DELETE | `/employees/{employee_id}/education/{education_id}` | `delete_education` (1185) | perm | `EMPLOYEE.UPDATE_SENSITIVE` | — | `None` | 204_NO_CONTENT |
| GET | `/employees/{employee_id}/dependents` | `list_dependents` (1221) | perm | `EMPLOYEE.VIEW_NOMINEE` | — | `ListEnvelope[EmployeeDependentRead]` | 200_OK |
| GET | `/employees/{employee_id}/dependents/{dependent_id}` | `get_dependent` (1241) | perm | `EMPLOYEE.VIEW_NOMINEE` | — | `DataEnvelope[EmployeeDependentRead]` | 200_OK |
| POST | `/employees/{employee_id}/dependents` | `create_dependent` (1263) | perm | `EMPLOYEE.UPDATE_SENSITIVE` | `EmployeeDependentCreate` | `DataEnvelope[EmployeeDependentRead]` | 201_CREATED |
| DELETE | `/employees/{employee_id}/dependents/{dependent_id}` | `delete_dependent` (1292) | perm | `EMPLOYEE.UPDATE_SENSITIVE` | — | `None` | 204_NO_CONTENT |
| POST | `/employees/{employee_id}/documents` | `upload_employee_document` (1328) | perm | `EMPLOYEE.UPDATE_SENSITIVE` | — | `DataEnvelope[EmployeeDocumentRead]` | 201_CREATED |
| GET | `/employees/{employee_id}/documents` | `list_employee_documents` (1359) | perm | `EMPLOYEE.VIEW_DOCUMENTS` | — | `ListEnvelope[EmployeeDocumentWithUrlRead]` | 200_OK |
| DELETE | `/employees/{employee_id}/documents/{document_id}` | `delete_employee_document` (1379) | perm | `EMPLOYEE.UPDATE_SENSITIVE` | — | `DataEnvelope[dict[str, bool]]` | 200_OK |
| POST | `/employees/{employee_id}/documents/{document_id}/review` | `review_employee_document` (1405) | perm | `EMPLOYEE.UPDATE_SENSITIVE` | `EmployeeDocumentReviewRequest` | `DataEnvelope[EmployeeDocumentRead]` | 200_OK |

## `modules/employee_import/router.py`

| Method | Path | Handler (line) | Auth | Permission | Body model | Returns | Status |
|---|---|---|---|---|---|---|---|
| POST | `/employee-imports` | `create_employee_import` (43) | tenant | — | — | `DataEnvelope[EmployeeImportBatchRead]` | 201_CREATED |
| GET | `/employee-imports/template` | `get_employee_import_template` (63) | public | — | — | `Response` | 200_OK |
| GET | `/employee-imports/reference-data` | `get_employee_import_reference_data` (76) | tenant | — | — | `DataEnvelope[dict[str, list[dict[str, str]]]]` | 200_OK |
| GET | `/employee-imports/{batch_id}` | `get_employee_import` (86) | tenant | — | — | `DataEnvelope[EmployeeImportBatchRead]` | 200_OK |
| GET | `/employee-imports/{batch_id}/errors` | `list_employee_import_errors` (97) | tenant | — | — | `ListEnvelope[EmployeeImportRowErrorRead]` | 200_OK |

## `modules/health/router.py`

| Method | Path | Handler (line) | Auth | Permission | Body model | Returns | Status |
|---|---|---|---|---|---|---|---|
| GET | `/health` | `health_check` (16) | public | — | — | `DataEnvelope[HealthData]` | 200_OK |
| GET | `/health/live` | `liveness_check` (24) | public | — | — | `dict[str, str]` | 200_OK |
| GET | `/health/ready` | `readiness_check` (33) | public | — | — | `DataEnvelope[ReadinessData]` | 200 |

## `modules/identity/router.py`

| Method | Path | Handler (line) | Auth | Permission | Body model | Returns | Status |
|---|---|---|---|---|---|---|---|
| POST | `/auth/login` | `login` (61) | public | — | `LoginRequest` | `DataEnvelope[PublicTokenResponseData]` | 200_OK |
| POST | `/auth/token/refresh` | `refresh_token` (82) | public | — | `RefreshRequest | None` | `DataEnvelope[PublicTokenResponseData]` | 200_OK |
| POST | `/auth/password/forgot` | `forgot_password` (110) | public | — | `ForgotPasswordRequest` | `DataEnvelope[dict[str, bool]]` | 202_ACCEPTED |
| POST | `/auth/password/reset` | `reset_password` (120) | public | — | `ResetPasswordRequest` | `DataEnvelope[dict[str, bool]]` | 200_OK |
| POST | `/auth/email/verify` | `verify_email` (130) | public | — | `VerifyEmailRequest` | `DataEnvelope[dict[str, bool]]` | 200_OK |
| POST | `/auth/email/resend-verification` | `resend_verification_email` (140) | public | — | `ResendVerificationRequest` | `DataEnvelope[dict[str, bool]]` | 202_ACCEPTED |
| POST | `/auth/logout` | `logout` (150) | user | — | — | `None` | 204_NO_CONTENT |
| GET | `/auth/me` | `get_me` (160) | tenant | — | — | `DataEnvelope[MeResponseData]` | 200_OK |
| GET | `/auth/admin/users-check` | `admin_users_check` (174) | perm | `SETTINGS.USER.MANAGE` | — | `DataEnvelope[dict[str, str]]` | 200_OK |
| GET | `/auth/companies/{company_id}` | `get_company` (184) | tenant | — | — | `DataEnvelope[CompanyDetail]` | 200_OK |

## `modules/leave/router.py`

| Method | Path | Handler (line) | Auth | Permission | Body model | Returns | Status |
|---|---|---|---|---|---|---|---|
| GET | `/leave-types` | `list_leave_types` (136) | tenant | — | — | `ListEnvelope[LeaveTypeRead]` | 200_OK |
| POST | `/leave-types` | `create_leave_type` (160) | perm | `LEAVE.TYPE_MANAGE` | `LeaveTypeCreate` | `DataEnvelope[LeaveTypeRead]` | 201_CREATED |
| GET | `/leave-types/{leave_type_id}` | `get_leave_type` (178) | perm | `LEAVE.TYPE_MANAGE` | — | `DataEnvelope[LeaveTypeRead]` | 200_OK |
| PATCH | `/leave-types/{leave_type_id}` | `update_leave_type` (189) | perm | `LEAVE.TYPE_MANAGE` | `LeaveTypeUpdate` | `DataEnvelope[LeaveTypeRead]` | 200_OK |
| GET | `/leave-policies` | `list_leave_policies` (216) | perm | `LEAVE.POLICY_MANAGE` | — | `ListEnvelope[LeavePolicyRead]` | 200_OK |
| POST | `/leave-policies/setup` | `setup_leave_policy` (227) | perm | `LEAVE.POLICY_MANAGE` | `LeavePolicySetup` | `DataEnvelope[LeavePolicySetupRead]` | 201_CREATED |
| POST | `/leave-policies` | `create_leave_policy` (246) | perm | `LEAVE.POLICY_MANAGE` | `LeavePolicyCreate` | `DataEnvelope[LeavePolicyRead]` | 201_CREATED |
| GET | `/leave-policies/{policy_id}` | `get_leave_policy` (264) | perm | `LEAVE.POLICY_MANAGE` | — | `DataEnvelope[LeavePolicyRead]` | 200_OK |
| PATCH | `/leave-policies/{policy_id}` | `update_leave_policy` (275) | perm | `LEAVE.POLICY_MANAGE` | `LeavePolicyUpdate` | `DataEnvelope[LeavePolicyRead]` | 200_OK |
| GET | `/leave-policies/{policy_id}/versions` | `list_leave_policy_versions` (297) | perm | `LEAVE.POLICY_MANAGE` | — | `ListEnvelope[LeavePolicyVersionRead]` | 200_OK |
| POST | `/leave-policies/{policy_id}/versions` | `create_leave_policy_version` (308) | perm | `LEAVE.POLICY_MANAGE` | `LeavePolicyVersionCreate` | `DataEnvelope[LeavePolicyVersionRead]` | 201_CREATED |
| GET | `/leave-policies/{policy_id}/versions/resolve` | `resolve_leave_policy_version` (328) | perm | `LEAVE.POLICY_MANAGE` | — | `DataEnvelope[LeavePolicyVersionRead]` | 200_OK |
| GET | `/leave-policies/{policy_id}/versions/{version_id}` | `get_leave_policy_version` (342) | perm | `LEAVE.POLICY_MANAGE` | — | `DataEnvelope[LeavePolicyVersionRead]` | 200_OK |
| PATCH | `/leave-policies/{policy_id}/versions/{version_id}` | `update_leave_policy_version` (354) | perm | `LEAVE.POLICY_MANAGE` | `LeavePolicyVersionUpdate` | `DataEnvelope[LeavePolicyVersionRead]` | 200_OK |
| DELETE | `/leave-policies/{policy_id}/versions/{version_id}` | `discard_leave_policy_version` (378) | perm | `LEAVE.POLICY_MANAGE` | — | `DataEnvelope[LeavePolicyVersionRead]` | 200_OK |
| POST | `/leave-policies/{policy_id}/versions/{version_id}/publish` | `publish_leave_policy_version` (403) | perm | `LEAVE.POLICY_MANAGE` | `LeavePolicyVersionPublishRequest` | `DataEnvelope[LeavePolicyVersionRead]` | 200_OK |
| GET | `/leave-year-setting` | `get_leave_year_setting` (432) | perm | `LEAVE.YEAR_SETTING_MANAGE` | — | `DataEnvelope[LeaveYearSettingRead]` | 200_OK |
| PUT | `/leave-year-setting` | `upsert_leave_year_setting` (442) | perm | `LEAVE.YEAR_SETTING_MANAGE` | `LeaveYearSettingUpsert` | `DataEnvelope[LeaveYearSettingRead]` | 200_OK |
| GET | `/leave-combination-rules` | `list_leave_combination_rules` (468) | perm | `LEAVE.COMBINATION_RULE_MANAGE` | — | `ListEnvelope[LeaveCombinationRuleRead]` | 200_OK |
| POST | `/leave-combination-rules` | `create_leave_combination_rule` (478) | perm | `LEAVE.COMBINATION_RULE_MANAGE` | `LeaveCombinationRuleCreate` | `DataEnvelope[LeaveCombinationRuleRead]` | 201_CREATED |
| DELETE | `/leave-combination-rules/{rule_id}` | `delete_leave_combination_rule` (496) | perm | `LEAVE.COMBINATION_RULE_MANAGE` | — | `None` | 204_NO_CONTENT |
| POST | `/leave-ledger/adjustments` | `create_leave_ledger_adjustment` (533) | perm | `LEAVE.BALANCE_ADJUST` | `LeaveLedgerAdjustmentCreate` | `DataEnvelope[LeaveLedgerEntryRead]` | 201_CREATED |
| POST | `/leave-ledger/encashments` | `create_leave_ledger_encashment` (575) | perm | `LEAVE.BALANCE_ADJUST` | `LeaveLedgerEncashmentCreate` | `DataEnvelope[LeaveLedgerEntryRead]` | 201_CREATED |
| GET | `/leave-ledger` | `list_leave_ledger_entries` (619) | tenant | — | — | `ListEnvelope[LeaveLedgerEntryRead]` | 200_OK |
| GET | `/leave-balances` | `get_leave_balances` (645) | tenant | — | — | `ListEnvelope[LeaveBalanceRead]` | 200_OK |
| POST | `/leave-applications` | `create_leave_application` (671) | tenant | — | `LeaveApplicationCreate` | `DataEnvelope[LeaveApplicationRead]` | 201_CREATED |
| GET | `/leave-applications` | `list_leave_applications` (728) | tenant | — | — | `ListEnvelope[LeaveApplicationRead]` | 200_OK |
| GET | `/leave-applications/decision-center` | `get_leave_decision_center` (758) | perm | `LEAVE.APPLICATION_APPROVE` | `DecisionTab` | `DataEnvelope[DecisionCenter]` | 200_OK |
| GET | `/leave-applications/{application_id}` | `get_leave_application` (776) | tenant | — | — | `DataEnvelope[LeaveApplicationRead]` | 200_OK |
| POST | `/leave-applications/{application_id}/cancel` | `cancel_leave_application` (791) | tenant | — | `LeaveApplicationCancelInput | None` | `DataEnvelope[LeaveApplicationRead]` | 200_OK |
| POST | `/leave-applications/{application_id}/approve` | `approve_leave_application` (840) | perm | `LEAVE.APPLICATION_APPROVE` | `LeaveApplicationReviewInput` | `DataEnvelope[LeaveApplicationRead]` | 200_OK |
| POST | `/leave-applications/{application_id}/reject` | `reject_leave_application` (869) | perm | `LEAVE.APPLICATION_APPROVE` | `LeaveApplicationReviewInput` | `DataEnvelope[LeaveApplicationRead]` | 200_OK |
| POST | `/leave-applications/{application_id}/reassign-approver` | `reassign_leave_application_approver` (896) | perm | `LEAVE.APPLICATION_REASSIGN` | `LeaveApplicationReassignInput` | `DataEnvelope[LeaveApplicationRead]` | 200_OK |
| GET | `/statutory-leave-minimums` | `list_statutory_leave_minimums` (927) | perm | `LEAVE.STATUTORY_MINIMUM_MANAGE` | — | `ListEnvelope[StatutoryLeaveMinimumRead]` | 200_OK |
| POST | `/statutory-leave-minimums` | `create_statutory_leave_minimum` (937) | perm | `LEAVE.STATUTORY_MINIMUM_MANAGE` | `StatutoryLeaveMinimumCreate` | `DataEnvelope[StatutoryLeaveMinimumRead]` | 201_CREATED |
| DELETE | `/statutory-leave-minimums/{minimum_id}` | `delete_statutory_leave_minimum` (955) | perm | `LEAVE.STATUTORY_MINIMUM_MANAGE` | — | `None` | 204_NO_CONTENT |
| POST | `/leave-reconciliation/preview` | `preview_leave_reconciliation` (1003) | perm | `LEAVE.BALANCE_ADJUST` | `LeaveReconciliationScope` | `DataEnvelope[LeaveReconciliationPreviewRead]` | 200_OK |
| POST | `/leave-reconciliation/apply` | `apply_leave_reconciliation` (1047) | perm | `LEAVE.BALANCE_ADJUST` | `LeaveReconciliationApply` | `DataEnvelope[LeaveReconciliationRunRead]` | 200_OK |

## `modules/notification/router.py`

| Method | Path | Handler (line) | Auth | Permission | Body model | Returns | Status |
|---|---|---|---|---|---|---|---|
| GET | `/notifications` | `list_notifications` (48) | tenant | — | — | `ListEnvelope[NotificationRead]` | 200_OK |
| GET | `/notifications/unread-count` | `get_unread_count` (67) | tenant | — | — | `DataEnvelope[UnreadCountRead]` | 200_OK |
| POST | `/notifications/read-all` | `read_all` (76) | tenant | — | — | `DataEnvelope[ReadAllRead]` | 200_OK |
| PATCH | `/notifications/{notification_id}/read` | `mark_read` (86) | tenant | — | — | `DataEnvelope[NotificationRead]` | 200_OK |
| POST | `/notifications/{notification_id}/dismiss` | `dismiss` (96) | tenant | — | — | `Response` | 204_NO_CONTENT |
| POST | `/notifications/devices` | `register_device` (106) | tenant | — | `DeviceRegister` | `DataEnvelope[DeviceRead]` | 200_OK |
| POST | `/notifications/devices/unregister` | `unregister_device` (126) | tenant | — | `DeviceUnregister` | `Response` | 204_NO_CONTENT |

## `modules/onboarding/public_router.py`

| Method | Path | Handler (line) | Auth | Permission | Body model | Returns | Status |
|---|---|---|---|---|---|---|---|
| GET | `/public/onboarding/{token}` | `get_public_onboarding_case` (46) | public | — | — | `DataEnvelope[PublicOnboardingCaseRead]` | 200_OK |
| PATCH | `/public/onboarding/{token}/sections/{section}` | `update_onboarding_section` (57) | public | — | — | `DataEnvelope[PublicOnboardingCaseRead]` | 200_OK |
| POST | `/public/onboarding/{token}/submit` | `submit_onboarding_case` (84) | public | — | — | `DataEnvelope[PublicOnboardingCaseRead]` | 200_OK |
| POST | `/public/onboarding/{token}/documents` | `upload_onboarding_document` (93) | public | — | — | `DataEnvelope[OnboardingDocumentRead]` | 201_CREATED |
| GET | `/public/onboarding/{token}/documents` | `list_onboarding_documents` (116) | public | — | — | `ListEnvelope[OnboardingDocumentRead]` | 200_OK |
| DELETE | `/public/onboarding/{token}/documents/{document_id}` | `delete_onboarding_document` (125) | public | — | — | `DataEnvelope[dict[str, bool]]` | 200_OK |

## `modules/onboarding/router.py`

| Method | Path | Handler (line) | Auth | Permission | Body model | Returns | Status |
|---|---|---|---|---|---|---|---|
| POST | `/onboarding-cases` | `create_onboarding_case` (92) | perm | `ONBOARDING.CREATE` | `OnboardingCaseCreate` | `DataEnvelope[OnboardingCaseRead]` | 201_CREATED |
| GET | `/onboarding-cases` | `list_onboarding_cases` (133) | perm | `ONBOARDING.VIEW` | — | `ListEnvelope[OnboardingCaseRead]` | 200_OK |
| GET | `/onboarding-cases/status-counts` | `get_onboarding_status_counts` (151) | perm | `ONBOARDING.VIEW` | — | `DataEnvelope[OnboardingStatusCounts]` | 200_OK |
| GET | `/onboarding-cases/{case_id}` | `get_onboarding_case` (165) | tenant | — | — | `DataEnvelope[OnboardingCaseDetailRead]` | 200_OK |
| POST | `/onboarding-cases/{case_id}/send-invite` | `send_onboarding_invite` (176) | tenant | — | `OnboardingInviteSendRequest | None` | `DataEnvelope[OnboardingInviteRead]` | 200_OK |
| GET | `/onboarding-cases/{case_id}/invitation/compose` | `get_invitation_compose` (202) | tenant | — | — | `DataEnvelope[InvitationComposeRead]` | 200_OK |
| POST | `/onboarding-cases/{case_id}/invitation/preview` | `preview_invitation` (214) | tenant | — | `InvitationPreviewRequest` | `DataEnvelope[InvitationPreviewRead]` | 200_OK |
| GET | `/onboarding-cases/{case_id}/messages` | `list_onboarding_messages` (230) | tenant | — | — | `ListEnvelope[OnboardingMessageRead]` | 200_OK |
| GET | `/onboarding-cases/{case_id}/documents` | `list_onboarding_case_documents` (241) | tenant | — | — | `ListEnvelope[OnboardingDocumentWithUrlRead]` | 200_OK |
| POST | `/onboarding-cases/{case_id}/documents/{document_id}/review` | `review_onboarding_document` (254) | tenant | — | `OnboardingDocumentReviewRequest` | `DataEnvelope[OnboardingDocumentRead]` | 200_OK |
| POST | `/onboarding-cases/{case_id}/sections/{section}/review` | `review_onboarding_section` (279) | tenant | — | `OnboardingSectionReviewRequest` | `DataEnvelope[OnboardingSectionReviewRead]` | 200_OK |
| POST | `/onboarding-cases/{case_id}/request-changes` | `request_onboarding_changes` (305) | tenant | — | — | `DataEnvelope[OnboardingCaseRead]` | 200_OK |
| POST | `/onboarding-cases/{case_id}/cancel` | `cancel_onboarding_case` (323) | tenant | — | `OnboardingCaseCancelRequest | None` | `DataEnvelope[OnboardingCaseRead]` | 200_OK |
| POST | `/onboarding-cases/{case_id}/activate` | `activate_onboarding_case` (346) | tenant | — | — | `DataEnvelope[OnboardingCaseRead]` | 200_OK |

## `modules/organisation/router.py`

| Method | Path | Handler (line) | Auth | Permission | Body model | Returns | Status |
|---|---|---|---|---|---|---|---|
| GET | `/companies/registration-config` | `get_registration_config` (161) | public | — | — | `DataEnvelope[RegistrationConfigRead]` | 200_OK |
| POST | `/companies/register` | `register_company` (176) | public | — | `CompanyRegistrationRequest` | `DataEnvelope[PublicTokenResponseData]` | 201_CREATED |
| GET | `/companies/current` | `get_company_profile` (197) | perm | `ORG.COMPANY.MANAGE` | — | `DataEnvelope[CompanyProfileRead]` | 200_OK |
| PATCH | `/companies/current` | `update_company_profile` (207) | perm | `ORG.COMPANY.MANAGE` | `CompanyProfileUpdate` | `DataEnvelope[CompanyProfileRead]` | 200_OK |
| GET | `/companies/current/setup-checklist` | `get_setup_checklist` (227) | perm | `ORG.COMPANY.MANAGE` | — | `DataEnvelope[SetupChecklistRead]` | 200_OK |
| GET | `/companies/current/setup-progress` | `get_setup_progress` (238) | perm | `ORG.COMPANY.MANAGE` | — | `DataEnvelope[CompanySetupProgressSummary]` | 200_OK |
| GET | `/companies/current/subscription` | `get_subscription_summary` (248) | perm | `ORG.COMPANY.MANAGE` | — | `DataEnvelope[SubscriptionSummary]` | 200_OK |
| GET | `/dashboards/company` | `get_company_dashboard` (258) | perm | `DASHBOARD.COMPANY.VIEW` | — | `DataEnvelope[CompanyDashboardSummary]` | 200_OK |
| GET | `/dashboards/company/insights` | `get_company_dashboard_insights` (268) | perm | `DASHBOARD.COMPANY.VIEW` | `LeaveScope` | `DataEnvelope[CompanyDashboardInsights]` | 200_OK |
| GET | `/legal-entities` | `list_legal_entities` (288) | perm | `ORG.LEGAL_ENTITY.MANAGE` | — | `ListEnvelope[LegalEntityRead]` | 200_OK |
| POST | `/legal-entities` | `create_legal_entity` (298) | perm | `ORG.LEGAL_ENTITY.MANAGE` | `LegalEntityCreate` | `DataEnvelope[LegalEntityRead]` | 201_CREATED |
| GET | `/legal-entities/{entity_id}` | `get_legal_entity` (316) | perm | `ORG.LEGAL_ENTITY.MANAGE` | — | `DataEnvelope[LegalEntityRead]` | 200_OK |
| PATCH | `/legal-entities/{entity_id}` | `update_legal_entity` (327) | perm | `ORG.LEGAL_ENTITY.MANAGE` | `LegalEntityUpdate` | `DataEnvelope[LegalEntityRead]` | 200_OK |
| DELETE | `/legal-entities/{entity_id}` | `deactivate_legal_entity` (349) | perm | `ORG.LEGAL_ENTITY.MANAGE` | — | `DataEnvelope[LegalEntityRead]` | 200_OK |
| GET | `/branches` | `list_branches` (372) | perm | `ORG.BRANCH.MANAGE` | — | `ListEnvelope[BranchRead]` | 200_OK |
| POST | `/branches` | `create_branch` (382) | perm | `ORG.BRANCH.MANAGE` | `BranchCreate` | `DataEnvelope[BranchRead]` | 201_CREATED |
| GET | `/branches/{branch_id}` | `get_branch` (400) | perm | `ORG.BRANCH.MANAGE` | — | `DataEnvelope[BranchRead]` | 200_OK |
| PATCH | `/branches/{branch_id}` | `update_branch` (411) | perm | `ORG.BRANCH.MANAGE` | `BranchUpdate` | `DataEnvelope[BranchRead]` | 200_OK |
| DELETE | `/branches/{branch_id}` | `deactivate_branch` (433) | perm | `ORG.BRANCH.MANAGE` | — | `DataEnvelope[BranchRead]` | 200_OK |
| GET | `/departments` | `list_departments` (456) | perm | `ORG.DEPARTMENT.MANAGE` | — | `ListEnvelope[DepartmentRead]` | 200_OK |
| POST | `/departments` | `create_department` (466) | perm | `ORG.DEPARTMENT.MANAGE` | `DepartmentCreate` | `DataEnvelope[DepartmentRead]` | 201_CREATED |
| GET | `/departments/{department_id}` | `get_department` (484) | perm | `ORG.DEPARTMENT.MANAGE` | — | `DataEnvelope[DepartmentRead]` | 200_OK |
| PATCH | `/departments/{department_id}` | `update_department` (495) | perm | `ORG.DEPARTMENT.MANAGE` | `DepartmentUpdate` | `DataEnvelope[DepartmentRead]` | 200_OK |
| DELETE | `/departments/{department_id}` | `deactivate_department` (517) | perm | `ORG.DEPARTMENT.MANAGE` | — | `DataEnvelope[DepartmentRead]` | 200_OK |
| GET | `/designations` | `list_designations` (540) | perm | `ORG.DESIGNATION.MANAGE` | — | `ListEnvelope[DesignationRead]` | 200_OK |
| POST | `/designations` | `create_designation` (550) | perm | `ORG.DESIGNATION.MANAGE` | `DesignationCreate` | `DataEnvelope[DesignationRead]` | 201_CREATED |
| GET | `/designations/{designation_id}` | `get_designation` (568) | perm | `ORG.DESIGNATION.MANAGE` | — | `DataEnvelope[DesignationRead]` | 200_OK |
| PATCH | `/designations/{designation_id}` | `update_designation` (579) | perm | `ORG.DESIGNATION.MANAGE` | `DesignationUpdate` | `DataEnvelope[DesignationRead]` | 200_OK |
| DELETE | `/designations/{designation_id}` | `deactivate_designation` (601) | perm | `ORG.DESIGNATION.MANAGE` | — | `DataEnvelope[DesignationRead]` | 200_OK |
| GET | `/grades` | `list_grades` (624) | perm | `ORG.GRADE.MANAGE` | — | `ListEnvelope[GradeRead]` | 200_OK |
| POST | `/grades` | `create_grade` (634) | perm | `ORG.GRADE.MANAGE` | `GradeCreate` | `DataEnvelope[GradeRead]` | 201_CREATED |
| GET | `/grades/{grade_id}` | `get_grade` (652) | perm | `ORG.GRADE.MANAGE` | — | `DataEnvelope[GradeRead]` | 200_OK |
| PATCH | `/grades/{grade_id}` | `update_grade` (663) | perm | `ORG.GRADE.MANAGE` | `GradeUpdate` | `DataEnvelope[GradeRead]` | 200_OK |
| DELETE | `/grades/{grade_id}` | `deactivate_grade` (685) | perm | `ORG.GRADE.MANAGE` | — | `DataEnvelope[GradeRead]` | 200_OK |
| GET | `/shifts` | `list_shifts` (708) | perm | `ORG.SHIFT.MANAGE` | — | `ListEnvelope[ShiftRead]` | 200_OK |
| POST | `/shifts/setup` | `setup_shift_route` (718) | perm | `ORG.SHIFT.MANAGE` | `ShiftSetup` | `DataEnvelope[ShiftSetupRead]` | 201_CREATED |
| POST | `/shifts` | `create_shift` (738) | perm | `ORG.SHIFT.MANAGE` | `ShiftCreate` | `DataEnvelope[ShiftRead]` | 201_CREATED |
| GET | `/shifts/{shift_id}` | `get_shift` (756) | perm | `ORG.SHIFT.MANAGE` | — | `DataEnvelope[ShiftRead]` | 200_OK |
| PATCH | `/shifts/{shift_id}` | `update_shift` (767) | perm | `ORG.SHIFT.MANAGE` | `ShiftUpdate` | `DataEnvelope[ShiftRead]` | 200_OK |
| DELETE | `/shifts/{shift_id}` | `deactivate_shift` (789) | perm | `ORG.SHIFT.MANAGE` | — | `DataEnvelope[ShiftRead]` | 200_OK |
| GET | `/shifts/{shift_id}/deletion-check` | `check_shift_deletion` (812) | perm | `ORG.SHIFT.MANAGE` | — | `DataEnvelope[ShiftDeletionCheck]` | 200_OK |
| POST | `/shifts/{shift_id}/delete` | `delete_shift` (824) | perm | `ORG.SHIFT.MANAGE` | `ShiftDeleteRequest` | `Response` | 204_NO_CONTENT |
| GET | `/shifts/{shift_id}/versions` | `list_shift_versions` (854) | perm | `ORG.SHIFT.MANAGE` | — | `ListEnvelope[ShiftVersionRead]` | 200_OK |
| POST | `/shifts/{shift_id}/versions` | `create_shift_version` (870) | perm | `ORG.SHIFT.MANAGE` | `ShiftVersionCreate` | `DataEnvelope[ShiftVersionRead]` | 201_CREATED |
| GET | `/shifts/{shift_id}/versions/resolve` | `resolve_shift_version` (892) | perm | `ORG.SHIFT.MANAGE` | — | `DataEnvelope[ShiftVersionRead]` | 200_OK |
| GET | `/shifts/{shift_id}/versions/{version_id}` | `get_shift_version` (907) | perm | `ORG.SHIFT.MANAGE` | — | `DataEnvelope[ShiftVersionRead]` | 200_OK |
| PATCH | `/shifts/{shift_id}/versions/{version_id}` | `update_shift_version` (919) | perm | `ORG.SHIFT.MANAGE` | `ShiftVersionUpdate` | `DataEnvelope[ShiftVersionRead]` | 200_OK |
| DELETE | `/shifts/{shift_id}/versions/{version_id}` | `discard_shift_version` (945) | perm | `ORG.SHIFT.MANAGE` | — | `DataEnvelope[ShiftVersionRead]` | 200_OK |
| POST | `/shifts/{shift_id}/versions/{version_id}/publish` | `publish_shift_version` (970) | perm | `ORG.SHIFT.MANAGE` | `ShiftVersionPublishRequest` | `DataEnvelope[ShiftVersionRead]` | 200_OK |
| GET | `/holiday-calendars` | `list_holiday_calendars` (1006) | perm | `ORG.HOLIDAY.MANAGE` | — | `ListEnvelope[HolidayCalendarRead]` | 200_OK |
| POST | `/holiday-calendars` | `create_holiday_calendar` (1016) | perm | `ORG.HOLIDAY.MANAGE` | `HolidayCalendarCreate` | `DataEnvelope[HolidayCalendarRead]` | 201_CREATED |
| GET | `/holiday-calendars/{calendar_id}` | `get_holiday_calendar` (1034) | perm | `ORG.HOLIDAY.MANAGE` | — | `DataEnvelope[HolidayCalendarRead]` | 200_OK |
| PATCH | `/holiday-calendars/{calendar_id}` | `update_holiday_calendar` (1045) | perm | `ORG.HOLIDAY.MANAGE` | `HolidayCalendarUpdate` | `DataEnvelope[HolidayCalendarRead]` | 200_OK |
| DELETE | `/holiday-calendars/{calendar_id}` | `deactivate_holiday_calendar` (1067) | perm | `ORG.HOLIDAY.MANAGE` | — | `DataEnvelope[HolidayCalendarRead]` | 200_OK |
| GET | `/holiday-calendars/{calendar_id}/holidays` | `list_holidays` (1092) | perm | `ORG.HOLIDAY.MANAGE` | — | `ListEnvelope[HolidayRead]` | 200_OK |
| POST | `/holiday-calendars/{calendar_id}/holidays` | `create_holiday` (1109) | perm | `ORG.HOLIDAY.MANAGE` | `HolidayCreate` | `DataEnvelope[HolidayRead]` | 201_CREATED |
| GET | `/holidays/{holiday_id}` | `get_holiday` (1129) | perm | `ORG.HOLIDAY.MANAGE` | — | `DataEnvelope[HolidayRead]` | 200_OK |
| PATCH | `/holidays/{holiday_id}` | `update_holiday` (1140) | perm | `ORG.HOLIDAY.MANAGE` | `HolidayUpdate` | `DataEnvelope[HolidayRead]` | 200_OK |
| GET | `/weekly-off-patterns` | `list_weekly_off_patterns` (1169) | perm | `ORG.CALENDAR.MANAGE` | — | `ListEnvelope[WeeklyOffPatternRead]` | 200_OK |
| POST | `/weekly-off-patterns` | `create_weekly_off_pattern` (1179) | perm | `ORG.CALENDAR.MANAGE` | `WeeklyOffPatternCreate` | `DataEnvelope[WeeklyOffPatternRead]` | 201_CREATED |
| GET | `/weekly-off-patterns/{pattern_id}` | `get_weekly_off_pattern` (1197) | perm | `ORG.CALENDAR.MANAGE` | — | `DataEnvelope[WeeklyOffPatternRead]` | 200_OK |
| PATCH | `/weekly-off-patterns/{pattern_id}` | `update_weekly_off_pattern` (1208) | perm | `ORG.CALENDAR.MANAGE` | `WeeklyOffPatternUpdate` | `DataEnvelope[WeeklyOffPatternRead]` | 200_OK |
| DELETE | `/weekly-off-patterns/{pattern_id}` | `deactivate_weekly_off_pattern` (1231) | perm | `ORG.CALENDAR.MANAGE` | — | `DataEnvelope[WeeklyOffPatternRead]` | 200_OK |
| GET | `/work-calendars` | `list_work_calendars` (1256) | perm | `ORG.CALENDAR.MANAGE` | — | `ListEnvelope[WorkCalendarRead]` | 200_OK |
| POST | `/work-calendars` | `create_work_calendar` (1266) | perm | `ORG.CALENDAR.MANAGE` | `WorkCalendarCreate` | `DataEnvelope[WorkCalendarRead]` | 201_CREATED |
| GET | `/work-calendars/{work_calendar_id}` | `get_work_calendar` (1284) | perm | `ORG.CALENDAR.MANAGE` | — | `DataEnvelope[WorkCalendarRead]` | 200_OK |
| PATCH | `/work-calendars/{work_calendar_id}` | `update_work_calendar` (1295) | perm | `ORG.CALENDAR.MANAGE` | `WorkCalendarUpdate` | `DataEnvelope[WorkCalendarRead]` | 200_OK |
| DELETE | `/work-calendars/{work_calendar_id}` | `deactivate_work_calendar` (1318) | perm | `ORG.CALENDAR.MANAGE` | — | `DataEnvelope[WorkCalendarRead]` | 200_OK |
| GET | `/work-calendars/{work_calendar_id}/day-type` | `get_work_calendar_day_type` (1340) | perm | `ORG.CALENDAR.MANAGE` | — | `DataEnvelope[DayTypeRead]` | 200_OK |
| GET | `/work-calendars/{work_calendar_id}/exceptions` | `list_calendar_exceptions` (1358) | perm | `ORG.CALENDAR.MANAGE` | — | `ListEnvelope[CalendarExceptionRead]` | 200_OK |
| POST | `/work-calendars/{work_calendar_id}/exceptions` | `create_calendar_exception` (1376) | perm | `ORG.CALENDAR.MANAGE` | `CalendarExceptionCreate` | `DataEnvelope[CalendarExceptionRead]` | 201_CREATED |
| PATCH | `/calendar-exceptions/{exception_id}` | `update_calendar_exception` (1396) | perm | `ORG.CALENDAR.MANAGE` | `CalendarExceptionUpdate` | `DataEnvelope[CalendarExceptionRead]` | 200_OK |
| GET | `/policy-assignments` | `list_policy_assignments` (1453) | tenant | — | — | `ListEnvelope[PolicyAssignmentRead]` | 200_OK |
| POST | `/policy-assignments` | `create_policy_assignment` (1487) | tenant | — | `PolicyAssignmentCreate` | `DataEnvelope[PolicyAssignmentRead]` | 201_CREATED |
| GET | `/policy-assignments/coverage` | `get_policy_coverage` (1535) | tenant | — | — | `DataEnvelope[PolicyCoverageRead]` | 200_OK |
| POST | `/policy-assignments/batch` | `save_policy_assignment_batch` (1554) | tenant | — | `PolicyAssignmentBatch` | `DataEnvelope[list[PolicyAssignmentRead]]` | 201_CREATED |
| POST | `/policy-assignments/{assignment_id}/end` | `end_policy_assignment` (1576) | tenant | — | `PolicyAssignmentEnd` | `DataEnvelope[PolicyAssignmentRead]` | 200_OK |
| GET | `/calendar-resolution` | `get_calendar_resolution` (1609) | perm | `ORG.CALENDAR.MANAGE` | — | `DataEnvelope[CalendarResolutionRead]` | 200_OK |
| GET | `/work-calendars/{work_calendar_id}/days` | `get_work_calendar_days` (1630) | perm | `ORG.CALENDAR.MANAGE` | — | `DataEnvelope[WorkCalendarDaysRead]` | 200_OK |
| GET | `/work-calendar-setup` | `get_work_calendar_setup_status` (1645) | perm | `ORG.CALENDAR.MANAGE` | — | `DataEnvelope[WorkCalendarSetupStatus]` | 200_OK |
| POST | `/work-calendar-setup/preview` | `preview_work_calendar_setup` (1656) | perm | `ORG.CALENDAR.MANAGE` | `WorkCalendarSetupPreviewRequest` | `DataEnvelope[WorkCalendarSetupPreview]` | 200_OK |
| POST | `/work-calendar-setup/confirm` | `confirm_work_calendar_setup` (1668) | perm | `ORG.CALENDAR.MANAGE` | `WorkCalendarSetupConfirmRequest` | `DataEnvelope[WorkCalendarSetupConfirmed]` | 201_CREATED |
| GET | `/employee-calendar/me` | `get_my_calendar` (1692) | perm | `ATTENDANCE.VIEW` | — | `DataEnvelope[EmployeeCalendarRead]` | 200_OK |
| POST | `/work-calendar-changes/preview` | `preview_work_calendar_change` (1760) | tenant | — | `ImpactPreviewRequest` | `DataEnvelope[ImpactPreview]` | 200_OK |
| POST | `/work-calendar-changes/confirm` | `confirm_work_calendar_change` (1775) | tenant | — | `ImpactConfirmRequest` | `DataEnvelope[ImpactConfirmed]` | 201_CREATED |
| GET | `/employee-work-profile/me` | `get_my_work_profile` (1796) | perm | `ATTENDANCE.VIEW` | — | `DataEnvelope[MyWorkProfileRead]` | 200_OK |

## `modules/payroll/router.py`

| Method | Path | Handler (line) | Auth | Permission | Body model | Returns | Status |
|---|---|---|---|---|---|---|---|
| GET | `/payroll/salary-components` | `list_salary_components` (162) | perm | `PAYROLL.SETUP_MANAGE` | — | `ListEnvelope[SalaryComponentRead]` | 200_OK |
| POST | `/payroll/salary-components` | `create_salary_component` (169) | perm | `PAYROLL.SETUP_MANAGE` | `SalaryComponentCreate` | `DataEnvelope[SalaryComponentRead]` | 201_CREATED |
| PATCH | `/payroll/salary-components/{component_id}` | `update_salary_component` (183) | perm | `PAYROLL.SETUP_MANAGE` | `SalaryComponentUpdate` | `DataEnvelope[SalaryComponentRead]` | 200_OK |
| GET | `/payroll/salary-structures` | `list_salary_structures` (209) | perm | `PAYROLL.SETUP_MANAGE` | — | `ListEnvelope[SalaryStructureRead]` | 200_OK |
| POST | `/payroll/salary-structures` | `create_salary_structure` (216) | perm | `PAYROLL.SETUP_MANAGE` | `SalaryStructureCreate` | `DataEnvelope[SalaryStructureRead]` | 201_CREATED |
| GET | `/payroll/salary-structures/{structure_id}` | `get_salary_structure` (230) | perm | `PAYROLL.SETUP_MANAGE` | — | `DataEnvelope[SalaryStructureRead]` | 200_OK |
| PATCH | `/payroll/salary-structures/{structure_id}` | `update_salary_structure` (237) | perm | `PAYROLL.SETUP_MANAGE` | `SalaryStructureUpdate` | `DataEnvelope[SalaryStructureRead]` | 200_OK |
| POST | `/payroll/salary-structures/{structure_id}/versions` | `create_salary_structure_version` (260) | perm | `PAYROLL.SETUP_MANAGE` | `SalaryStructureVersionCreate` | `DataEnvelope[SalaryStructureRead]` | 201_CREATED |
| PUT | `/payroll/salary-structures/{structure_id}/versions/{version_id}/lines` | `update_salary_structure_version_lines` (278) | perm | `PAYROLL.SETUP_MANAGE` | `SalaryStructureVersionLinesUpdate` | `DataEnvelope[SalaryStructureRead]` | 200_OK |
| POST | `/payroll/salary-structures/{structure_id}/versions/{version_id}/publish` | `publish_salary_structure_version` (304) | perm | `PAYROLL.SETUP_MANAGE` | `SalaryStructureVersionPublish` | `DataEnvelope[SalaryStructureRead]` | 200_OK |
| DELETE | `/payroll/salary-structures/{structure_id}/versions/{version_id}` | `discard_salary_structure_version` (330) | perm | `PAYROLL.SETUP_MANAGE` | — | `DataEnvelope[SalaryStructureRead]` | 200_OK |
| POST | `/payroll/salary-structures/{structure_id}/versions/{version_id}/preview` | `preview_salary_structure_version` (352) | perm | `PAYROLL.SETUP_MANAGE` | `SalaryBreakupPreviewInput` | `DataEnvelope[SalaryBreakupRead]` | 200_OK |
| GET | `/employees/{employee_id}/salary` | `list_employee_salaries` (370) | perm | `EMPLOYEE.VIEW_COMPENSATION` | — | `ListEnvelope[EmployeeSalaryRead]` | 200_OK |
| POST | `/employees/{employee_id}/salary` | `create_employee_salary` (384) | perm | `PAYROLL.SETUP_MANAGE` | `EmployeeSalaryCreate` | `DataEnvelope[EmployeeSalaryRead]` | 201_CREATED |
| GET | `/employees/{employee_id}/salary/breakup` | `get_employee_salary_breakup` (399) | perm | `EMPLOYEE.VIEW_COMPENSATION` | — | `DataEnvelope[EmployeeSalaryBreakupRead]` | 200_OK |
| GET | `/employees/{employee_id}/salary/setup` | `get_employee_salary_setup` (418) | perm | `EMPLOYEE.VIEW_COMPENSATION` | — | `DataEnvelope[EmployeeSalarySetupRead]` | 200_OK |
| POST | `/employees/{employee_id}/salary/setup/preview` | `preview_employee_salary_setup` (437) | perm | `PAYROLL.SETUP_MANAGE` | `EmployeeSalarySetupPreviewInput` | `DataEnvelope[EmployeeSalarySetupPreviewRead]` | 200_OK |
| POST | `/employees/{employee_id}/salary/setup` | `save_employee_salary_setup` (449) | perm | `EMPLOYEE.UPDATE_COMPENSATION`, `PAYROLL.SETUP_MANAGE` | `EmployeeSalarySetupSave` | `DataEnvelope[EmployeeSalarySetupRead]` | 200_OK |
| POST | `/payroll/salary-assignments/bulk` | `bulk_assign_salary_structure` (474) | perm | `PAYROLL.SETUP_MANAGE` | `EmployeeSalaryBulkAssign` | `DataEnvelope[EmployeeSalaryBulkResult]` | 200_OK |
| GET | `/payroll/settings` | `get_payroll_settings` (493) | perm | `PAYROLL.SETUP_MANAGE` | — | `DataEnvelope[PayrollSettingRead]` | 200_OK |
| PUT | `/payroll/settings` | `update_payroll_settings` (500) | perm | `PAYROLL.SETUP_MANAGE` | `PayrollSettingUpdate` | `DataEnvelope[PayrollSettingRead]` | 200_OK |
| GET | `/payroll/pay-runs` | `list_pay_runs` (519) | perm | `PAYROLL.RUN_VIEW` | — | `ListEnvelope[PayRunRead]` | 200_OK |
| POST | `/payroll/pay-runs` | `create_pay_run` (536) | perm | `PAYROLL.RUN_PROCESS` | `PayRunCreate` | `DataEnvelope[PayRunRead]` | 201_CREATED |
| GET | `/payroll/pay-runs/{run_id}` | `get_pay_run` (550) | perm | `PAYROLL.RUN_VIEW` | — | `DataEnvelope[PayRunRead]` | 200_OK |
| PATCH | `/payroll/pay-runs/{run_id}` | `update_pay_run` (557) | perm | `PAYROLL.RUN_PROCESS` | `PayRunUpdate` | `DataEnvelope[PayRunRead]` | 200_OK |
| DELETE | `/payroll/pay-runs/{run_id}` | `delete_pay_run` (578) | perm | `PAYROLL.RUN_PROCESS` | — | `None` | 204_NO_CONTENT |
| POST | `/payroll/pay-runs/{run_id}/lock-inputs` | `lock_pay_run_inputs` (587) | perm | `PAYROLL.RUN_PROCESS` | — | `DataEnvelope[PayRunRead]` | 200_OK |
| POST | `/payroll/pay-runs/{run_id}/compute` | `compute_pay_run` (606) | perm | `PAYROLL.RUN_PROCESS` | — | `DataEnvelope[PayRunRead]` | 200_OK |
| POST | `/payroll/pay-runs/{run_id}/approve` | `approve_pay_run` (625) | perm | `PAYROLL.RUN_APPROVE` | — | `DataEnvelope[PayRunRead]` | 200_OK |
| POST | `/payroll/pay-runs/{run_id}/finalise` | `finalise_pay_run` (644) | perm | `PAYROLL.RUN_APPROVE` | — | `DataEnvelope[PayRunRead]` | 200_OK |
| POST | `/payroll/pay-runs/{run_id}/mark-paid` | `mark_pay_run_paid` (663) | perm | `PAYROLL.RUN_APPROVE` | — | `DataEnvelope[PayRunRead]` | 200_OK |
| POST | `/payroll/pay-runs/{run_id}/rollback` | `rollback_pay_run` (682) | perm | `PAYROLL.RUN_PROCESS` | `PayRunRollback` | `DataEnvelope[PayRunRead]` | 200_OK |
| GET | `/payroll/pay-runs/{run_id}/employees` | `list_pay_run_employees` (703) | perm | `PAYROLL.RUN_VIEW` | — | `ListEnvelope[PayRunEmployeeRead]` | 200_OK |
| GET | `/payroll/pay-runs/{run_id}/employees/{employee_id}` | `get_pay_run_employee` (717) | perm | `PAYROLL.RUN_VIEW` | — | `DataEnvelope[PayRunEmployeeDetailRead]` | 200_OK |
| POST | `/payroll/pay-runs/{run_id}/employees/{employee_id}/acknowledge-variance` | `acknowledge_pay_run_variance` (728) | perm | `PAYROLL.RUN_PROCESS` | `PayRunVarianceAcknowledge` | `DataEnvelope[PayRunEmployeeRead]` | 200_OK |
| GET | `/payroll/statutory-rates` | `list_statutory_rates` (754) | perm | `PAYROLL.STATUTORY_MANAGE` | — | `ListEnvelope[StatutoryRateRead]` | 200_OK |
| POST | `/payroll/statutory-rates` | `create_statutory_rate` (765) | perm | `PAYROLL.STATUTORY_MANAGE` | `StatutoryRateCreate` | `DataEnvelope[StatutoryRateRead]` | 201_CREATED |
| PATCH | `/payroll/statutory-rates/{rate_id}` | `update_statutory_rate` (779) | perm | `PAYROLL.STATUTORY_MANAGE` | `StatutoryRateUpdate` | `DataEnvelope[StatutoryRateRead]` | 200_OK |
| POST | `/payroll/statutory-rates/{rate_id}/verify` | `verify_statutory_rate` (800) | perm | `PAYROLL.STATUTORY_MANAGE` | — | `DataEnvelope[StatutoryRateRead]` | 200_OK |
| GET | `/payroll/pay-runs/{run_id}/employees/{employee_id}/payslip` | `get_pay_run_payslip` (826) | perm | `PAYROLL.RUN_VIEW` | — | `DataEnvelope[PayslipRead]` | 200_OK |
| GET | `/payroll/pay-runs/{run_id}/bank-advice` | `download_bank_advice` (834) | perm | `PAYROLL.BANK_ADVICE_DOWNLOAD` | — | `Response` | 200_OK |
| GET | `/me/payslips` | `list_my_payslips` (855) | perm | `PAYROLL.PAYSLIP_VIEW_OWN` | — | `ListEnvelope[PayslipSummaryRead]` | 200_OK |
| GET | `/me/payslips/{run_id}` | `get_my_payslip` (863) | perm | `PAYROLL.PAYSLIP_VIEW_OWN` | — | `DataEnvelope[PayslipRead]` | 200_OK |
| GET | `/payroll/adjustments` | `list_pay_adjustments` (876) | perm | `PAYROLL.RUN_VIEW` | — | `ListEnvelope[PayAdjustmentRead]` | 200_OK |
| POST | `/payroll/adjustments` | `create_pay_adjustment` (898) | perm | `PAYROLL.RUN_PROCESS` | `PayAdjustmentCreate` | `DataEnvelope[PayAdjustmentRead]` | 201_CREATED |
| DELETE | `/payroll/adjustments/{adjustment_id}` | `delete_pay_adjustment` (928) | perm | `PAYROLL.RUN_PROCESS` | — | `None` | 204_NO_CONTENT |

## `modules/platform/email_log_router.py`

| Method | Path | Handler (line) | Auth | Permission | Body model | Returns | Status |
|---|---|---|---|---|---|---|---|
| GET | `/platform/face-comparisons` | `list_comparisons` | platform super admin | — | — | `ListEnvelope[ComparisonRead]` | 200 |
| GET | `/platform/face-comparisons/setup` | `comparison_setup` | platform super admin | — | — | `DataEnvelope[ComparisonSetup]` | 200 |
| GET | `/platform/face-comparisons/summary` | `comparison_summary` | platform super admin | — | — | `DataEnvelope[ComparisonSummary]` | 200 |
| PATCH | `/platform/face-comparisons/{comparison_id}/ground-truth` | `label_comparison` | platform super admin | — | `GroundTruthInput` | `DataEnvelope[ComparisonRead]` | 200 |
| GET | `/platform/emails` | `list_emails` (68) | platform-admin | — | — | `ListEnvelope[EmailLogItem]` | 200 |
| GET | `/platform/emails/{email_id}` | `get_email` (114) | platform-admin | — | — | `DataEnvelope[EmailLogDetail]` | 200 |

## `modules/platform/log_router.py`

| Method | Path | Handler (line) | Auth | Permission | Body model | Returns | Status |
|---|---|---|---|---|---|---|---|
| GET | `/platform/logs/files` | `log_files` (63) | platform-admin | — | — | `DataEnvelope[LogFilesOut]` | 200 |
| GET | `/platform/logs/entries` | `log_entries` (75) | platform-admin | — | — | `DataEnvelope[LogEntriesOut]` | 200 |

## `modules/platform/router.py`

| Method | Path | Handler (line) | Auth | Permission | Body model | Returns | Status |
|---|---|---|---|---|---|---|---|
| POST | `/platform/auth/login` | `login` (70) | public | — | `PlatformLoginRequest` | `DataEnvelope[PlatformTokenData]` | 200_OK |
| POST | `/platform/auth/logout` | `logout` (81) | platform-admin | — | — | `None` | 204_NO_CONTENT |
| GET | `/platform/auth/me` | `me` (86) | platform-admin | — | — | `DataEnvelope[PlatformMe]` | 200 |
| GET | `/platform/dashboard` | `dashboard` (91) | platform-admin | — | — | `DataEnvelope[DashboardData]` | 200 |
| GET | `/platform/companies` | `list_companies` (96) | platform-admin | — | — | `ListEnvelope[CompanyListItem]` | 200 |
| GET | `/platform/companies/{company_id}` | `get_company` (114) | platform-admin | — | — | `DataEnvelope[CompanyDetail]` | 200 |
| POST | `/platform/companies/{company_id}/approve` | `approve_company` (121) | platform-admin | — | `OptionalReasonRequest` | `DataEnvelope[CompanyDetail]` | 200 |
| POST | `/platform/companies/{company_id}/reject` | `reject_company` (135) | platform-admin | — | `ReasonRequest` | `DataEnvelope[CompanyDetail]` | 200 |
| POST | `/platform/companies/{company_id}/suspend` | `suspend_company` (145) | platform-admin | — | `ReasonRequest` | `DataEnvelope[CompanyDetail]` | 200 |
| POST | `/platform/companies/{company_id}/reactivate` | `reactivate_company` (155) | platform-admin | — | `OptionalReasonRequest` | `DataEnvelope[CompanyDetail]` | 200 |
| POST | `/platform/companies/{company_id}/terminate` | `terminate_company` (169) | platform-admin | — | `TerminateRequest` | `DataEnvelope[CompanyDetail]` | 200 |
| PATCH | `/platform/companies/{company_id}/subscription` | `patch_subscription` (188) | platform-admin | — | `SubscriptionPatch` | `DataEnvelope[CompanyDetail]` | 200 |
| POST | `/platform/companies/{company_id}/admin/unlock` | `unlock_admin` (200) | platform-admin | — | — | `DataEnvelope[CompanyDetail]` | 200 |
| GET | `/platform/audit-log` | `audit_log` (208) | platform-admin | — | — | `ListEnvelope[PlatformAuditEntry]` | 200 |
| GET | `/platform/plans` | `list_plans` (226) | platform-admin | — | — | `DataEnvelope[list[PlanItem]]` | 200 |
| POST | `/platform/companies/{company_id}/admin/resend-verification` | `resend_admin_verification` (231) | platform-admin | — | — | `DataEnvelope[CompanyDetail]` | 200 |
| GET | `/platform/admins` | `list_admins` (239) | platform-admin | — | — | `DataEnvelope[list[PlatformAdminItem]]` | 200 |
| POST | `/platform/admins` | `create_admin` (246) | platform-admin | — | `PlatformAdminCreate` | `DataEnvelope[PlatformAdminItem]` | 201_CREATED |
| POST | `/platform/admins/{admin_id}/disable` | `disable_admin` (254) | platform-admin | — | — | `DataEnvelope[PlatformAdminItem]` | 200 |
| POST | `/platform/admins/{admin_id}/enable` | `enable_admin` (262) | platform-admin | — | — | `DataEnvelope[PlatformAdminItem]` | 200 |
| POST | `/platform/admins/{admin_id}/reset-password` | `reset_admin_password` (270) | platform-admin | — | `PlatformAdminPasswordReset` | `DataEnvelope[PlatformAdminItem]` | 200 |
## Reading a schema (how to go from a row to the exact fields)

1. Find the *Body model* (e.g. `LoginRequest`) → open `apps/api/src/hrms/modules/<module>/schemas.py`.
2. Pydantic field types, `Field(min_length=…, ge=…)`, `@field_validator` and `@model_validator` define the **validation rules**; a violation yields HTTP 422 with `error.code = VALIDATION_ERROR` and per-field `details`.
3. The *Returns* column is the FastAPI response annotation. `DataEnvelope[T]` ⇒ `{"data": T, "meta": {...}}`; `ListEnvelope[T]` ⇒ `{"data": [T…], "pagination": {...}, "meta": {...}}` (`hrms/shared/pagination.py`, web `lib/api/types.ts`).
4. Errors always use `{"error": {"code","message","details","request_id","reference?"}}` (doc 13).
5. Mutations that can be retried by a client require the `Idempotency-Key` header (leave applications/adjustments/encashments per web client comments); optimistic concurrency uses `If-Match` (`shared/if_match.py`; payroll settings `_IfMatch`).

## Adding a new endpoint

See doc 18 §3 — router → schema → service → repository → permission → test → contract fixture.

## Known gaps in this reference
* Per-endpoint request/response *field lists*, validation rules and example payloads are **not** reproduced here (≈430 endpoints); they live in the schema classes named above. Doc 04 traces three endpoints fully. A hand-written per-endpoint chapter is a follow-up item (doc 99).
* Router-level `dependencies=[...]` passed to `APIRouter(...)` would not appear in the *Auth* column. A search found `APIRouter(` calls with only `prefix`/`tags` in the files inspected (`platform/*`, `platform/face_comparison_router.py`); other routers were not individually re-checked ❓.
* Related frontend calls: search `apps/web/src/lib/<domain>/` and `apps/mobile/lib/features/<domain>/data/` for the path string.
