# Shift Management — Real-World Usage Audit (27 Nov 2026)

**Status: read-only. No application code, schema, data, config or migration was changed. Nothing staged or committed.**
Audience: product owner and the engineer who will plan the next shift work.

## 0. Phase 0 — current state

| Item | Finding |
|---|---|
| Repo / branch / HEAD | `/media/varun/varun28/work/staff-spectrum/HRMS`, `test`, `87ccdf9` |
| Working tree | One pre-existing modification, `apps/api/scripts/sql/seed_company_mock_notifications.sql`. Untouched. This audit adds only the four new `SHIFT_*` documents in `docs/audits/`. |
| Prior shift audits (not repeated) | `SHIFT_MANAGEMENT_AUDIT_2026-11-15` (SH-xx, engine rules), `SHIFT_REMEDIATION_PLAN`, `SHIFT_CREATION_VALIDATION_AUDIT_2026-11-17` (SC-xx), `SHIFT_LIFECYCLE_PRODUCTION_SAFETY_AUDIT_2026-11-17` (SL-xx), `SHIFT_SCENARIO_MAP` |
| Fixes since those audits | SH-xx engine fixes (commits `ac18929`, `a258370`, `e5f30f8`, `6416420`, 15–16 Nov) and SC-01..04 (`33df696`). **No commit after 17 Nov touches the shift-integrity findings SL-01..SL-14.** `git log --since=2026-11-17` on `schedule_service.py`, `organisation/service.py`, `attendance/schemas.py` and the roster and shift web folders shows only UX navigation, error-reference and unrelated attendance work. No migration after `20261117090000` concerns shifts. |
| What I ran | Existing web shift tests (`vitest`: shifts pages, `lib/shift`, `lib/shift-roster`, `components/shift`, assignment dialog): **13 files, 91 tests, all pass**. I did not run the API suites or a database; the 17 Nov audit already ran 411 API tests plus executed probes, and nothing in those areas changed since. |
| Evidence labels | **[READ]** verified by reading current source at HEAD. **[PRIOR-EXEC]** executed by the 17 Nov audit and not changed since. **[UNVERIFIED]** not established. I did not click through the web app or run the mobile app. |

**What this audit adds.** The earlier audits asked "is each rule correct and safe?". This one asks "does the module work for an HR person and an employee in a real company?" It re-verified the open SL findings against current code, and found five problems the earlier audits did not raise (RW-01..RW-05), mostly where the data model and the screens disagree.

## 1. Architecture (condensed; detail in the 15/17 Nov audits)

- `shift` (identity, name, code, active, `min_staff`) → `shift_version` (DRAFT/PUBLISHED, effective-dated, immutable once published; GiST no-overlap; one open draft) → `shift_break`, `shift_duty_block`.
- A person gets a shift in three ways: **default shift** on `employee_assignment.shift_id` (effective-dated row), **roster row** (`shift_roster`, per employee per date, overrides the default), **swap** (two employees exchange published roster rows).
- Resolution on any date: published roster row, else assignment shift, else none; version chosen by date (`work_schedule.py`). Every calculated `attendance_day` stores the version it used.
- Writes that change attendance queue a recalculation in the same transaction (`recalc.py`). Closed periods refuse shift publish, roster and assignment writes.
- Payroll has no shift reference; it reads the attendance period summary.
- Types: FIXED, FLEXIBLE (web: SPLIT is read-only legacy). Overnight is derived (end earlier than start).
- Not supported by design: assignment by department, team, designation or location; rotation patterns; import.

## 2. Lifecycle walk-through

### 2.1 Create (web: Settings → Attendance → Shifts → Add Shift)
Single dialog with five templates (General 9–6, Morning, Evening, Night, Flexible) plus blank. Name, type, effective-from (defaults to today), start and end, breaks, night and overtime flags, and an "Advanced" fold (timezone, operates on holidays/weekly off). One call, `POST /shifts/setup`, creates and publishes in one transaction. **Assessment: good.** An admin gets a working shift in one screen with sensible defaults, and the names are plain. Overnight needs no flag; the form says so. Name uniqueness and break rules are enforced (SC-01..04).
Small issues: RW-06 (copy and field hints).

### 2.2 Edit
Published versions cannot be edited; a change is a new version with a later effective date. The detail page edits the draft and "Save and publish" together. This cleanly separates *editing a shift definition* from *changing an employee's schedule*, and historical days are protected because each stores its version and closed periods are locked. **Assessment: sound model.** Weak points: the admin cannot see who is affected before publishing (RW-03, SL-08); a breaks-only draft save bypasses the concurrency token (SL-01, still open, verified below); a wrong published version cannot be corrected, only superseded.

### 2.3 Assign
Only per employee: Employee profile → Assignment → "Shift change" with an effective date, or Edit on the Overview. Rules verified in `employee/service.py:2100–2330`: employment must cover the date; closed period refused; the shift must have a published version on that date; shift must belong to the company; a stale `If-Match` returns 409; the database prevents overlapping rows; a change dated before an already-scheduled future row splits the earlier row (SH-13); "No shift" (`clear_shift`) works. Future dating and corrections are therefore handled well. **Gaps:** no bulk or group assignment and no "who is on this shift" view (RW-03, RW-04).

### 2.4 Reassign / scenarios
Covered scenario by scenario in `SHIFT_REAL_WORLD_SCENARIO_MATRIX.md`. In short: next-week reassignment, past-date correction, future-dated change and transfer all behave correctly. A department transfer carries the current shift forward, which is the right default. A temporary change is done with roster rows (one per date); that works but is not obvious (RW-04).

### 2.5 Publish / activate / deactivate
Save and publish are distinct on the API (draft vs published). The web hides the distinction for the common case ("Add & publish", "Save and publish"). Publishing needs a later effective date than the open version, refuses closed periods, and queues recalculation from the effective date. Deactivation is refused while active employees hold the shift as default; it ignores future roster rows and pending swaps, and a draft on an inactive shift can still be published (SL-05, open). The deactivate dialog says only "will no longer be available for new activity" and gives no counts.

## 3. Administrator experience

| Aspect | Verdict | Evidence |
|---|---|---|
| Discoverability | Weak-moderate. Shifts live under Settings → Attendance, not the main nav; rosters are in the main nav. A dashboard quick action "Manage shifts" exists (`quick-actions.tsx:22`). | `nav-items.ts:88,210` |
| Creation | Good (templates, one step) | `shifts/page.tsx` |
| Shift list | Thin: name, code, "Published schedule" vs "No published schedule", draft badge, status. **No timings, no type, no number of employees.** Cannot tell Morning from Evening without opening each one. No search or sort. | `shifts/page.tsx:236–290` |
| Page copy | Misleading: header says "Shift timings, breaks, and grace periods"; grace is on the attendance policy, not the shift (the form comment says so). | `shifts/page.tsx:178` |
| Time entry | Free text "HH:mm" for start/end rather than a time control. [UNVERIFIED] how forgiving the validator is for "9:00". | `shift-version-form.tsx:118–145` |
| Flags | "Night shift" is a manual checkbox while overnight crossing is automatic; the relationship (night allowance vs midnight crossing) is not explained. | `shift-version-form.tsx` |
| Consequence preview | None on publish: the dialog states dates only, not how many employees or already-calculated days will be recalculated. | `shift-publish-dialog.tsx` |
| Assignment UI | Per employee only; dropdown lists shift names only (no times). | `assignment-form.tsx:196–212` |
| Change history | Versions tab lists drafts and past versions; audit log records every event with before/after. | `shifts/[id]/page.tsx`, 17 Nov audit §18 |
| Who works which shift | Only through rosters (Schedule day/week/month/list). Not available for default-shift employees (RW-01). | `schedule_service.py:238–270` |
| Mobile | Shift management, rosters (Coverage/Week/Month/Day/List) and swaps exist on mobile. Not run. | `nav_entries.dart` |

Can an HR administrator understand it without training? **Creating** a shift: yes. **Running** a workforce on it: partly. The two ways of assigning (default shift on the employee, dated roster rows) are never explained in one place, and the screens that show "who is where" use only one of them.

## 4. Employee experience

- **Current shift:** shown on the profile and mobile home via `GET /employee-work-profile/me` (shift name, start, end). On web, today's scheduled times appear on the attendance self-view (`self-view.tsx:130`). Mobile attendance shows "Scheduled 9:30 am – 6:30 pm IST". The shift's name is not readable through `/shifts` by an employee (needs `ORG.SHIFT.MANAGE`); the work profile is the route that avoids this. [READ]
- **Upcoming shift or a pending change:** no view. The employee nav (`EMPLOYEE_NAV_ITEMS`) has no schedule entry; "My Calendar" shows attendance, and the schedule page is a coverage view for rostered people. An employee told "you move to Evening from Monday" cannot confirm it in the app (RW-05).
- **Notification:** none on roster publish, roster edit or default-shift change; only swaps notify (`notification/types.py:73–74`, SL-11).
- **History:** past days show the scheduled times the engine used, so history is reliable; there is no shift history list.
- **Web and mobile consistency:** both read the same work-profile and day data; I found no contradictory source. [UNVERIFIED on device]

## 5. Integration with other modules

| Module | Result | Basis |
|---|---|---|
| Attendance | Correct. One resolution function; each day stores its version; overnight owned by start date; recalculation queued on publish, assignment and roster writes. Engine rules fixed 15–16 Nov. | `work_schedule.py`, 17 Nov audit §14 |
| Overtime | Uses the day's stored snapshot, not the latest version | 15 Nov audit |
| Grace | Lives on the attendance policy (SHIFT-scope policy possible), not the shift. Correct design, but see RW-06 copy. | `shift-version-form.tsx` comment |
| Leave | Leave reads roster overrides to decide which days consume leave. The reverse is not checked: rostering onto approved leave is accepted (SL-07, a policy decision not a defect). | 17 Nov §15 |
| Holiday / weekly off | Engine uses the work calendar; shift flags "operates on holiday / weekly off" are honoured (SH-03). Roster week-off and holiday-working overrides exist. | 15 Nov audit |
| Employee / department | Transfer carries the shift forward. A termination does not cancel future roster rows or pending swaps; pay is safe because the engine labels such days EXITED. | `employee/service.py:2211`, SL-07 |
| Payroll | No shift link; protected by locked periods. No path found by which a shift edit changes finalized pay. | 17 Nov §16 |
| Notifications | Swaps only | SL-11 |

## 6. Technical and data integrity

Strengths (all previously executed, unchanged since): tenant isolation (12 cross-company probes, all 404), GiST no-overlap on versions and assignments, unique open draft, unique roster date, composite tenant FK on roster, concurrency-safe version publish, atomic server bulk, RLS forced, full audit trail.

Still open and re-verified by me against HEAD:
- **SL-01 (High)** `update_shift_version` applies `patch.breaks` and `patch.duty_blocks` after the `if values:` token check with no version check or bump (`organisation/service.py:3350–3395`). Two admins editing breaks on the same draft silently overwrite each other, and publish (`:3509`) reads breaks without a lock. A published version cannot be edited, so a wrong break set is permanent for its effective range.
- SL-02 to SL-14 are unchanged since 17 Nov (git history above). I re-read SL-05 (deactivation guard and dialog), SL-06 (copy day loops, no web or mobile caller of `/rosters/bulk`) and SL-11 and they still hold. I did not re-execute the probes.

## 7. New findings (RW-xx)

Severity scale as requested. "Necessary?" is my honest judgement.

### RW-01 — Coverage, weekly schedule and swap candidates ignore default-assignment shifts · **High** (workflow failure) · Defect
- **Location:** Shift Rosters → Coverage (the page Shift Rosters opens on), weekly schedule, swap candidates.
- **Current:** `weekly_schedule` counts only `ShiftRoster` rows with status PUBLISHED (`attendance/schedule_service.py:238–265`, `by_cell` at `:276`). A shift with no published roster row is skipped unless nobody is rostered and it has a timing (`:322` `continue`). The page shows "X of Y active headcount assigned" and "No one is rostered for this week" (`coverage/page.tsx:277,321`). Swap candidates need the caller's own published roster row with a shift (`schedule_service.py:624`).
- **Expected:** a company that gives people their shift through the employee's assignment, the path the Employee page and assignment dialog use, should see those people on the schedule. Otherwise the default and the roster are two inconsistent sources of "who works when".
- **Impact:** an admin who set up shifts only through assignments (the normal first-run path) opens Shift Rosters and sees an empty week and 0% rostered; employees on the default shift cannot request a swap. The attendance engine is unaffected (it resolves both), so this is a display and workflow gap, not a pay error.
- **Root cause:** the coverage query was written against rosters only; it never joins `employee_assignment.shift_id`.
- **Fix:** resolve each employee-date with the same function the engine uses (roster, else assignment) for the coverage, schedule and swap-candidate queries, or make the page say clearly that it shows only roster entries. Prefer the first; the single-resolution function already exists.
- **Necessary:** yes.

### RW-02 — `min_staff` cannot be set anywhere · **Medium** · Defect (dead feature)
- **Current:** the coverage page, mobile schedule and `weekly_schedule` read `shift.min_staff` and print "short-staffed" text (`coverage/page.tsx:254`). The column exists (`organisation/models.py:263`) but no API schema accepts it and no web or mobile form sets it (grep of `apps/api/src` shows only the model and the reader).
- **Impact:** "below minimum" indicators can never fire, but the page explains them as if they could. Admins who read it will think coverage is fine.
- **Fix:** either add one numeric "Minimum staff per day" to the shift form (small), or remove the explanatory copy until it is wanted. **Necessary:** decide; do not leave the copy and the dead column.

### RW-03 — The admin cannot see who or how many are on a shift · **Medium** · Missing safeguard
- **Current:** the list has no headcount or timings; the detail page has no "employees on this shift"; the publish and deactivate dialogs give no counts. The only feedback is an error after trying to deactivate, and that error does not list the people.
- **Impact:** an admin changes the timing of "Evening" or retires it without knowing whether 3 or 300 people, and which days, are affected. This is the real-world face of SL-08 and SL-05.
- **Fix (small):** show headcount (current default assignments plus future roster rows) and the effective timing on the list and detail page; in the publish and deactivate dialogs show the same count. The deletion-check already counts assignments, rosters and history; reuse it. No new concept.
- **Necessary:** yes.

### RW-04 — Assignment is one employee at a time · **Medium** · Inefficient workflow
- **Current:** a default shift is changed on each employee's page. There is no multi-select on the employee list and `/rosters/bulk` (single employee, create-only) has no client. Each change also needs that employee's current `If-Match` version.
- **Impact:** rolling a department of 40 to a new shift takes 40 visits. For a 10–20 person company this is acceptable; at hundreds it is not. A temporary change needs one roster row per date.
- **Fix (smallest useful):** one server endpoint "set shift for these N employees from date D" that applies the existing assignment rules per employee in one transaction and returns who failed and why; a multi-select on the employee list. Do **not** build department or rotation rules (the owner already scoped those out, SL-16) unless customers ask.
- **Necessary:** conditional on target customer size. Worth doing before onboarding a company of ~50+. It also removes SL-06, the half-created client loops.

### RW-05 — Employees have no forward view of their schedule and are not told of changes · **Medium** · Missing feature that matters
- **Current:** only the current shift (profile, home) and today's times; no upcoming view; no notification on roster or default change (SL-11).
- **Impact:** a shift change reaches employees by word of mouth; a missed shift becomes a lateness or absence dispute and a regularization request.
- **Fix:** (1) notify the employee when a roster row is published or a default shift changes (use the existing notification type pattern); (2) show "next shift" and "starts Monday" on the profile card and mobile home from the already-loaded assignment and roster. No new screens.
- **Necessary:** yes for (1); (2) is a cheap addition, optional.

### RW-06 — Copy and form hints · **Low**
Page header names "grace periods" (not a shift setting); free-text HH:mm entry; "Night shift" flag not explained; Split shown as a disabled legacy type; shift names only in the assignment dropdown. **Fix:** change the header, add timings to the dropdown label ("Evening · 14:00–22:00"). Cosmetic but cheap, and the dropdown label prevents wrong picks.

## 8. Findings carried over (still open, not repeated in detail)

| ID | Sev | One line | Needed? |
|---|---|---|---|
| SL-01 | High | Breaks-only draft saves skip the concurrency token | Yes, small |
| SL-02 | Medium | Roster accepts people not employed on the date | Yes (needs decision D-L1) |
| SL-03 | Medium | PATCH can create a week-off row that still has a shift | Yes, small + migration (owner merge) |
| SL-04 | Medium | Duplicate pending swaps | Yes, small + migration |
| SL-05 | Medium | Deactivation ignores rosters; draft publishes on an inactive shift | Yes after D-L2 |
| SL-06 | Medium | Client "copy day / publish all" loops can strand drafts | Yes; resolved by RW-04's endpoint |
| SL-07 | Medium | Leave, rest, swap-today, termination not checked | Policy decision only |
| SL-08 | Medium | No correction or impact preview for published versions | Preview yes (RW-03); correction deferred by owner |
| SL-09..SL-14 | Low | Races, silent recalc failure, permission mismatch, DB depth, swap disclosure | Opportunistic |

## 9. Test coverage
Existing: web shift tests pass (91). API: 411 shift tests per the 17 Nov audit. Missing (unchanged): concurrency of roster, swap, deactivation, breaks-only edits; SL-02/03 states; coverage when only default assignments exist (RW-01); `min_staff` end to end; partial failure of client loops.

## 10. Overall assessment
**The module is fundamentally sound, with a small number of specific problems. It does not need an architectural rework.** The version/assignment/roster model is the right one, history is protected, creation is easy, and reassignment dates are handled well. What fails in real use is mostly *visibility*: the admin cannot see who a shift affects, the coverage screen does not see default shifts, and employees are not told. See `SHIFT_FINAL_ASSESSMENT.md`.
