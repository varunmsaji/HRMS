# Employee bulk import — both clients missing

Audit date: 29 Nov 2026. This is not a mobile parity gap. Neither `apps/web/src` nor `apps/mobile/lib` calls `/employee-imports`. The API is implemented. No UI was added by this audit.

## What the API does today

Module: `apps/api/src/hrms/modules/employee_import/`.

| Method | Path | Role |
|---|---|---|
| POST | `/v1/employee-imports` | Upload a CSV. Creates a batch, stores the file, enqueues Celery |
| GET | `/v1/employee-imports/template` | `employee_import_template.csv` |
| GET | `/v1/employee-imports/reference-data` | This company's legal entities, branches, departments, designations, grades, for the values the CSV must use |
| GET | `/v1/employee-imports/{batch_id}` | Status, counts |
| GET | `/v1/employee-imports/{batch_id}/errors` | Per-row errors |

There is **no** list-batches route and **no** dry-run route. A screen cannot show history of past imports unless the API grows a list, or the browser remembers the last batch id. A screen cannot validate and then ask the admin to confirm. `POST` starts processing.

Permission: `EMPLOYEE.BULK_IMPORT` (`permissions.py`), and `import_access` refuses branch-restricted scopes with `BRANCH_RESTRICTED_IMPORT`. The import can place people in any branch, so a branch manager must not run it. Company admin and a company-wide HR role that holds the permission can.

Limits (`schemas.py`): 1,000 data rows, 5 MB. The handler uses `read_upload_bounded`. The comment says the hard cap is also `MaxUploadSizeMiddleware`. Extra columns fail (`extra="forbid"` on `EmployeeImportRow`). Encoding and CSV parse errors fail the upload before a batch is stored (`_parse_and_validate_shape`).

Columns on `EmployeeImportRow` (fixed, not mapped by the user): `employee_code` (optional), `first_name` (required), `middle_name`, `last_name`, `date_of_birth`, `gender`, `blood_group`, `marital_status`, `nationality`, `personal_email`, `personal_mobile`, `legal_entity`, `branch`, `department`, `designation` (those four required, matched by code or name), `grade`, `reporting_manager` (employee code or personal email), `work_location_type` (blank becomes OFFICE), `joining_date`, `annual_ctc_minor` (integer minor units, required, greater than 0), `currency` (3 letters).

Processing (`service.py` `process_batch`):

- Only a `PENDING` batch is claimed. A redelivered Celery message does not create a second set of employees for that batch id.
- Rows are created one by one. One bad row does not abort the rest.
- Status ends `COMPLETED`, `FAILED` (nothing created), or `COMPLETED_WITH_ERRORS`.
- Duplicate protection inside a company is on `employee_code` or `personal_email` (error text in `_resolve` / create path: a colliding code or email is a row error). Rows with no employee code and no email can be created again if the admin uploads the file a second time, because that is a new batch id. The claim guard does not cover a second upload.
- Progress commits mid-batch, and row errors commit. People from successful rows stay created if later rows fail. There is no batch rollback.
- RLS: `set_rls_company_id` is reapplied after each commit (`_commit_and_restore_rls`). Storage key is `employee-imports/{company_id}/{batch_id}/import.csv`.
- Audit: the create path records the batch (see `create_batch` audit call). Row-level audit is the employee create audit those services already write. **UNVERIFIED:** the exact audit action name on create was not copied out in this pass. The implementation review should quote it from `create_batch` before building the UI.

Tests exist under `apps/api/tests` for this module (search `employee_import`). This audit did not re-run them.

## What not to build first

The ten-step wizard in the request (column mapping, validate, then confirm, then execute, plus a history list and a downloadable error file) does not match this API.

- Column mapping: the template is the contract. A mapper would accept files the server will reject.
- Validate then confirm: needs a new preview endpoint that does not enqueue `process_batch`. Without it, the only honest UI is upload, then watch the batch.
- History: needs `GET /employee-imports`.
- Error download: the errors endpoint returns JSON. The web can turn that JSON into a CSV in the browser. No new file endpoint is required for that.

## Recommended web UI (phase 1, current API)

Page under Employees, visible with `EMPLOYEE.BULK_IMPORT`, hidden for branch-restricted users (the API will 403 them anyway).

1. Download template.
2. Show reference data (legal entity, branch, department, designation names) so the admin can fill the CSV. This replaces column mapping.
3. Upload. Reject non-csv and oversize files in the browser as a courtesy. The server still enforces type, size, and row count.
4. Poll `GET /employee-imports/{id}` until a terminal status.
5. Show success count, error count, and status.
6. List row errors. Offer "Download errors" as a client-built CSV.
7. Warn, before upload, that a second upload of the same file can create people again when a row has no employee code and no email, and that a partial batch is not rolled back.

Do not add this page to the phone. CSV editing and a 1,000-row review are a desktop task. Revisit mobile only if HR staff must start an import away from a computer. Even then, upload-and-poll is enough. No mapping UI on a phone.

## Later API, only if phase 1 is not enough

- `POST /employee-imports/preview` that parses and validates and returns row errors without creating employees or writing storage. Must use the same `_parse_and_validate_shape` and `_resolve_row` as the real run, or the preview will lie.
- `GET /employee-imports` paginated, company-scoped, for history.
- Optional idempotency key (hash of file bytes plus company) that refuses a second identical upload while an earlier batch is pending or completed. This is the real fix for duplicate people. The UI warning is not a control.

## Security

- Tenant: every method takes `tenant.company_id`. Branch-restricted callers are rejected before the service.
- File: bounded read, CSV only, row cap, `csv` module (not a formula interpreter). Downloaded error CSV on the web must use the same formula-prefix rule as `apps/web/src/lib/attendance/export.ts` `csvCell`, because error text can start with `=`.
- No cross-company reference data: `get_reference_data(tenant.company_id)`.
- Do not log raw CSV rows. They contain personal email, mobile, and pay.

## Files for a future web page

- New `apps/web/src/app/app/employees/import/page.tsx` (path to confirm against the employees information architecture)
- New `apps/web/src/lib/employee-import/` for the client
- Nav entry next to Employees, permission `EMPLOYEE.BULK_IMPORT`
- No mobile files in phase 1
- No migration unless preview or history is approved

## Effort

Phase 1 web UI: 5 to 8 engineer-days (upload, poll, reference table, error table, tests against a mocked client).
Preview plus history API and UI: 4 to 6 further days. Not in the first parity release.
