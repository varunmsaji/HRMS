# UI and UX audit (mobile)

**Method:** code review of screens and shared widgets, plus the existing golden and widget tests. **No screen was viewed on a device or emulator in this audit.** Every visual statement below rests on code or golden tests, not on observation. Earlier UX audits (`MOBILE_UX_AUDIT_2026-11-15.md`, `MOBILE_UX_NEXT_STEPS.md`) produced the `MOB-UX-0xx` items. Many of them are implemented in this code (for example MOB-UX-001, 003, 005, 029, 030, 031, 045 and 047).

## 1. Navigation and consistency

| Topic | Observation | Finding |
|---|---|---|
| Tab structure | Four tabs, the same on both surfaces: Home, Attendance, Leave, Profile. Everything else is under More, grouped by area | OK |
| Back behaviour | On the employee surface Back returns to Home before leaving the app (`app_shell.dart` `PopScope`) | OK |
| Deep links and notifications | Item links open the item. Employee links open the list. Unknown paths show the framework's error page | MOB-017, MOB-014 |
| Missing-profile state | The employee lands on the administrator dashboard and Attendance says "No employee record" | MOB-003 |
| Approvals | One inbox across four kinds, with a swipe shortcut that always confirms. It lists items the user cannot decide | MOB-005 |

## 2. Screen states

Shared building blocks give consistent loading, empty, error and retry states: `StateMessage`, `ErrorView` with an `ERR-` reference, `ApprovalQueue.failed`, and "couldn't load" for each block on Home. The shared error view and the exposure guard are covered by `error_screens_test.dart` and `error_exposure_guard_test.dart`.

Gaps:

| State | Gap | Finding |
|---|---|---|
| Download failure | Shown as success: the share sheet opens with a broken file | MOB-002 |
| Session expiry in a form | Input lost | MOB-022 |
| Offline | No offline banner or queued actions. Each request fails individually with a network message. Acceptable for V1 if stated | n/a |

## 3. Forms and interactions

- **Leave apply:**
  - Inline field errors mapped from API `details`.
  - Asks before discarding edits.
  - Busy flag.
  - Idempotency key.
- **Correction form:** offers options the policy refuses (MOB-006).
- **Decision dialog:**
  - Validates the reason and minutes.
  - Explains 403 and 409.
  - Shows no progress while sending (MOB-016).
- **Date pickers:** default to the device date. Business-today uses the company zone, so the two differ only when the device and company zones differ.
- **Text scaling:** the bottom bar clamps at 1.15×, a deliberate choice for 320 dp phones. Screens keep the full system scale. Large-scale layouts were **not verified** on a device.

## 4. Accessibility

| Signal | Value | Source |
|---|---|---|
| `IconButton`s with tooltips | 46 of 50 | grep (E-12) |
| `Semantics(...)` wrappers | 70 | grep (E-12) |
| `semanticLabel` / `semanticsLabel` | 26 | grep (E-12) |
| Status-colour contrast test | `employee_status_contrast_test.dart` | n/a |
| Guideline tests (`meetsGuideline`) | 0 | MOB-024 |
| TalkBack / VoiceOver pass | Not done | n/a |

## 5. Visual usability (not verified)

None of the following could be observed without a device:

- Small-screen layout and orientation changes.
- Clipped or overflowing text at large font scales.
- Touch target sizes.
- Long lists and horizontal tables (roster grid, register).
- Camera screen framing.

Golden tests (`screens_golden_test.dart`, `employee_components_golden_test.dart`) pin some screens at fixed sizes. They were run as part of the suite and pass, but they cover only the sizes they were written for.

Recommended device checks are in Phase 5 of `REMEDIATION_ROADMAP.md`.
