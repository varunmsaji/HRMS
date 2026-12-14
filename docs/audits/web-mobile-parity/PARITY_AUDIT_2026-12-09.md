# Web and mobile parity audit, 9 Dec 2026

## Verdict

**Mostly, but not fully up to date.** Almost every web screen has a mobile counterpart. There is one
functional break on mobile, one missing safety step, and a short list of web features that mobile
does not have.

## What was checked

- Branch `test` at `f1b554a` (2 commits ahead of `origin/test`). `main` is `d82a86e`.
- Mobile code is the same on `main` and `test`.
- The web working tree has uncommitted work on branches, departments, designations and grades.
- The API's 436 operations were matched against the calls in `apps/web/src` and `apps/mobile/lib`.
  Request fields, response fields, permissions and enum values were also compared, and routes and
  menus. The differences reported here were then checked by searching or reading the code.
- Not done: no run against a live API, no browser walkthrough, no phone or emulator, no visual
  comparison. A screen present on both sides was not compared control by control.

## 1. Broken on mobile

### A new version of a shift or policy cannot be published (high)

Affects shifts, attendance policies, overtime policies, correction (regularization) policies and
leave policies.

- The first version publishes. Any later version is refused whenever a published version already
  exists.
- The API requires `expected_previous_version` in that case
  (`apps/api/src/hrms/modules/attendance/service.py`, `organisation/service.py`,
  `leave/service.py`; error codes `*_PREVIOUS_VERSION_REQUIRED`).
- Mobile sends only `publish_reason`
  (`apps/mobile/lib/core/resource/versions_section.dart`, `_publish`).
- Web sends it (`policy-version-publish-dialog.tsx`, `shift-publish-dialog.tsx`,
  `policy-detail-page.tsx`).
- The mobile test `test/versioned_resources_test.dart` asserts the body without the field, so the
  suite passes. The API integration tests assert that a publish without it is refused.
- Evidence is source and tests on both sides. It was not reproduced against a running server.

**Fix:** send the current published version's `version` as `expected_previous_version`, and update
the mobile test. `PolicyRepository.publishVersion` has the same omission but no caller.

## 2. Missing safety step on mobile

Editing a **weekly-off pattern** on web shows the change-impact preview first
(`WEEKLY_OFF_PATTERN_UPDATE`). Mobile saves directly (`weeklyOffPatternResource` in
`org_resources.dart`). Holiday, exception and calendar edits do show the preview on mobile.

## 3. On web, not on mobile

| Feature | Weight | Note |
|---|---|---|
| Automation Centre (rules, templates, dry run, history, retry) | Large | Notifications from automation do open on mobile (per the 7 Dec status) |
| Attendance email (digest) settings | Small | Two switches |
| Shift hours shown in shift pick-lists | Small | The API fields exist |
| Policy list status: draft pending, live from, who it is assigned to | Small | |
| Pay run pre-disbursal checklist | Small | |
| Role summary on the public onboarding page | Small | |
| Dashboard growth chart, birthdays, department headcount | Small | Recorded as intentional |
| Settings guide and per-module settings pages | Medium | |
| Platform console (`/platform/*`) | n/a | Intentional, including the new Admin / Super admin split |
| Newer layouts: company profile (committed), branches, departments, designations, grades (uncommitted) | Visual | Mobile still uses its generic screens |

## 4. On mobile, not on web

- Face punch with liveness check.
- Location-checked punching.
- Push notifications.
- A single Approvals inbox.
- Manual leave balance adjustment (web has no screen that calls `/leave-ledger/adjustments`).
- Subscription details on the dashboard.

## 5. In the API, with no screen on either app

- Employee bulk import.
- Employee break start and end, and break overrides (both apps only read the day's break events).
- Orphaned punches review.
- Leave reconciliation, and reassigning a leave approver.
- Bulk roster creation.

Some of these may be deliberate. Each needs a product decision.

## 6. Release readiness is a separate matter

`docs/audits/mobile-production-readiness/` (8 Dec) rates the app **not ready for production**:
release signing and API address (MOB-001), file downloads saving error bodies as files (MOB-002),
profile load failure at start-up (MOB-003) and the iOS build setup (MOB-004). Those findings were
not re-checked here. That audit does not list the publish failure in section 1.

## Suggested order

1. Fix the version publish.
2. Add the impact preview to weekly-off pattern edits.
3. Fix the release blockers MOB-001 to MOB-003.
4. Add digest settings and shift hour labels.
5. Decide whether Automation Centre belongs on mobile.

## Automated checks

Run on 9 Dec in `apps/mobile`:

- `flutter analyze`: no issues.
- `flutter test`: 1,664 passed, 2 skipped. This does not catch the publish failure, because the
  mobile test expects the incomplete request.
- No change to mobile code since `main` (`d82a86e`).

Web and API tests were not run in this audit.
