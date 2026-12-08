# Settings information architecture

## 1. Current structure

Source: `apps/web/src/components/layout/nav-items.ts`.

```
Sidebar
├─ Workspace: Dashboard, My Profile, My Calendar, My Payslips
├─ People: Employees, Onboarding
├─ Time & Attendance: Attendance, Shift Rosters, Regularizations, Overtime
├─ Leave & Payroll: Leave, Leave Balances, Payroll, Attendance Periods
└─ Administration: Automation, Settings
       Settings hub (search · guide · 5 cards)
       ├─ Company & structure
       │    1 Company: Company Profile, Legal Entities, Branches
       │    2 People structure: Departments, Designations, Grades
       ├─ Attendance
       │    1 When people work: Shifts, Work Calendars, Holiday Calendars, Weekly-Off Patterns
       │    2 Where people punch: Workplace Geofences
       │    3 Attendance rules: Attendance, Overtime, Correction Policies (+ face enrollment card)
       │    4 Who follows which rules: company-wide summary + Rules by Group, Check a Person's Rules
       │    5 Closing the month: Attendance Periods
       │    6 Attendance emails: Attendance Emails
       ├─ Leave
       │    1 Leave types and rules: Leave Types, Leave Policies, [Show 3 more: Leave Year,
       │      Combination Rules, Statutory Minimums]
       │    2 Who follows which rules
       ├─ Payroll
       │    1 Pay setup: Salary Components, Salary Structures, Statutory Rates
       └─ Access & setup
            Users, Setup
```

## 2. Assessment

| Question | Answer | Evidence / finding |
|---|---|---|
| Logically grouped? | **Mostly yes.** Module pages show sections in setup order with live status. This is better than most HRMS products. | `settings/[module]/page.tsx` |
| Related settings together? | Mostly. Weekly offs are split across three places (F-13). Statutory minimums sit after the leave policies they constrain. | F-13 |
| Too many items? | 28 screens in 5 groups is reasonable. The hub hides nothing important except Leave Year. | F-05 |
| Too broad or fragmented? | "Attendance" carries 6 sections and 11 screens, which is heavy. "Access & setup" mixes two unrelated things. | F-25 |
| Hard-to-find settings? | Leave Year (hidden). Shift assignment (only on each employee or in Rosters). The company code. Field-level settings, because search can't find "grace" (F-21). | F-21 |
| Duplicated paths? | Rules by Group ≡ Check a Person's Rules (one page, two cards). Attendance Periods in both the sidebar and Settings. "Who follows which rules" repeated in Attendance and Leave. | F-25 |
| Labels HR understands? | Mostly. "Correction Policies" is good. "Legal Entities" versus "Company" is muddled (F-20). "Regularizations" in the sidebar versus "Correction" in Settings is inconsistent. | F-20 |
| Hierarchy too deep? | Three levels (hub → module → screen → detail tab). Acceptable with search; a sidebar sub-nav inside Settings would help. | n/a |
| Relationships understood? | The module page "steps" and the company-follows summary help. Nothing shows that *people* need placement before any of this applies. | F-01 |
| Permission-aware? | Web: no (F-12). Mobile: yes. | F-12 |

## 3. Recommended structure

Keep the module-page model. It works. Re-cut the groups around the questions an HR admin asks, and add a setup and health entry point.

```
Settings
├─ ★ Setup & health                  (new; replaces Access & setup › Setup, the welcome dialog,
│                                      the dashboard banner logic)
├─ Organisation
│    Company profile · Legal entities · Branches · Departments · Job titles (Designations) · Grades
├─ Working time
│    Holiday calendars · Work calendars (incl. weekly offs) · Shifts · Punch locations (Geofences)
├─ Attendance rules
│    Attendance policies · Correction policies · Overtime policies · Attendance emails
├─ Leave
│    Leave year · Leave types · Statutory minimums · Leave policies · Combination rules
├─ Payroll
│    Statutory rates · Salary components · Salary structures
├─ Who follows what               (one shared entry, not repeated per module)
│    Rules by group  [tabs: Set for a group · Check a person · All assignments · Coverage gaps]
└─ Team access
     Users & roles
```

Attendance Periods leaves Settings. It is a monthly operation, not a configuration, and it already sits in the sidebar under Leave & Payroll.

### What belongs where, and why

| Category | Contents | Why | Moves from |
|---|---|---|---|
| **Setup & health** | Readiness by module, people gaps, unverified statutory rates, open months, starter defaults | A single answer to "what is left / what is wrong" (F-06, F-07, F-17) | Access & setup › Setup; dashboard banner; welcome dialog |
| **Organisation** | Company profile through grades | Who the employer is and how people are organised. All are placement prerequisites (F-01). | Company & structure (renamed). "Designations" shown as "Job titles (designations)". |
| **Working time** | Calendars, shifts, punch locations | *When and where* work happens. Splitting it from rules shortens the Attendance page from 11 items to 4. | Attendance › When people work, Where people punch |
| **Attendance rules** | Three policy kinds, digests | *How a day is judged and corrected*. Same policy framework for all three. | Attendance › Attendance rules, Attendance emails |
| **Leave** | Reordered: Leave year → Types → Statutory minimums → Policies → Combination rules | Follows the enforced dependency order (minimums block publish). Leave year is no longer hidden. | Leave (Show more removed for Leave Year and Statutory minimums) |
| **Payroll** | Reordered: Statutory rates first | Rates must be verified before any run (F-17) | Payroll |
| **Who follows what** | The existing Rules by Group page, plus a Coverage gaps tab | One place to answer "which rules apply to whom" across all kinds | Merged from two cards repeated in Attendance and Leave (F-25) |
| **Team access** | Users and roles, with role descriptions (F-30) | Separate from setup | Access & setup › Users |

### Consolidate

| Consolidate | Reason |
|---|---|
| Weekly-Off Patterns into Work Calendars, as a tab "Weekly offs" with "Use a different weekly off for a group" | Three-place problem (F-13). Patterns rarely exist without a calendar. |
| Rules by Group + Check a Person's Rules | Already one page |
| Welcome dialog + dashboard banner + Settings banner + `/app/setup` | One readiness source (F-06) |
| Company profile "Working days" | Remove, or use only to prefill the calendar setup (F-13) |

### Keep separate

| Keep separate | Reason |
|---|---|
| Attendance, Overtime and Correction policies | Different owners, approvers and assignment patterns. They already share one framework. |
| Holiday calendars | Reused across work calendars; often per state |
| Shifts and Rosters | Shifts are configuration; rosters are day-to-day planning and stay in the sidebar |
| Statutory rates | Need a compliance verifier, separately from structures |
| Geofences | Only needed with the location check; keep them findable from the attendance policy's location-check section |

## 4. Navigation details

- **Inside Settings:** a left sub-nav on desktop listing the eight categories with completion dots. It replaces the "back to Settings" round trip.
- **Breadcrumbs:** Settings › Attendance rules › Attendance policies › "Factory policy".
- **Permission-aware:** categories with nothing the user may open are hidden; read-only screens show a "View only" badge (F-12).
- **Search:** indexes screen names *and* field names and keywords from `content.json`, and jumps to the section (F-21).
- **Single canonical labels:**
  - "Corrections" everywhere (sidebar "Regularizations" renamed).
  - "Legal entity" everywhere, with "employing company" as explanation (F-20).
  - "Job titles (designations)".

## 5. Verification

- Card-sort or tree test with 5 HR users: find "grace period", "night shift timings", "where holidays are set", "which rules apply to Priya". Target ≥4 of 5 correct first clicks per task.
- A snapshot test of `SETTINGS_MODULES` per role (Company admin, HR admin, branch manager) asserts only openable items appear.
