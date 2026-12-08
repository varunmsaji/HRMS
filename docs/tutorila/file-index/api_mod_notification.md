# 21b — File Index: API module `notification`

`apps/api/src/hrms/modules/notification/`

_Generated from source by AST/regex extraction. 'Purpose' is the first sentence of the file's own module docstring (Python), leading/first-export doc comment (TS), or doc comment on the first class (Dart) — not an interpretation; `—` means none was found. 'Defines' lists top-level names._


## `src/hrms/modules/notification/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `__init__.py` | 2 | Generic in-app notification feed (per recipient user, per tenant). | — |
| `approvals.py` | 223 | Notifications for the staged approval workflows (leave, attendance regularization, overtime). | `fmt_date()`, `_days()`, `_minutes()`, `class ApprovalFlow`, `async _stage_reviewers()`, `async notify_approval_change()` |
| `dependencies.py` | 14 | — | `get_notification_service()` |
| `models.py` | 64 | ORM model for the in-app notification feed. | `class Notification`, `class DeviceToken` |
| `producer.py` | 198 | Helpers for modules that produce notifications. | `async employee_user_id()`, `async employee_user_ids()`, `async employee_name()`, `async permission_holder_user_ids()`, `async reviewer_user_ids_for_employee()`, `async notify()`, `async settle()` |
| `push.py` | 181 | Push delivery for mobile (Firebase Cloud Messaging HTTP v1). | `class PushResult`, `class PushMessage`, `class PushSender`, `class DisabledPushSender`, `build_fcm_body()`, `_is_invalid_token()`, `class FcmPushSender`, `_load_service_account()` … (+1) |
| `repository.py` | 166 | Every query here is scoped by BOTH company and recipient: | `_visible()`, `class NotificationRepository`, `class DeviceRepository` |
| `router.py` | 135 | The caller's own notification feed. | `_uid()`, `_meta()`, `async list_notifications()`, `async get_unread_count()`, `async read_all()`, `async mark_read()`, `async dismiss()`, `async register_device()` … (+1) |
| `schemas.py` | 50 | — | `class NotificationRead`, `class UnreadCountRead`, `class ReadAllRead`, `class DeviceRegister`, `class DeviceUnregister`, `class DeviceRead` |
| `service.py` | 269 | Notification service. | `to_read()`, `_check_metadata_keys()`, `validate_metadata()`, `_check_action_url()`, `class NotificationService` |
| `tasks.py` | 75 | Celery task that pushes one notification to the recipient's registered phones. | `async push_notification()`, `send_push()` |
| `types.py` | 111 | Central catalogue of notification types. | `class NotificationType` |

**Totals for this document:** 12 files, 1,488 lines.