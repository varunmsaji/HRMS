# Web and mobile settings parity

**Sources:**

- web: `apps/web/src/components/layout/nav-items.ts`
- mobile: `apps/mobile/lib/core/router/app_router.dart`, `apps/mobile/lib/core/nav/nav_entries.dart`, `apps/mobile/lib/features/shell/settings_hub_screen.dart`

Source inspection only. The mobile app was not run.

## 1. Summary

Mobile is **far closer to web than expected**. Almost every settings screen has a mobile route. Org masters use the generic `ResourceListScreen` and `FormSpec` forms that mirror the API schemas. Policies and shifts have a template-based create screen (`PolicySetupScreen`). There is a work-calendar guided setup, a calendar change-impact screen, policy assignments and resolution, and a setup screen.

Mobile also does one thing **better** than web: its settings menu is filtered by the permission each screen's API checks (F-12, F-31).

## 2. Availability by screen

| Setting | Web | Mobile | Classification | Reasoning |
|---|---|---|---|---|
| Setup checklist | ✓ | ✓ (plus a "Registration" card from `setup-progress`) | **Mobile-compatible, worth supporting** | Admins check progress on the go. The extra Registration card is a fifth progress view (F-06). |
| Company profile | ✓ | ✓ | Mobile-compatible, low priority | Rare edits; a long form is awkward on a phone |
| Legal entities, branches, departments, designations, grades | ✓ | ✓ (generic forms) | **Worth supporting** | Small forms. Adding a department or branch from a phone is realistic. |
| Shifts (create with template) | ✓ | ✓ | Worth supporting | Supervisors adjust shift timings |
| Shift versions, breaks and duty blocks in depth | ✓ | Partly (create; detail through the generic resource) | Requires product decision | Split shifts and duty blocks are hard on small screens |
| Work calendar guided setup | ✓ | ✓ | Worth supporting | Already a step flow |
| Holiday calendars | ✓ | ✓ (with year view) | **Worth supporting** | Adding a holiday at short notice is a common mobile task |
| Weekly-off patterns | ✓ | ✓ | Mobile-compatible, low priority | n/a |
| Calendar change impact | ✓ | ✓ | Keep | Safety must match on both platforms |
| Geofences | ✓ | ✓ (map) | **Better on mobile** | Standing at the site to capture the location is the natural use |
| Attendance, overtime and correction policies | ✓ | ✓ (template create) | **Web-only by design (recommended)** for editing; view on mobile | Dense rule forms; mistakes affect payroll. Mobile could show the summary and followers read-only. |
| Leave types | ✓ | ✓ | Low priority | n/a |
| Leave policies | ✓ | ✓ | **Web-only by design (recommended)** for editing | Same reasoning as attendance policies |
| Leave year | ✓ | ✓ | **Not suitable for mobile** editing until F-05 is fixed | Unguarded, high-impact change |
| Combination rules, statutory minimums | ✓ | ✓ | Low priority | n/a |
| Rules by Group / Check a person | ✓ | ✓ | **Worth supporting** (Check a person especially) | "Why was Ravi marked late?" is asked away from a desk |
| Attendance periods (lock) | ✓ | ✓ | Worth supporting | Month-end lock with approvals |
| Salary components and structures | ✓ | ✓ | Web-only by design (recommended) for editing | Tabular, high-impact |
| Statutory rates (verify) | ✓ | ✓ | Requires product decision | Verification is a compliance act and may need a desk review |
| Users and roles | ✓ | ✓ | Worth supporting | Inviting someone from a phone is common |
| Attendance emails (digests) | ✓ | ✗ | Mobile-compatible, low priority | Two toggles; easy to add (F-27) |
| Settings guide | ✓ | ✗ | **Worth supporting** as in-context help | Rather than porting the long page, link each mobile screen's "?" to its guide section (F-27) |
| Module pages with progress and the company-follows summary | ✓ | ✗ (flat grouped menu) | Worth supporting in the setup and health view | The proposed Setup & health hub should be one API rendered by both apps (F-06) |
| Face enrollment policy card | ✓ | ✓ | Keep | n/a |

## 3. Small-screen concerns (from markup, not observed)

- Generic `FormSpec` forms present every schema field in one column. For legal entities (13 fields) this means long scrolling. Group statutory codes into a collapsible section.
- Policy create on mobile renders the full rule set. Mistakes are easy and the dependency on publish date and assignment is easy to miss. This supports the "view on mobile, edit on web" recommendation above.
- Tables (structure lines, policy bands) need horizontal scrolling or a card layout. This was not verified.

## 4. Recommended mobile scope

1. **Keep and polish:**
   - setup and health
   - org masters
   - holidays
   - geofences
   - Check a person
   - users
   - period lock
2. **Change to read-only plus "Edit on web":** attendance, overtime, correction and leave policy rules; salary structures; leave year.
3. **Add:** attendance-digest toggles, and a "?" help link per screen to the guide section.
4. **Shared server contract:** setup and health readiness (F-06), people gaps (F-07) and permission-filtered menus must come from the same API on both platforms, so counts and visibility always agree.

## 5. Verification

- Run the mobile app as Company admin and as HR admin. Compare its menu with the web sidebar and Settings hub for the same account; there should be no differences after F-12 and F-31.
- Device test at 360×640: create a branch, add a holiday, check a person.
