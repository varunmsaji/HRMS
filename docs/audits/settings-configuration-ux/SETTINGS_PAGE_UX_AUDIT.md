# Settings pages: screen-by-screen UX review

**Method.** Source inspection of each `page.tsx` and its components. **No screen was rendered** (see `AUDIT_EVIDENCE.md`), so layout, spacing, contrast and responsive behaviour are inferred from markup, not seen. Findings use register IDs. New observations that are too small for the register are listed inline as "notes".

## 1. Patterns shared by every settings screen (good)

These patterns make Settings feel like one product rather than a set of separate pages. Keep them.

- **Shared shells.** `PageHeader` (title, description, back link), `LoadingState`, `ErrorState` (with a 403-specific message), `EmptyState`/`TableEmpty`, and `FormField` (label, description, required marker, accessible error).
- **Create, then open.** Create happens in a dialog; detail and edit happen on `/[id]`; deactivate and reactivate use a confirmation dialog on the detail page. This holds for every master (legal entities, branches, departments, designations, grades, calendars).
- **Optimistic concurrency.** Stale edits are caught with an `If-Match` version check, and the user gets a reload path.
- **One framework for all four policy kinds.** Attendance, overtime, correction and leave policies all share it (`components/policy/*`):
  - templates
  - draft and publish
  - the "Rules / Who follows this / History" tabs
  - a publish dialog that includes assignment
- **Two shared error helpers.** `describeLifecycleError` turns in-use refusals into plain language: "This department can't be deactivated: 3 active employees are still assigned to it. Reassign them first, then try again."

## 2. Inconsistencies across screens

| Pattern | Where it differs | Effect | Finding |
|---|---|---|---|
| Unsaved-changes guard | Only the shift detail page has one. The company profile (a 25-field form), the policy rule editors and the salary structure editor do not. | Lost edits on navigation | Note (new P3) |
| List tools | No search or status filter on any master list | Long lists will get hard to use | F-22 |
| Inactive records | Shown mixed into the same list, with a badge | Clutter, and inactive rows are easy to pick by mistake | F-22 |
| Header descriptions | Some are plain ("Offices and locations"); some are technical ("Composes holiday calendars, a weekly-off pattern, and dated exceptions into what kind of day…"); three cite internal spec sections | Uneven tone | F-19, terminology doc |
| Deactivate wording | "No longer available for new activity" (shift); "Existing assignments are unaffected" (policy); the legal entity dialog says "Deactivate company?" | Unclear consequence | F-23, F-20 |
| What-happens-next previews | Calendars have a full impact preview. Policies, the leave year, the timezone and masters have none. | Inconsistent safety | F-14, F-05, F-11 |
| Delete versus deactivate | Shifts have a guarded hard delete. Masters' DELETE means deactivate. Calendars and patterns delete. | Users can't predict permanence | Note: label the button "Deactivate" wherever DELETE means deactivate |

## 3. Screen by screen

The verdict column uses: **Keep** (no change), **Copy** (wording and help), **Form** (better form), **Restructure** (information restructuring), **Redesign** (layout redesign), **Merge** (consolidate).

| Screen | What works | Problems | Verdict |
|---|---|---|---|
| **Settings hub** | Search, module cards with progress, guide link, and checklist banner | Not permission-filtered (F-12). Search is shallow (F-21). The banner uses the checklist that undercounts (F-01, F-02). | Restructure (IA doc) |
| **Module page** (`/settings/[module]`) | Numbered sections in setup order; live status per item ("2 policies · 1 not assigned"); company-follows summary | Attendance carries 11 screens in 6 sections. Leave Year is hidden behind "Show more". | Restructure |
| **Setup** `/app/setup` | One list, required and optional separated, live from data | Wrong items and counting (F-01, F-02, F-09, F-10, F-18). Buried under "Access & setup". | Redesign (Setup & health) |
| **Company Profile** | Concurrency handling; field errors now mapped | One long form with a single Save and no unsaved guard. Timezone and currency lock without warning (F-11). Working days are unused (F-13). | Form: split into sections with save-per-section; show lock states |
| **Legal Entities** | Clear statutory fields; deactivate is guarded | Called "Company" in the dialog, loading and empty states (F-20). No duplicate warning (F-15). | Copy |
| **Branches** | Quick "Set up your company" when no legal entity exists (a good dependency pattern); location and radius | "under your companies" (F-20). It doesn't say that the timezone locks (F-11) or that location matters only with the location check. | Copy |
| **Departments** | Optional branch and parent, depth limit, head | The description "Company → Branch → Department" suggests a branch is required (it is optional). No duplicate warning (F-15). Head must be an existing employee, which is circular during setup. | Copy, plus help text: "You can set the head later" |
| **Designations** | Simple | "Designation" is jargon for some users (terminology doc). Duplicates (F-15). | Copy |
| **Grades** | Band, notice, probation, approval limit | Probation days here, and probation in leave policies; the relationship is not explained | Copy |
| **Shifts** list and add | Templates; validation; name uniqueness; "Lateness and grace are set in the attendance policy" | No way to see or assign who works the shift from here. Assignment happens per employee or by roster (F-10, F-07). | Restructure: add a "People on this shift" tab with bulk assign |
| **Shift detail** | Edit and publish in one go; versions tab; unsaved guard; guarded delete with blocker list | Deactivate wording (F-23); future rosters (R-01) | Copy |
| **Work Calendars** + guided setup | The best screen: suggestion → preview → confirm; impact preview on every change; exceptions | List description is technical. Weekly-offs model split (F-13). | Keep (copy tweak) |
| **Holiday Calendars** | Year view; impact on change | None found | Keep |
| **Weekly-Off Patterns** | Rich patterns (nth week, half day) with impact | Relationship to the calendar's own pattern unclear (F-13) | Merge into Work Calendars |
| **Workplace Geofences** | Filters | Disconnected from the policy's "Location check" toggle that makes them matter | Copy: cross-link both ways |
| **Attendance / Overtime / Correction Policies** | Templates; HR-friendly labels; Advanced section; publish includes assignment; History; followers tab | Back-dated publish wording (F-04). No impact preview (F-14). "(note only)" and minute units (F-26). No version diff (F-29). No unsaved guard. | Form, Copy |
| **Attendance Periods** | Clear lock model | Duplicated in the sidebar and Settings (F-25); it is an operation, not a setting | Move out of Settings |
| **Attendance Emails** | Simple toggles | Web only (F-27) | Keep |
| **Leave Types** | Code uniqueness; statutory category | Spec reference in help (F-19). The list doesn't show which types have no policy (F-09). | Copy, plus a "Rules: none yet" status per type |
| **Leave Policies** | Same strong framework; leave type fixed at creation, and said so | The statutory floor blocks publish, but the floor's screen is hidden and listed after this one | Restructure (order) |
| **Leave Year** | Plain choices with labels | Hidden; unguarded (F-05); numeric month (F-24); spec reference (F-19) | Form, Copy |
| **Combination Rules** | Plain | None found | Keep |
| **Statutory Minimums** | "No figures are pre-filled" is honest | Spec reference (F-19); order | Copy |
| **Salary Components / Structures** | Seeded defaults; system components locked; versions | "Component bundles per grade" (card text) suggests structures are per grade; this was not verified | Copy (verify) |
| **Statutory Rates** | Verification with a second person | Unverified state not surfaced in setup (F-17) | Restructure (into Setup & health) |
| **Users** | Invite with role; branch restriction for HR and branch-manager roles | No description of what each role can do (F-30). Doesn't warn that HR admins can't place people (F-03). | Copy |
| **Rules by Group** | Coverage per scope with inherited value and source; batch save; Check a person; history | Check a person omits the shift (F-07). No company-wide gap view (F-07). Two cards lead to it (F-25). | Restructure (add Coverage gaps tab) |
| **Employee: Add + Employment + Assignment** (where settings take effect) | Effective-dated; manager-change impact | Three disconnected steps; empty dropdowns with no route out (F-16); HR admins see empty lists (F-03) | Redesign |

## 4. Forms that are unnecessarily complicated

1. **Company Profile:** 25 fields, one Save, mixed concerns (identity, locale, branding, working days). Split into sections, each with its own save; remove or repurpose working days (F-13).
2. **Adding a person:** three separate saves on two screens (F-16).
3. **Attendance policy:** the form itself is well organised (common first, Advanced collapsed). The complexity is inherent, so do not simplify the rules. Add a plain-language summary at the top ("Late after 10 min; 3 late days = half day; missing punch → Incomplete") and show it again in the publish dialog. `attendance-policy-summary.tsx` already exists and could feed this.
4. **Leave policy:** many interacting toggles (probation, accrual, carry-forward, encashment, negative balance, sandwich). Add a worked example: "An employee joining on 15 June gets N days by 31 December."

## 5. Empty, loading, error and success states

| State | Today | Recommendation |
|---|---|---|
| Empty list | Consistent, with a sentence and an Add button | Add *why it matters* and *what comes next*. For example, Departments empty: "You need at least one department to place employees. Next: job titles." |
| Empty dropdown | Silent: "Select a company" with no options (F-16, F-03) | "No branches yet. Add a branch" (link), or "You can't see branches. Ask a company admin." |
| Loading | A text spinner | Fine for settings; skeletons are optional |
| 403 on a list | "You do not have permission to view departments." | Fine, but avoidable with F-12 |
| Success | Toasts: "Draft saved. It isn't live until you publish it." (good) | Extend the same pattern: after publishing, "Live from 1 Jan for the whole company (48 people)" |
| Configuration error at runtime | Shown as an incomplete day | F-08 |

## 6. Verification approach

Once a browser session is available, walk each screen at 1440 px and 375 px. Check:

- that header, actions and tabs don't overflow on the module pages
- keyboard order in the publish dialog
- contrast of muted status text ("None yet")
- that long names truncate with a tooltip in item cards
