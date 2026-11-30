# Risks, dependencies, and decisions

Date: 29 Nov 2026. Decisions are unresolved. The design does not assume an answer. Implementation should wait for D1, D3, and D5.

## Owner decisions

### D1 — Second message on a fact the product already notifies

Confirmed: `attendance.run_incomplete_reminders` already emails employees about incomplete days (`attendance/reminders.py`). `notify_approval_change` already tells the reviewer when a request is submitted.

The pending-age template is a later message, so it is a new fact (age), not a duplicate, as long as the copy says “still waiting” and the dedupe key differs.

The missing-punch template is the conflict. Options:

- A. The new rule replaces the email for companies that enable it, and the old job skips those companies. Changes a live job. Higher risk.
- B. The old job stays the only employee email. The new rule only adds an in-app notice, or only the manager. Smaller.
- C. The new rule is the only implementation and the old task is left scheduled but no-ops when the rule exists. Same as A, staged.

Recommendation, not a decision: B for the first release, so phase 1 does not edit `reminders.py`. The UI must say the 10:00 email still runs.

### D2 — How long execution history is kept

Proposal: 180 days, then delete. The rows say who was absent or near probation. This is not a legal opinion. If the owner wants a different period, it is a retention job, not a schema change.

### D3 — Who may author a rule

Proposal: company-wide `AUTOMATION.MANAGE` only. Branch-restricted callers get 403, the same stance as employee bulk import. A rule emails people across the company even with a department filter.

If the owner wants branch HR to author rules, evaluation must filter employees by that HR user’s branches on every run, and the unique key must include the branch. That is more than a permission flag. It should not be slipped into phase 1.

### D4 — May AI draft a rule

Proposal: not in phase 1 or 2. Phase 3 only after the provider and the prompt boundary are accepted. The model cannot enable a rule. See `AI_ASSISTED_AUTOMATION_ASSESSMENT.md`.

### D5 — One notification type or one per template

`notification/types.py` is a code registry. Options:

- One `AUTOMATION_NOTICE` type, title taken from the template catalogue in code. Fewer registry edits. The inbox cannot filter “probation” separately unless metadata carries the template code. Metadata is allowed if the key is not in `FORBIDDEN_METADATA_KEY_PARTS`.
- One type per template. Clearer inbox categories. A code change for every template.

Recommendation: one type per phase 1 template (four), because the existing registry is already specific (`LEAVE_APPROVAL_REQUESTED`, `PAYSLIP_AVAILABLE`) and the inbox is built around that. Revisit if phase 2 adds many near-duplicates.

### D6 — Email sweep and RLS

Unresolved until someone reads `deliver_due` in `onboarding/tasks.py` and the session it opens. The automation worker must set `app.company_id` itself. It must not copy a bypass if one exists. This blocks the email action, not the in-app action.

## Confirmed findings

- No rule engine, no automation tables, no domain-event bus.
- Celery Beat is the scheduler. No RQ. No leader election (`OPS-006`).
- `notify()`, the email outbox, pattern alerts, incomplete-day detection, approval notifications, and `probation_end_date` exist.
- Contract end, training, and a generic HR task list were not found.
- WhatsApp and SMS were not found.
- The working tree has unrelated uncommitted changes. They were not part of this audit and must not be mixed into an automation change.

## Assumptions

- Company timezone on the company profile is the right clock for “morning”, because `business_today` already uses it. If a company has no timezone, the runner should skip and record a failure, not fall through to UTC silently. **Needs verification** that every company row has a timezone.
- “Pending” status constants will be taken from each module at implementation time. They were not copied into this audit.
- Push follows an in-app notification when a device token exists. The enqueue path was not traced for every `notify()` caller. **Needs verification** if a template promises push.

## Risks

| Risk | Effect | Mitigation |
|---|---|---|
| Double send with the incomplete-day job | Employees get two emails | D1 option B until a later change |
| Beat overlap | Two workers, one company | Unique execution key |
| Runner recalculates lateness or absence | Disagrees with the attendance engine | Templates may only read engine output |
| Rule sends pay figures | Compensation data in email and history | Bodies are code-owned. Payroll templates forbidden from including amounts |
| Cross-tenant read | One company sees another’s absences | RLS plus company id in SQL plus a harness test |
| Branch HR receives out-of-scope names | Scope leak | `scoped_permission_holder_user_ids` |
| Admin-authored HTML | Injected email content | Not in v1. Copy is the template’s |
| Stale `celery_app.py` comment that the outbox sweep is unimplemented | A reader disables a sweep that does run | Do not “fix” that comment inside the automation change. Mention it so nobody turns the sweep off. The sweep is in `beat_schedule` |
| Large company, 15-minute task overruns | Overlap with the next tick | Unique key. Watch duration. Split by template only if logs show a problem |
| Uncommitted shift and mobile work lands in the same branch | Review mixes two projects | Automation work stays in its own commits, after this tree is dealt with by whoever owns it |

## Dependencies

- Alembic revision, human-merged.
- Permission seed for the new codes, in the same place other company permissions are seeded. **Needs verification** of the exact seed file before editing it. Do not guess the path in a migration without reading it.
- Existing Celery worker and Beat process. No new broker.
- Staging company and a person to click through before release.

## What this audit did not verify

- Redis URL in compose.
- `deliver_due` RLS.
- Onboarding “task” table beyond cases and documents.
- Whether the leave reassign API is exposed in the web UI.
- A production AI route.
- That production digest intent is the app timezone rather than each company’s morning. The code schedules digests on the app clock.
- Device behaviour of face, GPS, and push.

## Stop

No implementation is included. The next step is an explicit approval, plus D1, D3, and D5.
