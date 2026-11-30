# Security and privacy fixes (Phase 1.1)

Local implementation; every statement is from code read or tests run in this session. Nothing was applied to staging or production.

## F-01: probation notices reached people who could not open the employee

**Issue (verified in the source first).** `PROBATION_ENDING` took its recipients from `permission_holder_user_ids(EMPLOYEE.CONFIRM)`, which returns every user whose *role* carries the permission at company scope. The system HR role does, so every `HR_ADMIN` was told, with the employee's name and probation date in the text, including branch-limited HR for other branches. RBAC narrows HR to assigned branches only when a request is made, so the role-level lookup could not see it. The notice's link (`/app/employees/<id>`) then returned 404 for those people.

**Root cause.** A role-level permission lookup used where a per-employee visibility decision was needed. The approvals code already had the right rule (`reviewer_user_ids_for_employee`) but it is per employee and costs several queries each.

**Fix** (`modules/automation/lookups.py`, `catalogue.py`). Two rules, both reusing the system's own, are applied in bulk:
1. *Can act:* `confirmers_by_employee` is the approvals' rule computed for all employees at once: a genuine company-wide grant covers everyone; an HR whose grant was narrowed to assigned branches covers employees currently placed at one of them; nobody else.
2. *Can open the record the link points at:* `openable_by` resolves each candidate's `EMPLOYEE.VIEW` scope into visible employee ids with `EmployeeService.resolve_visible_employee_ids`, the same call `GET /employees/{id}` uses. Recipients are the manager and the confirmers, minus the employee, who pass both. A manager without `EMPLOYEE.VIEW` is no longer told (the link would be dead and the text names the employee).

**Tests** (`test_probation_scoping.py`, 11, run as `hrms_app`, real engine): two branches, several HR users. Branch-limited HR for A is told about A's employee only; the HR for B about B's; an HR with both branches about both; an HR with no assignment about nobody; a removed (soft-deleted) assignment and an inactive branch stop the notices; moving an employee to another branch moves who is told; a company-wide confirmer who can view hears of everyone; a confirmer without employee visibility hears of nobody; the reporting manager is told when they can open the employee and not otherwise; no text about another branch's employee reaches a restricted user; an employee is never told about their own probation; and every notification's link is opened through the real `GET /v1/employees/{id}` as its recipient (200 for each recipient, 404 for the out-of-branch HR). Against the pre-fix `catalogue.py`, 8 of the 11 fail.

**Remaining limits.** Missing-punch and repeated-absence notices go only to the employee's own reporting manager (a reporting-line relationship, not a role grant), so they have no equivalent leak. A restricted HR who legitimately receives a notice still depends on `EMPLOYEE.VIEW` scope staying consistent with `EMPLOYEE.CONFIRM`; the test covers the common shapes (company, assigned branches, none).

## F-06 / F-10 side effect: reviewers are resolved in bulk with the same answer

`pending_reviewers` replaces a per-request call of a private helper. `test_pending_reviewers_match_the_per_request_helper` compares the two on a company with branch-limited, company-wide and unassigned HR users and managers with and without logins (18 requests): identical for every request. The pending-approval reminder also no longer imports the private `_stage_reviewers`.

## F-09: no silent UTC

`lookups.company_tz_name` used to return `"UTC"` for a blank timezone. It now raises `TimezoneUnavailableError` for a blank or unknown zone. Callers: the two templates that need the zone (unreachable with a bad zone, because the engine skips the company first), and the template list, which now returns the stored text and `company_timezone_valid: false` instead of pretending. Tests: blank, whitespace and unknown zones through the API, and the preview still answers `COMPANY_TIMEZONE_UNAVAILABLE`.

## Visibility tiers (D3) unchanged, with two additions

History date filters (`date_from`, `date_to`) were added; restricted callers get the same single 403 before any validation for any value, valid or not (added to the 12-shape probe list). The Automation nav link is hidden without `AUTOMATION.VIEW`; the API is still the only enforcement.

## New findings recorded, not fixed (decisions needed)

- The absence template follows the attendance summary's population and does not exclude `employee.is_active = false`; the missing-punch and probation templates do. Pinned by `test_absence_counts_an_inactive_flagged_employee_decision_needed`.
- No manager fallback exists for missing-punch or absence notices when an employee has no reporting manager (pinned by two `..._decision_needed` tests).
