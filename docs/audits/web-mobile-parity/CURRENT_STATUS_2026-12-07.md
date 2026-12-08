# Web and mobile parity: current status

Date: 7 Dec 2026. Documentation refresh only. No application code, schema, branch or deployment was changed.

## Repository state verified

| Item | Value |
|---|---|
| Branch | `test` |
| `HEAD`, `origin/test` | `76628d4` (level) |
| `origin/main` | 48 commits behind `test` (`git log origin/main..test`) |
| Apps | `apps/web` (Next.js), `apps/mobile` (Flutter), `apps/api` (FastAPI) |
| Working tree | Only documentation changes, plus one unrelated untracked file (`docs/deployment/VPS_TESTING_RELEASE_AUDIT_AND_PLAN.md`) that is not part of this work |

## Status vocabulary

- **Committed**: in a commit on `test` / `origin/test`.
- **Released**: in `origin/main`. Merging to `main` does not deploy anything.
- **Unit tested**: automated tests passed locally on 7 Dec. This is not API, browser or device evidence.
- **Verified against a running API / on a device**: not done for anything in this document.

## Feature status

| Feature | Commit | Committed | Unit tested | Running API | Device | Released to `main` |
|---|---|---|---|---|---|---|
| Assigned branches picker, web and mobile | `7d426f9` (26 Nov) | Yes | Yes | No | No | No |
| Monthly attendance statement, mobile | `9bdd58a` (26 Nov) | Yes | Yes | No | No | No |
| Pattern alerts, mobile | `fac7130` (26 Nov) | Yes | Yes | No | No | No |
| Register and report exports, mobile | `0d2fdd5` (26 Nov) | Yes | Yes | No | No | No |
| Attendance population filters, filter-aware export, late-band and weekday drill-downs, company login code on company profile, mobile | `968ba58` (7 Dec) | Yes | Yes (`attendance_filters_test`, `attendance_drilldown_test`, `company_profile_test`) | No | No | No |
| Shift hour fields on `ShiftRead`, weekly-schedule and draft-concurrency changes, API | `074cf1f` (7 Dec) | Yes | API tests not re-run | No | No | No |
| Shift label and pick-lists, web | `620d1e6` (7 Dec) | Yes | Yes (web suite) | No | n/a | No |
| Shift contract fixtures, mobile | `1e26ec7` (7 Dec) | Yes (fixtures only) | Yes | No | No | No |
| Automation Centre, API and web | `ec340fd`, `dfb84c5`, `d01a9ef`, `0be4b48` | Yes | Web suite passed. API tests not re-run | No | n/a | No |

Earlier documents describe the 26 to 29 Nov work as uncommitted. That is out of date. It is committed but unreleased.

## Open gaps

Each gap below is a missing screen. The API already exists in every case, so none is a backend deficiency.

| # | Gap | Where it exists | Not implemented on |
|---|---|---|---|
| 1 | Automation Centre management screens (rules, templates, dry-run, run history, retry) | Web `apps/web/src/app/app/automation/`, API `modules/automation` | Mobile. Notification links from automation already route on mobile |
| 2 | Shift-hour labels in pick-lists | Web `lib/shift/label.ts`, API `ShiftRead` fields | Mobile. It has contract fixtures but no label code |
| 3 | Attendance digest settings (`GET`/`PUT /attendance/digest-settings`) | Web `attendance-digests`, API | Mobile |
| 4 | Employee bulk import (`/employee-imports`: template, reference data, upload, status, row errors) | API only | Neither web nor mobile |

## Intentional differences

- **Web only:** `/platform/*` console, settings guide, first-login welcome dialog, company dashboard growth chart, birthdays and department headcount table. See `INTENTIONAL_PLATFORM_DIFFERENCES.md`.
- **Mobile only:** face punch with liveness, GPS punch, push notifications, single Approvals inbox. See `MOBILE_SPECIFIC_CAPABILITIES.md`.

## Automated checks run 7 Dec

| Check | Web | Mobile |
|---|---|---|
| Type check / `flutter analyze` | Clean | No issues |
| Unit tests | 1,350 passed (182 files) | 1,512 passed, 2 skipped |

## Not verified (limitations)

- **No physical-device verification** has been done for any mobile feature.
- **No browser end-to-end verification** was performed as part of this audit.
- **API tests were not re-run.**
- **Nothing was verified against a running API.**
- **Weekly-schedule response compatibility with mobile is not conclusively verified.** Mobile has `weekly_schedule_screen.dart` and `weekly_schedule.dart`, and `074cf1f` changed the API response. The two were not compared.
- **Shift-field availability in the actual mobile environment is not verified.** Committed does not mean deployed.
- **The automatic API-route comparison was unreliable** (it missed the Automation Centre and flagged false positives) and was not used as evidence. Gaps were confirmed by searching code and reading git history.
- **Visual and UX parity was not comprehensively assessed.** Only feature presence was compared.
- Behaviour inside screens that exist on both sides was not compared beyond the searches described.

Source code existing does not make an item verified.

## Discrepancies found

- 29 Nov docs said shift and Phase 1 work was uncommitted. It is committed.
- The 26 Nov audit described assigned branches, statement, pattern alerts and export as closed. They are closed in code on `test` only, and are not on `main`.
- The 29 Nov docs predate the Automation Centre, so they did not list it.
- Not a discrepancy, but a limit: the 29 Nov roadmap treats the shift label as blocked on uncommitted API code. That blocker is gone. It now depends on deployment, which is unknown.

## Suggested order

1. Device and running-API QA of the committed mobile features.
2. Confirm the shift fields are deployed, then port the shift label to mobile.
3. Decide whether Automation Centre and digest settings come to mobile or stay web-only, and record it in `INTENTIONAL_PLATFORM_DIFFERENCES.md`.
4. Decide on a bulk import screen.
