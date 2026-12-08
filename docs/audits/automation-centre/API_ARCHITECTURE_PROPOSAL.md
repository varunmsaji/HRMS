# API architecture proposal

Date: 29 Nov 2026. Not implemented. Routes would live under the existing `/v1` API, a new module `hrms.modules.automation`, same shape as other routers: thin handlers, service, company from `TenantContext`, permission dependencies.

All routes are company-scoped by RLS and by `tenant.company_id`. A UUID from another company is a 404, the same pattern as the attendance statement handler (unknown and forbidden look the same).

Proposed permissions, new codes, company scope only:

- `AUTOMATION.VIEW`
- `AUTOMATION.MANAGE` (create, edit params, enable, disable)
- `AUTOMATION.RETRY` (can be the same as MANAGE in v1 if the owner wants fewer codes)

Branch-restricted grants are rejected, same rule as `employee_import` `import_access`, until decision D3 says otherwise.

## Endpoints

### `GET /v1/automation/templates`

Permission: `AUTOMATION.VIEW`.

Response: list of code templates. Fields: `code`, `version`, `name`, `description`, `category`, `param_schema` (JSON schema subset the UI can render), `actions` (codes), `auto` boolean. No secrets.

Errors: 403.

### `GET /v1/automation/templates/{code}`

Permission: `AUTOMATION.VIEW`. 404 if the code is not in the registry.

### `GET /v1/automation/rules`

Permission: `AUTOMATION.VIEW`.

Response: the company’s rules, joined with template name, `enabled`, params, last execution status, last finished time. Params are echoed. They contain thresholds, not employee lists.

### `PUT /v1/automation/rules/{template_code}`

Permission: `AUTOMATION.MANAGE`.

Body: `{ "enabled": bool, "params": { ... }, "expected_version": int | null }`.

Validation: params against the template Pydantic model. Unknown keys rejected (`extra=forbid`). Ids in params must belong to the company. `expected_version` is the optimistic lock. Missing rule plus `enabled: true` creates it.

Response: the rule.

Errors: 422 invalid params, 409 stale version, 403, 404 unknown template.

This is upsert of the single v1 instance. It avoids a create/update pair until multiple instances exist.

### `POST /v1/automation/rules/{template_code}/test`

Permission: `AUTOMATION.MANAGE`.

Runs `evaluate` and returns the matches (employee id, display name, reason) without sending. Capped at 50 rows. Does not write an execution. Rate limit: **needs verification** against the API’s existing rate-limit helper. If none fits, add a simple per-user cooldown in the service. A test must not be a way to export the whole company.

Errors: 422, 403.

### `GET /v1/automation/executions`

Permission: `AUTOMATION.VIEW`.

Query: `template_code`, `status`, `date_from`, `date_to`, `page`, `per_page`. Same page style as other lists.

Response: execution summary rows. No email body.

### `GET /v1/automation/executions/{id}`

Permission: `AUTOMATION.VIEW`.

Response: execution plus action rows (status, failure code, notification id). 404 if another company.

### `POST /v1/automation/executions/{id}/retry`

Permission: `AUTOMATION.RETRY` or `MANAGE`.

Only `FAILED` or `DEAD`. Increments attempt, clears dead if under the cap, runs `act` again. Does not create a second idempotency key. 409 if already succeeded. 409 if attempt cap and the caller is not forcing. V1 has no force flag.

### `GET /v1/automation/stats`

Permission: `AUTOMATION.VIEW`.

Response: counts for today in the company timezone: succeeded, failed, skipped, dead, enabled rules. Computed by SQL on `automation_execution`, not by a second metrics store. Prometheus is for operators, this endpoint is for the HR screen.

## Not in v1

- Delete. Disable is enough. A delete endpoint can wait.
- Arbitrary action preview that sends to one address. Test is dry-run only.
- Platform-admin routes to edit another company’s rules. None.

## Errors

Use the existing error envelope (`code`, message, `ERR-` reference). Do not put SQL or exception text in the body. That rule is already the API’s direction (client error work in late November 2026).

## Mobile

V1 does not need these routes on the phone. When mobile history is built, it uses `GET` rules, executions, and stats only. No `PUT` and no test from the phone in the first mobile slice.
