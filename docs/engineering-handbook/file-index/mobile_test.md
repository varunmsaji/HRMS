# 21k — File Index: Mobile `test` and `tool`



_Generated from source by AST/regex extraction. 'Purpose' is the first sentence of the file's own module docstring (Python), leading/first-export doc comment (TS), or doc comment on the first class (Dart) — not an interpretation; `—` means none was found. 'Defines' lists top-level names._


## `test/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `active_liveness_flow_test.dart` | 341 | — | `_Ui`, `_Repo` |
| `active_liveness_test.dart` | 432 | Feeds frames 100 ms apart starting at [from]; | `_Feeder` |
| `approvals_test.dart` | 136 | — | — |
| `assignment_change_test.dart` | 66 | — | `_Opener` |
| `attendance_calendar_test.dart` | 306 | — | `_PagedDays` |
| `attendance_day_corrections_test.dart` | 135 | — | `_Repo` |
| `attendance_day_timeline_test.dart` | 133 | — | `_Repo`, `_Employees` |
| `attendance_export_test.dart` | 100 | — | `_Repo` |
| `attendance_history_test.dart` | 273 | Serves `items` in pages of the requested `per_page`, with real pagination metadata. | `_PagedClient`, `_Repo` |
| `attendance_insights_test.dart` | 277 | — | `_Repo` |
| `attendance_mismatch_screens_test.dart` | 287 | — | `_Repo` |
| `attendance_mismatch_test.dart` | 71 | — | — |
| `attendance_month_and_day_test.dart` | 329 | — | `_Repo` |
| `attendance_periods_test.dart` | 254 | — | — |
| `attendance_pulse_test.dart` | 384 | Serves `/employees/directory/rows` (a list, which the base fake cannot) for e1 → Sales, e2 → Ops. | `_Api`, `_Repo` |
| `attendance_reports_test.dart` | 202 | — | — |
| `attendance_screens_test.dart` | 524 | — | `_FakeAttendance`, `_FakeFaceRepo` |
| `attendance_self_mandatory_face_test.dart` | 104 | — | `_Repo` |
| `attendance_sticky_bar_test.dart` | 148 | — | `_Repo` |
| `attendance_summary_test.dart` | 37 | — | — |
| `calendar_change_review_test.dart` | 225 | — | — |
| `calendar_views_test.dart` | 207 | Records every GET (with its query) and serves `/days` per requested range. | `_Api` |
| `company_dashboard_test.dart` | 248 | — | `_Repo`, `_FailingRepo` |
| `company_profile_test.dart` | 101 | — | — |
| `company_read_only_banner_test.dart` | 27 | — | — |
| `contract_fixtures_test.dart` | 551 | — | — |
| `correction_form_choices_test.dart` | 144 | — | — |
| `correction_prefill_test.dart` | 46 | — | — |
| `csv_export_test.dart` | 18 | — | — |
| `day_display_test.dart` | 61 | — | — |
| `day_explanation_test.dart` | 33 | — | — |
| `day_timeline_test.dart` | 85 | — | — |
| `decision_centers_test.dart` | 393 | Records the query the panel asks for (the base fake drops it). | `_Api` |
| `deep_link_test.dart` | 35 | — | — |
| `employee_analytics_test.dart` | 150 | — | — |
| `employee_attendance_profile_test.dart` | 208 | — | `_Repo` |
| `employee_components_golden_test.dart` | 88 | — | — |
| `employee_home_test.dart` | 517 | — | `_Repo` |
| `employee_insights_test.dart` | 135 | — | `_FakeAttendance` |
| `employee_overview_test.dart` | 265 | — | `_FakeEmployees`, `_FakeLeave` |
| `employee_record_actions_test.dart` | 293 | The API's real refusal for a manager change with pending requests: | `_ManagerChangeApi` |
| `employee_record_sections_test.dart` | 21 | — | — |
| `employee_status_contrast_test.dart` | 60 | — | — |
| `employee_widgets_test.dart` | 227 | — | — |
| `employees_screen_test.dart` | 295 | A server that filters by `q` and serves two pages: | `_DirectoryApi` |
| `face_enrollment_policy_test.dart` | 101 | Serves the setting and answers a PUT with what was sent, like the API. | `_Api` |
| `face_framing_test.dart` | 30 | — | — |
| `face_liveness_capture_test.dart` | 136 | Answers the two face-punch calls from canned envelopes, recording what was sent. | `_RecordingClient` |
| `face_pose_tracker_test.dart` | 87 | — | — |
| `face_punch_card_test.dart` | 338 | A capture stand-in: records the challenge it was given, answers with [outcome]. | `_Punch`, `_FakeRepository`, `_FakeCapture` |
| `face_punch_result_test.dart` | 23 | — | — |
| `face_setup_card_test.dart` | 84 | — | `_Repo` |
| `form_inputs_test.dart` | 92 | — | — |
| `form_spec_test.dart` | 129 | — | — |
| `geofences_screen_test.dart` | 247 | — | `_Gateway` |
| `home_stats_test.dart` | 67 | — | — |
| `if_match_headers_test.dart` | 72 | Records the path and `ifMatch` of every write. | `_RecordingClient` |
| `leave_applications_test.dart` | 307 | — | `_FakeLeave` |
| `leave_apply_test.dart` | 109 | — | `_Leave` |
| `leave_balances_picker_test.dart` | 86 | Two pages of employees; | `_PagedApi` |
| `leave_decimal_parsing_test.dart` | 41 | — | — |
| `list_filter_test.dart` | 147 | — | — |
| `location_capture_test.dart` | 193 | — | `FakeGateway` |
| `location_dialog_chrome_test.dart` | 217 | T1-10: every location failure through the real Attendance screen, in the employee dialog chrome. | `_Repo` |
| `login_test.dart` | 115 | — | `_Prefs`, `_Auth` |
| `mark_attendance_test.dart` | 158 | — | — |
| `metrics_parity_test.dart` | 61 | — | — |
| `month_payroll_test.dart` | 57 | — | — |
| `my_calendar_test.dart` | 204 | Records the query the screen asks for (the base fake drops it). | `_CalendarApi` |
| `notification_popup_test.dart` | 189 | — | `_Repo` |
| `notifications_test.dart` | 314 | — | `_Repo`, `_AttRepo` |
| `onboarding_actions_test.dart` | 328 | — | `_Repo` |
| `onboarding_case_detail_screen_test.dart` | 200 | — | `_FakeRepo`, `_FakeEmployees` |
| `onboarding_form_spec_test.dart` | 75 | — | — |
| `outside_shift_window_test.dart` | 62 | — | — |
| `pay_effect_test.dart` | 22 | — | — |
| `pay_runs_screen_test.dart` | 55 | — | — |
| `payroll_config_test.dart` | 306 | — | — |
| `payroll_test.dart` | 227 | — | `_FakePayroll`, `_FakeOrg` |
| `permission_matrix_test.dart` | 165 | — | — |
| `policy_assignments_test.dart` | 212 | — | — |
| `policy_followers_test.dart` | 222 | — | — |
| `policy_resolution_and_users_test.dart` | 125 | — | — |
| `policy_setup_test.dart` | 236 | — | — |
| `public_onboarding_screen_test.dart` | 81 | — | `_FakeRepo` |
| `punch_characterization_test.dart` | 199 | T1-03 characterization: | `_Repo` |
| `punch_controller_test.dart` | 244 | T1-03: the controller on its own, as Attendance and Home will both use it. | `_Ui`, `_Repo` |
| `punch_location_flow_test.dart` | 326 | Records what the screen sends and lets a test script the server's answers. | `_Repo`, `_SlowGateway` |
| `punch_warning_test.dart` | 42 | — | — |
| `push_registration_test.dart` | 120 | — | `_FakePush`, `_FakeRepo` |
| `pushed_route_theme_test.dart` | 84 | Detail routes are pushed with `Navigator.push`, above the per-route [EmployeeThemeScope]. | `_Opener` |
| `request_screens_test.dart` | 344 | — | — |
| `resource_screens_test.dart` | 234 | — | — |
| `roster_view_switcher_test.dart` | 56 | — | — |
| `roster_views_test.dart` | 441 | Records each entry returned for a page, and pages through them as the server does. | `_PagedRosters`, `_EmptyRosters` |
| `rosters_test.dart` | 189 | — | — |
| `router_navigation_test.dart` | 365 | — | `_AttendanceRepo` |
| `salary_setup_screen_test.dart` | 246 | Fails only the create POST: | `_CreateFails` |
| `screens_golden_test.dart` | 408 | — | `_Repo`, `EmployeeSectionHeaderPad`, `_DialogHost`, `_NoopCapture`, `_NoGateway` |
| `set_policies_test.dart` | 279 | Answers coverage per `scope_type` and records each coverage URL asked for. | `_ScopedCoverage` |
| `settings_hub_test.dart` | 153 | — | `_Auth` |
| `setup_and_bulk_assign_test.dart` | 135 | — | — |
| `shell_navigation_test.dart` | 140 | — | — |
| `shell_tabs_test.dart` | 34 | — | — |
| `shift_delete_test.dart` | 155 | — | — |
| `spec_form_sections_test.dart` | 131 | — | — |
| `surface_and_permissions_test.dart` | 42 | — | — |
| `team_attendance_quick_chips_test.dart` | 159 | — | `_Repo` |
| `theme_isolation_test.dart` | 139 | — | — |
| `time_test.dart` | 52 | — | — |
| `today_panel_and_check_in_test.dart` | 157 | — | — |
| `today_state_test.dart` | 181 | — | — |
| `versioned_resources_test.dart` | 147 | — | — |
| `weekly_schedule_test.dart` | 184 | Records the full path of each GET (the fake drops the query) and forwards to [inner]. | `_SpyApi` |
| `wfh_hidden_test.dart` | 11 | — | — |
| `work_calendar_setup_test.dart` | 232 | Serves the setup status, switching to CONFIGURED once a confirm succeeds. | `_Api` |
| `yuv420_to_nv21_test.dart` | 31 | — | — |

## `test/core/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `api_error_handling_test.dart` | 291 | Answers every request from [handler], recording what was sent. | `_StubAdapter` |
| `error_exposure_guard_test.dart` | 168 | CI guard: a raw error must not reach a user-facing surface, and a failure must not vanish. | `Finding`, `Allowed` |
| `error_screens_test.dart` | 136 | — | `_Crashes` |
| `punch_idempotency_test.dart` | 79 | Records the body of every POST and the form fields of every multipart POST. | `_RecordingClient` |
| `punch_location_payload_test.dart` | 115 | — | `_RecordingClient` |
| `token_refresh_test.dart` | 167 | Answers every request from [handler], recording the paths that were hit. | `_StubAdapter` |

## `test/device/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `device_check_main.dart` | 181 | — | `_Gateway`, `_Repo` |

## `test/live/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `live_contract_test.dart` | 195 | — | — |

## `test/support/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `fake_api_client.dart` | 60 | A scripted [ApiClient]: | `FakeApiClient` |
| `fake_auth.dart` | 28 | — | `_FakeAuthController` |
| `test_themes.dart` | 29 | — | — |
| `theme_fingerprint.dart` | 9 | — | — |
| `totals_fixture.dart` | 50 | — | — |

## `tool/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `export_contract_fixtures.py` | 118 | — | — |

**Totals for this document:** 131 files, 22,178 lines.