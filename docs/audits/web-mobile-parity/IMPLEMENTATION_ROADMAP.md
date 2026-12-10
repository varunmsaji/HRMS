# Implementation roadmap

> **Updated 7 Dec 2026.** Phase 1 is committed (`968ba58`). Phase 3 is no longer blocked by uncommitted code, because the API fields are committed (`074cf1f`). It still needs confirmation that they are deployed. Automation Centre is a new item. See `CURRENT_STATUS_2026-12-07.md`.

Audit date: 29 Nov 2026. No implementation in this change. Estimates assume one engineer who already works in this repository, and they exclude device QA, review, and release. They are ranges from the size of the screens that were read, not a measured velocity.

## Priority check

The suggested order holds, with two corrections from the code:

- Legal entity is not part of attendance filter parity. The web does not send it to summary or export.
- Chart drill-down is not "open Team attendance". Team attendance is one day. Late bands and weekday bars are a multi-day window. The work is a list over days already loaded.
- Shift-hour labels are P2 and **blocked** by uncommitted API work. Do not schedule them on the released schema.
- Bulk import is P2 for a web UI that matches the current API. The validate-then-confirm wizard is a later API project, not part of that UI.
- Unified Approvals on the web stays P3. The business actions already exist on both clients.

## Matrix

| Feature | Priority | Impact | Complexity | Backend | Security | Regression | Tests | Days |
|---|---|---|---|---|---|---|---|---|
| Company login code | P1 | Admins cannot hand employees the sign-in code from the phone | Low. Field is already in the profile JSON | None | Low. Identifier, already gated by `ORG.COMPANY.MANAGE`. Do not log or cache it separately | Edit patch must not start sending `login_code` | Widget test, patch body | 1 |
| Attendance filters | P1 | HR on a phone cannot look at one department or shift | Medium. Sheet, four selects, three reloads | None. Query params exist | Medium if the export is forgotten. Scope stays on the server | Summary cards and the day list use different department meanings on the web. Copy both | Query-string unit tests, screen test | 4 |
| Filter-aware export | P1 | A file that ignores the filter is the wrong population | Low, once the filter state exists | None. Same muster and report routes, synchronous, audited | High if the file is filtered only in Dart | PDF 62-day and 366-day limits already exist on both clients | Path test with `department_id` | 1 |
| Chart drill-down | P1 | Late bands and weekday bars are not explorable | Medium. New list, port of `inLateBand` | None | Low. List is a subset of days the caller already received | Must not replace KPI navigation to Team attendance | Parity fixture against web `LATE_BANDS` | 2.5 |
| Digest settings | P2 | Rare admin switch | Low | None. `GET`/`PUT`, `ATTENDANCE.POLICY_MANAGE`, audit already | Low | Do not add a local scheduler | Widget test of the PUT body and `deployment_enabled` | 1.5 |
| Shift-hour labels | P2, blocked | Pick-lists do not say when the shift is | Low after the API ships | Uncommitted `ShiftRead` fields. Not on `2cc4790` | Low. Read-only fields | Choice value must stay the shift id. Do not touch the draft-lock diff | Port of `label.test.ts` | 1 after release |
| Bulk import UI | P2, web only | API feature nobody can use | Medium for upload-and-poll. High if preview and history are added | Phase 1: none. History and dry-run: new routes, no migration if batches are already stored | High. Pay and contact data, partial commits, second upload can duplicate people | Branch-restricted users must stay refused | Web tests with a mocked client. API tests already exist and were not re-run here | 5 to 8, plus 4 to 6 if preview and list are approved |
| Web Approvals inbox | P3 | Navigation only. Approve already works on each web page | Medium | None if it calls the existing lists | Must use each queue's own permission and scope | Must not add a second approve call | Page test per queue visibility | 3 to 5 |

## What kind of change each item is

| Feature | Web | Flutter | API | Database | Blocked |
|---|---|---|---|---|---|
| Login code | No | Yes | No | No | No |
| Filters, export, drills | No | Yes | No | No | No |
| Digest screen | No | Yes | No | No | No |
| Shift labels | Already in the working tree | Yes, later | Already in the working tree | No | Yes, until that tree is committed and deployed |
| Bulk import phase 1 | Yes | No | No | No | No |
| Bulk import preview and history | Yes, later | No | Yes | No, unless a new column is wanted for an idempotency key | Product decision |
| Web Approvals | Yes | No | No | No | No |
| Settings guide, welcome dialog, dashboard extras, platform console | Leave them | Do not add | No | No | Not scheduled |

## Suggested sequence

**Phase 1 (Flutter, about 8 to 9 days).** Login code, then filters, then export query (same change set as filters if the same person is in the file), then the drill list. Ship together so export cannot lag behind the sheet.

**Phase 2 (Flutter, about 1.5 days).** Digest screen and menu entry. Independent of phase 1.

**Phase 3 (blocked).** After the shift `ShiftRead` fields are on the deployed API, port `shiftOptionLabel`. Do not edit `schedule_service.py`, `organisation/service.py`, or the web label files as part of the mobile task. They are someone else's uncommitted work.

**Phase 4 (web, 5 to 8 days).** Import page: template, reference data, upload, poll, errors. Copy the formula-safe CSV helper. No phone page.

**Not in this roadmap unless asked:** platform console on mobile, growth chart on mobile, a dry-run import, a web Approvals inbox.

## Working tree to leave alone

Modified and untracked files at the start of this audit include the shift API and web label work, shift tests, seed SQL, and large untracked doc trees (`docs/engineering-handbook/`, `docs/tutorila/`, `docs/infrastructure/`, `docs/audits/SHIFT_*.md`). This roadmap adds only `docs/audits/web-mobile-parity/`. It does not stage or revert anything else.

## Phase 1 status (29 Nov 2026)

Implemented in Flutter and covered by automated tests, not yet tried on a device: login code, attendance filters, filter-aware exports, late-band and weekday drill-downs. Details, files and tests: `PHASE_1_IMPLEMENTATION_STATUS.md`. Phases 2 to 4 not started.
