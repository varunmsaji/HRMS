# Shift assignment and shift change: audit and improvement plan

Date: 2026-12-15. Branch: `test`. Scope: web app, API, and a light pass over mobile.
Method: code reading only. Nothing here was exercised in a browser, so each finding says how
sure it is. "Confirmed" means it follows directly from the code quoted. "Verify" means it needs a
quick check before work starts.

## 1. What exists today

There are two separate ways a person ends up on a shift, and one way to change it for a single day.

| Concept | Where it lives | Who uses it | Scope of one action |
|---|---|---|---|
| **Default shift** | `employee_assignment.shift_id`, effective-dated. Written by an `SHIFT_CHANGE` assignment (`components/employee/assignment-change-dialog.tsx`, opened from the employee page). | HR | One employee, from a start date onwards. |
| **Roster entry** | `shift_roster` row per employee per date. A published row beats the default shift. `DRAFT` until published. | Roster managers | One employee, one date. |
| **Shift swap** | `shift_swap_request`. Employee asks a colleague, colleague consents, manager approves. Approval writes published roster rows for both people. | Employees and managers | Two people, one date. |

Screens: Coverage (overview and swap queue), Schedule with Week, Month, Day (board) and List views.
All of them write roster entries through the same `RosterEntryDialog`, except Day, which writes
directly. The API has `POST /rosters/bulk` (one employee, many dates). **No web or mobile screen calls it.**

## 2. Findings

Severity: **High** = a user is likely to be misled or blocked in normal use. **Med** = costly or
confusing. **Low** = polish.

### A. Assigning shifts

**A1. High. "Assign Shift" does not fill the gap it is meant to fill. (Confirmed)**
The main button on Coverage opens `RosterEntryDialog`, which always creates a `DRAFT`
(`service.py` `_insert` sets `status="DRAFT"`). Coverage counts only published rows
(`schedule_service.py` `_effective_shifts` reads `status == "PUBLISHED"`). So after the manager
fills a short-staffed day, coverage is unchanged, and the only hint is a toast saying "added as
draft". Publishing then means finding the entry in List or Month and opening it again.

**A2. High. Publish behaviour differs by screen. (Confirmed)**
- Day board: drag or pick, then it creates and immediately publishes (two requests).
- Coverage, Week, Month, List: create a draft and stop.
- Day "copy to next day": create then publish, per entry.
- Month "publish all drafts": publishes one by one, only for one employee.
A manager cannot predict whether a change is live.

**A3. High. Everything is one employee, one day. (Confirmed)**
`RosterEntryDialog` takes one employee and one date. Rostering ten people for a month is hundreds
of dialogs. The API already supports multiple dates for one employee (`/rosters/bulk`), but the
UI never uses it, and no endpoint takes multiple employees.

**A4. High. Bulk paths are slow and can stop half-way. (Confirmed)**
"Copy to next day" (`schedule/day/page.tsx`) does a `window.confirm`, then for each entry sends
one create and one publish, strictly in sequence. A failure leaves some days copied and some not,
and the toast only says "Copy stopped part-way". There is no "copy week", no "same as last week",
and no undo for a copy. Month "publish all" has the same sequential, non-atomic shape.

**A5. Med. Day board's "Unassigned" column is misleading. (Confirmed)**
The column is titled "Unassigned, default shift applies". Those people do have a shift, their
default one, but the board does not say which. A manager cannot tell "no shift at all" from
"default shift". Moving someone into Unassigned deletes the roster entry.

**A6. Med. Schedule views cannot be filtered by branch, department or shift. (Confirmed)**
Week offers only: go to date, days, a name search over the current page, and "only rostered".
Coverage has branch and department filters but they do not carry into Schedule. Week pages
employees 50 at a time, so "rostered per day" at the bottom covers everyone while the grid shows
one page. Managers of a department have to page through the whole company.

**A7. Med. No warning about leave, holidays or weekly offs when assigning. (Confirmed for leave)**
`create_roster_entry` and `bulk_create` validate the period lock and that the shift is active and
scheduled on the date. Neither checks approved leave. A person on leave can be rostered with no
warning.

**A8. Med. No rotation or repeat. (Known, deferred as WD-27)**
Weekly or rotating patterns must be expanded by hand. `ShiftRotationPattern` is documented as
deferred. This is the biggest time sink for shift-heavy sites, but it is a product decision.

**A9. Low. A bulk insert reports conflicts one date at a time. (Confirmed)**
`bulk_create` inserts entry by entry and raises on the first clash. The user fixes one date,
retries, and meets the next.

### B. Changing shifts

**B1. High. Changing one person's default shift opens a very large dialog. (Confirmed)**
`AssignmentChangeDialog` is the full assignment form: change type, effective date, branch,
department, designation, grade, work location, reporting manager. A shift change needs three
inputs: the new shift, the date, and a reason. The rest is noise and a chance to change
something by accident (the form is built to "carry forward" blanks, which helps, but the screen is
still heavy).

**B2. High. No way to change many employees' shift at once. (Confirmed)**
The employee list has no row selection or bulk action, and the shift page has only Overview and
Versions tabs, with no list of the people on a shift. Counts exist (the shift deletion check and
`count_active_employees_for_master` report how many people depend on a shift), but no endpoint or
screen lists those people. I did not find a shift filter on the employee list API (verify).
Moving a team from General to Morning is one dialog per employee.

**B3. High. No preview of what a shift change will do. (Confirmed)**
The save runs `request_recalc` from the effective date, and the assignment service does not
look at roster entries, which still win over the default. The user gets no warning that "this
person has 14 published roster entries in that range, so the new default will not apply on those
days", and no count of days that will be recalculated. The only impact preview in the employee
module is for a reporting-manager change (`manager-change-impact`); there is none for shifts.

**B4. Med. Swap coverage check is wrong in two ways. (Confirmed)**
`_coverage_ok` (`schedule_service.py`) counts only published roster rows for each shift.
- People on their default shift have no roster row, so a fully staffed shift can show "already
  below its coverage target" (the weekly schedule, by contrast, counts default-shift staff).
- The docstring says a swap keeps headcount unchanged, so the check only reports the current
  state. It cannot say whether approving this swap makes things better or worse.
The approve screen therefore shows a warning that is often untrue, or a green tick that proves little.

**B5. Med. Swaps ignore the work calendar when created or approved. (Verify)**
`candidates()` uses `calendar_aware=True`, so the employee screen hides colleagues who are off
that day. `_create` and `decide` call `_effective_shifts` without it, so the HR path
(`POST /rosters/swap-requests`) and a direct API call accept a swap that puts someone to work on a
weekly off or holiday. Check this against a real calendar before fixing.

**B6. Med. A draft roster entry blocks swap approval with a vague dead end. (Confirmed)**
If either person has any non-deleted roster row on that date (including a draft),
`_insert_swap_roster_row` raises "A draft roster entry exists... Publish or delete it first." The
manager is told what to do but not where, and cannot fix it from the swap card.

**B6b. Low. Swap approval checks the period lock company-wide. (Verify)**
`decide` calls `_ensure_date_open(..., employee_id=None)`. With `None`, a closed period of
*any* legal entity blocks the swap (`_is_date_closed`). Periods are per legal entity, and the
helper's own docstring reserves `None` for company-wide changes. In a multi-entity company, a
swap between two people in an open entity could be refused because another entity closed that
date. Passing each employee's id would be the precise check. This errs on the safe side, so it is
a false block, not a missed one.

**B7. Med. Swaps are same-department, one day, one for one only. (Confirmed)**
There is no cover-my-shift (give away to anyone qualified), no multi-day swap, and no open-shift
board. Employees also cannot ask for a permanent shift change; that is HR-only.

**B8. Low. Swap card reads as two states only. (Confirmed)**
Status is Pending, Approved or Declined, but the flow has more steps (waiting for colleague, ready
for manager, expired, withdrawn). The card shows some of this in a line of text. It is easy to
miss that the Approve button is disabled because the colleague has not agreed.

### C. Cross-cutting

**C1. Med. Mobile has its own list-style roster screen with publish and remove, and a separate
swaps screen. Nothing there is bulk either. (Confirmed)** Anything new should be API-first so
mobile can follow.

**C2. Med. Roster, swap and assignment writes all queue attendance recalculation. (Confirmed)**
Any hands-on testing of these flows must run against a disposable database, because every write
recalculates attendance for the affected days.

**C3. Low. Wording drifts.** "Assign Shift", "Add roster entry", "Add as draft", "Schedule",
"Unassigned", "Default shift", "Change work". One vocabulary would help (see the plan).

## 3. Plan

Four phases. Each is shippable on its own and each builds on the one before.

### Phase 0. Quick fixes (about 3 to 5 days)

Fix what is wrong or misleading without changing the model. Items 1 and 2 reverse the deliberate
draft-first design (WD-27), so they wait for decision 2 in section 4. Items 3 to 8 do not.

1. **Publish on save (needs decision 2).** In `RosterEntryDialog`, make "Add and publish" the
   main button and keep "Save as draft" as a secondary action. Coverage's "Assign Shift" then
   fills the gap. If drafts must stay the default, the minimum fix is a clear "Publish now"
   action in the toast and a draft count on Coverage. (A1, A2)
2. **One publish rule (needs decision 2).** Pick one default and apply it in Day, Week, Month,
   List and Coverage.
3. **Fix `_coverage_ok`** to count effective shifts (roster plus default), and show the headcount
   before and after the swap. (B4)
4. **Make swap create and approve calendar-aware**, after verifying B5.
5. **Rename "Unassigned"** to "Default shift" and show the shift name on each person. (A5)
6. **Leave warning** when assigning to a date with approved leave: warn, do not block. (A7)
7. **Swap card:** name the exact state ("Waiting for Priya", "Ready for you") and, for B6, add a
   "Review draft" link. Pass each employee id to the period-lock check. (B6b)

### Phase 1. Bulk assign (about 1.5 to 2 weeks)

The change that removes the most clicks.

- **API:** `POST /rosters/assign` taking employees (ids, or a filter such as department or
  branch), a date range, weekdays, a shift or week-off, and `publish: true|false`. Runs in one
  transaction. A `dry_run` flag returns what would be created, skipped (already has an entry), or
  flagged (leave, holiday, closed period) without writing. Add `POST /rosters/publish` taking a
  list of ids. (A3, A4, A9)
- **Web:** an "Assign shifts" dialog opened from Coverage and Schedule: pick people (with branch
  and department filters), pick dates and weekdays, pick the shift, see a preview table with
  conflicts, choose "skip or replace", then confirm. Replace "Copy to next day" with "Copy from
  another day or week" using the same endpoint. (A3, A4)
- **Filters:** add branch, department and shift filters to Week and Day, shared with Coverage.
  (A6)
- **Undo:** the assign response returns the created ids so "Undo" can delete them in one call.

### Phase 2. Faster grid editing (about 1.5 weeks)

- Week view: select a range of cells and apply a shift, fill right, copy and paste a row.
- A draft bar: "6 drafts, Publish all", across the visible range and all employees, not one person.
- Show leave and holidays in the cells so conflicts are visible before assigning.
- Keyboard support for the grid.

### Phase 3. Shift change, made small (about 1.5 to 2 weeks)

- **Focused "Change shift" dialog** (new shift, effective from, reason) that calls the same
  assignment endpoint with `SHIFT_CHANGE`. The full assignment form stays for everything else. (B1)
- **Impact preview** before saving: roster entries in the range that will still override the new
  default, days that will be recalculated, closed periods hit. Offer "also clear those roster
  entries". New read-only endpoint, similar to the existing `manager-change-impact`. (B3)
- **Bulk change:** a "People on this shift" tab on the shift page, plus a multi-select on the
  employee list, both opening one dialog: move N people to shift X from date D. API: a list
  endpoint for the people on a shift (the counts already exist), and a batch version of the
  assignment create that returns per-person results. (B2)
- **Employee requests:** employee can ask for a permanent shift change with a reason; their
  manager approves, which then creates the `SHIFT_CHANGE`. Needs a product decision (see below). (B7)

### Phase 4. Swaps and covers (about 2 weeks, optional)

- Cover-my-shift and an open-shift board; multi-day swaps. (B7)
- Notifications for each step. Manager inbox sorted by "ready to decide".
- Mobile parity on the new endpoints. (C1)
- Rotation patterns, if the decision below is yes. (A8)

## 4. Decisions needed from you

1. **What does "shift change" mean to your users?** The HR default-shift change, the employee
   swap, or both? Phase 3 and 4 depend on this. I assumed both.
2. **Publish by default?** Phase 0 changes drafts from the default to an explicit choice. Do
   managers rely on drafts to prepare a roster before releasing it?
3. **Rotation patterns (WD-27):** build them (large, valuable for factory or retail sites) or keep
   expanding by hand?
4. **Who approves an employee's request for a permanent change:** reporting manager, HR, or both?
5. **Mobile:** should Phases 1 and 3 ship on mobile in the same release?

## 5. Risks

- Roster and assignment writes queue attendance recalculation. Bulk operations must batch their
  recalc requests, or the queue will spike.
- Period locks apply per legal entity and per date. A bulk assign across a month boundary can hit
  a closed period part-way; the dry run must report that.
- All writes need the existing audit records and `If-Match` versioning. Batch endpoints should
  return per-row results, not a single pass or fail.
- Phase 0 items 1 and 2 change visible behaviour for current users. Tell managers before release.

## 6. Suggested order

Phase 0 items 3 to 7 now (they fix misleading behaviour and need no decision). Then Phase 1,
because bulk assign gives the largest saving. Estimates are rough and assume one developer. Phase 3 can start in parallel with Phase 2 since they touch different files
(`components/employee/*` against `components/shift-roster/*`).
