# Configuration dependency audit

Every dependency below was traced in code (schemas, services, resolvers). Similar names alone were never taken as proof of a relationship. Finding IDs refer to the register in `SETTINGS_REMEDIATION_ROADMAP.md`.

## 1. The rule that governs everything: fail closed

The system never guesses a default rule. When something is missing, the dependent operation stops or marks the day as an error. Nothing falls back to "something sensible".

| What is missing for an employee on a date | What happens | Where | Does the admin find out? |
|---|---|---|---|
| Work calendar (no `WORK_CALENDAR` assignment at any scope) | Day becomes `CONFIG_ERROR` ("no_calendar_resolved") | `apps/api/src/hrms/modules/attendance/calculation.py:1978` | Only as an "incomplete" exception day (F-08) |
| Published attendance policy | Day becomes `CONFIG_ERROR` ("no_policy_resolved") | `calculation.py:1982` | Same (F-08) |
| Shift (no assignment shift, no roster) | The attendance policy's "When no shift can be worked out and no punches exist" decides: Incomplete or Absent | `attendance/schemas.py:95` (`missing_shift_behaviour`) | No (F-10) |
| Correction policy | The employee's correction request is refused, `REGULARIZATION_POLICY_NOT_RESOLVED` | `attendance/exceptions.py:275` | Only when someone tries |
| Overtime policy | No overtime treatment (the policy is an optional input to the engine) | `calculation.py:286` (`ot_policy: ... = None`) | No. The inference is from the optional input; the exact output was not traced |
| Leave policy for that leave type | The leave application is refused, `LEAVE_APPLICATION_POLICY_NOT_RESOLVED` | `leave/exceptions.py:198` | Only when an employee applies (F-09) |
| Employment (legal entity, joining date) | The day is `NOT_EMPLOYED`; the person cannot be placed | `employee/schemas.py:346` | No (F-02) |
| First assignment (branch, department, designation) | Refused: `AssignmentFieldsRequiredError` | `employee/service.py:2154-2161` | Yes, at save, as a field error |
| CLOSED attendance period for the legal entity and month | The pay run cannot lock inputs: `PAY_RUN_ATTENDANCE_NOT_CLOSED` | `payroll/exceptions.py:172` | At pay-run time (F-17) |
| Verified statutory rate | The pay run is blocked with "has not been verified by compliance" | `payroll/statutory.py:131-134` | At pay-run time (F-17) |
| A second approver | The user who computed a run cannot approve it (maker-checker) | `payroll/exceptions.py` `PayRunMakerCheckerError` | At approval time (F-17) |

The fail-closed design is correct and should stay. The problem is that **setup does not lead the admin to cover every employee before these failures start**, and when they happen they are reported as ordinary attendance exceptions.

## 2. How a rule reaches an employee

Policies of every kind are attached to a **scope** with an effective-dated `PolicyAssignment`. For an employee and a date, the resolver walks these scopes from most specific to least specific and takes the first match (`organisation/calendar_resolution.py:50`):

`EMPLOYEE → SHIFT → DESIGNATION → GRADE → DEPARTMENT → BRANCH → LEGAL_ENTITY → COMPANY`

How the assignment rules work:

- **Kinds:** `WORK_CALENDAR`, `WEEKLY_OFF`, `ATTENDANCE_POLICY`, `OVERTIME_POLICY`, `REGULARIZATION_POLICY`, `LEAVE_POLICY`.
- **Leave is per leave type.** Each leave type has its own assignment (`leave_type_id`).
- **One open assignment per scope and kind.** Adding one at the same scope closes the previous one. An overlap is refused (`PolicyAssignmentOverlapError`).
- **Only usable policies can be assigned.** The policy must be **published** and **active** (`PolicyNotPublishedError`, `InvalidPolicyReferenceError`).
- **Calendar kinds** (`WORK_CALENDAR`, `WEEKLY_OFF`) go through the impact preview and are refused in batch saves (`policy_coverage.py`).
- **A `WEEKLY_OFF` assignment overrides** the work calendar's own weekly-off pattern for its scope (`calendar_resolution.py:636-660`).

## 3. Dependency diagram

Solid arrows mean "must exist first" (enforced). Dashed arrows mean "used by at runtime" (resolved per employee and date).

```mermaid
flowchart TD
  CP["Company profile<br/>timezone, currency"]
  LE["Legal entity"]
  BR["Branch<br/>(timezone, location)"]
  DEP["Department"]
  DES["Designation"]
  GR["Grade (optional)"]
  GEO["Workplace geofence"]
  HC["Holiday calendar"]
  WOP["Weekly-off pattern"]
  WC["Work calendar"]
  SH["Shift (published version)"]
  ROS["Roster entries"]
  AP["Attendance policy (published)"]
  OP["Overtime policy (published)"]
  RP["Correction policy (published)"]
  LY["Leave year"]
  LT["Leave type"]
  SLM["Statutory leave minimum"]
  LP["Leave policy per type (published)"]
  PA["Policy assignments<br/>(scope + effective date)"]
  EMP["Employee identity"]
  EMPL["Employment<br/>(legal entity, joining date)"]
  ASG["Assignment<br/>(branch, dept, designation,<br/>grade, shift, manager)"]
  ATT["Daily attendance"]
  LV["Leave applications and balances"]
  OT["Overtime"]
  REG["Corrections"]
  PER["Attendance period CLOSED"]
  SC["Salary components (seeded)"]
  SS["Salary structures (seeded)"]
  STR["Statutory rates (verified)"]
  SAL["Employee salary"]
  PR["Pay run"]

  LE --> BR
  BR -.optional parent.-> DEP
  DEP -.optional.-> DES
  GR -.optional.-> DES
  BR --> GEO
  HC --> WC
  WOP --> WC
  WC --> PA
  WOP --> PA
  AP --> PA
  OP --> PA
  RP --> PA
  LT --> LP
  SLM -.blocks publish below floor.-> LP
  LP --> PA
  EMP --> EMPL
  LE --> EMPL
  EMPL --> ASG
  BR --> ASG
  DEP --> ASG
  DES --> ASG
  SH -.optional.-> ASG
  SH --> ROS
  ASG --> ROS
  PA -.resolved per date.-> ATT
  ASG -.resolved per date.-> ATT
  ROS -.overrides shift.-> ATT
  CP -.timezone.-> ATT
  BR -.timezone.-> ATT
  GEO -.if location check on.-> ATT
  ATT --> OT
  ATT --> REG
  PA -.-> LV
  LY -.-> LV
  ATT --> PER
  PER --> PR
  SC --> SS
  SS --> SAL
  ASG --> SAL
  STR --> PR
  SAL --> PR
  LE --> PR
```

## 4. Dependency matrix

| Configuration | Prerequisites (enforced) | Used by | Needed for operation? | Validation today | Known risks |
|---|---|---|---|---|---|
| Company profile | None (created at registration) | Timezone for all days; currency for payroll | Yes (timezone) | Timezone is blocked once attendance exists | No warning before the lock (F-11). Working days are unused (F-13). |
| Legal entity | None | Branch, Employment, Pay run | **Yes** (cannot place staff without it) | Name required | Not in the checklist (F-01). Duplicates possible (F-15). Labelled "Company" (F-20). |
| Branch | Legal entity | Assignment, geofence, timezone, scopes | **Yes** (first assignment) | Deactivation is blocked while it has active employees | Marked optional in the checklist (F-01). Orphaned scope assignments (R-02). |
| Department | None (optional branch and parent; depth ≤5) | Assignment, scope, approval via department head | **Yes** (first assignment) | Deactivation guard | Not in the checklist (F-01). Duplicates (F-15). |
| Designation | None (optional department and grade) | Assignment, scope | **Yes** (first assignment) | Deactivation guard | Not in the checklist (F-01). Duplicates (F-15). |
| Grade | None | Assignment (optional), scope | No | Unique code; deactivation guard | None found |
| Holiday calendar | None | Work calendar (linked) | No (a calendar can exist without holidays) | Duplicate holiday dates refused; impact preview on change | None found |
| Weekly-off pattern | None | Work calendar default; `WEEKLY_OFF` assignment | Effectively yes (through the calendar) | Impact preview; refused while in use as a default | Three places define weekly offs (F-13) |
| Work calendar | Weekly-off pattern; holiday calendars optional | Every attendance day; leave day counting | **Yes** | Guided setup; impact preview; digest-checked confirm | None found; this is the best-protected area |
| Shift | None | Assignment, roster, `SHIFT` scope | Effectively yes (without one, days follow `missing_shift_behaviour`) | Unique name; overlap and time checks; deactivation guard | Checklist passes with nobody on a shift (F-10). Future rosters (R-01). |
| Roster | Shift, employee | Overrides the shift by date | No | Bulk create exists (`/rosters/bulk`) | Not inspected in depth |
| Geofence | Branch with a location | Location check in the attendance policy | Only if location check is on | Branch deactivation checks workplace authorisations | Not inspected in depth |
| Attendance policy | None to create; published to assign | Every attendance day | **Yes** | Draft→publish; effective dates; must be published to assign | Back-dated publish recalculates without saying so (F-04). No impact preview (F-14). |
| Overtime policy | Same | Overtime | No (optional) | Same | Same as above |
| Correction policy | Same | Correction requests | No, but without it corrections are refused | Same | Optional in the checklist, while missing it blocks a common employee action |
| Leave year | None (defaults to Calendar if never set) | Balances, accrual, carry-forward | Yes (implicitly) | Concurrency check only | Changeable any time (F-05, R-03). Hidden as advanced. |
| Leave type | None | Leave policy, assignments | Yes for leave | Unique code | No "no policy yet" status (F-09) |
| Statutory leave minimum | Leave type category | **Blocks leave-policy publish below the floor** (`leave/service.py:1068`) | No | Enforced at publish | Should be set *before* leave policies; listed after them and hidden |
| Leave policy | Leave type (fixed at creation) | Applications, balances | Yes, one per leave type | Draft→publish; per-type assignment | Checklist counts one type as all (F-09) |
| Combination rules | Leave types | Leave applications | No | Unique rule | None found |
| Policy assignment | Published, active policy; valid scope | All resolution | Yes | No overlap at a scope; version check | No company-wide "who is not covered" view (F-07) |
| Employee | None | Everything | Yes | Seat limit | Identity-only employees count as "set up" (F-02) |
| Employment | Employee, legal entity | Attendance population, payroll | Yes | Date sanity | Empty select when no legal entity exists (F-16) |
| Assignment | Employment; branch, department, designation on the first row | Every scope resolution | Yes | Required fields; manager-change impact | HR admin cannot load the options (F-03) |
| Users and roles | None | Approvals, maker-checker | Yes for payroll approval | Fixed roles; branch restriction for HR/branch manager | A single-admin company cannot approve payroll (F-17) |
| Salary components and structures | Seeded on first use | Employee salary | Payroll only | System components locked | None found |
| Statutory rates | Seeded, **unverified** | Pay run | Payroll only | Verification needed; self-verification refused | Not tracked in setup (F-17) |
| Attendance period | Attendance exists | Pay run | Payroll only | Lock and unlock permissions | Not tracked in setup (F-17) |

## 5. Readiness, defined from the code

This is what "ready" actually means. It is the basis for the readiness model in `RECOMMENDED_SETTINGS_EXPERIENCE.md` §3.

| Readiness | Condition (all must hold) |
|---|---|
| **Organisation ready** | Timezone and currency confirmed; ≥1 active legal entity; ≥1 active branch; ≥1 active department; ≥1 active designation |
| **People ready** (per employee) | Active employee with a current employment **and** a current assignment |
| **Attendance ready** (per employee and date) | Calendar resolves; a published attendance policy resolves; a shift resolves (assignment or roster), **or** the admin accepts the policy's missing-shift behaviour; if the location check is on, the branch has a location or geofence |
| **Corrections ready** | A published correction policy resolves (otherwise requests are refused) |
| **Overtime ready** (optional) | A published overtime policy resolves, and approvers can be resolved (reporting manager, department head or HR, depending on "Who approves") |
| **Leave ready** (per leave type) | Leave year confirmed; the type is active; a published policy for that type resolves for the employee; statutory minimum set if the type has a statutory category |
| **Payroll ready** (per legal entity and month) | Legal entity statutory codes present; statutory rates verified; salary assigned to each active employee; the month's attendance period CLOSED; at least two users can run and approve (maker-checker) |

## 6. Correct setup order (derived)

The hard dependencies only force this order:

```
legal entity → branch → (department, designation) → employment + assignment
weekly-off pattern (+ holiday calendars) → work calendar → assignment
leave type → statutory minimum (if any) → leave policy → assignment
any policy: draft → publish → assign
```

Everything else is ordering by *consequence*. Calendars and policies are not required to *create* employees. However, every day an employee spends employed without a calendar or attendance policy is a `CONFIG_ERROR` day. Those days are recalculated when the calendar is assigned (the calendar service queues recalculation, AC-02), but they show as exceptions in the meantime. So set the rules before adding people, or add people with a joining date that is not in the past.

The recommended order is in `INITIAL_SETUP_USER_JOURNEY.md` §4.

## 7. Configurations that save successfully but break things elsewhere

| Saved successfully | Breaks or misleads later | Finding |
|---|---|---|
| An employee with identity only | Checklist says people are added; no attendance is calculated | F-02 |
| A shift that nobody is assigned | Checklist done; days follow the missing-shift rule | F-10 |
| One of several leave types covered | Checklist done; other types refuse applications | F-09 |
| An attendance policy published with a past date | Unlocked past days recalculated | F-04 |
| A change to the leave year | Unknown effect on balances | F-05, R-03 |
| Company working days changed | Nothing changes, though the guide says they set the default week | F-13 |
| A duplicate department or designation | Split reporting, ambiguous scopes, import name lookups may pick either | F-15 |
| A shift deactivated while future rosters use it | Possibly a roster pointing at an inactive shift | R-01 |
| A policy published but assigned only to a branch | Everyone else is uncovered; the checklist link offers to create another policy | F-18 |

## 8. Changes after use: what is protected

| Change | Protected? | How |
|---|---|---|
| Edit a published policy or shift version | Yes | Immutable; publish a new version with a later date |
| Calendar, holiday or weekly-off change | Yes, strongly | Impact preview, digest-checked confirm, locked-period acknowledgement, recalculation of unlocked days |
| Deactivate a branch, department, designation, grade or shift | Yes, for active employees | `MasterDataInUseError`. Rosters and scope assignments are not checked (R-01, R-02). |
| Deactivate a branch with workplace authorisations | Yes | `_assert_no_workplace_authorizations` |
| Timezone change | Yes (blocked) | Blocked once attendance is computed; no warning beforehand (F-11) |
| Leave-year change | **No** | F-05 |
| Re-assign a policy at a scope | Partly | Closes and replaces; publish dialog says "Replaces X from this date"; no count of people (F-14) |
| Locked attendance months | Yes | Recalculation skips locked days |
| Audit trail | Yes | Every create, update, publish, deactivate and assignment records an audit event (`AuditService.record` calls throughout the services inspected) |

## 9. Misconfiguration cases from the brief (§9)

Validated means the server refuses the bad input. Warned means the UI tells the admin before they commit. Every create, update, publish, deactivate and assignment in the inspected services writes an audit event, so "Audited" is yes throughout. There is no screen to browse those events (see `RECOMMENDED_SETTINGS_EXPERIENCE.md` §6).

| Case | Validated? | Warned? | Downstream effect | Reversible? | Finding |
|---|---|---|---|---|---|
| Overlapping or invalid shift times | Yes. Breaks and duty blocks must sit inside the shift and not overlap, with midnight wrap handled (`_interval_overlaps`). Version dates cannot overlap (`ShiftVersionOverlapError`). Two *different* shifts may share hours, which is legitimate because a person has one shift per day. | Field errors | n/a | Publish a new version | n/a |
| Assigning incompatible policies | Partly. A policy must be published and active; a leave policy's type must match the assignment; there is one open assignment per scope. "Incompatible" combinations across kinds (for example an overtime policy expecting a night window with a shift lacking the night flag) are not cross-checked. | The publish dialog says Replaces or Overrides | Applies from the effective date | A new assignment closes the old one | F-14 |
| Publishing an incomplete roster | **Not inspected** | n/a | n/a | n/a | n/a |
| Deactivating configuration still in use | Masters (branch, department, designation, grade, shift): blocked while active employees use them. Policies: allowed, and current followers keep it. Future rosters and scope assignments are not checked. | Masters: only after the attempt (a clear message). Policies: vague dialog. | Policies continue silently | Reactivate | F-23, R-01, R-02 |
| Changing an effective date unexpectedly | Published versions are immutable; a new version must start after the current one | "This starts in the past" only | Back-dated publish recalculates unlocked days | Only by publishing again | F-04 |
| Duplicate departments or designations | **No** (also branches and legal entities). Shifts and grade codes are unique. | No | Ambiguous scopes and import matches | Deactivate the duplicate | F-15 |
| Removing a holiday already used | Yes, through the impact preview, with a digest-checked confirm and locked-period acknowledgement | Yes (people, days, approved leave) | Unlocked days recalculated; dated changes adjust approved leave | Re-add the holiday (recalculated again) | n/a (keep) |
| Changing weekly offs after leave is approved | Yes, through the impact preview. Approved leave is reported; non-dated changes need HR reconciliation. | Yes | As above | Change back | n/a (keep) |
| Changing attendance rules after calculation | Allowed through a new version | Only for past dates, and the wording is wrong | Unlocked days from the start date recalculated; locked months untouched | Publish another version | F-04, F-14 |
| Payroll settings with missing dependencies | Blocked at pay run (period not closed, unverified rates, errors, maker-checker) | Only at pay run | None until a run | n/a | F-17 |
| Changing the leave year | **No** | No | Unknown | Change back (effect unknown) | F-05, R-03 |
| Changing the timezone after attendance exists | Blocked | Only after the attempt | n/a | n/a | F-11 |
