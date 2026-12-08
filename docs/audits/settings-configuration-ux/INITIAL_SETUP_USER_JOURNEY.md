# Initial company setup: user journey

The persona is an HR administrator holding the Company admin role. They have just registered a new company and know HR well, but not this product. Findings are referenced by ID (`SETTINGS_REMEDIATION_ROADMAP.md`).

## 1. What a new company starts with

Registration (`organisation/service.py` `register_company`) creates:

- the company
- the admin user
- five roles and their permissions
- a setup-progress row
- a trial subscription

It creates **no configuration**: no legal entity, branch, department, designation, shift, calendar, policy, leave type or leave year (the leave year defaults to Calendar when read). Payroll is the exception: its system components and two salary structures are seeded the first time payroll is used. The admin also has **no employee record**.

If the platform requires approval, the company starts as `PENDING_APPROVAL` and is **read-only** until a platform admin approves it. Registration now says so (`apps/web/src/app/register/page.tsx:293`).

## 2. The journey today, step by step

```mermaid
journey
  title First-time admin today
  section Arrive
    Dashboard loads, welcome dialog opens: 3: Admin
    Dialog lists profile, company (legal entity), branches: 3: Admin
    Banner says 0 of 4 essentials and points to Create a shift: 2: Admin
  section Follow the banner
    Create shift from template and publish: 4: Admin
    Work calendar guided setup: 5: Admin
    New attendance policy from template, publish to whole company: 4: Admin
    Add your people via identity-only dialog: 3: Admin
  section Hit the wall
    Profile shows empty Company select (no legal entity): 1: Admin
    Branch/department/designation selects empty: 1: Admin
    Back to Settings to find Legal Entities, Branches, Departments, Designations: 2: Admin
  section Believe it is done
    Checklist shows 4 of 4 essentials done: 4: Admin
    Some employees have no shift, leave types without rules: 1: Admin
```

| # | Question from the brief | Today | Evidence / finding |
|---|---|---|---|
| 1 | What does the admin see after registration? | The dashboard with a one-time welcome dialog (profile, legal entity, branches), then a "Finish setting up: N of 4 essentials" banner. | `dashboard/page.tsx`, `welcome-setup-dialog.tsx` |
| 2 | Is it clear setup is required? | Yes: the banner and the Settings banner. | n/a |
| 3 | Does it explain what to configure? | Partly. Each item has one line. The *why*, and the consequences of skipping, are only in the Settings guide. | `setup_checklist.py` |
| 4 | Is there a checklist or wizard? | A checklist (8 items), plus one real wizard for the work calendar. | `/app/setup`, `/app/work-calendars/setup` |
| 5 | Does the user know where to start? | The dialog says "profile, legal entity, branches"; the banner says "Create a shift". They contradict each other. | F-06 |
| 6 | Are dependencies explained? | Not in the checklist. Partly in the guide. On the Branches page only (a quick legal-entity create). | F-01, F-16 |
| 7 | Can optional configuration be skipped? | Yes. Optional items are labelled. | n/a |
| 8 | Can progress be saved and resumed? | Yes, implicitly: every item is real data, and drafts persist. | n/a |
| 9 | Does the system remember completed steps? | Yes. The checklist is computed live from data. The welcome dialog is remembered per browser only. | F-06 |
| 10 | Can incomplete configuration be identified? | Only at company level, and some items count as done too early. There is no per-employee readiness. | F-02, F-07, F-09, F-10 |
| 11 | Is activation prevented when essentials are missing? | Nothing is "activated". Employees can punch at any time, and missing rules produce `CONFIG_ERROR` days. | `CONFIGURATION_DEPENDENCY_AUDIT.md` §1 |
| 12 | Does the system explain why an operation can't proceed? | At field level (for example "branch is required"). Missing-policy refusals are worded for administrators, not employees, and `CONFIG_ERROR` claims "HR has been told". | F-08 |
| 13 | Is there a clear "ready" moment? | "Essentials done" badge. It can be reached while nobody is calculable. | F-02 |

**Verdict.** A first-time admin can get most of the way, because the policy templates, the work-calendar wizard and the guide are good. However, they will:

- hit a dead end at the first employee
- see four different progress counts
- be told they are finished before they are

They cannot reliably configure the company without help today.

## 3. Missing or confusing steps

| Step | Problem | Finding |
|---|---|---|
| Timezone and currency | Lock silently later; not part of setup | F-11 |
| Legal entity, department, designation | Required, but absent from the checklist | F-01 |
| Branch | Required, but marked optional | F-01 |
| Leave year | Hidden under "Show more", and changeable any time | F-05 |
| Statutory leave minimums | Block leave-policy publish below the floor, but are listed after leave policies and hidden | `CONFIGURATION_DEPENDENCY_AUDIT.md` §4 |
| Leave coverage | One covered type marks all leave as done | F-09 |
| Shift coverage | Existence counts, not use | F-10 |
| People | Identity-only employees count; three separate screens to complete one person | F-02, F-16 |
| Correction policy | "Optional", yet without it employees cannot request a correction | §4 below |
| Users and roles | Not in setup. An HR admin invited early cannot place staff (F-03). A one-admin company cannot approve payroll (F-17). | F-03, F-17 |
| Verify | No "check everyone is covered" step | F-07 |

## 4. Recommended setup sequence (derived from dependencies)

Each step has a tag:

- **[Required]**: blocks the module.
- **[Recommended]**: the module works without it, but a common action fails.
- **[Optional]**
- **[Later]**: can be done after go-live.

| Stage | Step | Tag | Why here |
|---|---|---|---|
| **1. Company basics** | Confirm timezone and currency (company profile) | Required | Both lock once attendance or payroll start (F-11) |
| | Add the employing legal entity (statutory codes can wait) | Required | Needed by branches and employment |
| | Add branches (address, state, timezone; location if checking punch location) | Required | Needed by every placement; timezone per branch |
| | Add departments and designations | Required | Needed by every placement |
| | Grades | Optional | Only for grade-based rules or pay bands |
| **2. Working time** | Holiday calendar(s) for the year | Recommended | Otherwise holidays are working days |
| | Work calendar via the guided setup (weekly off + holidays), company-wide | Required | Without it every day is `CONFIG_ERROR` |
| | Shift(s): create from template and publish | Required | Without one, days follow the "no shift" rule |
| **3. Attendance rules** | Attendance policy: template → publish → whole company | Required | Without it every day is `CONFIG_ERROR` |
| | Correction policy → whole company | Recommended | Without it correction requests are refused |
| | Overtime policy | Optional | Only if overtime is paid or tracked |
| | Geofences / punch locations | Optional | Only if the policy's location check is on |
| **4. Leave** | Confirm the leave year | Required (for leave) | Changing it later is unguarded (F-05) |
| | Leave types | Required (for leave) | n/a |
| | Statutory minimums for statutory types | Recommended | Publishing a policy below the floor is refused, so set the floor first |
| | One published policy per leave type, whole company | Required (for leave) | Missing → applications refused |
| | Combination rules | Later | n/a |
| **5. People** | Add or import employees *with* job and placement (legal entity, joining date, branch, department, designation, shift, manager) | Required | Calculation needs employment and placement |
| | Check a few people's rules; review the readiness gaps | Required | Catches inheritance mistakes (F-07) |
| **6. Team access** | Invite HR admins, managers and employees; assign roles and branches | Recommended | Approvals route to managers and HR; payroll needs two people |
| **7. Payroll** *(deferrable)* | Statutory codes on the legal entity; verify statutory rates; review structures; assign salaries | Later until the first pay month | Pay runs are blocked otherwise |
| | Close the month's attendance period | Monthly | Pay run prerequisite |

Why rules come before people: nothing forces it, but every employed day without a calendar or policy becomes a `CONFIG_ERROR` exception until it is fixed. Setting rules first means the first attendance an admin sees is correct.

## 5. Proposed improved journey

The design is in `RECOMMENDED_SETTINGS_EXPERIENCE.md`. In short:

```mermaid
flowchart LR
  A[First login] --> B["Setup hub<br/>6 stages, one progress number"]
  B --> C{Use starter defaults?}
  C -- Yes --> D["Review screen:<br/>shift, calendar, policies,<br/>leave types created as normal records"]
  C -- No --> E[Stage-by-stage, each step opens the real screen]
  D --> F
  E --> F["Add people<br/>one flow incl. job + placement"]
  F --> G["Readiness check<br/>per module + people gaps"]
  G --> H["Ready for attendance / leave<br/>badges per module"]
  H --> I["Later: payroll stage<br/>unlocks when needed"]
```

1. **First login.** A full-page setup hub replaces the dialog. It shows six stages, the one number that matters ("Attendance: 3 of 5 required steps"), and one "Continue" button.
2. **Optional starter defaults** (F-28). These create normal editable records the admin reviews.
3. **Each step opens the real screen.** It does not open a separate wizard copy, so later edits use the same pages. On return, the hub shows what was created.
4. **Blocked steps say why.** For example, "Add people: needs at least one branch, department and job title" with links.
5. **People are added in one flow** (F-16).
6. **The readiness check lists gaps by employee** (F-07). The module badges turn green only when the gaps are zero, or the admin explicitly accepts them.
7. **After setup,** the hub becomes "Company health" (gaps, unverified rates, open months) and never forces the admin back through onboarding.

## 6. How to verify the improved journey

- **Usability test:** five first-time HR users, no help. Target: "Attendance ready" for 5 imported employees in under 30 minutes, with no dead ends.
- **API tests:** one fixture per partial setup (no legal entity, identity-only employee, one of three leave types covered, shift unused). Assert readiness flags and messages.
- **Playwright:** register → approve (platform) → setup hub → starter defaults → import 5 → readiness green → punch → day calculated.
