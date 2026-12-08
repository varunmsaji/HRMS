# API and web UI audit

Source: `automation/router.py`, `service.py`, `schemas.py`; web `app/app/automation/page.tsx`, `components/automation/*`, `lib/automation/*`. Evidence is code plus CI at `601b239`. No browser or server was run during this audit, so UI statements are code and vitest evidence only.

## 1. Endpoint inventory (`/v1/automation`)

All routes take the tenant from the authenticated context (`tenant.company_id`) and run under RLS as `hrms_app`. "View" is `AUTOMATION.VIEW`; "Manage" is `AUTOMATION.MANAGE`; every route also refuses a branch-restricted data scope (`BRANCH_RESTRICTED_AUTOMATION`, a safety net that is effectively unreachable today).

| Method and route | Permission | Request | Response | Validation and errors | Tests |
|---|---|---|---|---|---|
| `GET /templates` | View | none | list of `TemplateRead` (code, version, title, description, category, notification type, parameter JSON schema, defaults, company timezone, `rule`, `last_run`) | `last_run` omitted for tier `none`; counts emptied unless `full` | `test_library_lists_the_four_templates_with_forms_and_no_channel_choice`, `test_listing_shows_the_saved_rule_and_the_last_run`, privacy tests |
| `GET /templates/{code}` | View | none | one `TemplateRead` | 404 for an unknown code | same |
| `PUT /rules/{code}` | Manage | `RuleSave {params}`; `If-Match` required when the rule exists | `RuleRead` | 404 unknown template; 422 `INVALID_PARAMETERS` with per-field details; 422 `IF_MATCH_REQUIRED`; 409 `VERSION_CONFLICT`; creates disabled | `test_rule_lifecycle_is_versioned_validated_and_audited`, `test_view_only_user_can_read_but_never_change` |
| `POST /rules/{code}/enable`, `/disable` | Manage | `If-Match` (required header) | `RuleRead` | 409 on stale version; 404 if no rule | lifecycle test |
| `POST /templates/{code}/dry-run` | View and tier `full` | optional `DryRunRequest {params}` | `DryRunRead` (business date, total, truncated, up to 50 items with recipient count, title, body) | 422 `INVALID_PARAMETERS`, 422 `COMPANY_TIMEZONE_UNAVAILABLE`; other tiers get 403 `AUTOMATION_DETAILS_RESTRICTED` before anything is read | dry-run tests, privacy tests |
| `GET /executions` | View and tier `full` | `page`, `page_size`, `template_code`, `status` (enumerated pattern), `kind` (`sweep` or `subject`) | list of `ExecutionRead` with pagination | 422 on a malformed filter for an allowed caller; the 403 comes first for restricted callers | `test_history_filters_retry_and_statistics`, privacy tests |
| `POST /executions/{id}/retry` | Manage and tier `full` | none | `ExecutionRead` | 404 unknown id; 409 `NOT_RETRYABLE_*` (sweeps retry automatically, not failed, rule disabled, template unavailable); audited | `test_manual_retry_*`, privacy test |
| `GET /stats` | View | `days` 1 to 180 | `StatsRead {days, by_status, rules_needing_attention, visibility}` | counts empty and attention trimmed by tier | stats tests, privacy tests |

Not built, though planned: `GET /rules` (not applicable: each template carries its rule) and `GET /executions/{id}` (execution detail; the list row carries the same fields). There is no endpoint to delete a rule, by design (rules are disabled, never deleted).

Behavioural checks:

- **Permission enforcement is in the API.** `require_permission` on every route; `visibility_of` and `person_detail_access` decide what a permitted caller may see. A user with no permission is refused everywhere (`test_a_user_without_the_permission_is_refused_everywhere`).
- **Identifiers exposed.** Only to tier `full`: execution ids, subject ids (employee, leave, overtime, regularisation) and employee display names. Tier `status` and `none` receive no execution, subject or notification identifiers, names or message text. Rule and template identifiers are not sensitive. The `trace` field is counts only.
- **Dry run is read-only.** It runs in a transaction made read-only by Postgres, never calls `notify`, and returns at most 50 items; `test_dry_run_sends_and_writes_nothing` and `test_dry_run_of_a_real_template_sends_nothing` count notification and execution rows before and after. It does not create action records.
- **Probing.** A restricted caller's refusal is identical for every page, filter, template code and execution id, so zero and existence cannot be inferred from status codes or bodies (`test_history_in_every_form_is_refused_identically`, `test_previews_are_refused_whatever_the_template_or_parameters`, `test_retry_is_refused_even_when_manage_was_granted`).
- **Idempotent writes.** Enabling or disabling is a normal versioned update; retry never repeats a finished action.

## 2. Web UI (`/app/automation`)

| Area | Finding | Evidence |
|---|---|---|
| Navigation | "Automation" under Administration, **shown to every admin-nav user** (the repo's nav convention); a user without `AUTOMATION.VIEW` gets an error state instead of the page. The plan said to gate it (F-08) | `nav-items.ts` |
| Statistics | "Last N days: X people handled" plus counts of problem statuses (tier `full` only); a "Needs attention" banner from `rules_needing_attention` (tiers `full` and `status`) | `page.tsx`, vitest |
| Template library | Cards with category, description, On/Off/Not set up, a Last check line, Set up / Edit settings / View settings, Turn on, Turn off | vitest |
| Configuration dialog | Form generated from the JSON schema; labels, help text, company-timezone note; server field errors mapped to inputs; read-only for users without `AUTOMATION.MANAGE` | vitest |
| Enable and disable | Turn on asks first and shows today's reach (a dry run) and still works if the reach cannot be computed; Turn off is immediate and says so | vitest |
| Dry-run preview | Up to 50 items, truncation note, "Nothing has been sent"; hidden for tiers other than `full` | vitest |
| History | Filters Automation, Outcome and kind (people or daily checks); pagination; per-row retry (Manage and failed or dead rows only). **No date filter, no detail drawer, retry without a confirmation dialog** (F-08) | `history-panel.tsx` |
| Timezone marker | Shown as "Noticed `<date>` (UTC)" with the reason, never as a business date | vitest |
| Loading, empty, error, conflict states | Present (`LoadingState`, `EmptyState`, `ErrorState`, 409 message and reload) | vitest |
| Permission-based rendering | `canManage` from `AUTOMATION.MANAGE`; `canSeeDetails` and `canSeeStatus` from the API's `visibility` | vitest for `full`, `status`, `none` |
| Responsive layout | `md:grid-cols-2` for the cards and a table for history; never exercised at phone width | none |
| Accessibility | labelled controls, dialog roles, `aria-label` on retry, `role="alert"` and `role="status"` on messages; no axe or keyboard test | none |

Tests: `page.test.tsx` 26 and `params.test.ts` 7 (CI web job: 177 files, 1314 tests, build, typecheck and lint green at `601b239`).

**Direct-request check.** UI hiding is not relied on: for a branch-limited HR, a branch manager and a company-wide HR the API itself refuses history, previews and retry and trims stats and templates. This is proven by API integration tests as the real runtime role, not by the vitest tests. **No real-browser session of any role has been run** (no Playwright test exists for this feature; CI has no Playwright step).

## 3. Findings

| ID | Severity | Finding |
|---|---|---|
| F-08 | P2 | Nav item not gated; history lacks a date filter and drawer; retry has no confirmation |
| A-02 | P2 | No `GET /executions/{id}`; harmless while the list row carries everything, needed if a drawer is built |
| A-03 | P3 | `stats` adapted from the planned "enabled, failed today, dead" counts to per-status person counts; document the shape for consumers |
| A-04 | P2 | Accessibility and phone-width layout unverified |
