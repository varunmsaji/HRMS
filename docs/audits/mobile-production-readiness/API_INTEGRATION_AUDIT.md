# API integration audit

## 1. Client contract (`apps/mobile/lib/core/api/api_client.dart`)

| Aspect | Implementation | Assessment |
|---|---|---|
| Base URL | `--dart-define=API_BASE_URL`, default `http://localhost:8000`, path `/v1` | No release guard (MOB-001) |
| Auth headers | `Authorization: Bearer`, `X-Company-Id` from the stored session, `X-Request-Id` per call | Matches web |
| Envelope | `{data, meta}`. Lists via `ListEnvelope` with `pagination`. Errors as `{error: {code, message, details, request_id, reference}}` | Matches the API |
| Gateway errors | 502/503/504 without an envelope → `SERVICE_UNAVAILABLE` | OK |
| Timeouts | connect 10 s, receive 30 s, send 60 s; transfers 120 s | OK. Nothing retries automatically |
| 401 handling | Single-flight refresh, then replay. Three outcomes: refreshed, rejected (sign out) or unknown (keep the session) | OK, except for downloads (MOB-002) |
| Concurrency | `If-Match: version` on decisions and versioned resources (`if_match_headers_test.dart`) | OK |
| Idempotency | Header `Idempotency-Key` for leave and payroll adjustments. Body or form field `idempotency_key` for punches and day entries. Format `idem_<µs>_<hex>_<hex>` fits the API's 16–64 `[A-Za-z0-9_-]` pattern | OK. In memory only (MOB-008). Inconsistent 5xx rule (MOB-009) |
| Non-JSON success body | `payload as Map` would throw `TypeError`, not `ApiError` | Low risk. Shown as the generic error |

## 2. Contract verification in place

- **Contract fixtures:** `apps/mobile/tool/export_contract_fixtures.py` generates sparse and full JSON samples from the API's Pydantic schemas. CI (`.github/workflows/ci.yml:70-77`) fails when they drift.
- **Fixture test:** `contract_fixtures_test.dart` parses them through the mobile models.
- **Coverage today:** 679 fixtures across these modules:

  | Module | Fixtures |
  |---|---|
  | attendance | 192 |
  | organisation | 158 |
  | payroll | 106 |
  | leave | 70 |
  | employee | 62 |
  | onboarding | 46 |
  | identity | 24 |
  | account_invite | 14 |
  | employee_import | 6 |

- **Not covered by fixtures:**

  | Response | Mobile parser | Assessment |
  |---|---|---|
  | `NotificationRead` | `AppNotification.fromJson` | Compatible by reading: `title`, `body`, `type`, `is_read`, `created_at` are non-null in the schema |
  | `WeeklySchedule` and nested models in `schedule_service.py` | `weekly_schedule.dart` | Tolerant parser. MOB-023 |
  | `/client-errors` request | n/a | n/a |
  | Push device registration | n/a | n/a |
  | Leave and regularization decision-centre payloads | `leave_decision_center.dart`, `regularization_decision_center.dart` | No fixture found. Covered only by hand-written widget-test JSON (`decision_centers_test.dart`) |

- **Live contract test:** `test/live/live_contract_test.dart` drives real repositories against a running API. GET only, and it refuses port 8000. It was **not run**: that needs an isolated API and test credentials.

## 3. Notification links

Every `action_url` the API builds was compared with mobile routes (`app_router.dart`, `mobileRouteFor`):

| API source | `action_url` | Mobile route |
|---|---|---|
| `notification/approvals.py` | `/app/leave-applications/{id}`, `/app/regularizations/{id}`, `/app/overtime/{id}` | Item routes ✔ |
| `automation/catalogue.py:524` | `{flow.path}/{id}` (same three) | ✔ |
| `automation/catalogue.py:224,233,373` | `/app/regularizations`, `/app/attendance` | ✔ |
| `automation/catalogue.py:678` | `/app/employees/{id}` | Opens the list (MOB-017) |
| `notification/types.py` | `/app/attendance/face-setup`, `/app/attendance`, `/app/me/payslips[/{run}]`, `/app/onboarding[/{id}]` | ✔ |
| `notification/types.py` | `/app/rosters/schedule` | Alias to `/app/shift-swaps` ✔ |
| `leave/reconciliation.py` | `/app/leave-applications` | ✔ |
| `organisation/setup_checklist.py` | `/app/shifts`, `/app/work-calendars/setup`, `/app/*-policies/new`, `/app/employees`, `/app/leave-types`, `/app/branches` | `appPath` strips `/new` and `/setup` ✔. `/app/work-calendars/setup` becomes the list, while the setup route also exists |

There is no `errorBuilder` for anything outside this table (MOB-014).

## 4. Recent API changes since the last parity audit

| Change | Mobile impact | Status |
|---|---|---|
| Attendance filters and exports, statement, pattern alerts, late band and weekday drill-downs, company login code (`968ba58`, `446cac7`) | Mobile models covered by fixtures and tests (`attendance_filters_test`, `attendance_drilldown_test`, `company_profile_test`) | Compatible by test. The download path is defective (MOB-002) |
| Shift-hour fields `current_start_time` and others on `ShiftRead` (`074cf1f`, fixtures in `1e26ec7`) | Fixtures parse. Mobile does not display them (MOB-021) | Compatible |
| Weekly schedule logic (`074cf1f`) | No schema change | MOB-023 |
| Shift draft concurrency (`074cf1f`) | Mobile shift edits send `If-Match`. Whether drafts follow the new rule was not traced | Not verified |
| Automation Centre notification links (`d01a9ef`) | Routes resolve (section 3) | OK |
| Approval stages (`MANAGER_THEN_HR`, three-level leave) | The inbox ignores the stage | MOB-005 |

## 5. Business-logic placement

- Mobile does not recompute attendance status, late minutes, overtime, leave balances or pay.
- It displays server values, and attendance times are shown in the company zone (`core/time.dart`).
- Client-side figures are limited to:
  - month-card counts of returned statuses;
  - "worked so far" on Home, from punch instants (`employee_home_screen.dart:756`).
  - `metrics_parity_test.dart` covers both.
- Date-only defaults in date pickers use the device date (`DateTime.now()`, about 20 call sites). Business-today uses the company zone.

## 6. What remains unverified

- Any response from a deployed API, including whether the 7 Dec shift fields are deployed.
- Pagination beyond page 1 on long lists. The inbox reads page 1 only (MOB-015).
- Timezone behaviour for a non-IST company or a device not on IST. Logic exists; nothing was tested on a device.
- Error codes returned for a revoked membership (H9 in `USER_FLOW_AUDIT.md`).
