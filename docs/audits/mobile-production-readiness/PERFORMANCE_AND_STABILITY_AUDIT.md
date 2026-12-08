# Performance and stability audit (mobile)

**No performance measurement was taken.** There was no device, profiler or running API. This document lists what the code does and what must be measured. Nothing here is a pass.

## 1. Network behaviour (from code)

| Area | Behaviour | Note |
|---|---|---|
| Timeouts | connect 10 s / receive 30 s / send 60 s; downloads and uploads 120 s | Fails fast on a dead network |
| Retries | No automatic retry. The user retries, with idempotency keys where needed | Deliberate |
| Refresh storms | One refresh in flight at a time (`_refreshOnce`) | OK |
| Notification polling | `GET /notifications?unread_only&per_page=10` every 30 s, foreground only. Stops on `paused` and `hidden` | Measure battery and data. FCM could replace polling when push is live |
| Approvals inbox | 4 queue requests (5 with both onboarding statuses), plus `/leave-types`, plus one `GET /employees/{id}` per distinct requester | Up to about 65 requests per open (MOB-015) |
| Home | About 9 providers loaded in parallel (today, employee, balances, leave, corrections, face status, payslip, work profile, month days) | Measure cold-start time to an interactive punch button |
| Request cancellation | No `CancelToken` use. A request finishes after the user leaves the screen. Results are dropped by `mounted` and `ui.active` checks | Acceptable. Wasted data on slow networks |
| Client error reports | At most 10 per session, de-duplicated, 5xx and crashes only | OK |

## 2. Lifecycle and resources

| Area | Observation |
|---|---|
| Controllers and subscriptions | `NotificationPopupHost` cancels its timers and streams in `dispose`. `PunchController` is auto-disposed and guards state writes with `mounted` |
| Camera and ML Kit | The liveness screen owns the camera. Frames are cleared after each attempt. Memory and thermal behaviour under ML Kit is **not measured** |
| GPS | One `getCurrentPosition` per punch, with a time limit and `LocationAccuracy.best` (`geolocator_gateway.dart:30`). No background location. Time to a usable fix indoors is not measured |
| App resume | Notifications re-checked on resume. **The profile is not re-fetched** (MOB-003). Today's state on Home re-reads on pull-to-refresh and after punches |
| Process death | Idempotency keys lost (MOB-008). The return path after expiry is in memory only, which is acceptable |
| Uncaught errors | Recorded and swallowed (`PlatformDispatcher.onError` returns true). The release error widget shows fixed text. Native crashes are not captured (MOB-011) |

## 3. Stability findings

| ID | Priority | Summary |
|---|---|---|
| MOB-003 | P1 | Stuck without a profile after a failed start-up load |
| MOB-002 | P1 | Downloads report success on failure |
| MOB-008 | P2 | Keys lost on process death |
| MOB-011 | P2 | No native crash or ANR telemetry |
| MOB-009 | P3 | Gateway 5xx treated as final on plain punch and leave |
| MOB-016 | P3 | `setState` after a closed dialog on a double tap |

## 4. What must be measured (Phase 4 and Phase 5)

1. Cold start to an interactive punch button on a low-end Android phone (2–3 GB RAM), on 4G and on throttled 3G.
2. A face punch end to end: camera open time, liveness duration, and peak memory.
3. Approvals inbox load time with 20 items per kind.
4. Battery and data over a one-hour foreground session (the 30 s poll).
5. Resume after 30 minutes in the background, with an expired access token.
6. Behaviour when the network drops during each write (punch, leave, decision).
