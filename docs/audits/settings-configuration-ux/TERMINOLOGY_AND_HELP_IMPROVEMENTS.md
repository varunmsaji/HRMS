# Terminology and help improvements

Every "current wording" quote below is copied from source. File paths are under `apps/web/src/` unless stated otherwise. The business meaning of a term is never changed; only the words are.

## 1. Overall

Most settings language is already plain and HR-friendly. Policy field labels in particular read well, for example:

- "Late arrival grace (minutes)"
- "Late days before a half-day (per month)"
- "When a punch in or out is missing"

The problems cluster in five places:

- internal references leaking into the UI
- the overloaded word "Company"
- two names for corrections
- error and status text that names the system's state instead of the fix
- a few technical device fields

## 2. Terminology table

| Current wording | Where | Problem | Recommended wording | Reason |
|---|---|---|---|---|
| "…one setting per company (client spec §10)." | `app/app/leave-year-setting/page.tsx:101` | Internal reference (F-19) | "The 12-month period that leave is earned, carried forward and reset in. Set this before employees have leave balances." | Says why it matters and when to set it |
| "The legal compliance floor (client spec §16) — a leave policy cannot be published below…" | `app/app/statutory-leave-minimums/page.tsx:149` | Internal reference (F-19) | "The least leave the law requires for each kind of leave in your states. A leave policy that gives less can't be published. Nothing is filled in for you: enter the minimums that apply." | Plain, keeps the rule |
| "Classifies this leave type against a legal minimum (client spec §16) — leave unset for types with no statutory floor (LOP, comp-off, bereavement, ...)." | `components/leave-type/leave-type-form.tsx:98` | Internal reference; "statutory floor" | "Which legal minimum this leave counts towards, if any. Leave blank for leave the law doesn't require, such as loss of pay, comp-off or bereavement." | n/a |
| "Legal Entities" page / "Add Company" dialog / "Loading companies…" / "No companies have been configured yet." | `app/app/legal-entities/page.tsx:130,145,164,217` | "Company" means the tenant elsewhere (F-20) | Page "Legal entities". Dialog "Add legal entity". Empty state: "No legal entity yet. A legal entity is the registered company that employs your people (the name on payslips and PF/ESI filings)." | One term per concept |
| "Company" (employment field), "Select a company", "Unknown company" | `components/employee/employment-panel.tsx:111,428`; `app/app/branches/page.tsx:95` | Same | "Employer (legal entity)", "Choose the employer", "Unknown legal entity" | n/a |
| "Physical work locations under your companies." | `app/app/branches/page.tsx:199` | Same | "Offices, sites and stores where people work. Each belongs to a legal entity." | n/a |
| "Organisational units under your branches — Company → Branch → Department." | `app/app/departments/page.tsx:158` | Suggests a branch is required (it is optional) | "Teams such as Sales or Accounts. Link a department to a branch only if it exists in one place." | Accurate |
| "Designations" | nav, pages | Jargon for some HR users | "Job titles (designations)" on the menu and page title; "Designation" in forms | Familiar word first |
| "Composes holiday calendars, a weekly-off pattern, and dated exceptions into what kind of day…" | `app/app/work-calendars/page.tsx` | Technical ("composes") | "Decides which days are working days, weekly offs and holidays. Built from a weekly-off pattern and your holiday lists." | n/a |
| "Regularizations" (sidebar) and "Correction Policies" (Settings) | `nav-items.ts` | Two names for one thing | "Corrections" everywhere, with "(regularization)" once in the policy page description | Consistency |
| "Rules by Group" and "Check a Person's Rules" | `nav-items.ts` | Two cards, one page (F-25) | One entry: "Who follows what" with tabs "Set for a group", "Check a person", "Coverage gaps" | n/a |
| "Late / early mark credit (minutes, both ends together)" | `components/attendance-policy/attendance-policy-version-form.tsx` | Hard to parse | "Count a late or early mark as worked time, up to (minutes)". Keep the existing long description as help. | Leads with the effect |
| "Oldest acceptable reading (seconds)" / "Worst acceptable GPS accuracy (metres)" | same file | Device jargon | "Refuse locations older than (seconds)" / "Refuse locations less accurate than (metres)", with help "Phones report how sure they are of a location. 100 m suits most offices." | n/a |
| "Treat repeat punches as one within (seconds)" | same file | OK, but in seconds | Keep; help "Stops a double tap counting as two punches." (exists) | n/a |
| "How it is paid (note only)", "How often (note only)" | `components/overtime-policy/overtime-policy-version-form.tsx` | "note only" is unclear (F-26) | Label "How it is paid"; help "For your records. Pay is calculated in payroll, not from this field." | n/a |
| "Per day (minutes)", "Per week (minutes)", "Per month (minutes)" | same | HR thinks in hours | "Most overtime per day" with an hours-and-minutes input (for example 2:30) | n/a |
| "Start month" + "1 = January … 12 = December." | `app/app/leave-year-setting/page.tsx:142-145` | Number for a month (F-24) | Month dropdown | n/a |
| "Published rules can't be edited, and past days keep the rules they had." | `components/policy-assignment/publish-assign-dialog.tsx:148` | Untrue for back-dated publishes (F-04) | "Published rules can't be edited. To change them, publish a new version with a later start date. Days before the start date keep their old rules." For a past date, add "Days from <date> that aren't locked will be recalculated with these rules." | Accurate |
| "This starts in the past." | same, :160 | States the fact, not the effect | "This starts in the past: attendance from <date> to today will be recalculated for <N> people. Locked months (<list>) won't change." | F-04 |
| Glossary: "…so changing a policy never rewrites the past." | `lib/settings-guide/content.json` | Untrue (F-04) | "…so a change only affects days from its start date. If you choose a start date in the past, those days are recalculated unless the month is locked." | n/a |
| Guide, Working days: "the company-wide default week; Work Calendars and Weekly-Off Patterns refine it." | `content.json` | Untrue: nothing reads it (F-13) | Remove the field. Or: "Used as the starting suggestion when you set up a work calendar. Your work calendar decides the actual working days." (only if implemented) | n/a |
| "We couldn't calculate this day. HR has been told." | `apps/api/src/hrms/modules/attendance/explanation.py:365` | HR is not told (F-08) | "We couldn't work out this day because your attendance rules aren't set up yet. Your HR team can fix this in Settings." | True and actionable |
| "Needs attention" (day status for a configuration error) | `attendance/day_classification.py:168` | Hides the cause | "Setup missing" | HR fixes settings, not punches |
| "No leave policy is configured for this employee and leave type" | `apps/api/src/hrms/modules/leave/exceptions.py:202` | Admin language shown to employees | To the employee: "You can't apply for <Sick Leave> yet. Your HR team hasn't set its rules." To admins: "<Sick Leave> has no rules for <name>. Add a leave policy or assign one." | Audience-specific |
| "No regularization policy is configured for this employee and date" | `apps/api/src/hrms/modules/attendance/exceptions.py:282` | Same | "Corrections aren't set up for you yet. Ask your HR team." | n/a |
| "This shift will no longer be available for new activity. You can reactivate it later." | `app/app/shifts/[id]/page.tsx:891` | Vague (F-23) | "Nobody new can be given this shift. If anyone is still on it, you'll be asked to move them first. You can reactivate it later." | n/a |
| "This policy can no longer be assigned to anyone new. Existing assignments are unaffected." | `components/policy/policy-detail-page.tsx:640` | The consequence is unclear (F-23) | "Nobody new can be given this policy. The <N> people who follow it now keep following it until you give them a different one." | n/a |
| Checklist "Add your offices" (optional) | `apps/api/src/hrms/modules/organisation/setup_checklist.py` | It is required (F-01) | "Add your company structure: legal entity, offices, departments and job titles", marked required | n/a |
| Checklist "Set up leave" | same | Unclear what counts (F-09) | "Set rules for each leave type (2 of 4 done)" | n/a |
| Checklist "Create a shift" | same | Existence is not use (F-10) | "Create your shifts" plus a separate readiness line "Everyone has a shift" | n/a |
| "Schedule version" (Shifts table column) | `app/app/shifts/page.tsx:225` | Internal concept | "Current timings", with a "Draft changes" tag when a draft exists | n/a |
| "Version: 3" and raw enums in views (reported 2026-11-26, C6) | company profile view | Internal | Hide versions; friendly status names | n/a |

## 3. Contextual help to add, in priority order

The settings that are hardest for non-technical HR users, and what to say. Use one-line help under the field plus an optional "Learn more" link into the guide section. Do not use long pages.

1. **"Who follows this policy?"** (publish dialog): "Choose the widest group first, usually the whole company. Add smaller groups only where the rules differ. A smaller group's rules win."
2. **Rules start on:** "Usually today or the start of next month. A past date recalculates unlocked attendance."
3. **Result bands** (attendance policy): an example table, "8 h or more = Present · 4–8 h = Half day · under 4 h = Absent". The existing "480 minutes is 8 hours" hint shows the idea is already started.
4. **When no shift can be worked out:** "Applies to people with no shift and no roster on a day. Choose Incomplete if you want to review them, or Absent if everyone must have a shift."
5. **Leave year type:** one line per choice with an example date. "Anniversary: each person's year starts on their joining date (Priya joined 15 Mar, so her year runs 15 Mar to 14 Mar)."
6. **Sandwich rule** ("Count weekly offs and holidays between two leave days"): "Fri leave + Mon leave = 4 days if on, 2 days if off."
7. **Carry forward and encashment:** a worked example with numbers.
8. **Branch timezone:** "Attendance for people at this branch is worked out in this timezone. It can't be changed after attendance is recorded."
9. **Department head:** "Used to route approvals that go to the department head. You can set it after adding employees."
10. **Statutory rates "Verify":** "A second person checks these against the latest government notification. Pay runs use only verified rates."

## 4. Recommended defaults to state explicitly

When a template is chosen, show its key values next to it, so the admin knows what they get without reading the full form. For example: "Standard office: 10 min grace, half-day after 3 lates, missing punch = Incomplete."

The templates already exist (`config.templates`). Only their description text needs these values.

## 5. Verification

- A CI grep fails on `§`, "client spec", `WD-`, `LD-` or `DEC-` inside JSX string literals and `description=` props.
- Review every changed string with one HR practitioner. They should be able to explain each field back correctly.
