# Web and mobile parity: work report

Period: 8 to 14 Dec 2026. Repository: `/media/varun/varun31/work/staff-spectrum/HRMS`, branch `test`.

## 1. Summary

| Item | Status |
|---|---|
| Audit: is mobile up to date with web? | Done. Mostly, not fully |
| Report `PARITY_AUDIT_2026-12-09.md` | Written, not committed |
| Fix: mobile cannot publish a second version | Done in code and tests, not committed, not tried on a device |
| Weekly-off pattern impact preview on mobile | Not started |
| Mobile release blockers (8 Dec audit) | Not started |
| "Approve the admin login link for the hosted one" | Waiting for clarification |

## 2. The audit

### Method

1. Read the existing parity documents in `docs/audits/web-mobile-parity/`. The 7 Dec status was out of date after the merge to `main`.
2. Generated the API's operation list from the FastAPI app: 436 operations.
3. Matched every operation against the API paths called in `apps/web/src` and `apps/mobile/lib`.
4. Compared request fields, response fields, permissions, enum values, routes and menus between the apps.
5. Read the code behind every difference. Paths built at run time gave false gaps (employee compensation, bank and statutory records, pay run actions, calendar resolution). These were dropped.
6. Ran `flutter analyze` and the full mobile test suite.

Not done: no live API, no browser, no device, no visual comparison. Screens present on both sides were not compared control by control.

### Findings

**Broken on mobile**

- A new version of a shift, or of an attendance, overtime, correction or leave policy, could not be published once a version was live. See section 3.

**Safety step missing on mobile**

- Weekly-off pattern edits save directly. Web shows the change-impact preview first (`WEEKLY_OFF_PATTERN_UPDATE`). Holiday, exception and calendar edits do show the preview on mobile.

**On web, not on mobile**

| Feature | Size |
|---|---|
| Automation Centre (rules, templates, dry run, history, retry) | Large |
| Settings guide and per-module settings pages | Medium |
| Attendance email (digest) settings | Small |
| Shift hours in shift pick-lists | Small |
| Policy list status (draft pending, live from, assigned to) | Small |
| Auto-close, half-day boundary, min/max scheduled minutes on policy and shift forms | Small. No data loss: mobile drafts start from the server's copy and save changed fields only |
| Pay run pre-disbursal checklist | Small |
| Role summary on the public onboarding page | Small |
| Dashboard growth chart, birthdays, department headcount | Intentional |
| Platform console `/platform/*` | Intentional |
| New list and detail layouts for company profile, branches, departments, designations, grades | Visual |

**On mobile, not on web:** face punch with liveness check, location-checked punch, push notifications, single approvals inbox, manual leave balance adjustment, subscription details on the dashboard.

**In the API, with no screen on either app:** employee bulk import, break start and end and break overrides, orphaned punch review, leave reconciliation, reassigning a leave approver, bulk roster creation.

**Release readiness (separate):** `docs/audits/mobile-production-readiness/` (8 Dec) rates mobile not ready: release signing and API address (MOB-001), downloads saving error bodies as files (MOB-002), profile load failure at start-up (MOB-003), iOS build setup (MOB-004). Not re-checked here.

## 3. The publish fix

### Cause

Publishing a draft closes the live version and opens the new one. The API checks two row versions to stop people overwriting each other:

| Row | Sent as |
|---|---|
| The draft | `If-Match` header |
| The live version being closed | `expected_previous_version` in the body |

When a version is live and `expected_previous_version` is missing, the API refuses (`POLICY_VERSION_PREVIOUS_VERSION_REQUIRED`, `SHIFT_VERSION_PREVIOUS_VERSION_REQUIRED`, `LEAVE_POLICY_VERSION_PREVIOUS_VERSION_REQUIRED`). Web sent it. Mobile did not, since `fa22c96` (3 Oct 2026). Mobile could create a shift or policy once, but never change it.

The mobile test asserted the incomplete body, so the suite passed with the bug in place.

### Change

| File | Change |
|---|---|
| `apps/mobile/lib/core/resource/versions_section.dart` | Publish sends `expected_previous_version`, the live version's row `version`, when a version is live |
| `apps/mobile/lib/features/attendance/data/policy_repository.dart` | `publishVersion` takes an optional `expectedPreviousVersion`. No caller today |
| `apps/mobile/test/versioned_resources_test.dart` | The publish test expects the field. A new test checks that a first publish omits it |

Mobile's "live" rule (`PUBLISHED`, no `effective_to`) matches the API repositories. The value matches what web sends. Salary structures publish through a different request and were not affected.

### Checks

| Check | Result |
|---|---|
| `flutter analyze` | No issues |
| `flutter test` | 1,665 passed, 2 skipped |
| Live API or device | Not done |

### Open risks

1. Not proven end to end. Next step: publish a second version from the app against a running API.
2. Shifts and leave policies share the code but have no publish test of their own.
3. When another admin publishes first, the API now correctly refuses. The wording of that error on mobile was not checked.

## 4. State of the working tree (14 Dec)

- My uncommitted files: the three above, plus `PARITY_AUDIT_2026-12-09.md` and this report.
- **Other uncommitted mobile work, not mine:** a late-day penalty setting (`late_penalty_mode`, `late_penalty_type`, `late_penalty_amount_minor`) in `attendance_setup_configs.dart` and `policy_resources.dart`, and regenerated contract fixtures in `apps/mobile/test/fixtures/contract/`. It should be committed separately from the publish fix.
- New commits on `test` since the audit: `e98d87e`, `325f11a`, `ffd1b22` (web timezone label, roster coverage page, shift pickers). They were not reviewed for parity.

## 5. Notes

- The disk's mount name keeps changing (`varun29`, `varun30`, `varun31`). The session folder `/media/varun/varun28/...` is an empty, read-only leftover. Open sessions from the `varun31` path.
- Nothing was committed, pushed or deployed.

## 6. Suggested next steps

1. Try a second-version publish on a device or emulator, then commit the three fix files on their own.
2. Add the impact preview to weekly-off pattern edits on mobile.
3. Fix mobile release blockers MOB-001 to MOB-003.
4. Add digest settings and shift-hour labels to mobile.
5. Decide whether Automation Centre and bulk import come to mobile, and record it in `INTENTIONAL_PLATFORM_DIFFERENCES.md`.
