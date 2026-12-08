# Policy configuration audit

**Scope.** This covers attendance, overtime, correction (regularization) and leave policies, plus the calendar kinds (`WORK_CALENDAR`, `WEEKLY_OFF`) wherever they share the assignment machinery. No business rule is proposed for change here. Each recommendation is about explaining the existing rules better.

## 1. The model as implemented

```mermaid
stateDiagram-v2
  [*] --> Draft: New from template or edit live rules
  Draft --> Draft: Save draft
  Draft --> [*]: Discard draft
  Draft --> Published: Publish with "Rules start on" date
  Published --> Superseded: Later version published (effective_to = day before)
  state Policy {
    Active --> Inactive: Deactivate (no new assignments, existing continue)
    Inactive --> Active: Reactivate
  }
```

- **Versions.** A policy holds versions. Only one draft can exist at a time (`PolicyDraftAlreadyExistsError`). Published versions are immutable. A new version must start after the current one (`PolicyPublishIncompleteError` when `effective_from <= current.effective_from`).
- **Assignments.** These are separate from versions: a scope plus an effective date (`CONFIGURATION_DEPENDENCY_AUDIT.md` §2). Only published, active policies can be assigned. Assigning at a scope that already has a policy closes the old assignment.
- **Leave policies** are fixed to one leave type for their lifetime. Each leave type has its own assignments.
- **Recalculation.** Publishing an attendance or overtime version queues recalculation for unlocked days from its start date, for everyone the policy is assigned to (`attendance/recalc.py:254`).
- **Audit.** Every create, update, version save, discard, publish and assignment change writes an audit event.

## 2. What the screens make clear, and what they don't

| Question an HR admin has | Answered? | Where / gap |
|---|---|---|
| What does this policy control? | **Mostly yes** | Labels such as "Late arrival grace (minutes)" with descriptions; the Advanced section is collapsed. A plain-language summary component exists (`*-policy-summary.tsx`) but is shown in lists and history, not at the top of the editor. |
| Who does it apply to? | **Partly** | The "Who follows this" tab lists scopes. It doesn't give a *people count*, and doesn't show people who inherit it from a wider scope (F-14). |
| When does it take effect? | Yes | "Rules start on" date; "Live rules since …"; "New rules from …" for scheduled versions |
| What happens when I create a new version? | Partly | "Published rules can't be edited … publish again with a new date." Good. |
| Does a change affect historical records? | **Wrong for past dates** | The dialog says past days keep their rules. A back-dated publish recalculates unlocked days (F-04). |
| Does it affect future calculations? | Yes, implicitly | n/a |
| Does another policy take precedence? | **Partly** | The publish dialog says "Replaces X from this date" or "Overrides the inherited X". Rules by Group shows the inherited value and its source. The precedence order is only in the guide's glossary. |
| How are conflicting policies resolved? | Not explained in the UI | The fail-closed, most-specific-wins rule. There are no same-scope conflicts, because overlap is impossible. |
| Which employees are currently affected? | No | There is no people list per policy (F-14) |

## 3. Each lifecycle operation

| Operation | Today | Assessment |
|---|---|---|
| Create | Template picker (radio cards) → name → rules → "Save & publish…" or "Save as draft" | Good. Templates give sensible starting values without hiding the rules. |
| Edit | The Rules tab edits a draft. If none exists, editing the live rules starts a draft. | Good. "Draft saved. It isn't live until you publish it." is clear. |
| Duplicate / copy | **Not available.** A second variant (for example "Factory" versus "Office") starts from a template, not from an existing policy. | MISSING. Add "Make a copy" (OPP, Phase 6). |
| Versioning | Draft, published, superseded; History tab with a date range and one-line summary | History does not show *who* published or the *reason* entered (the reason is stored). No comparison (F-29). |
| Effective dates | A date picker plus a warning when the date is in the past | Needs an impact statement (F-04). The earliest allowed date is not stated. |
| Assignment at publish | "Who follows this policy?": nobody yet, company, legal entity, branch, department, designation, grade, shift, employee | Good: it removes a separate step. The "Nobody yet" default for a brand-new policy is the main reason policies end up unassigned. Recommend defaulting to "Whole company" when no company-wide policy of that kind exists. |
| Activation / deactivation | Confirmation dialog: "can no longer be assigned to anyone new. Existing assignments are unaffected." | Accurate but incomplete. Say "The N people who follow it keep following it until you give them another policy." (F-23) |
| History | Published versions with dates | Add publisher, reason and a diff (F-29). |
| Conflicts | Prevented structurally (one open assignment per scope) | Good. Explain it in the UI: "Each group can have one attendance policy at a time." |
| Resolution | Rules by Group → Check a person (policies, with the scope they came from) | Good. Add the shift (F-07). |
| Existing assignments when re-assigning | The publish dialog notes Replaces/Overrides | Add a people count (F-14). |

## 4. Usability improvements, in priority order

| # | Improvement | Example of what the user should see | Finding |
|---|---|---|---|
| 1 | Back-dated publish impact | "Starts 10 days ago. 48 people's attendance from 1 Dec will be recalculated. November is locked and will not change. ☐ I understand." | F-04 |
| 2 | People count everywhere a policy is attached | Publish dialog: "Whole company: 48 people (6 follow a branch policy instead)." Who follows this tab: "Direct: Chennai branch (20). Inherited by: nobody." | F-14 |
| 3 | Plain summary at the top of the editor and in the publish dialog | "Late after 10 min grace · every 3rd late day is a half-day · missing punch → Incomplete · no location check" | Page UX §4 |
| 4 | Default assignment to "Whole company" when nothing company-wide exists | The default choice in "Who follows this policy?" | F-18 related |
| 5 | Precedence explained where it bites | A tooltip on "Overrides the inherited …": "A rule set for a smaller group wins over a wider one: person › shift › job title › grade › department › branch › legal entity › company." | n/a |
| 6 | Version comparison | Side-by-side for changed fields only | F-29 |
| 7 | Make a copy | "Copy this policy" opens New, prefilled from the live version | n/a |
| 8 | Leave examples | "Joining 15 Jun → 7.5 days by 31 Dec (1.25/month, probation not earning)" | Page UX §4 |
| 9 | Overtime "(note only)" fields | "For your records; not used to calculate pay" | F-26 |
| 10 | Validation before publish | Already blocks incomplete rules (`validateForPublish`). Add warnings that don't block, for example "Grace is 0 minutes: everyone a minute late is marked late." | n/a |

## 5. Assignment and employee impact

### How assignments are made

| Assignment kind | Today |
|---|---|
| Individual or by group | Policies can be set for one person, or by branch, department, designation, grade, shift, legal entity or the whole company. This happens in the publish dialog, on the policy's "Who follows this" tab, or in Rules by Group ("Set rules for a group": every kind for one scope, saved together). |
| Exceptions | Supported: an employee-scope assignment beats every group. |
| Shifts | Shifts are **not** policy assignments. Each employee gets one through their own assignment record, or day by day through rosters (with a bulk endpoint). No group-level "this department works General shift" exists, except that a shift can be a *scope* for other policies. |

### Can HR answer these questions?

| HR question | Can they answer it today? | Recommendation |
|---|---|---|
| Which attendance policy applies to this employee? | Yes: Check a person | Keep |
| Which shift is assigned to this employee? | Only on the employee profile or a roster; not in Check a person | Add the shift and its source to Check a person (F-07) |
| Which leave policy applies? | Yes, per leave type, in Check a person | Show all active leave types, including ones with **no** policy, flagged (F-09) |
| Which overtime policy applies? | Yes | Keep |
| Why is this policy applied? | Yes: the source scope is shown | Add a sentence: "From Chennai branch, because Priya works there." |
| What happens if I change her branch or department? | **No** | In the assignment-change dialog, show before and after for each policy kind, using the same resolver (the coverage service already computes inherited values) |

Overlapping assignments at the same scope are impossible (the open assignment closes). Across scopes, most-specific-wins applies, and the publish dialog describes the effect for the chosen target.

## 6. Things to keep

- Templates instead of empty forms.
- Draft and publish with immutable history.
- Assigning in the publish dialog.
- The "Nothing was saved" failure message when a publish fails.
- "Published, but not assigned. Assign it from the Who follows this tab." when the publish succeeds but the assignment fails.
- The fail-closed resolution.

## 7. Verification

- A test fixture of a policy followed company-wide (48) plus one branch override (20): the publish dialog shows 28 directly affected and 20 unaffected.
- A back-dated publish over a locked month: the dialog lists the locked month; after publish only unlocked days have new `calculated_at`.
- A usability task: "Make the Chennai branch use a 15-minute grace from next Monday." Success without help, and nobody outside Chennai is affected.
