# Recommended settings experience

This is the target design, built from the findings (`SETTINGS_REMEDIATION_ROADMAP.md`), the dependency rules (`CONFIGURATION_DEPENDENCY_AUDIT.md`) and the structure in `SETTINGS_INFORMATION_ARCHITECTURE.md`. No business rule changes. The design adds guidance, readiness and safety around the rules that exist.

## 1. Approach: a guided dashboard, not a wizard

| Option | Fit |
|---|---|
| Step-by-step wizard | ✗ It duplicates every screen as wizard pages, makes later edits a second path, and suits only the first day. The work calendar is the one place where a short wizard already works; keep it. |
| Checklist only (today) | ✗ It tells you *what*, not *why* or *what is blocking*. Its counting is unreliable (F-01, F-02, F-09, F-10). |
| **Guided dashboard + contextual guidance** | ✓ This is the recommendation. A setup and health hub with stages, blocked-step reasons and people gaps. Every step opens the *real* screen, which shows a slim "Setup: step 3 of 6 · Back to setup" bar while setup is incomplete. |
| Optional starter defaults | ✓ An accelerator, not a replacement (F-28) |

Why this wins: the admin learns the real screens, nothing is configured twice, and after go-live the same hub becomes the health view, so there is no onboarding to repeat.

## 2. First login

The page replaces the welcome dialog, the dashboard banner and `/app/setup`. Until "Attendance ready" is reached, `/app/dashboard` shows this hub for Company admins.

```
┌──────────────────────────────────────────────────────────────────────────┐
│ Set up Acme Pvt Ltd                                          Guide  ?    │
│ Get attendance running first. Leave and payroll can follow.              │
│                                                                          │
│  Attendance ready   ███████░░░  5 of 7 required    Leave ░░░░ 0 of 3     │
│                                                                          │
│  ┌ Want a head start? ───────────────────────────────────────────────┐   │
│  │ Create typical settings for an Indian office: General shift       │   │
│  │ (9:30–18:30), Sunday off, a standard attendance policy, and       │   │
│  │ CL/SL/EL. You review everything before it goes live.              │   │
│  │                                        [Review starter settings]  │   │
│  └───────────────────────────────────────────────────────────────────┘   │
│                                                                          │
│ 1 Company basics                                        ✓ Done           │
│ 2 Working time                                          ✓ Done           │
│ 3 Attendance rules                                      ● 1 left         │
│     ✓ Attendance policy, whole company                                   │
│     ○ Corrections policy (recommended): without it, people can't         │
│       ask to fix a missed punch                           [Set up]       │
│     ○ Overtime (optional)                                 [Skip] [Set up]│
│ 4 Leave                                                 ○ Not started    │
│ 5 People                                                ⚠ 3 need a shift │
│     12 people added · 9 ready · 3 have no shift           [Fix 3]        │
│ 6 Team access                                           ○ Only you       │
│     Payroll approval needs a second person                [Invite]       │
│ 7 Payroll (when you're ready)                           ○ Later          │
└──────────────────────────────────────────────────────────────────────────┘
```

Rules for the hub:

- **One number per module.** Required steps only. Optional steps never lower the percentage.
- **Blocked steps say why and link to the blocker.** For example, "People: add at least one branch, department and job title first."
- **Steps can be skipped.** "Skip" records an explicit decision, such as "We don't pay overtime". The hub stops asking, and Settings shows "Not used" instead of "None yet: needed".
- **Completion is live from data.** Nothing is ticked by hand, except Skip.

## 3. Readiness model (server-defined, one source)

This is a single endpoint, for example `GET /companies/current/readiness`. It replaces:

- `setup-checklist`
- `setup-progress` for display
- the welcome dialog steps
- the "needed" tags in `item-status.ts`

Web and mobile both render it (F-06).

```mermaid
flowchart TD
  subgraph Org["Organisation ready"]
    O1[Timezone and currency confirmed]
    O2[Legal entity] --> O3[Branch]
    O4[Department]
    O5[Job title]
  end
  subgraph Time["Working time ready"]
    T1[Company-wide work calendar]
    T2[At least one published shift]
  end
  subgraph Att["Attendance ready"]
    A1[Company-wide published attendance policy]
    A2["People ready: every active employee has<br/>employment + placement + shift (or roster)"]
    A3[No one without a resolved calendar or policy]
  end
  subgraph Lv["Leave ready"]
    L1[Leave year confirmed]
    L2[Every active leave type has a published policy covering everyone]
  end
  subgraph Pay["Payroll ready (per legal entity)"]
    P1[Statutory codes on legal entity]
    P2[Statutory rates verified]
    P3[Every active employee has a salary]
    P4[Two users can process and approve]
    P5[Month's attendance period closed]
  end
  Org --> Att
  Time --> Att
  Org --> Lv
  Att --> Pay
```

| Module | Required to show "ready" | Recommended (warning, not blocking) | Optional |
|---|---|---|---|
| Organisation | Timezone and currency confirmed; ≥1 active legal entity, branch, department and job title | Statutory codes on the legal entity | Grades |
| Working time | Company-wide work calendar; ≥1 published shift | Holiday list for the current year | Geofences (required only if the location check is on) |
| Attendance | Company-wide published attendance policy; **0 people gaps** (no placement, shift, calendar or policy) | Correction policy | Overtime policy |
| Leave | Leave year confirmed; each active leave type has a published policy that resolves for every active employee | Statutory minimums for statutory leave types | Combination rules |
| Payroll | Statutory codes; verified rates; salary for each active employee; a second approver | n/a | n/a |
| Monthly (health, not setup) | n/a | Last month's attendance period closed; no `CONFIG_ERROR` days in open months | n/a |

**How each module's number is calculated.** Required items done ÷ required items. The people-gap check counts as one item that is either done or not, with its count shown. "Skip" applies only to optional and recommended items.

**Performance.** The people-gap check runs the resolver per employee. Reuse the grouping approach in `calendar_impact.py`, which groups employees by identical placement history, and cap the work with an "at least N" result, as that service already does.

## 4. People gaps (F-07)

These appear in two places: the "People" stage on the hub, and a "Coverage gaps" tab in Who follows what.

| Gap | Fix link |
|---|---|
| No employment (no legal entity or joining date) | Employee → Job |
| No placement (branch, department or job title) | Employee → Placement, or bulk "Set placement" |
| No shift and no roster this week | Bulk "Give a shift" (new), or Rosters |
| No work calendar resolves | Who follows what → Work calendar |
| No attendance policy resolves | Who follows what → Attendance |
| No policy for leave type X | Leave policies → X |
| Unsalaried (when payroll is used) | Payroll → Salary assignments (bulk exists) |

## 5. Guided configuration details

- **Context bar on real screens during setup.** "Setup · Working time · step 2 of 3 · Next: Shifts → · Back to setup". It is hidden once the module is ready.
- **Prerequisite empty states.** Every dropdown that depends on another setting says what is missing and links to it (F-16).
- **One "Add employee" flow** (F-16):
  1. Person
  2. Job: employer, joining date, probation
  3. Placement: branch, department, job title, shift, manager

  Each step can be skipped, and the profile shows an "Incomplete" badge.
- **Starter defaults** (F-28). The review screen lists every record that will be created, with its key values. All records are created as normal drafts, then published together after the admin presses "Create and publish". The data model needs nothing new.
- **Impact before commit** for every change that affects calculated days (F-04, F-14), using the same pattern as the calendar impact preview: who, which dates, which locked months are excluded, and an acknowledgement.

## 6. Ongoing settings management (after setup)

- **The hub becomes "Setup & health".** It is never forced on the admin again. Settings › Setup & health shows:
  - readiness, which stays green unless a gap appears
  - people gaps
  - unverified statutory rates
  - open months older than the cut-off
  - `CONFIG_ERROR` days in open months
  - policies published but followed by nobody
- **New-joiner safety.** Employee creation and onboarding activation show the resolved rules ("Will follow: General shift · Standard attendance · CL/SL/EL rules") before saving.
- **Change history.** A "Recent changes" list in Settings (who changed what, when, with the reason) read from the existing audit log. This addresses the brief's "recently modified" and "configuration history" asks. Audit events are recorded today but are not browsable.
- **Search** (F-21). It indexes screen names, field names and keywords from `content.json`, and returns results like "Late arrival grace → Attendance policies › Lateness and leaving early". Typing "night shift" finds both Shifts (night flag) and Overtime policies (night overtime).
- **Filters on lists** (F-22). Name search plus Active/Inactive/All, defaulting to Active. For policies, add "Followed by nobody".

## 7. Visual and interaction direction

The goal is "calm and professional". These changes are justified by usability, not by style:

- **Keep** the existing card and module language. It is consistent, and the module page's numbered steps already communicate order.
- **Add a Settings sub-nav** with category completion dots. It removes the round trips through the hub; on mobile it is a list with chevrons.
- **Inline status chips** on every list row: Live · Draft changes · Scheduled from <date> · Inactive · Followed by N.
- **A sticky action bar** on long editors (company profile, policies) with an unsaved-changes guard (Page UX §2).
- **The same dialog anatomy** for every consequential action: title as a question, one paragraph of consequence with numbers, optional acknowledgement checkbox, then Cancel and the action.

## 8. What should stay unchanged

- Fail-closed rule resolution and most-specific-wins precedence.
- Draft and publish with immutable history; templates.
- Calendar impact preview with the digest-checked confirm.
- The master-data deactivation guard and the friendly in-use message.
- The work-calendar guided setup.
- The Who follows what coverage view (inherited value plus source).
- The HR admin versus Company admin split for *managing* rules and structure.
- Mobile's permission-driven menu (make web match it).

## 9. How to verify the experience

| Check | Method | Pass |
|---|---|---|
| First-time setup without help | Moderated usability test, 5 HR users, starting from an approved empty company | ≥4 of 5 reach Attendance ready for 5 imported employees in under 30 min, with no dead ends |
| Counts agree everywhere | API plus web plus mobile tests on fixtures | Identical readiness numbers |
| No false "done" | Fixtures for each partial setup | Each partial setup shows the correct open item and reason |
| Safe changes | Back-dated publish and leave-year change fixtures | Impact shown; acknowledgement required; locked months untouched |
| HR admin works | HR_ADMIN with an employee record, on web | Can place and onboard staff; sees only permitted settings |
| Findability | Tree test | ≥4 of 5 first-click success on "grace period", "holiday", "Priya's rules", "night shift" |
