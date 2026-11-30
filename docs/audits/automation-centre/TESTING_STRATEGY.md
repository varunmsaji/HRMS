# Testing strategy

Date: 29 Nov 2026. Tests are not written. This is the list an implementation must add. Follow `apps/api/tests` layout: integration tests with a real database and RLS, the way attendance and employee tests do. Do not rely only on mocks.

## Unit

- Each template’s param model: below min, above max, extra key, wrong type.
- Idempotency key format is stable for the same inputs.
- Due predicate: before local time, after local time, company zone west and east of the app default, date line around midnight.
- Version mismatch disables the rule and does not call `act`.
- Skip reasons: no user, no manager, employee not in status.

Pure functions only. Time enters as an argument, not `datetime.now()` inside the assertion.

## Integration

- Enable a rule, run the company task, assert one notification and one execution.
- Run the task twice, assert one notification (`dedupe_key` and execution key).
- Two companies, each with the rule on, assert company B’s employee is not notified and not listed in company A’s history. Use the RLS harness (`apps/api/tests/security/test_rls_harness.py`).
- Overlapping tasks: two transactions, one unique-key failure, one send.
- `notify` failure rolls the execution back or marks it failed, and does not mark it succeeded.
- Email enqueue uses a stable `message_id`. A second attempt does not insert a second outbox row.
- Probation: null date sends nothing. Past date sends one overdue. Status already active sends nothing. The confirm endpoint is not called. Assert with a query on the employee row.
- Absence: a fixture the pattern service already treats as absent matches, and a weekly off does not. Build the fixture through the attendance services, not by hand-setting a status the engine would never write, unless the test is explicitly “given this status, the template trusts it”.
- Pending approval: a submitted leave older than N days matches. A decided leave does not. The leave status is unchanged after the run.
- Test endpoint writes no execution and no notification.
- 409 on a stale `expected_version`.
- Branch-restricted caller receives 403 on `PUT`.
- Worker session: a task invoked with company A cannot `SELECT` company B’s rule. This is the test that answers the bypass-role question.

## Failure recovery

- Kill the transaction before commit (raise in the test) and run again. One send.
- Force `attempt=3` and a failure. Status becomes `DEAD`. Next tick does not send. Retry endpoint sends once.

## Web

- Component tests for the form: schema renders inputs, save sends `expected_version`, 409 message, test button shows names, enable switch.
- The nav item is absent without the permission. Follow the existing nav tests if they exist. **Needs verification** of a nav test file. If there is none, a component test of the gate is enough.

Playwright is not required for v1 if the component tests cover the form. A single browser pass is still required before release because this repo’s rule is that CI does not click through the web app (`AGENTS.md`). That pass is a person, on a staging company, not this audit.

## Mobile

No tests in v1. There is no mobile UI.

## End to end, staging

One company, four rules on, one fixture employee for each:

1. Incomplete day after calculation, employee receives one reminder, second morning task does not duplicate.
2. Pattern absence, manager receives one.
3. Old submitted leave, reviewer receives one, status still submitted.
4. Probation date inside the lead window, manager receives one, status still probation.

Then turn the rule off and run again. No new messages.

## What this audit did not run

No pytest, no device, no load test. Counts of employees at which the company task becomes slow are unknown. The first production company should be watched for task duration using the existing logs.
