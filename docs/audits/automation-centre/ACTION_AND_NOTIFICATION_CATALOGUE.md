# Action and notification catalogue

Date: 29 Nov 2026.

## Channels that exist

| Channel | Call | Limits |
|---|---|---|
| In-app | `notification.producer.notify` | Dedupe key required. Savepoint. Metadata size and forbidden keys. Recipient must be a user id in the company |
| Push | `notification.send_push` after the in-app row, when a `device_token` exists | No token means no push. The in-app row still exists. Web users see the inbox |
| Email | `EmailOutbox` via `onboarding/email_outbox.py` `enqueue_email` | `message_id` unique. Sweep retries. Body cleared after a terminal state |
| Email, attendance jobs | `EmailSender` inside `digests.py` and `reminders.py` | Separate from the outbox. Leave those jobs alone in v1 |
| WhatsApp, SMS | None | No action |

There is no per-user “email off, push on” preference table in the code that was searched. A template cannot promise to honour one. The digest opt-out is company-level and only for those two digests.

## Action classes

### Safe to run unattended

- In-app notification with a template-owned title and body.
- Email with a template-owned body, addressed to a user the server resolved.
- Push, as a consequence of the in-app row.
- Record an execution row and an audit row (`AuditService.record`, the same service reminders use).

The body may include the employee’s display name and a date. It may not include pay figures, document contents, or biometric data.

### Needs a permission check beyond the rule author

- Notifying every holder of a permission. Use `scoped_permission_holder_user_ids` so a branch-restricted HR member is not told about an employee outside their branches (`producer.py`).
- Linking `action_url` to an existing screen (`/app/leave-applications/{id}` and the other paths `notification/types.py` already uses). The screen re-checks permission. The notification is not a grant.

### Human approval required (not in v1)

- Reassign an approver (`LeaveService.reassign_approver`).
- Create an onboarding case or send an invite (`onboarding/service.py` `send_invite`).
- Any “create HR task” that inserts a business row. There is no generic task table. Creating an onboarding case is a business write.

### Never automatic

- `confirm_employee`, terminate, change salary, change a salary structure, create or finalise a pay run, post a leave ledger adjustment, approve or reject leave, overtime, or a regularisation, publish a policy, delete a shift.
- These stay on their existing endpoints, with the existing permissions and version checks.

## Recipients

Resolved only on the server at execution time:

| Token | Resolution |
|---|---|
| `subject_employee` | `employee_user_id`. No login means skip that channel and record `no_user` |
| `reporting_manager` | Current assignment’s manager, then their user id |
| `permission:<code>` | `scoped_permission_holder_user_ids` |

Stored user ids inside the rule JSON are not allowed. People change jobs. The token is stable.

## Duplicates with existing notices

If a template would notify on leave submit, it duplicates `LEAVE_APPROVAL_REQUESTED`. V1 does not include that template. The pending-age template must set its dedupe key so it cannot collide with the submit notification’s key, and its copy must say it is a reminder, not a new request.

Payslip availability stays in `payroll/service.py` (`PAYSLIP_AVAILABLE` plus the run id). Do not add a second payslip template in v1.

## Delivery failure

Email: the outbox already retries and then marks FAILED. The execution row should store the outbox id, not a copy of the body. In-app: `notify` returns 0 and logs if the savepoint fails. The execution should be `FAILED` in that case so it can retry. Do not treat “employee has no email” as a retry. It is a skip.

## History shown to HR

Show template, employee display name, status, timestamps, and a failure code. Do not show the rendered email HTML. Do not show metadata keys the notification module already bans.
