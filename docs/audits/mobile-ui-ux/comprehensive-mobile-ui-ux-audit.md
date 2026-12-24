# Krewoxa HRMS Mobile: Comprehensive UI/UX Audit

| | |
|---|---|
| Date | 22 December 2026 |
| App | `apps/mobile` (`hrms_mobile` 0.1.0+2, Flutter) |
| Code audited | Branch `test`, commit `84141df`, **including the uncommitted work in the tree** (new roster screens, new employee detail screens) |
| Type | Read-only audit. No Dart, theme, test, golden or configuration file was changed |
| Paths | Relative to `apps/mobile/lib/` unless stated otherwise |

**How statements are labelled**

| Label | Meaning |
|---|---|
| **Confirmed** | Seen in the source, in a render, or measured |
| **Design observation** | A judgement about consistency or clarity. Not a defect |
| **Potential risk** | The code allows it, but it was not reproduced |
| **Recommendation** | A proposal. Nothing has been implemented |
| **Unverified** | Not tested here. See section 19 |

---

## 1. Executive summary

The app is functionally broad and its foundations are sound: permission-driven navigation, honest failure states on Home and the Dashboard, a semantic icon registry, a good leave application form and a strong "Why this result" attendance day view. It does not need a rewrite.

Its problems fall into five groups:

1. **Some screens cannot be reached.** Employees have no route to their published roster. Managers who tap "Shift Rosters" now get their own roster instead of the planning screens. Administrators get the new Roster screen, which has no link to the Week, Month, Day and List views. This comes from **uncommitted work in the tree**, so it can be corrected before it is committed.
2. **Some screens state things that are not true.** Password reset says "Check your email" when the request failed. An incomplete day is shown as "Half-day", and a configuration error as "Absent". Several load failures look like empty lists.
3. **High-consequence actions are too easy.** Approving a pay run, locking payroll inputs and verifying a whole onboarding case each run on one tap.
4. **The visual system is really several systems.** There are 164 distinct hard-coded colours, 22 font sizes, 7 card styles and 5 status chip styles. This is the main reason the app feels less polished than its features deserve.
5. **Accessibility gaps are concentrated in shared parts.** Status chips measure between 2.07:1 and 3.15:1 against a 4.5:1 minimum. Form labels ignore the phone's text size setting. Fixing a few shared widgets repairs most screens.

| Priority | Count | Meaning used here |
|---|---|---|
| P0 | 0 | App unusable, data loss or a security exposure for most users |
| P1 | 12 | A task is blocked, information is wrong, or a consequential action is unprotected |
| P2 | 28 | Clear friction, inconsistency or an accessibility failure with a workaround |
| P3 | 14 | Polish and maintenance |

**Recommended first step:** Phase 1 in section 18. It corrects wrong information, restores unreachable screens and adds the missing confirmations. It is mostly small, local changes and needs no redesign.

---

## 2. Scope and audit methodology

| Activity | What was done |
|---|---|
| Source inspection | Router, navigation, theme, shared widgets, and the employee, manager, HR and admin screens. Depth per screen is given in section 4 |
| Reachability | Searched for every constructor call and route string to find screens that nothing opens |
| Rendering | The app's own render harness was run in a **copy outside the repository**, with fixture data. 89 views (screens, sheets, dialogs and role variants) |
| Widths | 320, 360, 390, 412 and 480 dp at text scale 1.0 |
| Text scales | 1.15, 1.3, 1.5 and 2.0 at 360 dp, and 2.0 at 320 dp |
| Accessibility | Flutter's tap target (48 dp), labelled target and text contrast guidelines at 390 dp, plus WCAG contrast calculated from the colour tokens |
| Counts | Text searches over `lib/`. Treat them as accurate to within a few items |

Limits that affect how to read this report:

- Renders come from widget tests with fixture data, not from a phone or a live server.
- Render artefacts (blocked-out bold text, a missing logo, repeated names) were ignored.
- Flutter's contrast check misreads small antialiased text, so contrast claims here rely on calculated ratios, not on that check.
- No test, analyzer or build was run in the repository.

---

## 3. Repository and architecture overview

| Area | Finding |
|---|---|
| Size | About 62,000 lines of Dart in `lib`, of which about 34,000 are in feature presentation folders |
| State and routing | Riverpod 2; go_router 14 with a six-branch `StatefulShellRoute`; Dio |
| Navigation source | `core/nav/nav_entries.dart` drives both the More menu and the route guards |
| Two surfaces | *Employee* (Home at `/app/home`) and *Administrator* (Dashboard at `/app/dashboard`), chosen in `core/auth/surface.dart` |
| Shared screen engines | `ResourceListScreen`, `RequestListScreen`, `SpecFormScreen`, `PolicySetupScreen`, `AsyncListScreen`, `DecisionCenterView` |
| Theme | `core/theme/app_theme.dart`, `app_colors.dart`, `employee_tokens.dart`. Everyone receives the employee light theme; `AppTheme.light` and `AppTheme.dark` are not used at runtime |
| Icons | `AppIcon` registry with a guard test |
| Largest screens | `dashboard_screen.dart` (1,617 lines), `face_enrollment_screen.dart` (1,350), `attendance_insights_screen.dart` (1,079) |

**Strength worth protecting:** the shared engines. One good change to `SpecFormScreen` or `ResourceListScreen` improves dozens of screens, so most of the roadmap targets them.

**Design documentation is out of date (Confirmed).** `apps/mobile/DESIGN.md:91` names Inter; the app uses IBM Plex Sans. It asks for no new gradients, while `HeroCard` and the employee header use blue gradients.

---

## 4. Complete screen inventory

The tables list 91 screens. Eighteen of them are configuration lists that share one engine, so they were checked through the engine and a sample.

**Depth:** *Full* = source read and rendered. *Source* = source read, not rendered with real content. *Skim* = partly read, with a render where noted.

### Authentication and account

| Screen | Source | Reached from | Depth |
|---|---|---|---|
| Splash | `features/splash/splash_screen.dart` | App start | Source |
| Sign in | `features/auth/presentation/login_screen.dart` | Signed out | Full |
| Register company | `…/auth/presentation/register_screen.dart` | Sign in | Full |
| Forgot password | `…/auth/presentation/forgot_password_screen.dart` | Sign in | Full |
| Reset password | `…/auth/presentation/reset_password_screen.dart` | Email link | Full |
| Verify email | `…/auth/presentation/verify_email_screen.dart` | Email link | Full |
| Accept invitation | `…/auth/presentation/accept_invite_screen.dart` | Email link | Full |
| Profile unavailable | `…/auth/presentation/profile_unavailable_screen.dart` | Session restore failure | Skim |
| Candidate onboarding | `features/onboarding/presentation/public_onboarding_screen.dart` | Email link | Full |
| My profile | `features/profile/presentation/profile_screen.dart`, `my_profile_view.dart` | Home avatar, More | Full |

### Employee self-service

| Screen | Source | Reached from | Depth |
|---|---|---|---|
| Employee Home | `features/home/presentation/employee_home_screen.dart` | Tab | Full |
| My attendance | `features/attendance/presentation/my_attendance_screen.dart` | Tab | Full |
| My calendar | `…/attendance/presentation/my_calendar_screen.dart` | More | Full |
| Face attendance setup | `…/attendance/presentation/face_setup_screen.dart` | Home card | Full |
| Face enrolment, liveness | `…/face_enrollment_screen.dart`, `face_liveness_capture_screen.dart` | Setup, punch | Source |
| Leave | `features/leave/presentation/leave_applications_screen.dart` | Tab | Full |
| Apply for leave | `…/leave_apply_screen.dart` | Leave, Home | Full |
| Leave detail | `…/leave_application_detail_screen.dart` | Leave, Approvals | Full |
| Leave balances | `…/leave_balances_screen.dart` | Leave, More | Full |
| Corrections, Overtime | `core/requests/request_screens.dart` | More, Home | Full |
| Shift swaps | `…/attendance/presentation/shift_swaps_screen.dart` | More | Full |
| **My roster** | `…/attendance/presentation/roster/my_roster_screen.dart` | **No link for ordinary employees.** Managers reach it by tapping "Shift Rosters" | Full |
| Payslips | `features/payroll/presentation/my_payslips_screen.dart` | Tab | Full |
| Payslip | `…/payslip_screen.dart` | Payslips | Full |
| Notifications | `features/notifications/presentation/notifications_screen.dart` | Bell, More | Full |
| More | `features/shell/settings_hub_screen.dart` | Tab | Full |

### Manager and HR

| Screen | Source | Reached from | Depth |
|---|---|---|---|
| Dashboard | `features/dashboard/presentation/dashboard_screen.dart` | Admin Home tab | Full |
| Approvals | `features/approvals/presentation/approvals_screen.dart` | More, Home, Dashboard | Full |
| Leave decision centre | `…/leave_decision_center_screen.dart` | Leave tab | Full |
| Corrections decision centre | `…/regularization_decision_center_screen.dart` | More | Full |
| Employees | `features/employees/presentation/employees_screen.dart` | Tab | Full |
| Employee detail | `…/employee_detail_screen.dart` | Employees | Full |
| Full employee record | `…/employee_full_record_screen.dart`, `employee_record_sections.dart` | Employee detail | Source |
| Employee documents | `features/profile/presentation/employee_documents_panel.dart` | Employee detail | Source |
| Team attendance | `…/team_attendance_screen.dart` | More, Dashboard | Full |
| Attendance day detail | `…/attendance_day_detail_screen.dart` | Team lists, calendars | Source |
| Attendance calendar, person view | `…/attendance_calendar_screen.dart`, `employee_attendance_profile_screen.dart` | More | Full |
| Attendance insights | `…/attendance_insights_screen.dart` | More | Skim, rendered |
| Drill-down, days that need fixing | `…/attendance_drill_screen.dart`, `attendance_mismatches_screen.dart` | Insights, Team | Skim |
| Mark attendance | `…/mark_attendance_screen.dart` | Team attendance | Full |
| Attendance periods, period detail | `…/attendance_periods_screen.dart`, `attendance_period_detail_screen.dart` | More | Skim, list rendered |
| Roster (Schedule, Coverage) | `…/roster/roster_home_screen.dart` | More, Dashboard. **Administrators only** | Full |
| Add to roster | `…/roster/add_to_roster_flow.dart` | Roster | Skim, first step rendered |
| Roster swap requests | `…/roster/roster_swap_requests_screen.dart` | Roster | Skim |
| **Week, Month, Day, List rosters** | `workforce_roster_screen.dart`, `roster_calendar_screen.dart`, `shift_board_screen.dart`, `rosters_screen.dart` | **Only from one another** | Skim, all rendered |
| Onboarding cases, case detail | `onboarding_cases_screen.dart`, `onboarding_case_detail_screen.dart` | More | Source; list rendered |
| Invitation composer | `invitation_composer_screen.dart` | Case detail | Skim |

### Payroll, organisation and administration

| Screen | Source | Depth |
|---|---|---|
| Pay runs | `features/payroll/presentation/pay_runs_screen.dart` | Full |
| Pay run detail, employee pay | `pay_run_detail_screen.dart`, `pay_run_employee_screen.dart` | Source |
| Salary setup, bulk assignment | `salary_setup_screen.dart`, `bulk_assign_salary_dialog.dart` | Skim |
| Statutory rates | `statutory_rates_screen.dart` | Skim, rendered |
| Company setup checklist | `features/onboarding/presentation/setup_screen.dart` | Full |
| Users and roles | `users_screen.dart` | Full |
| Company profile | `features/organisation/presentation/company_profile_screen.dart` | Skim, rendered |
| Work calendar setup | `work_calendar_setup_screen.dart` | Skim. Rendered without content |
| Calendar change impact | `change_impact_screen.dart` | Skim |
| Leave year | `features/leave/presentation/leave_year_setting_screen.dart` | Full |
| Policy setup, rules by group, check a person's rules | `policy_setup_screen.dart`, `policy_assignments_screen.dart`, `policy_resolution_screen.dart` | Skim, rendered |
| Workplace geofences | `geofences_screen.dart` | Full |
| Delete shift | `shift_delete_screen.dart` | Skim |
| Branches, departments, designations, grades, legal entities, shifts, holiday calendars, weekly-off patterns, work calendars, leave types, leave policies, combination rules, statutory minimums, attendance, overtime and correction policies, salary components, salary structures | `core/resource/resource_screens.dart` with one configuration each | Engine: full. Rendered: branches, departments, shifts, holiday calendars, salary structures, leave policies, attendance policies |

### Code nothing opens (Confirmed by constructor search)

`WeeklyScheduleScreen`, `AttendanceSelfScreen`, `AttendanceReportsScreen`, `EmployeeOverview` (and, through it, `EmployeeInsights`), `LeaveBalanceStrip`, `EmployeeFormScaffold`, `ProgressTrack`, `RequestRow`, `BarChart`.

### Not present in the app

Company announcements, a team directory for ordinary employees, notification preferences, a language setting, and in-app help were not found. They are listed as absent, not as defects.

---

## 5. Role-by-role experience evaluation

The API supplies no fixed "Manager" or "Employee" role. Roles are configured per company; the codes seen are `COMPANY_ADMIN`, `HR_ADMIN`, `BRANCH_MANAGER`, `REPORTING_MANAGER` and `EMPLOYEE`. The app decides by permission.

| Role | Works well | Main obstacles | Rating |
|---|---|---|---|
| **Employee** | Punch from Home, leave form, payslips, clear retry states | Cannot see their roster; day statuses can be wrong; leave balance is not on Home; profile corrections have no request route | Good base, gaps in self-service |
| **Manager** | One Approvals inbox, Team attendance ranks people needing attention | **Cannot reach roster planning**, even with the roster permission; Approvals is not a tab; swaps are missing from the inbox; account is labelled "Employee account"; People list sits below a full screen of figures | Fair |
| **HR** | Dashboard blocks fail independently; employee search; onboarding next-step card | Employment record shows internal IDs; filters and export cover loaded rows only; "Verify all" has no confirmation | Fair |
| **Administrator** | Searchable More menu; setup checklist; policy templates | Two of six tabs are personal pages. With no employee record, Attendance is a permanent dead end | Weakest fit |
| **Candidate** (public link) | Step count, save per section, clear rejected and verified banners | System Back leaves the wizard without warning; no camera capture | Fair |

### Which administration screens suit a phone (Recommendation)

| Classification | Screens |
|---|---|
| Suitable for mobile | Dashboard, Approvals, Employees, Employee detail, Team attendance, day detail, Mark attendance, Onboarding review, Users, Geofences ("Use my current location" is better on a phone than on web) |
| Simplified mobile version only | Attendance insights (Today tab), Pay runs (status, approve, issues), Attendance periods (status and blockers), Branches, Departments, Designations, Grades, Shifts, Holidays |
| Better on web | Salary structures and components, statutory rates, leave and attendance policy authoring, combination rules, statutory minimums, rules by group, work calendar design, bulk salary assignment |
| Needs a mobile-specific workflow | Roster planning, pay run approval, document verification, bulk approvals |

"Better on web" means: keep the screen readable on mobile and say that detailed editing is easier on web. It does not mean removing access.

---

## 6. Overall visual design audit

### Design language

**Design observation.** Individual screens are tidy, but they look as if they come from different products. The clearest example is the header: the Dashboard, the admin Leave tab and the corrections list use a solid blue header, while every other screen uses white.

### Typography

**Confirmed.** 22 distinct `fontSize` values are written into widgets, from 8 to 32.

| Size | Uses | Comment |
|---|---|---|
| 12 | 242 | The most common size in the app. It carries body text, not only captions |
| 14 | 110 | |
| 11, 11.5 | 75 | Below a comfortable minimum for reading |
| 13, 12.5, 14.5, 15, 17, 19 | about 100 | In-between sizes that blur the hierarchy |
| 8, 9, 10, 10.5 | 16, plus the 10.5 navigation labels | Too small for meaningful text |

**Recommended scale**

| Role | Size / weight | Use |
|---|---|---|
| Display figure | 28 / 700 | Net pay, one number per screen |
| Page title | 20 / 700 | App bar |
| Section title | 16 / 700 | Card and section headings |
| Body strong | 14 / 600 | Row titles, values |
| Body | 14 / 400 | Default reading text |
| Caption | 12 / 500 | Dates, hints, chips. Smallest permitted size |

### Colour

**Confirmed.** 610 `Color(0x…)` literals (398 in feature folders) with 164 distinct values, and 54 uses of raw Material colours such as `Colors.green`.

- **Two brand blues.** `#004AC6` (`core/theme/app_theme.dart:46`) on switches and the selected Employees filter, and `#2563EB` on buttons and navigation. They appear together on the Employees screen.
- **Three near-black inks:** `#102A43`, `#0F172A`, `#111827`.
- **At least five card borders:** `#E4E7EB`, `#E2E8F0`, `#D5DBE3`, `#DDE3EA`, `#E5E9F2`.
- **Status colours are used directly as text**, which causes the contrast failures in section 11.

### Icons

**Confirmed.** The `AppIcon` registry is a good foundation and Material Symbols are adequate. **There is no evidence that supports replacing the icon provider.** The remaining work is adoption: about 457 direct `Icons.*` references remain against 77 `AppIconView` uses.

- Every configuration list row uses the same folder icon (`core/resource/resource_screens.dart:186`).
- Almost every notification uses the same bell (`features/notifications/presentation/notifications_screen.dart:243`).
- The payslip row shows a download icon that does not download (finding CUX-14).

### Competing components

| Need | Versions in use today | Recommended standard |
|---|---|---|
| Card | `AppCard` (34 uses), `RosterCard` (23), `SpCard` (14), `EmployeeListGroup` (11), `DashPanel` (8), `DdCard` (4), `DecisionCardShell`, plus inline containers | `AppCard`: white, 1 px border, radius 12, no shadow |
| Status chip | `StatusChip` (43), `SpChip` (5), `EmployeeStatusChip`, `RosterStatusBadge`, `_Look` | `StatusChip`, with the accessible colours of `EmployeeStatusChip` |
| Empty and error | `StateMessage` (92), `EmployeeEmptyState`, `HomeSectionError`, roster `_StateCard`, plain text | `StateMessage` plus one compact inline version |
| Main action | `StitchFab` full width (8), extended FAB (5), sticky bar, inline button | Sticky bar for forms, extended FAB for lists |
| Tabs and filters | `SegmentedButton`, `TabBar`, `DecisionTabBar`, `_tabPills`, `ChoiceChip`, custom month switch | `TabBar` for sections, `ChoiceChip` for filters, `SegmentedButton` for views |

Corner radii in use include 3, 4, 5, 6, 8, 9, 10, 12, 14, 16, 18, 20, 24 and 28.

### Wording

**Confirmed.** Single ideas have several names:

| Idea | Words in the app |
|---|---|
| Recording attendance | "Mark Attendance", "Punch out", "Punch in instead", "Clocked-in", "Check-in", "Face punch" |
| Fixing attendance | "Regularize", "Corrections", "Attendance Corrections", "regularization workflow" |
| Waiting for a decision | "Pending", "Awaiting approval", "Needs your action" |

**Recommendation:** use "Punch in / Punch out", "Correction" and "Awaiting approval" everywhere.

---

## 7. Screen-by-screen findings

Finding numbers (CUX-nn) refer to the register in section 15. "Evidence" there gives source lines.

### 7.1 Employee Home

| | |
|---|---|
| **Purpose** | See today's state, punch, and reach common tasks |
| **Usability problems** | The status sentence ("Punched in") is the last line of the card, in 12 px. The main button says "Mark Attendance" to go in and "Punch out" to go out. The most asked question, "how much leave do I have?", is not answered, although Home already loads the balances (CUX-25) |
| **Visual problems** | A green or amber dot sits beside "TODAY'S SHIFT" with no explanation. The face setup card has a different corner radius and shadow from the punch card |
| **Hierarchy problems** | The button outranks the state it depends on |
| **Navigation / interaction** | The quick action "Attendance calendar" opens "My calendar"; HR has a different screen also named "Attendance Calendar". The shift pill is about 24 dp high |
| **Recommended redesign** | Lead with the state, then the action, then two useful facts |
| **Suggested structure** | 1. "Punched in at 9:04 AM · 3h 12m" as a 16 px heading. 2. Shift hours. 3. One button, "Punch out". 4. Text link, "Punch in instead". 5. Row: next leave, leave available. 6. Waiting for a decision. 7. Shortcuts |
| **Components** | `AppCard`, `StatusChip` with words instead of the bare dot |
| **Accessibility** | Put the state in the button's screen reader hint; raise the shift pill to 48 dp |
| **Priority / benefit** | P2. Fewer wrong or doubtful punches, fewer trips to other tabs |
| **Source** | `features/home/presentation/employee_home_screen.dart` |

Keep: per-section error and retry, stale-data notice, both punch directions available.

### 7.2 My attendance (tab)

| | |
|---|---|
| **Purpose** | Review the month and one day |
| **Usability problems** | A missing punch is shown as "Half-day" and a configuration error as "Absent" (CUX-05). There is no way to open the day's details or raise a correction (CUX-23) |
| **Visual problems** | At 320 dp the title becomes "My atte…". At text scale 2.0 the month name is cut off |
| **Hierarchy problems** | Totals and a legend sit between the calendar and the selected day, so a tap on a date changes something further down the page |
| **Navigation / interaction** | A dead end: every useful next step is elsewhere |
| **Recommended redesign** | Make the selected day an action card and use truthful statuses |
| **Suggested structure** | Month switcher on its own row, calendar, selected day card (status, in, out, hours, reason) with "View details" and "Request correction", then month totals |
| **Components** | One shared month calendar for this screen, My calendar and the person view |
| **Accessibility** | Replace `#94A3B8` day numbers (2.4:1 on the page background); cells are 44 dp high |
| **Priority / benefit** | P1. Employees can trust the page and fix a wrong day where they see it |
| **Source** | `features/attendance/presentation/my_attendance_screen.dart` |

### 7.3 My calendar

| | |
|---|---|
| **Purpose** | See working days, weekly offs, holidays and leave |
| **Problems** | No back button although it is a pushed screen (CUX-24). It says "Regular Shift" when only the day type is known. It overlaps heavily with the Attendance tab |
| **Recommended redesign** | Merge into one calendar with two layers, "Attendance" and "Schedule", and add the published shift from My roster |
| **Suggested structure** | App bar with back, month row, segmented Attendance / Schedule, calendar, selected day card |
| **Accessibility** | The Month / Week / List control is 40 dp high; text scaling is capped at 1.15 in the header |
| **Priority / benefit** | P2. One place to answer "when am I working?" |
| **Source** | `features/attendance/presentation/my_calendar_screen.dart` |

### 7.4 Leave

| | |
|---|---|
| **Purpose** | See balance and requests, apply |
| **Usability problems** | Tabs filter only the pages loaded so far, and "Load more" is hidden when a tab is empty, so older requests can look missing (CUX-32). A failed balance load leaves no message |
| **Visual problems** | The balance strip has a fixed 92 dp height. It overflows at text scale 1.15 and clips the figure from 1.3 (CUX-17) |
| **Hierarchy problems** | Good: balance, requests, one main action |
| **Recommended redesign** | Keep the layout. Let cards size to their content and filter on the server |
| **Suggested structure** | Balance cards in a wrapping row, tabs with counts, list, extended FAB |
| **Accessibility** | Tabs are 40 dp high; the date tile breaks "24" across two lines at scale 2.0 |
| **Priority / benefit** | P2. Balance readable for everyone |
| **Source** | `features/leave/presentation/leave_applications_screen.dart` |

### 7.5 Apply for leave and leave detail

| | |
|---|---|
| **Purpose** | Submit and follow a request |
| **Usability problems** | Balances appear twice. No warning was found when the chosen days exceed the balance. A supporting document is only a typed reference. The detail screen shows "3.00 day(s)", "Approval chain" and "Attachment reference —" |
| **Hierarchy problems** | On the detail screen, approve and reject sit at the top and scroll away |
| **Recommended redesign** | Show the balance inside each leave type choice and a live summary, "3 days · 5 left after this" |
| **Suggested structure** | Type, dates, day-by-day summary, reason, sticky Submit. Detail: status and dates, who decides next, history, sticky actions |
| **Components** | Shared sticky action bar |
| **Accessibility** | Field labels do not follow text size (CUX-18) |
| **Priority / benefit** | P2. Fewer rejected requests |
| **Source** | `leave_apply_screen.dart`, `leave_application_detail_screen.dart` |

### 7.6 Payslips

| | |
|---|---|
| **Purpose** | See and save pay documents |
| **Usability problems** | The download icon opens the payslip instead of downloading. The list says "Finalised" and "Paid on 30 Nov" for a payslip whose detail chip says "Paid" (CUX-14). "YTD" is the calendar year with no explanation (CUX-47) |
| **Visual problems** | Opened from the list, the title is built twice: "Payslip · November 2026 · November 2026". The detail date is "2026-11-30" |
| **Navigation / interaction** | Two equal download actions; share and print show no progress and no error |
| **Recommended redesign** | Make the icon real, use one status word, one title |
| **Suggested structure** | List: month, net pay, one status, working download button. Detail: net pay, earnings, deductions, days, one sticky "Download PDF" |
| **Accessibility** | Both screens overflow at text scale 2.0 (CUX-38) |
| **Priority / benefit** | P2. Pay documents must look reliable |
| **Source** | `my_payslips_screen.dart`, `payslip_screen.dart` |

### 7.7 My profile

| | |
|---|---|
| **Purpose** | Check personal and job details |
| **Problems** | Values do not line up at the right edge. "Ask HR to update your record" offers no way to ask. "Employment records" opens the HR view of an employee, with Call, WhatsApp and Email buttons to yourself (CUX-36) |
| **Recommended redesign** | Label above value, and an employee version of the record screen |
| **Suggested structure** | Name and job, Work, Contact, Bank and statutory (masked), Documents, Request a change, Sign out |
| **Priority / benefit** | P2. Fewer messages to HR |
| **Source** | `features/profile/presentation/my_profile_view.dart` |

### 7.8 My roster and shift swaps

| | |
|---|---|
| **Purpose** | See upcoming shifts and exchange one |
| **Problems** | Ordinary employees cannot open My roster (CUX-01). In the swap sheet, a failed lookup says "No one in your department is on a different shift that day" (CUX-13). Decline, Withdraw and Approve act at once (CUX-33) |
| **Recommended redesign** | Add "My roster" to More and to Home's shift pill |
| **Suggested structure** | Today, next 7 days, "Request swap" on each shift, swaps needing an answer |
| **Priority / benefit** | P1. The screen is already built; employees only need the link |
| **Source** | `roster/my_roster_screen.dart`, `shift_swaps_screen.dart` |

### 7.9 Dashboard (administrator Home)

| | |
|---|---|
| **Purpose** | Today's situation and what needs a decision |
| **Problems** | Present, Absent and On leave all open the same unfiltered Team attendance (CUX-37). Pull to refresh replaces the page with placeholders. The page is long |
| **Hierarchy problems** | "Waiting for you" is the most valuable block but sits below six tiles |
| **Recommended redesign** | Decisions first, then attendance figures that open the matching filter |
| **Suggested structure** | Branch selector, "Waiting for you", four attendance tiles, exceptions, shortcuts. Move charts to Insights |
| **Accessibility** | At text scale 2.0, tile labels become "Present…" and "Pendin…" |
| **Priority / benefit** | P2. The first screen answers "what must I do?" |
| **Source** | `features/dashboard/presentation/dashboard_screen.dart` |

Keep: independent blocks with "Couldn't load this".

### 7.10 Approvals and decision centres

| | |
|---|---|
| **Purpose** | Decide requests quickly and correctly |
| **Usability problems** | Shift swaps are missing from the inbox and every decision needs a separate detail visit (CUX-16). "Select for bulk approval" opens one dialog per request (CUX-20) |
| **Hierarchy problems** | On the Leave decision centre at 360 × 800, four figure cards, a tip and a checkbox come first. The first request's buttons are off screen and the "Apply on behalf" button covers its status (CUX-19) |
| **Recommended redesign** | Requests first, figures in one line |
| **Suggested structure** | Chips by type with counts, sort by oldest or soonest start, request card (person, dates, balance after, clash with team), Approve and Reject on the card, selection mode with one sticky "Approve 4" |
| **Components** | One request card for leave, corrections, overtime and swaps |
| **Accessibility** | Bulk checkbox row is 26 dp high; dates read "2026-12-24" |
| **Priority / benefit** | P2. This is the most frequent manager task |
| **Source** | `approvals_screen.dart`, `leave_decision_center_screen.dart`, `core/requests/decision_center_view.dart` |

### 7.11 Employees and employee record

| | |
|---|---|
| **Purpose** | Find a person and act |
| **Usability problems** | Export contains only loaded rows and does not say so (CUX-11). The Assignment section prints internal IDs for branch, department, manager and shift (CUX-09) |
| **Visual problems** | Two blues on one screen; the status chip squeezes names at 320 dp and large text |
| **Hierarchy problems** | Employee detail is good: identity, contact, warnings, tabs |
| **Recommended redesign** | Move status under the name; resolve every ID to a name; export on the server or load all rows first |
| **Suggested structure** | Row: avatar, name, designation · department, status below. Record: grouped facts with readable dates and rupee amounts, history collapsed |
| **Priority / benefit** | P1. Assignment data is currently unreadable |
| **Source** | `employees_screen.dart`, `employee_detail_screen.dart`, `features/profile/presentation/employee_record_sections.dart` |

### 7.12 Team attendance and Mark attendance

| | |
|---|---|
| **Purpose** | Know who is missing and fix it |
| **Problems** | Eight figure tiles and five bars fill the first screen, so people start below it. Four app bar icons have no visible labels (CUX-26). In Mark attendance, employees scroll inside a 220 dp box |
| **Recommended redesign** | People first. Collapse figures to one line: "10 present · 1 absent · 1 late" |
| **Suggested structure** | Date and filter, search, summary line, "Needs attention" people, everyone else, overflow menu for calendar and insights |
| **Accessibility** | Status bars are 25 dp high tap targets; orange, green and red figures are between 2:1 and 3:1 on grey |
| **Priority / benefit** | P2. Managers reach the person in one scroll less |
| **Source** | `team_attendance_screen.dart`, `mark_attendance_screen.dart`, `attendance_summary.dart` |

### 7.13 Roster planning

| | |
|---|---|
| **Purpose** | Plan, check coverage and publish shifts |
| **Usability problems** | `/app/schedule` chooses the screen by user type, so a manager with the roster permission gets My roster. Administrators get the new Roster, which does not link to Week, Month, Day or List. The Day board holds "Copy to next day" and Undo (CUX-02). Adding many entries saves one at a time and stops at the first error, leaving some saved (CUX-08) |
| **Visual problems** | Two generations: new cards on Roster, older lists on the other four. List rows cut names ("Aara…" at text scale 1.5) |
| **Recommended redesign** | One Roster area with views Day, Week, Coverage, and a menu for Month and List |
| **Suggested structure** | Week strip, draft and gap banner, view switch, groups by shift, extended FAB. Four-step "Add to roster" flow is good; add a result page: "18 saved, 2 not saved, retry" |
| **Accessibility** | Coverage cells are 31 × 36 dp; checkboxes in the people step have no spoken name |
| **Priority / benefit** | P1. Gives managers rosters back and prevents half-saved plans |
| **Source** | `roster/roster_home_screen.dart`, `roster/add_to_roster_flow.dart`, `roster_view_switcher.dart` |

### 7.14 Pay runs

| | |
|---|---|
| **Purpose** | Compute, check, approve and finalise pay |
| **Usability problems** | "Lock inputs" and "Approve" run on one tap (CUX-06). Issues show a short code and the explanation is only in a long-press tooltip. "Roll back" does nothing, silently, when the reason is empty. Dates are typed as YYYY-MM-DD (CUX-31) |
| **Hierarchy problems** | Eight different actions appear in one wrapping row depending on status, and primary and administrative ones look alike |
| **Recommended redesign** | A step list showing where the run is, with one main action |
| **Suggested structure** | Status steps (Inputs, Compute, Review, Approve, Finalise, Paid), totals, issues as a readable list, employees with search, sticky next action, other actions in the menu |
| **Priority / benefit** | P1. The highest-consequence screen in the app |
| **Source** | `pay_runs_screen.dart`, `pay_run_detail_screen.dart` |

Keep: the finalise warning, the "same person cannot approve" rule and the busy guard.

### 7.15 Onboarding administration

| | |
|---|---|
| **Purpose** | Review a candidate and create the employee |
| **Problems** | "Verify all" marks every remaining section and document as verified on one tap (CUX-07). When documents fail to load, the text says "You do not have permission … or none have been uploaded yet". Rejecting is the same weight as verifying |
| **Recommended redesign** | A review checklist with one section open at a time |
| **Suggested structure** | Candidate and status, progress, sections with Verify / Reject, documents with preview, sticky next step |
| **Priority / benefit** | P1. Verification is evidence and should be deliberate |
| **Source** | `onboarding_case_detail_screen.dart` |

### 7.16 Users and roles

| | |
|---|---|
| **Purpose** | Invite people and assign roles |
| **Problems** | Dialogs have no progress state. An empty email does nothing. Errors appear behind the dialog. A failed branch load says "No active branches yet". Changing a role has no confirmation (CUX-22) |
| **Recommended redesign** | Full screen form with the shared form engine, and a role description |
| **Priority / benefit** | P2. Access changes need clear feedback |
| **Source** | `features/onboarding/presentation/users_screen.dart` |

### 7.17 Attendance insights and periods

| | |
|---|---|
| **Purpose** | Analyse attendance and close the month |
| **Problems** | Dense for a phone: ranges, tabs, metric chips, trends, tables. Periods open with a wall of figures above the list of periods, and the full-width button covers the last rows (CUX-39) |
| **Recommended redesign** | Mobile version: exceptions, trend, period status with blockers. Leave tables and exports to web |
| **Suggested structure** | Period detail first shows "Ready to finalise" or the list of blockers |
| **Priority / benefit** | P2 |
| **Source** | `attendance_insights_screen.dart`, `attendance_periods_screen.dart`, `attendance_period_detail_screen.dart` |

Keep: the period detail's readiness checks and finalise dialog are clear and complete.

### 7.18 Configuration screens

| | |
|---|---|
| **Purpose** | Maintain master data and rules |
| **Problems** | Same folder icon on every row, no search, and a full reload with placeholders after each visit (CUX-40). Leave year hides a failed load (CUX-10). Copy such as "which precedence level resolved it" (CUX-51). Geofences lead with coordinates |
| **Recommended redesign** | Improve `ResourceListScreen` once: search, module icon, key fact per row, keep scroll position |
| **Priority / benefit** | P2, except Leave year at P1 |
| **Source** | `core/resource/resource_screens.dart`, `leave_year_setting_screen.dart`, `policy_resolution_screen.dart`, `geofences_screen.dart` |

### 7.19 Sign in, recovery and registration

| | |
|---|---|
| **Purpose** | Get into the right company account |
| **Problems** | Forgot password and Resend verification report success on failure (CUX-04). Registration is one long page and asks for country and currency codes as text (CUX-46). "Secured with 256-bit encryption" is a claim, not help (CUX-49) |
| **Recommended redesign** | Truthful result messages with "Send again"; registration in two steps |
| **Accessibility** | "Sign in" links are 48 × 22 dp; labels do not follow text size |
| **Priority / benefit** | P1 for the false message, P3 for the rest |
| **Source** | `features/auth/presentation/` |

### 7.20 Notifications and More

| | |
|---|---|
| **Problems** | Same bell for most types; an unknown link does nothing; no preferences (CUX-48). More repeats My profile, My Payslips and Attendance Periods, and calls managers "Employee account" (CUX-50) |
| **Recommended redesign** | Icon and colour by type; each entry once; show the person's real role |
| **Priority / benefit** | P3 |
| **Source** | `notifications_screen.dart`, `settings_hub_screen.dart`, `core/nav/nav_entries.dart` |

Keep: More's search and the collapsed Company setup group.

### 7.21 Remaining fields for the shorter entries

The entries above that group their problems are completed here, so that every major screen has visual, hierarchy, navigation, component and accessibility notes. "None noted" means nothing stood out, not that it was proved correct.

| Screen | Visual | Hierarchy | Navigation / interaction | Component improvements | Accessibility improvements |
|---|---|---|---|---|---|
| My calendar | 12 px month label in a tinted box unlike any other header | Totals line sits between calendar and selected day | No back button | Shared month calendar | 48 dp view switch, allow larger text |
| Leave | Status chip and title share one line | None noted | FAB stays above the last row | Self-sizing balance card | 48 dp tabs, balance at any text size |
| Apply for leave, detail | Balance cards repeat the leave type choices | Decision buttons at the top of the detail | Actions scroll away | Sticky action bar | Labels scale and link to inputs |
| Payslips | Two chip styles for one status | Net pay is clear | Icon does not match its action | `StatusChip`, one download button | Wrap title and chip |
| My profile | Uneven right edge | Good grouping | HR screen used for the employee | Label above value row | 12 px help text is too small for its importance |
| My roster, swaps | Shift badge colours carry the meaning of the shift name | Today first: good | Screen has no entry | Shared shift badge | Say the shift name and hours together |
| Dashboard | Solid blue header only here | Decisions below figures | Three tiles, one destination | `StatTile` with a filter link | Allow tile labels to wrap |
| Approvals, decision centres | Up to four small text sizes on one card | Figures before requests | FAB covers content | Shared request card | 48 dp checkbox row, spoken selection state |
| Employees, record | Two blues, squeezed names | Good | Good; record sections open separately | Accessible status chip, readable values | Name first, status second when read aloud |
| Team attendance | Coloured figures on grey tiles | Figures before people | Four unlabelled icons | Compact summary line | Darker figures, taller bars or no tap |
| Roster | Two design generations | Draft and gap banner first: good | No link to the older views | `AppCard`, shared chip | Named checkboxes, larger coverage cells |
| Pay run detail | Gradient header, many button styles | Next step not distinct | Row of up to four text buttons per employee | Step list, sticky action | Issue text visible, not in a tooltip |
| Onboarding case | Gradient header above plain cards | Many actions before the content | Verify and Reject look alike | Checklist with collapsed sections | Announce the section status after a decision |
| Users | Dialog form differs from other forms | None noted | Errors behind the dialog | Shared form screen | Error text beside its field, announced |
| Insights, periods | Dense chips and small tiles | Analysis before exceptions | Full-width button covers rows | Exception list, status steps | Text alternative for charts |
| Configuration lists | Same folder icon for all | Active state equals name in weight | List reloads on return | Search and module icon in the shared list | Name the on/off switches in Geofences |
| Sign in, register | Brand panel uses much of a small screen at large text | None noted | No "Send again" | Shared result page | Larger "Sign in" links |
| Notifications, More | Repeated bell icon | Unread and age are clear | Unknown link does nothing | Type icon | 11 px age text to 12 px |

---

## 8. Workflow and usability audit

Score: ● good, ◐ partly, ○ poor. "Steps" counts main taps from the landing screen, excluding typing.

| Workflow | Entry clear | Next action obvious | Understandable | Steps | Progress shown | Errors understandable | Recovery | Completion clear |
|---|---|---|---|---|---|---|---|---|
| Sign in | ● | ● | ● | 1 | ● | ● | ◐ | ● |
| Reset password | ● | ◐ | ○ | 2 | ● | ○ | ○ | ○ |
| Daily punch | ● | ◐ | ◐ | 1, plus face check | ● | ● | ● | ◐ |
| Review own attendance | ● | ○ | ○ | 2 | ◐ | ◐ | ◐ | n/a |
| Correct a wrong day | ◐ | ◐ | ◐ | 3 | ● | ● | ● | ● |
| Apply for leave | ● | ● | ● | 4 | ● | ● | ● | ● |
| Check leave balance | ◐ | ● | ● | 1 | ◐ | ○ | ◐ | n/a |
| View a payslip | ● | ◐ | ◐ | 2 | ● | ● | ● | ◐ |
| See own roster | ○ | n/a | n/a | Not possible | n/a | n/a | n/a | n/a |
| Find an employee | ● | ● | ● | 2 | ● | ● | ● | n/a |
| Approve one request | ◐ | ● | ● | 4 | ◐ | ● | ● | ● |
| Approve several | ○ | ◐ | ○ | 2 per request | ◐ | ● | ◐ | ◐ |
| Plan a roster (administrator; not possible for managers) | ◐ | ● | ● | 6 | ◐ | ◐ | ○ | ◐ |
| Close a period | ◐ | ● | ● | 4 | ● | ● | ● | ● |
| Run payroll | ◐ | ○ | ◐ | About 8 | ● | ◐ | ◐ | ● |
| Onboard a candidate | ● | ● | ● | Many | ● | ◐ | ◐ | ● |
| Read notifications | ● | ● | ● | 1 | ● | ● | ● | ◐ |

**Interruptions.** The leave form, face capture and invitation composer handle leaving midway well. The public onboarding wizard does not: system Back leaves it without a warning (CUX-34).

---

## 9. Navigation audit

| Observation | Type | Finding |
|---|---|---|
| My roster has a route but no link for ordinary employees, and the menu's roster entry requires a team permission | Confirmed | CUX-01 |
| "Shift Rosters" opens My roster for managers. Week, Month, Day and List link only to each other | Confirmed in code | CUX-02 |
| Administrators see Attendance and Payslips tabs for personal data, even with no employee record | Confirmed | CUX-03 |
| Six tabs when the user can view employees. Android's guidance is three to five | Confirmed | CUX-15 |
| Approvals, a daily manager task, is in More | Design observation | CUX-16 |
| My calendar has no visible back button | Confirmed | CUX-24 |
| A blocked deep link sends the user Home without a message | Confirmed | CUX-35 |
| Roster and My roster back buttons call `context.pop()` without checking for a previous page | Potential risk | Covered in CUX-02 |

**Recommended tabs**

| Role | Tabs |
|---|---|
| Employee | Home · Attendance · Leave · Payslips · More |
| Manager | Home · Team · Approvals · Leave · More |
| HR and administrator | Dashboard · Approvals · Employees · Attendance (team) · More |

Personal pages remain one tap away behind the avatar. This matches the permission model already in `nav_entries.dart`, so it needs no API change.

---

## 10. Responsive design audit

All results are from renders in the isolated copy.

| Condition | Result |
|---|---|
| 320 dp, scale 1.0 | Usable. One 1 px overflow in Invite user. "My attendance" and "Team attendance" titles are cut. With six tabs, "Attendance" wraps to "Attendanc / e" |
| 360, 390, 412, 480 dp, scale 1.0 | No overflow. At 480 dp the layout only stretches, which is acceptable |
| 360 dp, scale 1.15 | Leave balance strip overflows by 6 px. The six-tab "Attendance" label wraps |
| 360 dp, scale 1.3 | Balance strip clips the figure. Attendance policies card overflows by 13 px |
| 360 dp, scale 1.5 | Balance strip, Attendance policies (57 px) and Invite user (14 px) overflow. Names cut to four letters in roster lists |
| 360 dp, scale 2.0 | Also Payslips (75 px), Payslip (25 px), Register (56 px) |
| 320 dp, scale 2.0 | Also filters, roster coverage, roster calendar, leave balances and attendance periods |

**Reading of this:** width is handled well; **text size is the weak point**. The causes are fixed heights, single-line rows that hold both a title and a chip, and dropdowns not set to expand.

**Recommendation:** treat 360 dp at 1.3 as a required design size, and 320 dp at 2.0 as "nothing cut off, scrolling allowed".

Landscape, tablets, foldables and split screen were not tested.

---

## 11. Accessibility audit

Reference: WCAG 2.2 level AA (text contrast 4.5:1, text resize to 200%, targets at least 24 px) and Android's 48 dp target recommendation. Links are in section 16.

### Contrast (calculated)

| Pair | Ratio | Result | Where |
|---|---|---|---|
| Warning chip `#F59E0B` on `#FFFBEB` | 2.07 | Fails | Pending, Deactivating, Draft |
| Info chip `#0EA5E9` on `#E0F2FE` | 2.42 | Fails | Live preview, Open |
| Danger chip `#EF4444` on `#FEE2E2` | 3.08 | Fails | Rejected |
| Success chip `#16A34A` on `#F0FDF4` | 3.15 | Fails | Approved, Published |
| `#94A3B8` on page background | 2.38 | Fails | Weekend and future dates, small headings |
| `#64748B` on page background | 4.41 | Just fails | Section labels |
| `#64748B` on white | 4.76 | Passes | Captions on cards |
| White on `#2563EB` | 5.17 | Passes | Buttons |

**Ready replacements for chip text:** warning `#B45309` (4.84), info `#0369A1` (5.17), danger `#B91C1C` (5.30), success `#15803D` (4.79), each on its existing background.

### Targets, names and text size

| Issue | Evidence | Type |
|---|---|---|
| Undersized targets | 17 of the 89 views had at least one below 48 dp. Examples: coverage cells 31 × 36, geofence coordinates 132 × 20, "Sign in" 48 × 22, calendar grid names 17 high, segmented tabs 40 high. Of these, three are below WCAG's 24 px: coordinates, "Sign in" and grid names | Confirmed |
| Controls with no spoken name | Checkboxes in Add to roster; on/off switches in Geofences | Confirmed by the guideline check |
| More account card has no spoken name | Reported by the check. Confirm with TalkBack | Potential risk |
| Form labels ignore text size | `AuthFormField` uses `RichText` with no text scaler; it is used by the shared form engine, so nearly every form is affected | Confirmed |
| Labels not linked to inputs | The label is a separate text above the field | Potential risk. Needs TalkBack |
| Navigation text capped at 1.15× | `features/shell/app_shell.dart:50` | Design observation. Common practice, but the 10.5 px base makes it small |
| Meaning by colour | The calendar uses coloured dots with a legend; the person view adds icons, which is better | Design observation |

**Strengths:** 20 live region uses, a well-described face capture flow, and Home rows that rearrange at large text.

---

## 12. Loading, error and offline-state audit

● handled, ◐ partly, ○ not handled, – not applicable, ? not inspected closely.

| Screen | Loading | Partial data | Empty | API failure | No permission | Validation | Retry | Double tap |
|---|---|---|---|---|---|---|---|---|
| Employee Home | ● | ● | ● | ● | ● | – | ● | ● |
| My attendance | ● | ◐ | ● | ◐ | ● | – | ◐ | – |
| My calendar | ◐ spinner | ◐ | ● | ● | ● | – | ● | – |
| Leave | ● | ○ balance silent | ◐ | ◐ replaces list | ● | – | ● | – |
| Apply for leave | ● | ◐ | – | ● | ● | ● | ● | ● |
| Payslips | ● | – | ● | ● | ● | – | ● | ◐ share, print |
| Shift swaps | ● | ○ lookup | ● | ● | ● | ◐ | ● | ● |
| Dashboard | ● | ● | ● | ● | ● | – | ● | – |
| Approvals | ● | ● | ● | ● | ● | – | ● | – |
| Review dialogs | – | – | – | ● | ● | ● | ● | ○ |
| Employees | ● | ◐ | ● | ● | ● | – | ● | – |
| Employee detail | ● | ● | ● | ● | ● | – | ● | ● |
| Day detail | ● | ○ punches | ◐ | ● | ● | – | ● | ● |
| Mark attendance | ● | ◐ directory | ◐ | ● | ● | ● | ● | ● |
| Roster | ◐ spinner | ○ swaps, details | ● | ● | ● | ● | ● | ● |
| Pay run detail | ● | ◐ | ● | ◐ snackbar | ● | ◐ | ● | ● |
| Onboarding case | ● | ○ documents | ◐ | ● | ● | ● | ● | ● |
| Users | ● | ○ branches | ● | ● | ● | ○ | ● | ○ |
| Leave year | ● | – | ○ | ○ | ○ | ◐ | ○ | ● |
| Configuration lists | ● | ◐ | ● | ● | ● | ● | ● | ● |

**Common states**

| State | Finding |
|---|---|
| Offline | Requests fail with "Can't reach the server". Home has a dedicated notice and employee detail can show saved details. Other screens show their normal error. There is no offline punch queue; none is claimed by the app |
| Expired session | Handled centrally: the user is signed out with a reason and returned afterwards. **Good** |
| Slow responses | A 10 s connect and 30 s response limit, with a distinct message that a change "may or may not have been saved" |
| Long tasks | Roster saves, "Verify all" and period calculation run item by item or without a count |

**Main pattern (Confirmed).** Feature code contains 69 `recordHandled` calls and 49 `catch (_)` blocks. Many are reasonable. The harmful ones turn a failure into an empty list (CUX-13).

---

## 13. Performance observations

No profiling was done.

| Observation | Type | Source |
|---|---|---|
| Home loads leave balances and the latest payslip but shows neither figure | Confirmed | `employee_home_screen.dart:116-126` |
| Home's hours counter rebuilds every second while showing only hours and minutes | Confirmed | `employee_home_screen.dart:491` |
| Most lists build every row at once: 82 `ListView(` against 7 lazy builders | Confirmed in code. Impact unmeasured | `features/` |
| Pay run detail builds all employees in one list | Potential risk for large companies | `pay_run_detail_screen.dart` |
| Insights loads all days, employees, overtime and periods, up to 50 pages each | Potential risk | `attendance_insights_screen.dart` |
| Team attendance can read up to 50 pages of employees | Potential risk | `team_attendance_screen.dart:184` |
| My roster downloads every roster entry the user may see, then filters | Potential risk. Harmless for users who may see only their own | `roster/my_roster_screen.dart:48-56` |
| Roster changes are sent one at a time | Confirmed | `roster/roster_home_screen.dart:287-303` |

**Recommendation:** profile Dashboard, Team attendance, Insights and Pay run detail with realistic data (for example 500 employees) on a low-cost phone before optimising.

---

## 14. Design-system evaluation

| Element | Today | Verdict |
|---|---|---|
| Icon registry (`core/icons`) | Semantic names, one provider, guard test | **Retain.** Use the same pattern for colour and type |
| `StateMessage`, `ListSkeleton` | Widely used and consistent | **Retain** |
| `InvitationComposer`, leave form, face flow | Good flows | **Retain** |
| `StatusChip` | Widely used, poor contrast | **Improve** colours only |
| `AuthFormField` | Used by every form | **Improve** text scaling and semantics, then rename |
| `ResourceListScreen`, `RequestListScreen` | Strong engines, plain result | **Improve** once for many screens |
| `StitchFab` | Covers content | **Improve** with bottom padding, or use a sticky bar |
| Cards, chips, tabs | See section 6 | **Consolidate** |
| `EmployeeTokens`, `AppStatusColors`, `Sp`, `Dd`, `RColors`, `_Look`, private `_ink`, `_line` | Seven or more token sources | **Consolidate** into one theme extension |
| Unused `AppTheme.light` and `.dark`, unopened widgets | Dead weight | **Replace or remove** after confirming with the team |
| `MoreAction` | Called in 12 app bars, displays nothing | **Remove** |

---

## 15. Prioritised findings register

Complexity: S = local change, M = several files or a shared widget, L = redesign of an area. These are relative sizes, not schedules. Short file names refer to files listed in section 4.

**Totals: P0 0 · P1 12 · P2 28 · P3 14 · 54 findings.** No finding met the P0 definition.


### P1: fix first

| ID | Screen | Issue | Evidence | User impact | Recommended solution | Size | Depends on |
|---|---|---|---|---|---|---|---|
| CUX-01 | My roster | Ordinary employees have no way to open their published roster. The route exists but nothing links to it, and the menu's roster entry needs a team permission | `core/router/app_router.dart:248`; `core/nav/nav_entries.dart:104`; no other reference in `lib` | Employees must ask someone when they work | Add "My roster" to the employee menu and open it from Home's shift pill | S | None |
| CUX-02 | Roster planning | "Shift Rosters" opens My roster for every user with an employee record who is not an administrator, including managers with the roster permission. Administrators get Roster, which has no link to Week, Month, Day or List. The change is uncommitted | `app_router.dart:239-247`; `core/auth/surface.dart`; `roster_view_switcher.dart:12-16`; `nav_entries.dart:100-106` | Managers cannot plan, publish or check coverage. Administrators lose the month view, copy to next day and Undo | Choose the screen by roster permission, not by user type. Give My roster its own entry. Add a view menu to Roster | S to restore, L to merge | None |
| CUX-03 | Tabs, administrator | An administrator with no employee record gets Attendance and Payslips tabs that can never show anything. Attendance says "No employee record is linked to your account." | `features/shell/app_shell.dart:90-94` adds the same tabs for everyone; rendered | Two of six main tabs are wasted, and Team attendance is hidden in More | Choose tabs by role (section 9). As a first step, hide personal tabs when there is no employee record | M | Agreement on role tabs |
| CUX-04 | Forgot password, Sign in | The "sent" message is set in `finally`, so it appears even when the request fails | `forgot_password_screen.dart:42-44`; `login_screen.dart:148-150` | A locked-out person waits for an email that was never sent | Show success only after a success reply. On failure show the error and "Send again" | S | None |
| CUX-05 | My attendance | `INCOMPLETE` is drawn as "Half-day" and `CONFIG_ERROR` as "Absent". Days with no record use the weekly-off marker | `my_attendance_screen.dart:42-62` | Employees think they lose pay or were marked absent, and do not fix a missing punch | Add "Missing punch", "Being checked" and "No record" looks from the shared status words | S | None |
| CUX-06 | Pay run detail | "Lock inputs" and "Approve" run on one tap with no confirmation | `pay_run_detail_screen.dart:336, 342`. Finalise, by contrast, does confirm (`:349`) | An accidental tap changes the state of the company's payroll. Roll back exists until it is finalised | Confirm with the month, employee count and net total | S | None |
| CUX-07 | Onboarding case | "Verify all" marks every remaining section and pending document verified on one tap. Verified sections no longer offer Verify or Reject | `onboarding_case_detail_screen.dart:112-131, 505` | Identity and bank details can be approved unread | Confirm with a list of what will be verified, or require each section to be opened | S | Policy decision by the product owner |
| CUX-08 | Add to roster | Entries are saved one by one. The first error stops the loop, and entries already saved stay saved without being reported | `roster_home_screen.dart:286-303`; error shown at `add_to_roster_flow.dart` `_submit` | A half-planned week, and a retry that may conflict with entries already created | Collect results per entry and show "18 saved, 2 not saved" with retry. A bulk API would be better | M | Bulk endpoint optional |
| CUX-09 | Employee record, Assignment | Branch, department, designation, grade, reporting manager and shift are printed as raw IDs | Fields at `employee_record_sections.dart:337-342`; `formatRecordValue` returns raw text (`:540-551`); the API's `AssignmentRead` returns only IDs | HR cannot read a person's assignment history | Resolve IDs using the choices the form already loads, and format codes, dates and rupees | M | None |
| CUX-10 | Leave year | Any load failure, including no connection, is treated as "not configured". The form shows CALENDAR with Save enabled | `leave_year_setting_screen.dart:45-47, 23` | An administrator could overwrite the real company setting | Treat only "not found" as not configured. Otherwise show an error with Retry and no form | S | None |
| CUX-11 | Employees, export | "Export CSV" writes only the rows loaded so far, with no notice | `employees_screen.dart:153-161` | HR may report from an incomplete list | Load all pages first, or state "48 of 312 employees" before sharing | S | Server export optional |
| CUX-12 | Status chips, all screens | Chip text uses the raw status colour. Ratios are 2.07 to 3.15 against 4.5 | `core/theme/app_colors.dart:47-56`; `core/widgets/ui.dart:99-133`; section 11 | The most important word on many rows is hard to read, especially outdoors | Add text shades for each status (values in section 11) | S | Golden files will change |

### P2: important

| ID | Screen | Issue | Evidence | User impact | Recommended solution | Size | Depends on |
|---|---|---|---|---|---|---|---|
| CUX-13 | Several screens | A failed load is shown as an empty result: swap colleagues, candidate documents, day punches, branches when inviting, documents in an onboarding case | `shift_swaps_screen.dart:246-247, 290`; `public_onboarding_screen.dart:71-72`; `attendance_day_detail_screen.dart:144, 215`; `users_screen.dart:97, 40`; `onboarding_case_detail_screen.dart:93-94` | People act on information that is not true | Keep "failed" separate from "empty" and offer Retry | M | Compact inline error widget |
| CUX-14 | Payslips | The download icon opens the payslip. Status is "Finalised" in the list and "Paid" in the detail. The month appears twice in the title. The date is in ISO form | `my_payslips_screen.dart:22, 96, 101, 104`; `payslip_screen.dart:71, 191, 199` | Pay documents look unreliable | Make the icon download; one status; one title; formatted date | S | None |
| CUX-15 | Bottom navigation | Six tabs for anyone who can view all employees. "Attendance" wraps at 320 dp, and at 360 dp from text scale 1.15 | `app_shell.dart:90-94`; `app_theme.dart:246, 468`; rendered | Looks broken on small phones and is harder to aim at | Five tabs by role | M | CUX-03 |
| CUX-16 | Approvals | In More rather than a tab. Shift swaps are not included. A decision always needs the detail screen | `approvals_screen.dart:203`; no swap reference in the file | Slower daily work, forgotten swaps | Approvals tab for approvers, add swaps, add actions on the card | M | CUX-15 |
| CUX-17 | Leave, balance strip | Fixed height of 92. Overflows from text scale 1.15 and clips the figure from 1.3 | `leave_applications_screen.dart:360, 376-378`; render logs | People using larger text cannot read their balance | Let height follow content and wrap the figure | S | None |
| CUX-18 | All forms | Field labels use `RichText` with no text scaler, so they stay small at any text size | `auth_form_field.dart:28`; rendered at 1.5 and 2.0 | Fails text resize for low-vision users on nearly every form | Use `Text.rich` and link the label to its input for screen readers | S | None |
| CUX-19 | Leave decision centre | At 360 × 800 the first request's buttons are off screen, and "Apply on behalf" covers part of the card | Rendered; `leave_decision_center_screen.dart`, `leave_applications_screen.dart:447` | A manager opens the screen and cannot see what to do | Figures in one line, requests first, bottom padding for the button | M | None |
| CUX-20 | Leave decision centre | "Select for bulk approval" opens a separate dialog for each selected request | `leave_decision_center_screen.dart:36-48` | The feature does not save time | One summary sheet with per-item results | M | Bulk endpoint optional |
| CUX-21 | Review dialogs | Approve and Reject have no progress state, so they can be tapped twice | `core/requests/request_screens.dart:499-545`; `leave_application_detail_screen.dart:277-357` | The version check protects the data, but the second tap can report that the request "has already moved on" | Disable while sending and show progress | S | None |
| CUX-22 | Users | No progress state. Empty email does nothing. Errors appear behind the dialog. No confirmation on role change | `users_screen.dart:118-146, 174` | Duplicate invitations and uncertain access changes | Use the shared form screen and confirm role changes | M | None |
| CUX-23 | My attendance | No link from a day to its details or to a correction. The detail screen is reachable by an employee only through My profile → Employment records → Attendance | `my_attendance_screen.dart:229-262`; constructor search for `AttendanceDayDetailScreen` | The person sees a wrong day and must start again elsewhere | "View details" and "Request correction" on the selected day | S | CUX-05 |
| CUX-24 | My calendar | The back button is switched off on a screen opened from another screen | `my_calendar_screen.dart:139` | No visible way back. iPhone users depend on the edge swipe | Remove the setting | S | None |
| CUX-25 | Employee Home | State is the last and smallest line. Leave balance is loaded but not shown. "Mark Attendance" pairs with "Punch out" | `employee_home_screen.dart:116-126, 556-559, 613` | Doubt about whether a punch worked, and extra navigation | See 7.1 | M | Wording decision |
| CUX-26 | Team attendance | Eight tiles and five bars come before the people. Four actions are icons only | `team_attendance_screen.dart:372-384`; rendered | The person needing help is a screen away | One-line summary, people first, overflow menu | M | None |
| CUX-27 | Touch targets and names | Targets under 48 dp on 17 of 89 views, three kinds under 24. Unnamed checkboxes and switches | Section 11 | Mis-taps, and screen reader users cannot tell which person or place a control belongs to | Enforce 48 dp in shared controls and add labels | M | None |
| CUX-28 | Design system | Seven card styles, five chip styles, seven or more token sources, 164 colours, 22 font sizes | Section 6 | Inconsistent look and slow, repeated work | Section 17 | L | Agreement on tokens |
| CUX-29 | Text legibility | `#94A3B8` is used for dates and headings (2.38 on the page background). Text at 8 to 11.5 px in about 90 places | Section 6 and 11; `my_attendance_screen.dart:39, 239` | Hard to read for many people | Minimum 12 px and `#475569` for secondary text on the page background | M | CUX-28 |
| CUX-30 | Dates | ISO dates are shown to users, and several must be typed as YYYY-MM-DD or YYYY-MM | `payslip_screen.dart:199`; `pay_run_detail_screen.dart:219`; `pay_runs_screen.dart` New pay run; `leave_balances_screen.dart:128` | Errors and an unfinished look | Shared date and month pickers and one display format | M | None |
| CUX-31 | Pay run detail | Eight different actions appear in one wrapping row, depending on status. Issues show a short code; the explanation is only in a long-press tooltip. "Roll back" does nothing when the reason is empty | `pay_run_detail_screen.dart:204, 336-360, 480` | The next step is unclear and problems are hidden | Status steps, visible issues, one main action, inline validation | L | None |
| CUX-32 | Leave, Corrections, Overtime | Leave tabs filter loaded rows and hide "Load more" when empty. Corrections and Overtime request 100 rows with no notice | `leave_applications_screen.dart:476-512`; `request_screens.dart:105` | Older requests appear not to exist | Filter on the server and page the lists | M | API filter check |
| CUX-33 | Shift swaps | Decline, Approve, Withdraw and Turn down act at once with no confirmation or reason | `shift_swaps_screen.dart:164-170` | Accidental decisions that affect two people | Confirm approve, ask for a reason on decline | S | API reason field to check |
| CUX-34 | Candidate onboarding | System Back leaves the wizard with no warning. Documents cannot be photographed. Uploaded documents are deleted without confirmation | `public_onboarding_screen.dart:429, 446-453, 489`; no `PopScope` in the file | Lost entries and abandoned onboarding | Back moves one step, camera option, confirm delete | M | None: `image_picker` is already a dependency |
| CUX-35 | Blocked links | A link the user may not open sends them Home with no explanation | `nav_entries.dart:202-211`; `app_router.dart:112-146` | Looks like a broken notification or link | Show "You don't have access to that page" once | S | None |
| CUX-36 | My profile | "Ask HR" has no way to ask. "Employment records" opens the HR view of an employee. Values do not align | `my_profile_view.dart:165, 175, 267-284`; rendered | Confusing self-service | Employee version of the record and a request action | M | A request needs product and API decisions |
| CUX-37 | Dashboard | Present, Absent and On leave open the same unfiltered list. Refresh swaps the page for placeholders | `dashboard_screen.dart:667, 676, 694` | A figure that cannot be followed up | Pass the filter, and keep content while refreshing | S | None |
| CUX-38 | Large text overflow | Attendance policies from 1.3; Invite user from 1.5; Payslips, Payslip and Register at 2.0 | `face_enrollment_policy_card.dart:77`; `users_screen.dart:109`; `my_payslips_screen.dart:58, 73`; `payslip_screen.dart:204`; `register_screen.dart:288` | Text cut off | `Flexible` or `Wrap`, and `isExpanded: true` on dropdowns | S | None |
| CUX-39 | Insights and Periods | Web-density analysis on a phone. Period figures push the period list down | `attendance_insights_screen.dart` (1,079 lines); rendered | Slow to find what needs action | Simplified mobile versions (7.17) | L | Agreement on scope |
| CUX-40 | Configuration lists | No search, one icon for all, full reload after each visit | `core/resource/resource_screens.dart:94, 137, 186` | Slow for companies with many records | Improve the shared list once | M | None |

### P3: polish and maintenance

| ID | Screen | Issue | Evidence | User impact | Recommended solution | Size | Depends on |
|---|---|---|---|---|---|---|---|
| CUX-41 | Headers | Blue on Dashboard, admin Leave and request lists; white elsewhere | Rendered | Feels like two apps | White everywhere, brand colour for actions | S | None |
| CUX-42 | Wording | Several names for the same idea | Section 6 | Harder to learn and support | Adopt one glossary | S | Wording decision |
| CUX-43 | Icons | About 457 direct `Icons.*` references remain. Quick actions, folders and bells repeat | `test/icon_registry_baseline.txt` | Inconsistent meaning | Continue the registry migration | M | None |
| CUX-44 | Unused code | Nine or more widgets and screens that nothing opens. `MoreAction` displays nothing in 12 app bars | Section 4; `features/shell/more_action.dart:17` | Extra maintenance and confusion | Remove after team confirmation | S | None |
| CUX-45 | Documentation | `DESIGN.md` names the wrong font and rules the app does not follow | `apps/mobile/DESIGN.md:91` | New screens copy the wrong rules | Update after tokens are agreed | S | CUX-28 |
| CUX-46 | Register company | Country and currency are typed codes, on one long page | `register_screen.dart:33-34` | Sign-up errors | Pickers and two steps | M | None |
| CUX-47 | Payslips | "YTD" sums the calendar year, not April to March, and does not say so | `my_payslips_screen.dart:51, 67` | May not match tax papers | Use the financial year, or label the period | S | Payroll decision |
| CUX-48 | Notifications | Same icon for most types, no preferences, unknown links do nothing | `notifications_screen.dart:93-94, 243` | Hard to scan | Icon by type and a detail fallback | M | None |
| CUX-49 | Sign in | "Secured with 256-bit encryption" | `auth_scaffold.dart:241` | A claim that does not help the user | Replace with a help link | S | None |
| CUX-50 | More | My profile, My Payslips and Attendance Periods are repeated. Managers are labelled "Employee account". "Attendance calendar" names two different screens | `nav_entries.dart:77-114, 146`; `settings_hub_screen.dart:251`; `employee_home_screen.dart:237` | Clutter and doubt | One entry each, real role name, distinct names | S | None |
| CUX-51 | Technical wording | "Which precedence level resolved it", "Resolve", raw values such as FINANCIAL, coordinates as the main line | `policy_resolution_screen.dart`; `leave_year_setting_screen.dart:10, 86`; `geofences_screen.dart:321` | Administrators need training | Plain labels | S | None |
| CUX-52 | Long lists | Most lists build every row | Section 13 | Possible slowness in large companies | Lazy lists where profiling shows need | M | Profiling |
| CUX-53 | Employee Home | Rebuilds every second to show minutes. Loads figures it does not show | `employee_home_screen.dart:491, 116-126` | Small battery and data cost | Update each minute, and show the balance | S | CUX-25 |
| CUX-54 | Loading style | Some screens use a spinner, others placeholders | Roster, My roster, My calendar, Face setup | Uneven feel | Use `ListSkeleton` | S | None |

---

## 16. Detailed redesign recommendations

All of this section is **Recommendation**. Section 7 has the layout for each screen; this section covers the changes that cross screens.

### 16.1 Role-based tabs

See section 9. Put Approvals and Team in the tabs of the people who use them daily. Keep personal pages behind the avatar for administrators who also have an employee record.

### 16.2 One request card

Use the same card for leave, corrections, overtime and swaps:

```
[AM] Aarav Mehta · Engineer                    Awaiting approval
     Casual leave · 24–26 Dec · 3 days
     8 days left before this · 2 others away
     "Attending a family wedding"
     [ Reject ]                          [ Approve ]
```

Selection mode shows one bar, "Approve 4", and one result: "3 approved, 1 needs your attention".

### 16.3 One attendance day card

```
Tue 15 Dec                               Missing punch
In 9:10 AM     Out —          Worked not counted yet
Reason: no punch-out was recorded
[ View details ]              [ Request correction ]
```

### 16.4 Confirmation rules

| Action type | Pattern | Examples |
|---|---|---|
| Easily reversed | Act, then offer Undo | Move one person to another shift |
| Affects another person | Confirm with the effect in words | Decline swap, change role |
| Affects pay, identity or many people | Confirm with names, counts and totals | Approve pay run, Verify all, Publish roster |
| Cannot be undone | Confirm and type or tick | Finalise, activate employee, delete shift |

### 16.5 States

Every block of data has four separate states: loading, loaded, empty, failed. "Empty" may be shown only after a successful reply. A refresh keeps the current content on screen.

### 16.6 External inspiration

These are ideas from outside the project. They are **not** findings about Krewoxa, and vendor statements were not tested.

| Source | Idea | How it could apply |
|---|---|---|
| [Android navigation bar guidance](https://developer.android.com/develop/ui/compose/components/navigation-bar) | Three to five destinations of equal importance | Supports five tabs by role |
| [Workday mobile](https://www.workday.com/en-us/products/platform-product-extensions/workday-mobile.html) | Check in, breaks, schedule, time off and balances together; manager approvals | Home shows shift, punch and leave balance |
| [BambooHR mobile](https://www.bamboohr.com/mobile/) | Time off with future balance calculation; approvals by phone | "5 left after this" in the leave form |
| [WCAG contrast](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html), [resize text](https://www.w3.org/WAI/WCAG21/Understanding/resize-text.html), [target size](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html) | 4.5:1, 200%, 24 px minimum | Acceptance tests in section 18 |

---

## 17. Proposed design-system improvements

Follow the icon registry's approach: names that describe meaning, one source, and a test that stops new exceptions.

### Tokens

| Group | Proposal |
|---|---|
| Brand | One action blue, `#2563EB`. Retire `#004AC6` as a separate interactive colour |
| Ink | Primary `#0F172A`, secondary `#475569`, disabled `#94A3B8` (never for readable text) |
| Surface | Page `#F6F6F8`, card white, inset `#F1F5F9` |
| Border | One: `#E2E8F0` |
| Status | Each status has `text`, `background` and `icon`. Text values from section 11 |
| Type | The six sizes in section 6 |
| Spacing | 4, 8, 12, 16, 24, 32 |
| Radius | 8 for inputs and buttons, 12 for cards, 16 for sheets, full for chips |
| Elevation | None on cards. One shadow level for floating buttons, sheets and dialogs |
| Breakpoints | Under 360: single column figures. 360 to 599: standard. 600 and over: maximum content width of 600 |
| Touch | 48 dp minimum, 8 dp between targets |

### Components

| Component | Action | Notes |
|---|---|---|
| `AppIcon` registry | Retain | Add notification types and configuration modules |
| `StateMessage` | Retain | Add a compact inline version to replace four others |
| `ListSkeleton` | Retain | Use only for the first load |
| `StatusChip` | Improve | Accessible colours, shared status words, wraps below the title when narrow |
| `AuthFormField` | Improve | Scales with text and is tied to its input. Consider the name `AppFormField` |
| `AppCard` | Improve, then make standard | Replaces `SpCard`, `DdCard`, `DashPanel`, `RosterCard` and `DecisionCardShell` step by step |
| Buttons | Consolidate | Primary, secondary, text, danger. Built-in progress state that keeps the label |
| Sticky action bar | Consolidate | One version for forms, details and wizards |
| Month calendar | Consolidate | One widget for My attendance, My calendar and the person view |
| Date, month and time picker fields | Add | Replace typed dates |
| Request card, attendance day card | Add | Section 16 |
| Token classes `Sp`, `Dd`, `RColors`, `_Look` and private colours | Replace | Move into the theme extension |

**No new package is needed** for any of this. `image_picker` and `camera` are already in `pubspec.yaml`, so photographing documents needs no new package either.

### Keeping it consistent

- Add a guard test like the icon one: no new `Color(0x…)` or `fontSize` below 12 outside the theme folder. Start from today's count and only allow it to fall.
- Add a small gallery screen for debug builds with every component in every state.
- Update `apps/mobile/DESIGN.md` once the tokens are agreed.

---

## 18. Phased implementation roadmap

Recommended order: **1 → 2 → 3 → 4 → 5 → 6**. Phase 3 depends on 2. Phases 4 and 5 can overlap when different people own the files.

### Phase 1: Trust and quick wins

| | |
|---|---|
| Objective | Remove false information, restore missing screens, protect high-consequence actions |
| Findings | CUX-01, 02 (access and links), 04, 05, 06, 07, 10, 11, 14, 21, 24, 33, 37 |
| Screens | My roster, Roster, Forgot password, Sign in, My attendance, Pay run, Onboarding case, Leave year, Employees, Payslips, My calendar, Shift swaps, Dashboard |
| Files | `app_router.dart`, `nav_entries.dart`, `employee_home_screen.dart`, `roster_home_screen.dart`, `forgot_password_screen.dart`, `login_screen.dart`, `my_attendance_screen.dart`, `pay_run_detail_screen.dart`, `onboarding_case_detail_screen.dart`, `leave_year_setting_screen.dart`, `employees_screen.dart`, `my_payslips_screen.dart`, `payslip_screen.dart`, `request_screens.dart`, `shift_swaps_screen.dart`, `dashboard_screen.dart` |
| Dependencies | None technical. "Verify all" needs a policy answer |
| Complexity | Mostly S |
| Risks | Several of these files have uncommitted work in the tree. Commit or agree ownership first |
| Acceptance | An employee opens their roster from Home. A manager with the roster permission opens Roster and can reach every view. A failed reset shows an error. A day with a missing punch says so. Pay run approve, lock and Verify all ask first. A failed Leave year load shows Retry and no Save. Export states its coverage |
| Testing | Widget tests for each failure path; navigation tests per role; existing suite |

### Phase 2: Shared foundation and accessibility

| | |
|---|---|
| Objective | Fix shared parts once |
| Findings | CUX-12, 17, 18, 27, 28 (tokens, chip, card), 29, 38, 45, 54 |
| Files | `core/theme/*`, `core/widgets/ui.dart`, `auth_form_field.dart`, `stitch_widgets.dart`, `spec_form.dart`, `leave_applications_screen.dart` |
| Dependencies | Agreement on section 17 tokens |
| Complexity | M |
| Risks | Many golden images change together. Review them as one deliberate update |
| Acceptance | Status text at least 4.5:1. Labels follow text size. No overflow at 360 dp and 1.3, nor at 320 dp and 2.0, on the employee screens. Controls at least 48 dp and named |
| Testing | Contrast unit test over tokens; Flutter accessibility guidelines per screen; overflow test at five scales; one TalkBack pass |

### Phase 3: Employee experience

| | |
|---|---|
| Objective | Answer daily questions on one screen |
| Findings | CUX-23, 25, 30, 32, 36, 42, 47, 53 |
| Screens | Home, My attendance with My calendar and roster, Leave, Payslips, My profile |
| Files | `employee_home_screen.dart`, `my_attendance_screen.dart`, `my_calendar_screen.dart`, `leave_*_screen.dart`, `my_profile_view.dart` |
| Dependencies | Phase 2 components. Product decision on profile change requests |
| Complexity | M |
| Risks | The punch path is the most used function. Change its layout, not its logic |
| Acceptance | State, hours, next shift and leave balance visible on Home without scrolling at 360 × 800. From a wrong day to a correction in two taps |
| Testing | Punch regression on real phones with face and location rules; short usability test with about five employees |

### Phase 4: Manager and HR

| | |
|---|---|
| Objective | Faster decisions and readable records |
| Findings | CUX-03, 08, 09, 13, 15, 16, 19, 20, 22, 26, 34, 35 |
| Screens | Tabs by role, Approvals, decision centres, Team attendance, Roster, Employee record, Users, candidate onboarding |
| Files | `app_shell.dart`, `nav_entries.dart`, `approvals_screen.dart`, `decision_center_view.dart`, `team_attendance_screen.dart`, `roster/*`, `employee_record_sections.dart`, `users_screen.dart`, `public_onboarding_screen.dart` |
| Dependencies | Agreement on tabs. Bulk endpoints help but are optional |
| Complexity | M to L |
| Risks | Changing tabs affects habits, training and notification links |
| Acceptance | Five tabs at most. Approve from the inbox without opening the detail. First request's buttons visible at 360 × 800. No internal ID on screen. Partial roster saves are reported |
| Testing | Role matrix navigation tests; partial failure tests; manager usability test |

CUX-03, 08 and 09 are P1. If Phase 4 will start late, bring 09 and the interim step of 03 (hide personal tabs without an employee record) into Phase 1.

### Phase 5: Payroll, analytics and configuration

| | |
|---|---|
| Objective | Suit administration to a phone |
| Findings | CUX-31, 39, 40, 46, 48, 49, 50, 51 |
| Files | `pay_run_detail_screen.dart`, `attendance_insights_screen.dart`, `attendance_periods_screen.dart`, `resource_screens.dart`, `settings_hub_screen.dart`, `notifications_screen.dart` |
| Dependencies | Decision on which tasks stay on web (section 5) |
| Complexity | L |
| Risks | Removing something an administrator relies on. Check usage first |
| Acceptance | A pay run shows its step and one next action. Every issue is readable without a long press. Lists are searchable |
| Testing | Full pay run cycle on test data with two users |

### Phase 6: Architecture and clean-up

| | |
|---|---|
| Objective | Lower the cost of change |
| Findings | CUX-02 (merge roster views), 28 (rest), 41, 43, 44, 52 |
| Work | Merge five roster screens, finish card and token migration, remove unopened code, split the largest screens, profile and add lazy lists |
| Dependencies | Phases 2 and 4 |
| Complexity | L |
| Risks | Broad changes with little visible benefit. Move one area at a time |
| Acceptance | One token source. Guard counts falling. No unopened screens |
| Testing | Golden comparison before and after each move; profiling with about 500 employees |

---

## 19. Unverified areas and audit limitations

| Area | Why |
|---|---|
| Real devices, iPhone and low-cost Android phones | Not available. Renders used widget tests |
| TalkBack and VoiceOver | Not run. Spoken order and label links are unconfirmed |
| Live server, real data, real offline and expired session behaviour | Judged from source only |
| Camera, face matching, location, push notifications, PDF sharing | Cannot be exercised in widget tests |
| Performance | No profiling. Section 13 lists risks, not measurements |
| Pay run detail, onboarding case detail, payslip opened from the list, some employee detail blocks | The fixture data did not fit, so only their error state rendered. Findings on these come from source |
| Shift detail | Failed to render because a fixture field was missing. Not reported as an app defect |
| Work calendar setup | Rendered with only its introduction. The cause may be the fixture |
| Screens marked *Skim* in section 4 | Partly read. More issues may exist there |
| Landscape, tablet, foldable, split screen, dark mode | Not tested. The app is locked to a light theme at runtime |
| Translations and right-to-left | No language setting was found |
| Real user behaviour | No analytics or interviews. Statements on frequency are judgements |
| Previous audits | Earlier reports in `docs/audits/` were consulted for context and left unchanged |

The working tree had uncommitted work during the audit. Line numbers match that tree and will move.

---

## 20. Final recommendations

1. **Start with Phase 1, and fix CUX-02 before the roster work is committed.** Phase 1 corrects what the app says and restores what employees and managers cannot reach.
2. **Then fix shared parts before restyling screens.** Chip colours, form labels and one card improve most of the app.
3. **Choose tabs by role.** It resolves the six-tab problem, the administrator dead end and the hidden approvals together.
4. **Separate "failed" from "empty" everywhere.** Trust in attendance and pay depends on it.
5. **Do not rewrite, and do not replace the icon provider.** The engines, registry and state handling are worth keeping.
6. **Decide what belongs on web.** Policy authoring and salary design do not need full mobile versions.
7. **Test on real phones before release**, especially punching, face capture and large text.

### Decisions needed from the product owner

| Decision | Recommendation | Affects |
|---|---|---|
| Tabs for managers and administrators | Section 9 | Phase 4 |
| Should "Verify all" remain? | Keep, with a confirmation listing each item | Phase 1 |
| Words for punching and corrections | "Punch in / out", "Correction" | Phases 1 and 3 |
| Payslip year to date | Financial year, April to March | Phase 3 |
| Can employees request profile changes in the app? | Yes, as an approval request | Phase 3, needs API work |
| Which administration tasks stay on web? | Section 5 | Phase 5 |

*End of report. No recommendation in this document has been implemented.*
