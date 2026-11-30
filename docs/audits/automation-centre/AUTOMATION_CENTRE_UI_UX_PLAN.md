# Automation Centre UI and UX plan

Date: 29 Nov 2026. Web first. No new visual system. Use the app shell, cards, and forms already used by settings and the attendance digest page (`apps/web/src/app/app/settings/attendance-digest/page.tsx` is the closest existing “a switch HR can flip” screen).

## Navigation

Add one item under the existing settings or HR group in `apps/web/src/components/layout/nav-items.ts`, gated by `AUTOMATION.VIEW`. Label: Automations. Do not add it to the mobile drawer in v1.

## Screens

### Dashboard `/app/settings/automations`

- Counts from `GET /v1/automation/stats`: enabled, failed today, dead.
- List of the four templates with a switch, last run, and a one-line description.
- Link to history.
- If the template is missing punch, a line that says whether the older 10:00 email job is still on, so HR does not think they turned reminders off when they only toggled the new switch. The exact sentence depends on decision D1.

Empty state: the four cards, all off, short explanation that nothing sends until a switch is on.

### Template detail `/app/settings/automations/[code]`

- Name, what it does, what it will not do (for probation: “This does not confirm the employee”).
- Form generated from `param_schema`: number inputs with min and max, a time input, recipient choice limited to the tokens the template allows.
- Save calls `PUT` with `expected_version`. On 409, reload and show the conflict. The shifts work in the dirty tree uses the same optimistic-lock idea. Do not copy that uncommitted code. The pattern already exists in other published forms.
- Test button: dry run, show up to 50 names, say the list is truncated.
- Enable switch.

No SQL box. No JSON editor. If a parameter cannot be rendered as a labelled input, it does not belong in v1.

### History `/app/settings/automations/history`

- Filters: template, status, date.
- Row opens a drawer: status, employee, failure code, attempt, link to the notification if the inbox route can take an id. If it cannot, show the notification id as text. **Needs verification** of a deep link to one notification.

### Execution retry

A button on `FAILED` and `DEAD` rows. Confirm dialog. Calls the retry endpoint.

## Copy

Written for an HR administrator. Each card states the source of the fact: “Uses the attendance day after the morning calculation”, “Uses the absence pattern already shown on Attendance”. That stops people believing the Centre has a second, conflicting rule.

## Mobile

Not in v1.

Later, a read-only list is reasonable: enabled rules, failed count, history. Place it under Settings, permission `AUTOMATION.VIEW`. Do not port the form. Approving a leave stays on the existing Approvals screen. The Centre does not add a second approval UI.

Push already delivers the message the rule sent. That is the mobile experience for employees and managers in v1, with no new screen.

## States to design

- Loading, empty, 403 (hide the nav instead of showing a broken page), 409 on save, 422 on a bad number, test with zero matches, test with the cap, rule disabled because the template version moved, dead executions.
- Company timezone shown next to the time field: “Sends after 10:00 in {zone}. The check runs every 15 minutes.”

## Accessibility

Use the existing form controls. Time and number inputs need labels. Switches need accessible names that include the template, not “on”.

## Out of scope

A drag-and-drop builder, custom email HTML, a mobile builder, and charts beyond the three counts.
