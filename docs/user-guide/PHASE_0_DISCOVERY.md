# User manual: Phase 0 discovery report

Date: 8 Dec 2026. Version inspected: `main` at `d82a86e`. This is a planning document for the manual's authors, not a page of the manual.

**How far to trust it.** Everything here comes from reading source code. Default role permissions were also checked with a read-only query on the local database (16 companies). **No screen was opened or clicked**, on web or mobile. Every item needs a screen check before it goes into the manual.

## 1. Repository state and safety

| Item | Value |
|---|---|
| Repository | `/media/varun/varun29/work/staff-spectrum/HRMS` (the session opened on `varun28`, an empty old mount) |
| Branch / HEAD | `main` / `d82a86e` (merge of PR #81 from `test`) |
| Working tree before this work | 10 modified or untracked paths, all under `docs/`, none under `docs/user-guide/`. Left untouched |
| What this phase added | This file only. Not staged or committed |
| Not done | No code, schema, settings or account changes. No migrations, seeds, branch switch, pull or server access |

`AGENTS.md` says to do all edits on `test`. You asked for no branch switching, so I stayed on `main`. The new file is untracked and will follow you if you switch.

## 2. Existing user documentation

| Document | What it is | Use for the manual |
|---|---|---|
| `docs/user-guide/SETTINGS_GUIDE.md` | The only end-user guide. 1,082 lines, plain English, covers the Settings screens | Keep and link to it. **Generated** from `apps/web/src/lib/settings-guide/content.json` (also shown in the app at `/app/settings/guide`), so do not hand-edit it |
| Gaps in that guide | Contents list has no Attendance Emails page; no Automation page | Fixing it means editing a file inside the web app: needs your approval |
| `documents/ATTENDANCE_ENGINE_GUIDE.md` / `.pdf` | Attendance rules explainer | Not reviewed for accuracy |
| `docs/product/` | Specifications and roadmap | Not evidence that a feature exists |
| `docs/product/STAFF_SPECTRUM_HRMS_FUNCTIONAL_GAPS.md` | Old gap register | **Out of date**: says employees cannot punch, HR cannot run onboarding, and there are no notifications, push or attendance export. Current code contradicts all of these |
| `docs/audits/settings-configuration-ux/` (8 Dec, untracked) | Settings and first-run audit | Strong source for setup order and pitfalls. Code-read only |
| `docs/audits/web-mobile-parity/CURRENT_STATUS_2026-12-07.md` | Parity status | Good source. Says no device or running-API verification was done |
| `docs/tutorila/`, `docs/modules/` | Developer material | Not for end users |

There is no employee, manager, HR, platform, setup, workflow, FAQ or troubleshooting guide.

## 3 and 5. Feature inventory with web and mobile availability

Roles: **E** Employee, **RM** Reporting Manager, **BM** Branch Manager, **HR** HR Administrator, **CA** Company Administrator, **PA** Platform Administrator.
Availability: **Yes** screen found, **Partial**, **No**.
Docs: **SG** covered only as a setting in the Settings Guide, **None** not documented.

### Account and access

| Feature | Who | Web | Mobile | What the user does | Needs | Docs |
|---|---|---|---|---|---|---|
| Register a company | New customer | Yes | Yes | Create company and first admin | Platform approval may be required (on by default) | None |
| Verify email | New admin | Yes | Yes | Confirm address from an email link | Email delivery | None |
| Sign in, sign out | All | Yes | Yes | Access the app | Account | None |
| Forgot / reset password | All | Yes | Yes | Reset by email link | Email delivery | None |
| Change password while signed in | All | No | No | Not available; use Forgot password | | None |
| Accept invitation | Invited user | Yes | Yes | Set up the account | Invitation (7 days) | None |
| Two-step verification | All | No | No | Not found | | None |
| Notifications (list, mark read, dismiss) | All | Yes | Yes | Open the related item | | None |
| Notification preferences | All | No | No | Not available | | None |
| Push notifications | All | No | Yes | Phone alerts | Push set up in the app build (unverified) | None |

### Employee self-service

| Feature | Who | Web | Mobile | What the user does | Needs | Docs |
|---|---|---|---|---|---|---|
| Home / dashboard | E | Yes | Yes | See today, pending items | Linked employee record | None |
| Punch in / out | E | Yes (no location) | Yes (location) | Record attendance | Shift, policy, calendar | None |
| Face punch with liveness | E | No | Yes | Punch by face | Face service enabled on the installation (off by default), approved enrolment | None |
| Face enrolment | E | Status only | Yes | Capture face, await approval | HR/admin opens enrolment | None |
| Start / end a break | E | No | No | **Server only.** Recorded breaks show on the day timeline | | None |
| My attendance and day detail | E | Yes | Yes | See status, late, early, hours | | None |
| My Calendar | E | Yes | Yes | Shifts, holidays, weekly offs | Work calendar | None |
| Monthly attendance statement | E | Yes | Yes | Download | | None |
| Attendance correction | E | Yes | Yes | Request, cancel, track | Correction policy | SG |
| Overtime | E | View | View | See detected overtime and its status. **There is no "request overtime"** | Overtime policy | SG |
| Apply for leave, withdraw, history | E | Yes | Yes | Apply and track | Leave type, published and assigned policy | SG |
| Leave attachment | E | Text reference | Text reference (screen check needed) | **Not a file upload** | | None |
| Leave balances | E | Yes | Yes | View balances | | None |
| Shift swaps | E | Yes | Yes | Request, agree, turn down, withdraw | Published roster | None |
| My Profile | E | View | View | Personal, employment, assignment, pay, statutory, bank | | None |
| Edit own profile or upload documents | E | No | No | HR does this | | None |
| Payslips | E | Yes, print / save as PDF | Yes, PDF | View and save | Finalised pay run | None |
| Fill in onboarding form | New joiner | Yes | Yes | Submit details and documents by link | Invitation | None |

### Manager

| Feature | Who | Web | Mobile | What the user does | Needs | Docs |
|---|---|---|---|---|---|---|
| Approvals inbox (one place) | RM, BM, HR, CA | No (per-page queues) | Yes | Decide requests | Approve permission | None |
| Approve / reject leave | RM, BM, HR, CA | Yes | Yes | Decide; may treat a shortfall as unpaid leave | Being the current approver | None |
| Approve / reject corrections | RM, BM, HR, CA | Yes | Yes | Decide | Same | SG |
| Approve / reject overtime | RM, BM, HR, CA | Yes | Yes | Decide; may approve fewer minutes | Same | SG |
| Team leave balances | RM, BM, HR, CA | Yes | Yes | View | | None |
| Team attendance and insights | BM, HR, CA | Partial for BM (no menu link) | Yes | Monitor | **RM has no access by default** | None |
| Employee directory | BM, HR, CA | Partial for BM (no menu link) | Yes | View | **RM has no list** | None |

| Approve / decline shift swaps | CA | Yes | Screen check needed | Final decision after the colleague agrees | Roster management permission | None |

Rejection reason: **not required** for leave, corrections or overtime (server and web dialogs). Mobile not checked.

### HR and company administration

| Feature | Who | Web | Mobile | What the user does | Docs |
|---|---|---|---|---|---|
| Company dashboard | CA | Yes | Yes (web has extra panels) | Headcount, approvals, alerts | None |
| Employee list, create, edit, confirm | HR, CA | Yes | Yes | Manage records | None |
| Placement, manager, transfer, promote | HR, CA | Yes | Yes | Effective-dated changes. See HR limit in section 4 | None |
| Salary, statutory, bank, documents | HR, CA | Yes | Yes | Maintain and review | None |
| Separation (terminate) | HR, CA | Yes | Screen check needed | End employment | None |
| Employee export | HR, CA | Yes (CSV) | Screen check needed | Download | None |
| Employee bulk import | HR, CA | No | No | **Server only** | None |
| Onboarding cases | HR, CA | Yes | Yes | Invite, review, activate, cancel | None |
| Users, roles, assigned branches | CA | Yes | Yes | Invite (one role per invitation), then add roles with **Manage roles** | SG |
| Send a login invitation from an employee record or activated onboarding case | HR, CA | Yes | Screen check needed | Give an employee access | None |
| Shifts | CA | Yes | Yes | Create and publish | SG |
| Rosters and coverage | CA manages | Yes | Yes | Plan and view schedules | None |
| Team attendance, calendar, mismatches, day fixes | HR (view), CA | Yes | Yes | Monitor and repair | None |
| Attendance reports, muster register, statements | HR, CA | Yes | Yes (device check needed) | Export CSV and statements | None |
| Attendance periods (lock month) | CA | Yes | Yes | Close and reopen | SG |
| Geofences | CA | Yes | Yes | Define workplaces | SG |
| Face enrolment management | CA | Yes | Yes | Open, approve | None |
| Attendance, overtime, correction policies | CA | Yes | Yes | Create, publish, assign | SG |
| Work calendars, holidays, weekly offs | HR, CA | Yes | Yes | Configure | SG |
| Rules by Group, Check a Person's Rules | CA (HR can open on mobile; what HR can change needs checking) | Yes | Yes | Assign and verify rules | SG |
| Leave types, policies, year, rules, minimums | CA | Yes | Yes | Configure | SG |
| Leave on behalf, adjust balance, reassign, cancel approved | HR, CA | Yes | Screen check needed | Administer leave | None |
| Leave report / export | | No export found | No export found | | None |
| Salary components, structures, statutory rates | HR, CA | Yes | Yes | Configure pay | SG |
| Pay runs (create, compute, review) | HR, CA | Yes | Yes (action-level check needed) | Prepare payroll | None |
| Approve, finalise, mark paid | CA | Yes | Screen check needed | The person who last computed cannot approve | None |
| Bank advice file | CA | Yes (CSV) | Screen check needed | Download | None |
| Company profile and structure (legal entities, branches, departments, designations, grades) | CA | Yes | Yes | Configure | SG |
| Setup checklist | CA | Yes | Yes | Track setup | SG |
| Automation Centre | CA manages, HR views | Yes | No | Rules, templates, dry run, history, retry | None |
| Attendance emails | CA | Yes | No | Daily and weekly summaries | None |

Prerequisites for these admin tasks are not fully mapped yet; Phase 4 will record them task by task. Confirmed now: invitations depend on email delivery, and an HR Administrator or Branch Manager who is not also a Company Administrator needs at least one assigned branch.

### Platform administration (web only, separate sign-in at `/platform/login`)

There is no sign-up screen for the first platform administrator; it is created by whoever runs the installation. Later ones are added in the console.

| Feature | What the user does | Docs |
|---|---|---|
| Dashboard | Overview | None |
| Companies | Approve, reject, suspend, reactivate, terminate, change subscription, unlock admin, resend verification | None |
| Platform admins | Add, disable, enable, reset password | None |
| Audit log, Emails, System logs | Review | None |

### Not found in the application

Recruitment, performance, expenses, assets, helpdesk and billing screens. Do not document them as features.

## 4. Roles and permissions

There are **five fixed company roles** plus the platform administrator. There is no role editor. A user can hold more than one role.

**The two manager roles include no self-service.** A manager also needs the **Employee** role to punch, see their own attendance, apply for leave or view payslips.

| Role | Reach | Can | Cannot (by default) |
|---|---|---|---|
| Employee | Self | Punch, see own records, request corrections, apply for leave, view payslips | Edit own record |
| Reporting Manager | Their reporting line | Approve leave, corrections, overtime; see team leave balances | See team attendance or the employee list |
| Branch Manager | Assigned branches | View branch employees and attendance; team leave balances | Approve anything unless also the named approver |
| HR Administrator | Company, or assigned branches | Employees, onboarding, calendars and holidays, attendance viewing, approvals, leave administration, payroll preparation, view automation | Company structure, shifts, rosters, attendance/leave policies, geofences, period locks, the Users page (but can send login invitations to employees), approve payroll, company dashboard |
| Company Administrator | Whole company | Everything company-level | Platform functions |
| Platform Administrator | All companies | Platform console | |

**Department head** is not a role: it is an assignment that can act as an approval stage. Leave approval chains can include Manager, Department head and HR stages; corrections and overtime use Manager and HR stages only. The policy decides.

**Shift swaps and face enrolment are approved by the Company Administrator only** by default.

### Behaviour the manual must warn about

These affect whether instructions can be followed. They look like product defects rather than intended behaviour, and need your decision.

1. **HR Administrator cannot load branches, departments, designations, grades, legal entities or shifts.** Those pick-lists will fail for HR when placing an employee (permission checks confirmed in code; screen behaviour not checked).
2. **HR Administrator has no company dashboard.** With a linked employee record, web shows them the **employee-only menu**. Without one, the dashboard shows a "no permission" message.
3. **Branch Manager on web** gets the employee menu, so team screens have no menu link. Mobile shows them.
4. **Reporting Manager** has no team attendance view. Whether their reports' requests all appear in the web list screens still needs checking.
5. **Web punch sends no location.** Where a geofence is enforced, expect web punches to be refused (screen check needed).
6. **A newly registered company is read-only** until a platform administrator approves it (default setting).
7. **Face enrolment wording:** the web page tells the employee their capture is waiting for **HR** approval, but by default only the Company Administrator can approve it.

From the 8 Dec settings audit, **not re-checked by me**: the setup checklist omits items needed to place an employee; publishing a policy with a past date recalculates unlocked days although the screen says otherwise; the timezone cannot change once attendance exists; company "working days" has no effect.

## 6. Missing documentation and open gaps

**Missing:** everything except settings reference: getting started, company setup walkthrough, employee, manager, HR, company admin and platform guides, workflows, reports, troubleshooting, FAQ, screenshots.

**Still to verify on screen** (code reading cannot settle these):

- Exact button labels, field lists, mandatory fields and defaults on every form.
- Action-level web/mobile parity on screens that exist on both.
- Whether emailed links open the mobile app or the browser.
- Which features your real installation has switched on: email, push, face verification, company approval.
- Anything on a physical phone. iOS is unverified.

## 7. Proposed manual structure

```
docs/user-guide/
  README.md              index by role and by task
  getting-started/       sign in, accounts, navigation, notifications, who can do what
  company-setup/         first-time checklist and steps
  SETTINGS_GUIDE.md      existing, stays where it is
  settings/              only what the generated guide lacks (who can change, web/mobile, warnings)
  employee/
  manager/
  admin/                 HR and Company Administrator, each task labelled with who can do it
  platform-admin/
  workflows/             end-to-end guides with diagrams
  reports-and-exports.md
  help/                  troubleshooting and FAQ by role
  screenshots/
  coverage-report.md
```

Changes from your suggestion: no separate `feature-guides/` or `web-and-mobile/` folders. Each task page carries its own **Web** and **Mobile** steps, with one availability table in `getting-started/`. This avoids writing every instruction twice.

## 8. Writing plan

| Phase | Delivers | Depends on |
|---|---|---|
| 1 | Getting started, accounts, navigation, company setup, settings additions | Decisions below |
| 2 | Employee guide (web and mobile) | Employee test account; a phone or emulator |
| 3 | Manager guide | Manager and branch manager accounts with pending requests |
| 4 | HR and Company Administrator guide, reports | HR and admin accounts with sample data |
| 5 | Platform administrator guide | Platform admin account |
| 6 | Workflows, troubleshooting, FAQ | Phases 1–5 |
| 7 | Screenshots, link check, coverage report | Safe demo data |

Screen verification and screenshots happen **inside each phase**; phase 7 is the final sweep. Each phase ends with a review report.

## Decisions needed before Phase 1

1. **Where may I check screens and take screenshots?** A web app, API and database are already listening locally. Checking screens needs sign-in accounts and sample data, and creating those changes the database, which your rules forbid. Options: you provide demo accounts on a demo company (recommended); you allow a separate throwaway database (this means running migrations and seeding it); or write from code with screenshot placeholders. Keep real client data (for example `documents/technobeala-import/`) out of any screenshot.
2. **The HR and manager limits in section 4:** document the app as it behaves today (recommended), or wait for fixes?
3. **Product name** for the manual. The app text says "Krewoxa"; the repository says "Staff Spectrum HRMS".
4. **Structure** in section 7: approve or change.
