# Company login code on mobile

Audit date: 29 Nov 2026. No code was changed.

## What the web does

`CompanyCodeCard` (`apps/web/src/components/company/company-code-card.tsx`) renders `profile.login_code` in full, in a mono font, with the sentence that employees who sign in with an employee ID type this code the first time. Copy uses `navigator.clipboard.writeText` and a toast. If the clipboard fails, the toast tells the admin to select the code by hand. If `login_code` is null, the card renders nothing.

It is mounted from `apps/web/src/components/company/company-profile-view.tsx`. The page loads `GET /v1/companies/current`.

## What the phone does

`CompanyProfileScreen` (`apps/mobile/lib/features/organisation/presentation/company_profile_screen.dart`) loads the same `GET /companies/current` and maps the body through `profileToForm`. The view lists name, legal name, registration number, address, hours and branding. It never reads `login_code`. The route is already limited to `ORG.COMPANY.MANAGE` (`nav_entries.dart`, company profile entry; the screen's edit button checks the same permission).

Sign-in already asks for the code. `login_screen.dart` and `auth_repository.dart` send `{company_code, employee_code, password}`. `login_prefs.dart` remembers the code on the device after a successful employee-ID sign-in. That is the employee's own convenience. It is not a substitute for the admin seeing the company's code.

## API and permission

`GET /companies/current` and `PATCH /companies/current` require `ORG_COMPANY_MANAGE` (`apps/api/src/hrms/modules/organisation/router.py`, `get_company_profile`).

`CompanyProfileRead.login_code` (`apps/api/src/hrms/modules/organisation/schemas.py`) is documented as what employees type in the company-code box to sign in with an employee ID. The read mapper sets `login_code=company.login_code`.

No new endpoint, field, or permission is required. The phone already holds the JSON.

## Security classification

This is a company identifier, not a password.

- Employees must be told the value. Masking it would fight the reason the card exists.
- The web shows it in full to anyone who can open the company profile. Matching that is the parity requirement.
- It is not hardcoded.
- Unauthorized employees cannot call `GET /companies/current` (403). The mobile menu already hides the screen. The API remains the boundary. Do not add a second permission.
- Do not write the code to a new preference, file, or log line. The profile response may stay in memory for the screen. `login_prefs` must keep storing only the code the signed-in employee typed, not an admin's view of it.
- Copy on the web does not call the API, so there is no audit event for a copy. Viewing is already authorized by the GET. A new audit event for every profile view would be noise. Do not add one unless the product later reclassifies the code as a secret. That would also mean changing the web card, which this parity task should not do.

## Proposed phone behaviour

On `CompanyProfileScreen`, under the hero and above Basic information, when `login_code` is a non-empty string:

- Label "Company code".
- The code in full.
- The same explanation as the web card, shortened if needed: employees who sign in with an employee ID type this code. Email sign-in does not need it.
- Copy button. `Clipboard.setData`, then a snackbar "Company code copied". On failure, "Select the code and copy it by hand."
- If the field is null or empty, show nothing. Do not show "Not configured" for this field. A missing code is an unusual company row, not a form blank.

No reveal/hide control. Masking would diverge from the web and from the schema comment.

Edit company profile must not send `login_code` back. `buildProfilePatch` in `company_profile_form.dart` already allow-lists the keys it sends (name, contact, address, and so on). `login_code` is not one of them, and the form spec has no field for it. The implementation must keep it that way. The code is assigned by the server.

## Files

- `apps/mobile/lib/features/organisation/presentation/company_profile_screen.dart`
- `apps/mobile/lib/features/organisation/domain/company_profile_form.dart` (read-only check)
- A widget test that pumps the screen with a profile fixture containing `login_code`

No API or web change.

## Effort

About 1 engineer-day, including the widget test and the patch-body check.

## Tests

- Profile with a code shows it and the copy control.
- Profile with null `login_code` does not show the block.
- A user without `ORG.COMPANY.MANAGE` still cannot open the route (existing guard).
- Save patch does not contain `login_code`.
