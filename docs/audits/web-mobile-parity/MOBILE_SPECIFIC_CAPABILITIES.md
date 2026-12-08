# Mobile-specific capabilities

Audit date: 29 Nov 2026. These stay on the phone. This audit read the client call sites and the API routes they hit. It did not run a camera, a GPS fix, or a push message on a device. Those paths are marked where the runtime was not observed.

## Face punch and liveness

Mobile:

- `AttendanceRepository` posts `POST /attendance/face-punches/me/liveness-sessions` then `POST /attendance/face-punches/me` (`attendance_repository.dart`).
- Capture UI: `face_liveness_capture_screen.dart`, `active_liveness_panel.dart`, pose tracking in `face_pose_tracker.dart`.
- Enrollment for the signed-in employee: route `/app/attendance/face-setup`.

Server (`apps/api/src/hrms/modules/attendance/face_service.py`):

- A liveness session is single-use and short-lived (client comment matches the route).
- Frame bytes are hashed. Identical frame digests in one session are rejected. A digest already seen on another session is rejected (`any_digest_seen`).
- The punch stores the scores the client sent, and the service checks them. The client does not decide "present".
- Default provider and liveness engine off: the routes return 503 `FACE_VERIFICATION_UNAVAILABLE` or `FACE_LIVENESS_UNAVAILABLE` (`test_employee_default_role_attendance.py`). Fail closed, not "a face was seen, so it is live".

Web manages the company requirement (face enrollment policy card) and does not capture a face. That split is correct. A browser camera flow is not required for parity.

**UNVERIFIED:** the exact challenge sequence (which poses, timeouts, and every error code the capture screen maps) was not stepped through on a device. Implementation work on filters must not change these files.

Error handling that is in the client: punch failures surface as `ApiError`. A full matrix of liveness error codes to screen copy was not re-derived in this audit.

## GPS punch

Mobile: `punch_location_flow.dart`, `location_provider.dart`, `GET /attendance/geofence-policy/me`. When the policy requires a location, the punch body carries it. `geofenceErrorIsRetryable` decides whether the user can try again. The message shown is the server's.

Admin geofences exist on both (`GeofencesScreen`, web `/app/attendance-geofences`). The phone can seed a fence from the current location. The web cannot. That is a reasonable phone extra, not a web hole.

Server validation of the punch coordinates is authoritative. The phone must not mark the day inside the fence locally. **UNVERIFIED:** a denied location permission was not exercised on a device. The flow file is the place that handles refusal. A later test should cover permission denied, poor accuracy, and outside the fence, against the API, not only a widget.

## Push notifications

`apps/mobile/lib/features/notifications/push/push_registration.dart`

- Registers `POST /notifications/devices` with token, platform, and app version.
- Listens for token refresh and re-registers.
- `unregister()` runs before the session is cleared: `POST /notifications/devices/unregister` with the token, 4 second timeout. Failure is recorded and does not block sign-out.
- If Firebase is absent, registration no-ops (token shorter than 20 characters returns). In-app notifications still work (`NotificationsScreen`, `notification_popup_host.dart`).

Web has an in-app inbox and a toast when the unread count rises (`notifications-provider.tsx`). It does not need device tokens.

Deep link: notification `action_url` values are the routes in `app_router.dart` (`/app/leave-applications/:id`, regularizations, overtime, onboarding, payslips). **UNVERIFIED:** a killed-app push tap was not exercised. The router table matches the paths the API is documented to emit (comment in `app_router.dart`, MOB-UX-003).

## Unified Approvals inbox

`ApprovalsScreen` (`apps/mobile/lib/features/approvals/presentation/approvals_screen.dart`) and `approvals_repository.dart`.

It lists what this user may decide: leave, attendance corrections, overtime, onboarding review. Each queue still checks its own approve permission (`nav_entries.dart`: `leaveApplicationApprove`, `attendanceRegularizationApprove`, `attendanceOvertimeApprove`, `onboardingReview`). A row opens the existing detail screen, where approve and reject already run. "See all" opens that module's list. The inbox does not approve by itself and does not bypass data scope. Scope is whatever those list endpoints already enforce.

Web has the same four queues on their own pages, plus decision centers on leave and regularizations. There is no single web inbox. Business outcome is the same if the approver opens the right page. A web inbox would only shorten navigation.

Recommendation: do not build it for parity. Optional P3 if approvers on the web complain they miss a queue. If built, it should call the same list endpoints and link to the existing detail pages. It must not add a second approve API.

## Do not remove

None of these should be simplified or dropped to match the web. The web's gaps relative to the phone are either impossible (push, a reliable camera and GPS) or optional (one inbox).
