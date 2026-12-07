# Shift Management — Real-World Audit Pack (27 Nov 2026)

Contents: 1. Final Assessment · 2. Usage Audit · 3. Scenario Matrix · 4. UX Improvement Plan


---

# Shift Module — Final Assessment (27 Nov 2026)

Read-only audit; evidence in `SHIFT_REAL_WORLD_USAGE_AUDIT.md`, `SHIFT_REAL_WORLD_SCENARIO_MATRIX.md`, plan in `SHIFT_UX_IMPROVEMENT_PLAN.md`. I did not click through the web app or run mobile. Web shift tests pass (91); API results rely on the 17 Nov executed audit, with no relevant code change since.

**Conclusion: the module is fundamentally sound and needs a few specific fixes, not a rework.**

1. **Ready for real organisational use?** Yes for a company with one or two administrators that assigns shifts through employee assignments. Not yet for several administrators editing at once (SL-01), or for heavy self-service swapping (SL-04).
2. **Can HR configure and manage shifts efficiently?** Configuring: yes (templates, one-step create and publish, automatic overnight). Managing: partly. The list shows no timings or headcount, there is no "who is on this shift", and changing many employees means one visit each.
3. **Can employees understand their schedule?** They can see their current shift and today's times. They cannot see an upcoming shift or change, and are not notified of one.
4. **Are changes and reassignments handled safely?** Mostly yes. Effective dates, future dating, splitting around a scheduled future row, closed-period refusal, overlap prevention and stale-write detection work. Gaps: breaks-only draft saves bypass the concurrency check; deactivation ignores future rosters; no impact preview.
5. **Are historical records protected?** Yes. Published versions are immutable, each day stores its version, closed periods refuse changes. The remaining exposure is an *open* past month, which recalculates silently if a version is backdated into it.
6. **Are integrations reliable?** Attendance, overtime and payroll: yes (payroll has no shift link and is protected by locked periods). Leave: one-directional by a pending policy decision, not a defect. Notifications: swaps only.
7. **Genuine blockers:** none that corrupt pay. The two High items are SL-01 (silent overwrite of breaks, permanent once published) and RW-01 (Coverage and swap candidates ignore default-assignment shifts, so the main Shift Rosters screen looks empty for a typical company).
8. **Worth implementing:** P3 (SL-01), P1 (RW-01), impact counts on list, publish and deactivate (RW-03), notify employees (RW-05, needs decision), the `min_staff` keep-or-remove decision (RW-02), SL-04 and SL-03. A bulk endpoint (RW-04) only when a larger customer is expected.
9. **Leave unchanged:** the version/assignment/roster model; immutable published versions; shift identity separate from schedule; roster-over-default precedence; owner-start-date attribution for overnight; grace on the attendance policy; the one-step create dialog and its templates; the audit trail; tenant isolation. Do not add department rules, rotation patterns or import without a customer need.

**Counts:** 6 new findings (1 High, 4 Medium, 1 Low) and 14 earlier findings re-checked as still open; 25 scenarios traced: 12 pass, 6 partial, 6 fail, 1 policy gap.

---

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

---

# Shift — Real-World Scenario Matrix (27 Nov 2026)

Read-only. Method: non-destructive code trace at HEAD `87ccdf9`, plus executed probes from the 17 Nov audit (**[PRIOR-EXEC]**, code unchanged since) and the 91 passing web shift tests. No scenario was executed against a database by me. PASS = correct for a real organisation; PARTIAL = correct but with a gap named; FAIL = wrong or unsafe result.
Finding IDs: RW-xx are new (see `SHIFT_REAL_WORLD_USAGE_AUDIT.md` §7); SL-xx / SH-xx are from earlier audits.

| # | Scenario | Expected | Actual | Result | Evidence | Issue | Action |
|---|---|---|---|---|---|---|---|
| 1 | Create a standard day shift and assign to an employee | Shift published in one step; employee gets it from a date; attendance uses it | Template "General 9–6" → `POST /shifts/setup` creates and publishes atomically; assignment needs employment on the date, a published version on that date, open period; recalculation queued | PASS | `shifts/page.tsx` (`handleCreate`); `employee/service.py:2108–2240`, `:2300` | Dropdown shows names only, no times (RW-06) | Add times to the dropdown label |
| 2 | Create an overnight shift and assign | Crossing midnight detected; one day owned by start date; overtime and holiday on the start date | End earlier than start → cross-midnight derived server-side; FLEXIBLE cannot cross; attendance attributes to start date; overnight engine fixes SH-01/02/05 landed | PASS | `organisation/service.py` `_derive_cross_midnight`; 15 Nov audit rows; `templates.ts` night template | "Night shift" checkbox vs automatic crossing not explained (RW-06) | Copy only |
| 3 | Assign the same shift to a whole department | One action | No department assignment; admin changes each employee | PARTIAL | 17 Nov audit §3 (unsupported by design); no bulk client | RW-04 | Bulk "set shift for selected employees" endpoint; not a department rule |
| 4 | Different shifts for employees in one department | Each keeps own shift | Shift is per employee, so independent | PASS | `employee_assignment.shift_id` per row | Coverage page does not show these people unless rostered (RW-01) | Fix coverage resolution |
| 5 | Change an existing shift's timing | Old days unchanged; new timing from a date; admin knows impact | Published versions immutable; change = new version effective later; previous closed at date−1; days store their version; closed periods locked; recalculation queued | PARTIAL | `organisation/service.py:3509–3640`; 15 Nov audit "Shift edited after use" PASS | No count of affected employees at publish (RW-03); a wrong version cannot be corrected (SL-08); backdate into open month recalculates silently | Show headcount in publish dialog |
| 5b | Two admins edit breaks of one draft | Second gets a conflict | Both succeed, last wins, version not bumped | FAIL | `organisation/service.py:3350–3395`; PRIOR-EXEC P3 | SL-01 | Bump and check version on nested edits; lock in publish |
| 6 | Reassign an employee to another shift effective next week | Old shift until then; new from date; past untouched | New row from date, previous closed the day before; recalculation from date; "No change/No shift" also supported | PASS | `employee/service.py:2160–2330` | Employee not notified (RW-05) | Notify |
| 7 | Temporary shift change (3 days) | A dated override that reverts automatically | Roster rows per date override the default; default resumes after. Works but one row per date, drafts must be published | PARTIAL | `work_schedule.py` precedence; 17 Nov §7 | No range entry; copy loops can strand drafts (SL-06); no employee notice | Server multi-date/multi-employee endpoint (RW-04) |
| 8 | Bulk reassignment (30 employees) | One operation, clear result | 30 separate assignment changes, each needing the current `If-Match`. `/rosters/bulk` is single-employee, create-only and unused | PARTIAL | `attendance/router.py:1639`; no web/mobile caller | RW-04, SL-06 | Same endpoint |
| 9 | Deactivate a shift that has assignments | Refuse, or show what is affected | Refused while active employees hold it as default (clear error). Future roster rows and pending swaps do not block; a draft on an inactive shift can still be published | PARTIAL | `organisation/service.py:1436, 2382`; PRIOR-EXEC P4a–c | SL-05; dialog gives no counts (RW-03) | Decide D-L2, then block or warn with counts |
| 10 | Transfer an employee to another department | Shift stays unless chosen; manager-change impact shown | New assignment row copies the existing shift forward; manager change requires impact acknowledgement | PASS | `employee/service.py:2211–2213`, `:2250–2280` | none | none |
| 11 | Employee with no active shift | Weekly offs and holidays respected; no false pay loss | No-shift days use hour bands; off days not absent (SH-08 fixed) | PASS | commit `ac18929`; 15 Nov rows | Employee sees only "—" for shift on attendance self-view | none |
| 12 | Correct an incorrectly assigned shift | Fix without damaging history | A new row dated the earlier date splits history (allowed when current row is in the future) or dated after the current row's start; open period recalculated; closed period refused. Rewriting a past row before the current open row is refused | PASS (with limit) | `employee/service.py:2160–2175`, `_row_to_split_before_future_row` | Correcting a mistake that began before the current row's start is not possible except by a new row after it | Acceptable; document |
| 13 | Overlapping or conflicting assignments | Rejected | DB GiST exclusion; stale `If-Match` → 409; roster unique per date (1×201, 3×409) | PASS | PRIOR-EXEC P8b; `employee_assignment_no_overlap` | Duplicate swaps are not prevented (SL-04) | Swap unique index |
| 14a | Historical assignment | Not rewritable in closed period | `assert_date_open` on assignment, roster and publish | PASS | `employee/service.py:2131`; `organisation/service.py:3547` | Open past months are changed silently at recalc | Preview (RW-03) |
| 14b | Future-dated assignment | Applies from date, visible | Supported; a later change before a pending future row is handled by splitting | PASS | `_row_to_split_before_future_row` | Employee cannot see it (RW-05) | Show next shift |
| 15 | Employee views their schedule | Current and upcoming shift, with changes announced | Current shift on profile/home; scheduled times on today's attendance; no upcoming view; no notification | PARTIAL | `self-view.tsx:130`; `home_providers.dart:91`; `EMPLOYEE_NAV_ITEMS`; `notification/types.py` | RW-05, SL-11 | Notify on change; show next shift |
| 16 | Admin checks "who works Evening this week" | Names and counts | Only for rostered people; default-shift people absent; page says "No one is rostered" | FAIL | `schedule_service.py:238–276`; `coverage/page.tsx:321` | RW-01 | Resolve by engine function |
| 17 | Admin sets a minimum staff and sees shortage | Warning on short days | `min_staff` has no input anywhere; indicator can never fire | FAIL | `organisation/models.py:263`; no schema or form | RW-02 | Add input or remove copy |
| 18 | Employee requests a swap while on default shift only | Candidates offered | Requires own published roster row with a shift | FAIL | `schedule_service.py:624` | RW-01 | Same fix |
| 19 | Employee double-taps swap request | One request | Four parallel creates → four PENDING [PRIOR-EXEC] | FAIL | `schedule_service.py:697,714` | SL-04 | Lock then check; partial unique index |
| 20 | Roster row for a person not yet joined | Rejected | 201 [PRIOR-EXEC] | FAIL | `attendance/service.py:2635` | SL-02 | Decide D-L1 |
| 21 | Rostering onto approved leave | Warn or block per policy | Silent | Policy gap | SL-07 | Needs owner decision | Decide D-L4 |
| 22 | Shift changes while payroll is finalized | Finalized pay unchanged | Writes into closed periods refused; payroll has no shift link | PASS | 17 Nov §16 | none | none |
| 23 | Cross-company access to shift data | 404 | 12 of 12 probes 404 [PRIOR-EXEC] | PASS | 17 Nov App. B | RLS runtime role not re-run | none |

**Totals:** 25 rows: 12 PASS, 6 PARTIAL, 6 FAIL, 1 policy gap (row 21). Four of the six FAILs (5b, 19, 20 and the swap part of 18) were already known from the 17 Nov audit; 16, 17 and 18 are new (RW-01, RW-02).

---

# Shift — Improvement Plan (27 Nov 2026)

Plan only; nothing implemented. Every item below traces to a finding in `SHIFT_REAL_WORLD_USAGE_AUDIT.md`. Items marked *owner decision* need an answer first. Anything not listed (department rules, rotation patterns, import, auto-assignment, monthly grace allowance) is deliberately **not** proposed.

## 1. Problems and workflow changes

### P1 — Make the schedule screens tell the truth (RW-01)  · High
- **Before:** admin assigns shifts on employee pages, opens Shift Rosters → Coverage, sees "No one is rostered for this week"; employees on a default shift cannot be offered as swap candidates.
- **After:** coverage, weekly schedule and swap candidates use the same "roster else assignment" resolution the attendance engine uses; people on a default shift appear on their shift's row.
- **Impact:** backend only (`schedule_service.py` queries; reuse `work_schedule.py`). No schema, no client change beyond the existing screens.
- **Risk:** the weekly query grows (one join on assignments); check at ~1,000 employees. Backward compatible.
- **Acceptance:** a company with default assignments only and no roster rows sees each employee under their shift on every working day; coverage totals equal the count of employees with a shift; a default-shift employee gets swap candidates; an existing roster row still overrides the default; a week-off row removes the person from that day.

### P2 — Show impact where decisions are made (RW-03, SL-08 preview, SL-05 counts) · Medium
- **Before:** list shows name and "Published schedule"; publish and deactivate dialogs show dates or generic text.
- **After:** list shows type and timing (e.g. "Fixed 14:00–22:00") and "N employees"; detail page shows the same plus a link to the employees; publish dialog adds "N employees use this shift; days from <date> will be recalculated"; deactivate dialog adds future roster rows and pending swaps.
- **Impact:** small read-only API addition (counts; the deletion-check already computes assignments and roster counts) and three web components; mobile mirrors the dialogs.
- **Risk:** low; read-only. **Dependency:** none. SL-05's block-or-warn choice needs *owner decision D-L2*.
- **Acceptance:** counts match the database for a seeded company; a publish dialog for a backdated date states that open-period days will be recalculated.

### P3 — Stop silent overwrites of breaks (SL-01) · High, small
- **Before:** two admins saving breaks on one draft both succeed; last wins; publish may freeze unvalidated breaks.
- **After:** any change to a draft, including breaks and duty blocks, checks and bumps `version` (409 with current copy on conflict); publish locks the draft row before reading children.
- **Impact:** backend, `organisation/service.py`; web and mobile already handle the 409. No migration.
- **Acceptance:** the criteria listed under SL-01 in the 17 Nov audit §26.

### P4 — One bulk operation for assignment and temporary cover (RW-04, SL-06) · Medium, conditional
- **Before:** one employee per visit; client loops for copy-day and publish-all can leave a draft that blocks retries.
- **After:** a server endpoint "set shift for selected employees from date D (optionally to date E)" applying the existing per-employee rules in one transaction, returning per-employee failures; a multi-select action on the employee list; the roster "copy day / publish all" use the same endpoint.
- **Impact:** backend endpoint plus two web and mobile entry points; no schema change.
- **Risk:** medium (concurrency tokens per employee; must stay all-or-nothing or report precisely). Do not add department, designation or rotation rules.
- **Dependency:** P1 first, so the result is visible. **Condition:** schedule when a customer above ~50 employees is expected.
- **Acceptance:** 40 employees changed in one action; one failing employee reports the reason without partial writes; no drafts remain after a failure.

### P5 — Tell employees (RW-05, SL-11) · Medium
- **Before:** a roster publish or default-shift change is invisible; no "next shift".
- **After:** the employee gets one notification when a roster row for them is published or changed or their default shift changes, saying the new shift and date (reuse the swap notification pattern, savepoint-isolated so a failure cannot undo the write); optionally a "Next shift" line on the profile card and mobile home from data already loaded.
- **Impact:** backend notification type and call sites (assignment create, roster publish, roster edit); optional small UI.
- **Decision D-L5** (already open) - approve before building.
- **Acceptance:** each change type sends exactly one notice; a notification failure does not roll back the shift change; bulk P4 sends one notice per employee, not per date.

### P6 — Dead or misleading settings (RW-02, RW-06) · Low-Medium
- `min_staff`: *owner decision* — either add a "Minimum staff per day" field to the shift form and schema, or remove the "short-staffed" explanation and indicators until wanted.
- Change the Shifts header from "timings, breaks, and grace periods" to "timings and breaks"; add timings to the assignment dropdown label; one sentence under the "Night shift" checkbox.
- **Impact:** copy and one optional field. **Acceptance:** no screen describes a setting that cannot be set.

### P7 — Integrity hardening already specified (SL-02..SL-14)
Follow the 17 Nov plan §25 unchanged: SL-04 and SL-03 first (each has a migration, so the owner merges), SL-02 and SL-05 after decisions D-L1 and D-L2, SL-09, SL-10, SL-12 opportunistically. Not repeated here.

## 2. Phases

| Phase | Items | Why this order |
|---|---|---|
| 1 | P3, P1, P6 copy | Removes the only High defects and the misleading screens; small |
| 2 | P2, P5 (after D-L5), SL-04, SL-03 | Makes changes visible and safe |
| 3 | P4, SL-02, SL-05 (after D-L1, D-L2) | Efficiency, once customer size justifies |
| Never unless asked | Department rules, rotations, import | No finding supports them |

## 3. Owner decisions needed
D-L1 (employment on roster date), D-L2 (deactivate with future rosters), D-L5 (notify employees), and `min_staff` keep-or-remove. D-L3, D-L4, D-L7 can wait.

## 4. Release gate
All items are code and merge to `test` then via PR. Any migration (SL-03, SL-04) touches `apps/api/alembic/`, which a person must merge. Nothing here deploys; the owner tries the screens before release.
