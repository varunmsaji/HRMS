# Features that stay on the web

Audit date: 29 Nov 2026. These are product choices already reflected in the code. They are not parity defects.

## Settings guide

Web: `apps/web/src/app/app/settings/guide/page.tsx`, content from `apps/web/src/lib/settings-guide/types.ts`. A long explanation of what each setting means.

Mobile: no route. The settings themselves are in `nav_entries.dart` (`navSettingsGroups`) and open the same resources.

Why web-only: it is reading material, not a task. The phone menu already names each setting. Putting the whole guide on a phone would be a document, not a missing action.

Alternative on the phone: the setup checklist (`/app/setup`) and the labels on each settings row.

Decision: keep it web-only. Revisit only if support staff report that admins on phones cannot tell settings apart. No functionality is missing underneath.

## First-login welcome dialog

Web: `apps/web/src/components/company/welcome-setup-dialog.tsx`. Shown once per user id (`localStorage` key `hrms.welcome-setup.seen.${userId}`) with steps from company setup progress.

Mobile: no dialog. `/app/setup` (`SetupScreen`) reads `GET /companies/current/setup-checklist`, the same checklist the web settings modules use.

Why web-only: the dialog is a prompt. The checklist is the feature, and both apps have it.

Decision: keep the dialog web-only. Do not add a first-login modal on the phone unless onboarding research asks for it. The checklist screen is the alternative.

## Company dashboard growth, birthdays, department table

Web: `apps/web/src/components/dashboard/dashboard-overview.tsx` requests `GET /dashboards/company/insights?growth_months=&leave_scope=` and renders growth, birthdays and departments.

Mobile: `dashboard_repository.dart` calls the same insights endpoint (`growth_months=6`) but the screen comment in `dashboard_screen.dart` says growth, birthdays and the department table stay web-only because they need the width. The phone does show the figures that fit: attendance overview, branch picker, leave month/year, pending approvals.

Why web-only: layout, stated in the mobile source. The data is already fetched for growth months, so this is not an API gap.

Decision: keep them web-only. If a later design wants a single growth number on the phone, that is a layout change, not a missing business rule. Do not add the wide department table as a squeezed list without a design pass.

## Platform console

Web only, under `apps/web/src/app/platform/`: companies, company detail (plan, seats, trial, unlock admin, resend verification), admins, emails, audit. Client: `apps/web/src/lib/platform/api.ts`, calling `/v1/platform/*` with a separate session from the company app.

Mobile: no `/platform` route and no platform API client.

Why: this is the operator console for Staff Spectrum, not a company HR user. Company mobile sessions use the tenant API and RLS. Mixing operator actions into that app would put cross-company tools on a device that is signed in as one company.

Decision: permanent for the company app. Do not add platform login, company unlock, plan changes, or the email log to the Flutter app to "reach parity". If operators need a phone later, that is a separate app or a separate login, and it is out of this roadmap.

## What this list is not

Attendance emails, the company login code, insight filters, and shift-hour labels are not in this list. Those are gaps, covered in the other documents. The phone's own face punch, GPS punch, push, and Approvals inbox are capabilities the web does not need to copy in order to stay consistent. See `MOBILE_SPECIFIC_CAPABILITIES.md`.
