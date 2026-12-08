# 30 — Notifications

An in-app row is the record. A phone push is a nudge that can be lost. Email is a different path (the outbox in doc 28), not this table.

## 1. One row, one recipient

`notification` is tenant-owned and forced-RLS (doc 26). The feed routes never take a user id. The recipient is the authenticated user in the token's company. The repository filters `company_id` and `recipient_user_id` together, so another person's id looks like a missing row.

There is no HTTP route that creates a notification. Producers call `notify` or `NotificationService.create_notification` from server code. The recipient must be an active member of that company with an active, non-deleted user. Otherwise the insert returns none. A type must be the object in `types.py` `REGISTRY`, not a lookalike string with the same code.

`action_url` has to be an app-relative path (`/app/...`). `//` and `://` are rejected, so a notification cannot send someone to another origin. Web and mobile both open that path, and the screen re-reads the server. The notification is not the source of truth.

Metadata is JSON, at most 2048 bytes, and a key containing words like `embedding`, `liveness`, `token`, `password`, or `photo` is refused. Face data does not ride along.

Reading and dismissing are not audited. Dismiss hides the row from the feed and keeps it. Mark-read is idempotent: a second call does not move `read_at`.

## 2. A failed notification must not undo the business change

`notify` inserts inside a savepoint. Any exception is logged and the function returns 0. The leave approval, or whatever called it, still commits. The row is in the same transaction, so a rollback of the business change takes the notification with it.

`dedupe_key` is insert-once (`ON CONFLICT DO NOTHING`). A repeated submit does not stack a second "please approve". `settle` marks earlier "awaiting approval" rows for that entity as read when the request moves on, so the previous stage is not left with a stale button.

Recipients are resolved on the server: the employee's linked user, the manager snapshotted on the request, or holders of a permission. They are never taken from the HTTP body. The actor is excluded, so you are not told about your own click. An employee with no login is skipped.

## 3. Approvals

Leave, regularization, and overtime share `notify_approval_change`. It re-reads the row after the state change.

* Still pending: tell the current stage. `MANAGER` and `HOD` are the snapshotted person, if they have a login. Otherwise, and for `HR`, it is everyone who can actually approve that employee: company-wide holders of the approve permission, plus HR limited to branches when the employee sits in one of those branches. That is the same rule the approve endpoint uses.
* `APPROVED`, `APPLIED` (a regularization that has been written onto the day), `REJECTED`, `CANCELLED`: tell the employee. The pending notifications for that request are marked read first.

The dedupe key includes the stage or the outcome, so a move from manager to HR is a new notification, and approving twice is not.

Other registered types, each a code constant rather than a migration: face enrollment requested and decided, shift swap requested and decided, payslip available, onboarding submitted, leave balance reconciled, leave balance shortfall.

## 4. Push

Default provider is not FCM. `get_push_sender` returns a disabled sender unless `push_provider == "fcm"` and a service-account JSON with `client_email` and `private_key` loads, plus a project id. A bad config is logged and push stays off. The in-app row is still written.

When push is on, `create_notification` defers `notification.send_push` until commit. The kick is at-most-once. The task re-reads the row and skips it if it was already read or dismissed. It sends the stored title and body, not a second copy built by the worker. FCM `UNREGISTERED`, or a 400 that names the token, deletes that device row. A 404 that might be a wrong project id does not. Other failures are not retried.

Registering a device is idempotent. The same FCM token on a second user in the company moves to the new user. Unregister on sign-out is a no-op if the token is already gone.

## 5. What to say if asked

* The feed cannot leak across users because the query is always (company, me), and create checks membership.
* Losing Redis or FCM loses the buzz, not the notification. The row commits with the business change.
* A notification bug cannot roll back payroll or leave. The savepoint isolates it.
* Who is notified for an approval is derived from the snapshotted stage, not from a client-supplied user id.
