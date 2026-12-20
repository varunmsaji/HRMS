# Mobile icon system audit and Phosphor migration plan

Read-only audit of `apps/mobile` (Flutter 3.29.2 per `.github/workflows/ci.yml:508`), branch `test`, 2026-12-20.
No code, dependency, or lock file was changed. Paths are relative to `apps/mobile/` unless shown otherwise.
Line numbers are from the working tree on audit day. Several files have uncommitted edits
(`lib/features/shell/app_shell.dart`, `lib/core/widgets/ui.dart`, `lib/features/dashboard/presentation/dashboard_screen.dart`,
`lib/core/widgets/dashboard_kit.dart`, `lib/core/requests/decision_center_view.dart`, and others), so lines may drift when those are committed.

## Verdict

**Do not migrate wholesale yet.** The app has no icon-package problem, it has an *icon-discipline* problem:
one package (Material `Icons`), but 190 distinct glyphs picked ad hoc in four visual dialects. Most of the benefit
(one dialect, one registry, semantic names) is available **without** a new dependency. Phosphor adds a coherent
look and a Fill/Duotone vocabulary, but also a stale package (last release May 2024), a visual split from the web app
(which uses `lucide-react`), and an unmeasured font-size cost. Recommended path: **Phase 0 registry on Material first, then a
time-boxed Phosphor spike**; adopt Phosphor only if the spike clears the gates in section 8.

---

## 1. Existing icon-system inventory

| Item | Finding | Evidence |
|---|---|---|
| Icon packages | None. Only Material `Icons` via `uses-material-design: true`. No `cupertino_icons`, FontAwesome, SVG or custom icon fonts. | `pubspec.yaml:38-39`; no matches for `CupertinoIcons`/`IconData(` in `lib/` |
| Lock file | No icon package in `pubspec.lock` (search for `icon`/`phosphor` empty). | `pubspec.lock` |
| Usage volume | 553 `Icons.*` references, **190 distinct glyphs**, 105 files across all 14 modules. | grep of `lib/` |
| Per module (references) | attendance 199, core 104, payroll 36, dashboard 30, onboarding 30, leave 29, profile 25, shell 24, home 22, employees 18, organisation 11, auth 11, notifications 8, approvals 6 | |
| Central helper | None. Icons are inlined at call sites. Reusable wrappers exist but take a raw `IconData`: `IconBadge` (`lib/core/widgets/ui.dart:136-151`, the tinted square used by empty states at `ui.dart:250`), `StateMessage` (`lib/core/widgets/ui.dart:222`), `EmployeeEmptyState` (`lib/core/widgets/employee/layout.dart:230`), `NavEntry` (`lib/core/nav/nav_entries.dart:26-29`). | |
| Closest thing to a semantic map | `glyphFor(StatusKind)` (`lib/core/widgets/employee/status_map.dart:13-21`) for attendance/request status; `look(kind)` in `attendance_day_detail_screen.dart:222`; `_destinations` (`lib/features/shell/app_shell.dart:67-73`). | |
| Tree-shaking today | Works. The built APK `builds/Krewoxa-HRMS-test-0.1.0+2.apk` contains `MaterialIcons-Regular.otf` at **29,692 bytes** versus 1,645,184 in the SDK (`~/flutter/bin/cache/artifacts/material_fonts`): about 98% already removed. Nothing passes `--no-tree-shake-icons`. | `unzip -l` on the APK |
| Web parity | Web uses `lucide-react` (`apps/web/package.json:27`). Mobile and web already differ in icon style. | |
| Design doc | `DESIGN.md` (untracked) mentions icons only as colour/tile guidance (lines 61, 85, 124, 128, 135); it defines no icon family, weight or size rules. | |

### Surfaces by requested scope

1. **Bottom nav / app nav**: `lib/features/shell/app_shell.dart:68-72` (5 tabs, outlined idle + rounded selected, `More` uses the same icon for both states at `:72`); `more_action.dart:53`; menus in `lib/core/nav/nav_entries.dart:63-160` (about 45 `NavEntry` rows); `settings_hub_screen.dart:100-477`.
2. **Attendance, face, location**: 199 references. Face: `face_enrollment_screen.dart` (`:840,:855-857,:874,:887-891,:998,:1021,:1127,:1341`), `face_enrollment_widgets.dart:15-18,:71,:128,:234,:340-352,:424,:482`, `face_punch_card.dart:153-179`, `face_setup_screen.dart:75-133`, `active_liveness_panel.dart:44-47,:115`, `face_liveness_capture_screen.dart:256,:345`, `face_enrollment_admin_card.dart:269`, `face_enrollment_policy_card.dart:78`. Location: `geofences_screen.dart:263,:293,:346,:399`, `punch_location_flow.dart:205`, `nav_entries.dart:130`.
3. **Employees and profiles**: `employees_screen.dart:207,:243,:353,:424,:601-603`, `employee_picker_sheet.dart`, `profile_screen.dart:79,:106`, `my_profile_view.dart:174,:217,:330,:351`, `employee_overview.dart:233,:246,:282,:386,:512`, `employee_documents_panel.dart:254`, `employee_record_sections.dart:633`.
4. **Shifts, roster, scheduling**: `weekly_schedule_screen.dart:114,:144,:168,:180,:203,:210,:429`, `shift_board_screen.dart:219-221`, `shift_swaps_screen.dart:152,:285`, `rosters_screen.dart`, `roster_calendar_screen.dart`, `workforce_roster_screen.dart:245`, `nav_entries.dart:96-98`.
5. **Leave and approvals**: `leave_*_screen.dart` (`leave_decision_center_screen.dart:96,:217`, `leave_balances_screen.dart:206,:260,:311`, `leave_apply_screen.dart:333,:405`, `leave_application_detail_screen.dart:204`), `approvals_screen.dart:83,:121-123`, `decision_center_view.dart:126-131,:182,:333-348`, `regularization_decision_center_screen.dart:36`.
6. **Payroll and reports**: `payroll_resources.dart:109`, `payslip_screen.dart:75,:89,:181`, `statutory_rates_screen.dart:200`, `structure_lines_editor.dart:300,:358`, `pay_run_employee_screen.dart:94`, `attendance_reports_screen.dart:223,:265`, `attendance_insights_screen.dart:366,:551,:1034`.
7. **Notifications / settings / platform admin**: `notification_bell.dart`, `notification_popup_host.dart:204,:222,:225`, `notifications_screen.dart:174,:210,:243`, `settings_hub_screen.dart`, `company_profile_screen.dart:80,:192`, `work_calendar_*`, `holiday_year_view.dart`, `nav_entries.dart:114-158` (Settings groups).
8. **Empty / error / loading**: `StateMessage` (`ui.dart:222`), `async_list_screen.dart:89,:98,:131`, `request_screens.dart:249,:259,:394`, `resource_screens.dart:132,:137,:183`, `decision_center_view.dart:126-132`. Loading is **not icon-based**: 63 `CircularProgressIndicator`/`LinearProgressIndicator` uses (e.g. `check_in_action.dart:55`), which a font icon set cannot replace and which should stay as is.

---

## 2. Duplicate and inconsistent usage

**Four dialects mixed.** By name suffix: `_rounded` 260, `_outlined` 195, legacy `_outline` 21, unsuffixed (sharp/filled default) 77. Stroke weight, corner radius and fill therefore differ screen to screen.

**Same concept, several glyphs** (count of uses):

| Concept | Variants in use |
|---|---|
| Success tick | `check_circle_rounded` 4, `check_circle_outline_rounded` 4, `check_circle_outline` 4, `check_circle` 2, `check_rounded` 5, `check` 1, `task_alt_rounded` 1 |
| Error | `error_outline_rounded` 34, `error_outline` 4 (plus `warning_amber_rounded` 11 for warnings) |
| Chevrons | `chevron_right_rounded` 16 + `chevron_right` 11; `chevron_left` 7 + `chevron_left_rounded` 5 |
| Add | `add` 11 + `add_rounded` 6 |
| Clock | `schedule_rounded` 8, `schedule_outlined` 4, `schedule` 3, `timer_outlined` 6 |
| Calendar | `calendar_today_outlined` 10, `calendar_month_outlined` 9, `event_outlined` 4, `event_rounded` 2, `date_range_outlined` 2, `date_range_rounded` 1 |
| Leave/roster calendar-check | `event_available_outlined` 8, `event_available` 3, `event_available_rounded` 3 (the roster entries at `nav_entries.dart:96-97` share one glyph with Leave) |
| Lock | `lock_outline_rounded` 16, `lock_outline` 1, `lock_open_rounded` 2, `lock_clock_outlined` 2 |
| Face | `face_retouching_natural` 6, `face` 2, `face_rounded` 2, `camera_front` 2, `camera_front_outlined` 1, `face_retouching_natural_outlined` 1 |
| Search | `search_rounded` 2, `search` 2, `search_outlined` 1, `search_off_rounded` 6 |
| Person add | `person_add_alt` 1, `person_add_alt_1_outlined` 2, `person_add_alt_outlined` 1 |
| Close | `close` 3, `close_rounded` 3, `clear` 1, `cancel_outlined` 3, `cancel_rounded` 1 |
| Edit | `edit_outlined` 5, `edit_note` 3, `edit_note_rounded` 2, `edit_calendar_outlined` 2 |
| Delete / download / info / copy / link / radio | `delete_outline` 3 + `_rounded` 1; `download_outlined` 5 + `download` 1 + `file_download_outlined` 1; `info_outline` 4 + `_rounded` 2; `copy` 1 + `copy_rounded` 1; `link_rounded` + `link_outlined`; `radio_button_unchecked` + `_rounded` |

**Same glyph, different meaning**
- `event_available` marks Leave (`app_shell.dart:70`), Shift Rosters (`nav_entries.dart:96-97`) and a leave-balance stat (`leave_balances_screen.dart:260`). `event_busy_outlined` is both "On leave" status (`status_map.dart:18`) and the "no schedule" empty glyph (`weekly_schedule_screen.dart:180`).
- `schedule*` is Attendance tab, "Half day/Incomplete" status (`status_map.dart:15`), and generic time rows (`home_sections.dart:124`).
- `circle` is both Holiday and Neutral status (`status_map.dart:19`), so those two are distinguishable by colour only (this contradicts the file's own "colour is never the only signal" comment, `status_map.dart:8`).
- `payments_outlined` means Payroll (`nav_entries.dart:103`), an attendance salary row (`employee_attendance_profile_screen.dart:207`) and a dashboard tile (`dashboard_screen.dart:85`).

**Selected vs idle state.** Only the bottom nav does it, by switching `_outlined` to `_rounded` (`app_shell.dart:68-71`). `More` uses one glyph for both states (`:72`). Fill is otherwise absent as a deliberate state signal.

**Hard-coded sizes, no scale.** Sizes inline at call sites: 10 (`attendance_month_card.dart:202`), 16, 18 (`dashboard_kit.dart:134,:460`), 19 (`settings_hub_screen.dart:385`), 20, 22, 28 (`layout.dart:248`), and `IconBadge` uses size × 0.5 (`ui.dart:150`).

---

## 3. Feature-by-feature recommended mapping (concepts)

Phosphor names below are for `PhosphorIconsRegular.*` (names are from memory of the library; **verify each by compiling**, see risks). The full 190-row table is Appendix A.

| Feature | Recommended glyphs (Regular unless noted) | Notes |
|---|---|---|
| Bottom nav | Home `house`, Attendance `clock`, Leave `calendarCheck`, Payslips `receipt`, More `dotsThree`. Selected = Fill. | Replace Leave's glyph reuse in roster menus. |
| Menu / settings (`nav_entries.dart`) | one glyph per destination, from the registry; chevrons `caretRight`. | Rosters get `calendarDots`, not Leave's glyph. |
| Attendance (punch, history) | `signIn`/`signOut` for check in/out, `clock`, `timer`, `mapPin`, `calendarBlank`, `downloadSimple`. | |
| Face recognition | `userFocus` (identity), `scan` (alignment), `camera`, `sun` (lighting), `deviceMobile`, `fingerprint`, `caretDouble*` for head-turn prompts (`face_enrollment_widgets.dart:340-346`), `checkCircle` Fill on success. Pick **one** face glyph. | Today six face variants coexist. |
| Location / geofence | `mapPin`; no slash glyph exists, so "off" = `mapPin` in danger tone or a custom badge. | `geofences_screen.dart:263`. |
| Employees / profile | `user`, `users`, `usersThree`, `userPlus`, `userMinus`, `userGear`, `identificationBadge`, `envelope`, `phone`, `treeStructure`, `buildings`, `briefcase`. | |
| Shifts / roster | `calendarDots` (roster calendar), `calendarX` (no shift), `arrowsLeftRight` (swap), `moon` (night shift, `weekly_schedule_screen.dart:429`), `usersThree` (coverage). | |
| Leave / approvals | `calendarCheck`, `umbrellaSimple` (leave), `airplaneTakeoff`, `tray` (inbox), `notePencil` (correction), `clockCountdown` (overtime), `checkCircle` Fill / `xCircle` Fill for decided. | Swipe hints in `decision_center_view.dart:333-348`. |
| Payroll / reports | `money`, `wallet`, `receipt`, `fileText`, `printer`, `downloadSimple`, `percent`, `bank`, `scales`, `chartLineUp`. | Confirm INR vs `currencyDollar` for `attach_money` (`nav_entries.dart:148`). |
| Notifications | `bell`, `bellRinging` (Fill for unread). | |
| Settings / platform admin | `gear`, `shieldCheck`, `buildingApartment`, `gavel`, `stack`, `tag`, `gitMerge`, `listChecks`. | |
| Empty / error | error `warningCircle`, offline `cloudSlash`, no permission `lock`, no results `magnifyingGlass`, empty list `tray`. **Duotone** in the 72 dp badge. | |
| Loading | Keep Material progress indicators. | Not an icon concern. |

---

## 4. Exact mapping

See **Appendix A**. It covers all 190 existing glyphs, collapses duplicates, and lists use counts and first two locations. Where Phosphor has no direct equivalent (search-off, location-off, money-off) the row says so; those need a tone change or a small composed widget.

---

## 5. Regular, Fill or Duotone

| Context | Style | Reason |
|---|---|---|
| Default UI (lists, buttons, app bars, menu rows, form adornments) | **Regular** | Closest to current outlined look. |
| Bottom nav idle / selected | **Regular / Fill** | Keeps the existing idle→selected affordance (`app_shell.dart:68-71`); fixes `More` (`:72`). |
| Status glyphs inside badges and calendar cells (10–14 dp, `status_map.dart:13`, `attendance_month_card.dart:202`) | **Fill** (or Bold) | Thin strokes vanish at 10 dp. Phosphor Regular is lighter than Material outlined at 24 dp, so verify on devices. |
| Decided states (approved / rejected) in decision centers and details | **Fill** | Distinguishes outcome from the action. |
| Checkbox / radio selected (`leave_decision_center_screen.dart:96`, `policy_setup_screen.dart:234`) | **Fill** | |
| Unread bell, active notification (`notification_popup_host.dart:204`) | **Fill** | |
| Empty / error hero in `StateMessage` and `EmployeeEmptyState` (≥ 32 dp) | **Duotone** | Only place two-tone helps. Check contrast on the tinted badge (`ui.dart:150`); fall back to Regular if the secondary layer fails 3:1. |
| Face enrollment guidance and onboarding/auth hero tiles (≥ 28 dp) | **Duotone** | |
| Dense lists, chips, table cells (< 20 dp) | **Regular or Bold, never Duotone** | |

Do not mix more than two styles in one screen except Regular + Fill state pairs.

---

## 6. Proposed central registry / helper

Principle: **screens name a meaning, never a glyph.** The registry is the only file that imports an icon package, so the provider can be swapped (Material today, Phosphor later) without touching screens.

```
lib/core/icons/
  app_icon.dart       // enum AppIcon { home, attendance, leave, payslips, more, error, offline, ... }
  app_icon_set.dart   // abstract: IconData resolve(AppIcon, {AppIconStyle style})
  material_set.dart   // Phase 0 implementation (today's glyphs, deduplicated)
  phosphor_set.dart   // Phase 2 implementation (only if adopted)
  app_icon_widget.dart// AppIconView(AppIcon.error, size: AppIconSize.md, tone:, label:)
```

- `AppIconSize { xs 12, sm 16, md 20, lg 24, xl 32, hero 40 }`, replacing the inline numbers in section 2.
- `AppIconStyle { regular, fill, duotone }`; the Material set maps fill→rounded and duotone→regular so Phase 0 is behaviour-preserving.
- Keep `IconData` accepted by `IconBadge`/`StateMessage`/`NavEntry` during transition, then change their parameter type to `AppIcon`. `NavEntry` is `const` (`nav_entries.dart:26`), so `AppIcon` must be an enum or const value, not a function call.
- `label` is optional: absent means decorative (excluded from semantics), present means it announces.
- A test enumerates `AppIcon.values` against both sets so a missing mapping fails CI (`flutter test` is already a CI step, `ci.yml:519`), and a lint-style test greps `lib/` for raw `Icons.`/`Phosphor` outside `lib/core/icons/`.
- Status glyphs (`status_map.dart:13`) become `AppIcon` values, which also allows distinct Holiday vs Neutral glyphs.

---

## 7. Accessibility recommendations

Current state: 52 `IconButton`s, 47 have a `tooltip`; **5 do not**: `spec_form.dart:288`, `attendance_month_card.dart:135`, `attendance_month_card.dart:137`, `public_onboarding_screen.dart:489`, `notification_popup_host.dart:222`. One `Icon` uses `semanticLabel`. 24 `ExcludeSemantics` wrappers are used for decorative icons (good, e.g. `layout.dart:127,:141,:248`). Navigation destinations have labels (`app_shell.dart:68-72`).

1. Fix the 5 missing tooltips now, independent of any migration.
2. Default every registry icon to decorative; require `label` for icon-only controls (assert in debug).
3. Never let an icon be the only signal: pair status glyphs with text (already the pattern in `status_map.dart`) and give Holiday and Neutral different glyphs.
4. Keep the existing 48 dp tap-target rule; Phosphor glyphs have different optical padding, so check chevrons and close buttons.
5. Duotone secondary layer is rendered at reduced opacity: contrast-test against `toneColors` backgrounds (`ui.dart:147`) in light and dark.
6. Respect text scale: tie `AppIconSize` to `MediaQuery.textScalerOf` only for inline icons next to text, not for badges.
7. `PhosphorIcon` accepts `semanticLabel` like `Icon`; there is no accessibility gap versus Material.

---

## 8. Phosphor evaluation (`phosphor_flutter`)

Data from the pub.dev API and listing on 2026-12-20. Items I could not measure are marked **unverified**.

| Criterion | Finding |
|---|---|
| Latest version | **2.1.0, published 2024-05-10**. Prior: 2.0.1 (2023-11), 2.0.0 (2023-04). No release in about 19 months. |
| Flutter / Dart | Declares `sdk >=2.12.0 <4.0.0`, `flutter >=1.17.0`; no other dependencies. Compatible on paper with this repo (Dart `^3.7.2`, Flutter 3.29.2). pub.dev analysis shows a `has:error` tag and 55/160 points, so the package currently fails some automated checks (**cause unverified**; the spike must run `flutter analyze` and a release build). |
| Coverage | Phosphor core is roughly 1,500 base icons in 6 weights (Thin, Light, Regular, Bold, Fill, Duotone). The Flutter package ships all six weights; I did not count glyphs in 2.1.0 (**unverified**). Every concept in Appendix A has a plausible equivalent; three have no slashed variant (search-off, location-off, money-off). |
| Regular / Fill / Duotone | All exist as `PhosphorIconsRegular`, `PhosphorIconsFill`, `PhosphorIconsDuotone` (duotone rendered through the `PhosphorIcon` widget). |
| Tree-shaking | Glyphs are `const` `IconData` backed by font families, which is what Flutter's icon tree-shaker needs, so unused glyphs should be removed as happens for Material today. **Unverified**: that all six font files shrink to only referenced codepoints, and that duotone's second layer is also retained. The repo already depends on tree-shaking (APK Material font 29.7 KB); a build that falls back to full fonts would be a large regression. Must be measured. |
| Bundle size | Cannot be stated from the repo. Spike must build `flutter build apk --release --analyze-size` before/after. Baseline: APK 50,021,163 bytes (`builds/Krewoxa-HRMS-test-0.1.0+2.apk`), icon font 29,692 bytes. Expect an increase of tens of KB if shaken, hundreds of KB to MBs if not. |
| Accessibility | `PhosphorIcon` forwards `semanticLabel`; same as Material. |
| Maintenance | Official `phosphor-icons` org and publisher `phosphoricons.com`, 168 likes, ~88k downloads/30 days, but stale since 2024-05. Third-party forks such as `phosphor_icons` 3.x exist (**unvetted**; do not adopt without review). |
| Licence | MIT (pub tags `license:mit`, `osi-approved`). Fine for a commercial app; keep the notice in the licences page (`showLicensePage` covers pub packages that ship `LICENSE`). |
| Alternatives considered | (a) **Stay on Material with a registry** (zero dependency, tree-shaking proven); (b) `lucide_icons_flutter` to match web (`apps/web/package.json:27`); (c) Phosphor. (b) deserves a look because designers and web already share Lucide. |

Adoption gates for the spike: release build clean on Flutter 3.29.2 and the next stable; icon fonts shaken; APK growth under an agreed budget (suggest < 150 KB); visual review on 320, 360 and 390 dp widths against the existing goldens (`test/goldens/screens/*`).

---

## 9. Migration risks

1. **Golden tests.** 76 golden PNGs under `test/goldens/screens/` (plus two component goldens under `test/goldens/`) render icons; any glyph change fails them until regenerated. Regenerate once per phase and review diffs by eye, not blindly. The current working tree already has modified goldens, so coordinate with that in-flight work.
2. **In-flight uncommitted work** touches `app_shell.dart`, `ui.dart`, `dashboard_kit.dart`, `decision_center_view.dart`, leave screens, tests. A migration branched from `test` now will conflict. Wait for that work to land first.
3. **Stale package.** No release since May 2024 and a `has:error` pana result; a future Flutter or Dart break could block upgrades. Mitigated by the registry (one file to swap) and by pinning.
4. **Optical mismatch.** Phosphor Regular strokes are thinner than Material outlined at 24 dp and have different padding, so sizes and tap targets need a pass; 10 dp status glyphs need Fill/Bold.
5. **Missing glyphs** (search-off, location-off, money-off, `face_retouching_off`) and **meaning collisions** need design decisions, not a mechanical swap.
6. **Const contexts.** `NavEntry`, `_destinations` and `listActions` rely on `const`. Any registry design must stay const-friendly, and `PhosphorIconsDuotone` needs the widget, not just `IconData`, so duotone cannot be passed through `IconData`-typed APIs (`IconBadge`, `StateMessage`, `NavEntry`).
7. **Tree-shaking regression** if fonts are not shaken, or if someone adds dynamic icon lookup by string.
8. **Web divergence.** Mobile on Phosphor and web on Lucide widens the brand gap; the Stitch-derived screens (`DESIGN.md`) may assume Material glyphs.
9. **Name correctness.** Appendix A names are written without compiling against the package; some may differ in 2.1.0.
10. **Release process.** Per `AGENTS.md`, a pubspec change goes through CI and a PR from `test`; nothing here deploys, and the user tries the app before release.

---

## 10. Phased implementation plan (for approval, nothing started)

| Phase | Work | Output / gate |
|---|---|---|
| **0. Hygiene and registry on Material** (no new dependency) | Add `lib/core/icons/` with `AppIcon`, sizes, `MaterialIconSet`; migrate call sites module by module, collapsing the duplicates in section 2 to one glyph per concept; fix the 5 missing tooltips; add the enum-coverage and no-raw-`Icons` tests. | Visual diff limited to the deduplicated glyphs; goldens regenerated; this alone removes the inconsistency. |
| **1. Phosphor spike** (branch off, throwaway) | Add `phosphor_flutter`, implement `PhosphorIconSet` for ~25 high-use icons, build release APK with `--analyze-size`, check tree-shaking and analyzer, review on device and goldens at 320/360/390. | Go/no-go against the gates in section 8. |
| **2. Shell and shared widgets** | Switch bottom nav (Regular/Fill), `StateMessage`/`EmployeeEmptyState` (Duotone), `IconBadge`, status glyphs (Fill). | Bundle budget met; accessibility checks pass. |
| **3. Feature modules** | In order of risk: auth, dashboard/home, leave/approvals, profile/employees, payroll, onboarding, organisation, attendance (largest: face and roster last). One PR per module, goldens per PR. | Each PR through `ci.yml`. |
| **4. Cleanup** | Remove `MaterialIconSet` if unused, document icon rules in `DESIGN.md`, add the lint test, record sizes. | Registry is the only import site. |

If the spike fails a gate, stop after Phase 0: the app is consistent, dependency-free and still swappable.

---

## Appendix A. Existing icon → recommended Phosphor icon (all 190)

`Style` column: Regular unless stated. "F when selected" means use `PhosphorIconsFill.*` for the selected state.
Counts and locations are from grep on `lib/`; the full per-occurrence list can be regenerated with
`grep -rn "Icons\.<name>" lib`.

| Existing (Material) | Uses | Phosphor (`PhosphorIconsRegular.*`) | Style | First locations |
|---|---:|---|---|---|
| `Icons.error_outline_rounded` | 34 | `warningCircle` | Regular | core/requests/request_screens.dart:249, core/requests/request_screens.dart:394 |
| `Icons.cloud_off_rounded` | 17 | `cloudSlash` | Regular | core/requests/decision_center_view.dart:126, core/widgets/async_list_screen.dart:89 |
| `Icons.chevron_right_rounded` | 16 | `caretRight` | Regular | core/widgets/employee/layout.dart:127, core/widgets/employee/layout.dart:141 |
| `Icons.lock_outline_rounded` | 16 | `lock` | Regular | core/widgets/async_list_screen.dart:89, core/resource/resource_screens.dart:137 |
| `Icons.add` | 11 | `plus` | Regular | core/requests/request_screens.dart:220, core/resource/sub_resource_section.dart:180 |
| `Icons.chevron_right` | 11 | `caretRight` | Regular | core/widgets/dashboard_kit.dart:469, features/attendance/presentation/attendance_month_card.dart:137 |
| `Icons.warning_amber_rounded` | 11 | `warning` | Regular | features/attendance/presentation/punch_location_flow.dart:205, features/attendance/presentation/punch_warning_card.dart:80 |
| `Icons.calendar_today_outlined` | 10 | `calendarBlank` | Regular | core/forms/spec_form.dart:295, features/attendance/presentation/policy_resolution_screen.dart:154 |
| `Icons.event_busy_outlined` | 10 | `calendarX` | Regular | core/nav/nav_entries.dart:127, core/widgets/employee/status_map.dart:18 |
| `Icons.calendar_month_outlined` | 9 | `calendar` | Regular | core/nav/nav_entries.dart:71, core/nav/nav_entries.dart:85 |
| `Icons.logout_rounded` | 9 | `signOut` | Regular | core/widgets/employee/check_in_action.dart:56, core/widgets/employee/check_in_action.dart:86 |
| `Icons.description_outlined` | 8 | `fileText` | Regular | core/nav/nav_entries.dart:75, core/nav/nav_entries.dart:106 |
| `Icons.event_available_outlined` | 8 | `calendarCheck` | R; F when selected | core/forms/spec_form.dart:308, features/shell/app_shell.dart:70 |
| `Icons.schedule_rounded` | 8 | `clock` | R; F when selected tab | core/widgets/employee/status_map.dart:15, features/shell/app_shell.dart:69 |
| `Icons.chevron_left` | 7 | `caretLeft` | Regular | features/attendance/presentation/attendance_month_card.dart:135, features/attendance/presentation/shift_board_screen.dart:219 |
| `Icons.inbox_outlined` | 7 | `tray` | Regular | core/nav/nav_entries.dart:83, core/requests/request_screens.dart:259 |
| `Icons.payments_outlined` | 7 | `money` | Regular | core/nav/nav_entries.dart:103, features/attendance/presentation/employee_attendance_profile_screen.dart:207 |
| `Icons.swap_horiz_rounded` | 7 | `arrowsLeftRight` | Regular | core/nav/nav_entries.dart:74, core/nav/nav_entries.dart:99 |
| `Icons.add_rounded` | 6 | `plus` | Regular | core/widgets/async_list_screen.dart:131, features/payroll/presentation/structure_lines_editor.dart:358 |
| `Icons.expand_more_rounded` | 6 | `caretDown` | Regular | core/requests/decision_center_view.dart:182, core/forms/spec_form.dart:458 |
| `Icons.face_retouching_natural` | 6 | `userFocus (or smiley; pick one)` | Regular | features/attendance/presentation/face_enrollment_admin_card.dart:269, features/attendance/presentation/face_setup_screen.dart:88 |
| `Icons.search_off_rounded` | 6 | `magnifyingGlass (no-results; no slash glyph)` | Regular | core/requests/request_screens.dart:394, core/widgets/async_list_screen.dart:98 |
| `Icons.timer_outlined` | 6 | `timer` | Regular | core/nav/nav_entries.dart:134, features/attendance/presentation/attendance_month_card.dart:333 |
| `Icons.tune_rounded` | 6 | `slidersHorizontal` | Regular | core/widgets/list_filter.dart:108, core/widgets/list_filter.dart:109 |
| `Icons.beach_access_outlined` | 5 | `umbrellaSimple` | Regular | features/attendance/presentation/attendance_month_card.dart:243, features/dashboard/presentation/dashboard_screen.dart:834 |
| `Icons.check_rounded` | 5 | `check` | Regular | core/widgets/choice_picker.dart:54, core/widgets/employee/status_map.dart:14 |
| `Icons.chevron_left_rounded` | 5 | `caretLeft` | Regular | features/attendance/presentation/weekly_schedule_screen.dart:203, features/attendance/presentation/my_attendance_screen.dart:277 |
| `Icons.download_outlined` | 5 | `downloadSimple` | Regular | features/attendance/presentation/attendance_reports_screen.dart:223, features/attendance/presentation/attendance_month_card.dart:140 |
| `Icons.edit_outlined` | 5 | `pencilSimple` | Regular | core/resource/resource_screens.dart:370, features/organisation/presentation/company_profile_screen.dart:80 |
| `Icons.expand_less_rounded` | 5 | `caretUp` | Regular | core/requests/decision_center_view.dart:182, core/forms/spec_form.dart:458 |
| `Icons.groups_outlined` | 5 | `usersThree` | Regular | core/nav/nav_entries.dart:88, features/attendance/presentation/weekly_schedule_screen.dart:168 |
| `Icons.check_circle_outline` | 4 | `checkCircle` | Regular | features/attendance/presentation/attendance_month_card.dart:241, features/dashboard/presentation/dashboard_screen.dart:394 |
| `Icons.check_circle_outline_rounded` | 4 | `checkCircle` | Regular | core/requests/decision_center_view.dart:347, features/attendance/presentation/attendance_mismatches_screen.dart:108 |
| `Icons.check_circle_rounded` | 4 | `checkCircle` | F (status) / R | features/attendance/presentation/mark_attendance_screen.dart:265, features/attendance/presentation/mark_attendance_screen.dart:288 |
| `Icons.error_outline` | 4 | `warningCircle` | Regular | features/attendance/presentation/face_enrollment_widgets.dart:71, features/auth/presentation/widgets/auth_form_field.dart:129 |
| `Icons.event_outlined` | 4 | `calendarBlank` | Regular | core/widgets/employee/attendance_history.dart:87, features/attendance/presentation/shift_swaps_screen.dart:285 |
| `Icons.folder_open_outlined` | 4 | `folderOpen` | Regular | features/profile/presentation/employee_record_sections.dart:633, features/onboarding/presentation/public_onboarding_screen.dart:335 |
| `Icons.info_outline` | 4 | `info` | Regular | features/home/presentation/home_sections.dart:39, features/onboarding/presentation/public_onboarding_screen.dart:191 |
| `Icons.notifications_none_rounded` | 4 | `bell` | Regular | features/shell/settings_hub_screen.dart:127, features/notifications/presentation/notifications_screen.dart:174 |
| `Icons.people_outline` | 4 | `users` | Regular | core/nav/nav_entries.dart:86, features/attendance/presentation/workforce_roster_screen.dart:245 |
| `Icons.person_off_outlined` | 4 | `userMinus` | Regular | features/attendance/presentation/attendance_self_screen.dart:132, features/attendance/presentation/my_attendance_screen.dart:154 |
| `Icons.person_outline_rounded` | 4 | `user` | Regular | features/shell/settings_hub_screen.dart:126, features/auth/presentation/login_screen.dart:259 |
| `Icons.person_search_outlined` | 4 | `userList` | Regular | features/attendance/presentation/geofences_screen.dart:346, features/attendance/presentation/set_policies_panel.dart:265 |
| `Icons.refresh_rounded` | 4 | `arrowClockwise` | Regular | features/attendance/presentation/face_enrollment_widgets.dart:128, features/home/presentation/employee_home_screen.dart:526 |
| `Icons.schedule_outlined` | 4 | `clock` | R; F when selected tab | core/nav/nav_entries.dart:124, features/shell/app_shell.dart:69 |
| `Icons.apartment_outlined` | 3 | `buildingApartment` | Regular | core/nav/nav_entries.dart:114, features/home/presentation/home_sections.dart:130 |
| `Icons.calendar_view_month_outlined` | 3 | `calendarDots` | Regular | core/nav/nav_entries.dart:90, core/nav/nav_entries.dart:98 |
| `Icons.cancel_outlined` | 3 | `xCircle` | Regular | core/requests/decision_center_view.dart:348, features/attendance/presentation/attendance_month_card.dart:242 |
| `Icons.close` | 3 | `x` | Regular | features/home/presentation/home_sections.dart:53, features/attendance/presentation/face_liveness_capture_screen.dart:256 |
| `Icons.close_rounded` | 3 | `x` | Regular | core/widgets/employee/status_map.dart:16, features/notifications/presentation/notification_popup_host.dart:225 |
| `Icons.delete_outline` | 3 | `trash` | Regular | core/forms/spec_form.dart:226, features/onboarding/presentation/public_onboarding_screen.dart:282 |
| `Icons.edit_note` | 3 | `notePencil` | Regular | core/nav/nav_entries.dart:72, core/nav/nav_entries.dart:100 |
| `Icons.event_available` | 3 | `calendarCheck` | R; F when selected | core/nav/nav_entries.dart:96, core/nav/nav_entries.dart:97 |
| `Icons.event_available_rounded` | 3 | `calendarCheck` | R; F when selected | features/shell/app_shell.dart:70, features/attendance/presentation/employee_attendance_profile_screen.dart:190 |
| `Icons.home_outlined` | 3 | `house` | R; F when selected tab | core/widgets/employee/status_map.dart:20, features/shell/app_shell.dart:68 |
| `Icons.hourglass_bottom_rounded` | 3 | `hourglassLow` | Regular | features/attendance/presentation/employee_attendance_profile_screen.dart:191, features/attendance/presentation/employee_attendance_profile_screen.dart:210 |
| `Icons.lightbulb_outline_rounded` | 3 | `lightbulb` | Regular | features/attendance/presentation/face_enrollment_widgets.dart:424, features/home/presentation/employee_home_screen.dart:655 |
| `Icons.location_on_outlined` | 3 | `mapPin` | Regular | core/nav/nav_entries.dart:130, features/attendance/presentation/geofences_screen.dart:293 |
| `Icons.login_rounded` | 3 | `signIn` | Regular | core/widgets/employee/check_in_action.dart:56, core/widgets/employee/check_in_action.dart:75 |
| `Icons.schedule` | 3 | `clock` | R; F when selected tab | core/forms/spec_form.dart:320, features/home/presentation/home_sections.dart:124 |
| `Icons.account_balance_wallet_outlined` | 2 | `wallet` | Regular | core/nav/nav_entries.dart:69, core/nav/nav_entries.dart:102 |
| `Icons.account_tree_outlined` | 2 | `treeStructure` | Regular | core/nav/nav_entries.dart:119, features/employees/presentation/employees_screen.dart:207 |
| `Icons.alarm_on_outlined` | 2 | `alarm` | Regular | core/nav/nav_entries.dart:73, core/nav/nav_entries.dart:101 |
| `Icons.arrow_downward_rounded` | 2 | `arrowDown` | Regular | features/attendance/presentation/attendance_reports_screen.dart:265, features/attendance/presentation/face_enrollment_widgets.dart:18 |
| `Icons.arrow_forward_rounded` | 2 | `arrowRight` | Regular | features/dashboard/presentation/dashboard_screen.dart:807, features/profile/presentation/employee_overview.dart:282 |
| `Icons.arrow_upward_rounded` | 2 | `arrowUp` | Regular | features/attendance/presentation/attendance_reports_screen.dart:265, features/attendance/presentation/face_enrollment_widgets.dart:17 |
| `Icons.assignment_outlined` | 2 | `clipboardText` | Regular | core/nav/nav_entries.dart:133, features/onboarding/presentation/public_onboarding_screen.dart:327 |
| `Icons.business_outlined` | 2 | `buildings` | Regular | core/nav/nav_entries.dart:116, features/auth/presentation/login_screen.dart:277 |
| `Icons.camera_front` | 2 | `camera` | Regular | features/attendance/presentation/face_punch_card.dart:153, features/attendance/presentation/face_enrollment_screen.dart:874 |
| `Icons.center_focus_strong_outlined` | 2 | `scan` | Regular | features/attendance/presentation/face_setup_screen.dart:77, features/attendance/presentation/face_enrollment_screen.dart:891 |
| `Icons.check_circle` | 2 | `checkCircle` | F (status) / R | features/attendance/presentation/active_liveness_panel.dart:115, features/attendance/presentation/face_enrollment_screen.dart:887 |
| `Icons.circle` | 2 | `circle` | F | core/widgets/employee/status_map.dart:19, features/attendance/presentation/attendance_insights_screen.dart:366 |
| `Icons.date_range_outlined` | 2 | `calendarBlank` | Regular | core/nav/nav_entries.dart:125, features/leave/presentation/leave_apply_screen.dart:333 |
| `Icons.edit_calendar_outlined` | 2 | `calendarPlus` | Regular | features/home/presentation/employee_home_screen.dart:204, features/dashboard/presentation/dashboard_screen.dart:71 |
| `Icons.edit_note_rounded` | 2 | `notePencil` | Regular | features/dashboard/presentation/dashboard_screen.dart:837, features/approvals/presentation/approvals_screen.dart:121 |
| `Icons.event_rounded` | 2 | `calendarBlank` | Regular | features/leave/presentation/leave_application_detail_screen.dart:204, features/leave/presentation/leave_applications_screen.dart:239 |
| `Icons.face` | 2 | `userFocus (or smiley; pick one)` | Regular | features/attendance/presentation/face_punch_card.dart:179, features/attendance/presentation/active_liveness_panel.dart:47 |
| `Icons.face_rounded` | 2 | `userFocus (or smiley; pick one)` | Regular | features/attendance/presentation/face_enrollment_widgets.dart:15, features/attendance/presentation/face_enrollment_widgets.dart:482 |
| `Icons.fact_check_outlined` | 2 | `listMagnifyingGlass` | Regular | features/attendance/presentation/team_attendance_screen.dart:373, features/dashboard/presentation/dashboard_screen.dart:833 |
| `Icons.filter_list_rounded` | 2 | `funnel` | Regular | features/attendance/presentation/attendance_insights_screen.dart:1034, features/leave/presentation/leave_applications_screen.dart:358 |
| `Icons.flight_takeoff_rounded` | 2 | `airplaneTakeoff` | Regular | features/attendance/presentation/employee_attendance_profile_screen.dart:193, features/attendance/presentation/employee_attendance_profile_screen.dart:209 |
| `Icons.help_outline_rounded` | 2 | `question` | Regular | features/profile/presentation/profile_screen.dart:106, features/attendance/presentation/face_enrollment_screen.dart:1127 |
| `Icons.history` | 2 | `clockCounterClockwise` | Regular | features/attendance/presentation/employee_attendance_profile_screen.dart:253, features/dashboard/presentation/dashboard_screen.dart:88 |
| `Icons.hourglass_top_rounded` | 2 | `hourglassHigh` | Regular | features/shell/app_shell.dart:104, features/home/presentation/employee_home_screen.dart:632 |
| `Icons.info_outline_rounded` | 2 | `info` | Regular | features/auth/presentation/login_screen.dart:328, features/payroll/presentation/payslip_screen.dart:181 |
| `Icons.insights_outlined` | 2 | `chartLineUp` | Regular | core/nav/nav_entries.dart:91, features/attendance/presentation/team_attendance_screen.dart:369 |
| `Icons.lock_clock_outlined` | 2 | `lockKey` | Regular | core/nav/nav_entries.dart:105, core/nav/nav_entries.dart:138 |
| `Icons.lock_open_rounded` | 2 | `lockOpen` | Regular | features/attendance/presentation/attendance_periods_screen.dart:162, features/attendance/presentation/attendance_periods_screen.dart:174 |
| `Icons.mail_outline_rounded` | 2 | `envelope` | Regular | features/onboarding/presentation/invitation_history.dart:67, features/employees/presentation/employees_screen.dart:602 |
| `Icons.more_horiz_rounded` | 2 | `dotsThree` | Regular | features/shell/app_shell.dart:72, features/shell/app_shell.dart:72 |
| `Icons.person_add_alt_1_outlined` | 2 | `userPlus` | Regular | features/dashboard/presentation/dashboard_screen.dart:84, features/dashboard/presentation/dashboard_screen.dart:832 |
| `Icons.person_off_rounded` | 2 | `userMinus` | Regular | features/attendance/presentation/employee_attendance_profile_screen.dart:192, features/attendance/presentation/employee_insights.dart:311 |
| `Icons.radio_button_unchecked_rounded` | 2 | `circle` | Regular | features/onboarding/presentation/setup_screen.dart:75, features/onboarding/presentation/setup_screen.dart:150 |
| `Icons.receipt_long_outlined` | 2 | `receipt` | R; F when selected tab | features/shell/app_shell.dart:71, features/home/presentation/employee_home_screen.dart:202 |
| `Icons.rule_folder_outlined` | 2 | `listChecks` | Regular | features/attendance/presentation/policy_assignments_screen.dart:191, features/attendance/presentation/policy_assignments_screen.dart:196 |
| `Icons.search` | 2 | `magnifyingGlass` | Regular | features/attendance/presentation/mark_attendance_screen.dart:221, features/organisation/presentation/day_type_lookup.dart:74 |
| `Icons.search_rounded` | 2 | `magnifyingGlass` | Regular | core/widgets/choice_picker.dart:75, core/widgets/ui.dart:349 |
| `Icons.swap_vert_rounded` | 2 | `arrowsDownUp` | Regular | features/attendance/presentation/shift_swaps_screen.dart:152, features/attendance/presentation/face_enrollment_widgets.dart:348 |
| `Icons.track_changes_rounded` | 2 | `target` | Regular | features/attendance/presentation/attendance_month_card.dart:326, features/attendance/presentation/employee_insights.dart:329 |
| `Icons.trending_up_rounded` | 2 | `trendUp` | Regular | features/attendance/presentation/employee_attendance_profile_screen.dart:199, features/attendance/presentation/employee_insights.dart:348 |
| `Icons.upload_file` | 2 | `uploadSimple` | Regular | features/onboarding/presentation/public_onboarding_screen.dart:475, features/profile/presentation/employee_documents_panel.dart:254 |
| `Icons.verified_outlined` | 2 | `sealCheck` | Regular | features/onboarding/presentation/public_onboarding_screen.dart:259, features/onboarding/presentation/onboarding_case_detail_screen.dart:506 |
| `Icons.verified_user_outlined` | 2 | `shieldCheck` | Regular | features/attendance/presentation/face_liveness_capture_screen.dart:345, features/auth/presentation/widgets/auth_scaffold.dart:169 |
| `Icons.visibility_outlined` | 2 | `eye` | Regular | features/attendance/presentation/face_setup_screen.dart:76, features/auth/presentation/widgets/auth_form_field.dart:97 |
| `Icons.work_outline_rounded` | 2 | `briefcase` | Regular | core/widgets/employee/status_map.dart:17, features/profile/presentation/employee_overview.dart:386 |
| `Icons.account_balance_outlined` | 1 | `bank` | Regular | core/nav/nav_entries.dart:150 |
| `Icons.admin_panel_settings_outlined` | 1 | `shieldCheck` | Regular | features/shell/settings_hub_screen.dart:306 |
| `Icons.apps_rounded` | 1 | `dotsNine` | Regular | features/shell/more_action.dart:53 |
| `Icons.arrow_back` | 1 | `arrowLeft` | Regular | features/attendance/presentation/active_liveness_panel.dart:45 |
| `Icons.arrow_drop_down_rounded` | 1 | `caretDown` | Regular | features/employees/presentation/employees_screen.dart:424 |
| `Icons.arrow_forward` | 1 | `arrowRight` | Regular | features/attendance/presentation/active_liveness_panel.dart:46 |
| `Icons.assignment_turned_in_outlined` | 1 | `clipboardText` | Regular | core/nav/nav_entries.dart:142 |
| `Icons.attach_file_rounded` | 1 | `paperclip` | Regular | features/leave/presentation/leave_apply_screen.dart:405 |
| `Icons.attach_money_outlined` | 1 | `currencyInr (confirm currency; else currencyDollar)` | Regular | core/nav/nav_entries.dart:148 |
| `Icons.badge_outlined` | 1 | `identificationBadge` | Regular | features/shell/settings_hub_screen.dart:305 |
| `Icons.balance_outlined` | 1 | `scales` | Regular | core/nav/nav_entries.dart:145 |
| `Icons.block_rounded` | 1 | `prohibit` | Regular | features/attendance/presentation/mark_attendance_screen.dart:265 |
| `Icons.call_outlined` | 1 | `phone` | Regular | features/employees/presentation/employees_screen.dart:601 |
| `Icons.camera_front_outlined` | 1 | `camera` | Regular | features/attendance/presentation/face_punch_card.dart:161 |
| `Icons.cancel_rounded` | 1 | `xCircle` | Regular | features/profile/presentation/employee_overview.dart:512 |
| `Icons.celebration_outlined` | 1 | `confetti` | Regular | features/attendance/presentation/my_calendar_screen.dart:930 |
| `Icons.check` | 1 | `check` | Regular | features/attendance/presentation/face_enrollment_widgets.dart:234 |
| `Icons.check_box_outline_blank_rounded` | 1 | `square` | Regular | features/leave/presentation/leave_decision_center_screen.dart:96 |
| `Icons.check_box_rounded` | 1 | `checkSquare` | F | features/leave/presentation/leave_decision_center_screen.dart:96 |
| `Icons.checklist_outlined` | 1 | `listChecks` | Regular | core/nav/nav_entries.dart:154 |
| `Icons.circle_outlined` | 1 | `circle` | Regular | features/attendance/presentation/active_liveness_panel.dart:115 |
| `Icons.clear` | 1 | `x` | Regular | core/forms/spec_form.dart:289 |
| `Icons.coffee_outlined` | 1 | `coffee` | Regular | features/attendance/presentation/attendance_day_detail_screen.dart:207 |
| `Icons.copy` | 1 | `copy` | Regular | features/onboarding/presentation/onboarding_case_detail_screen.dart:213 |
| `Icons.copy_rounded` | 1 | `copy` | Regular | features/organisation/presentation/company_profile_screen.dart:192 |
| `Icons.date_range_rounded` | 1 | `calendarBlank` | Regular | core/widgets/list_filter.dart:213 |
| `Icons.delete_outline_rounded` | 1 | `trash` | Regular | features/payroll/presentation/structure_lines_editor.dart:300 |
| `Icons.domain_add_outlined` | 1 | `buildingOffice` | Regular | features/auth/presentation/login_screen.dart:201 |
| `Icons.download` | 1 | `downloadSimple` | Regular | features/payroll/presentation/payslip_screen.dart:89 |
| `Icons.emergency_outlined` | 1 | `firstAidKit` | Regular | features/profile/presentation/employee_overview.dart:246 |
| `Icons.event_busy_rounded` | 1 | `calendarX` | Regular | features/attendance/presentation/employee_attendance_profile_screen.dart:194 |
| `Icons.event_repeat_outlined` | 1 | `repeat` | Regular | core/nav/nav_entries.dart:143 |
| `Icons.face_retouching_natural_outlined` | 1 | `userFocus (or smiley; pick one)` | Regular | features/attendance/presentation/face_enrollment_policy_card.dart:78 |
| `Icons.face_retouching_off` | 1 | `prohibit / userMinus` | Regular | features/attendance/presentation/face_enrollment_screen.dart:857 |
| `Icons.file_download_outlined` | 1 | `downloadSimple` | Regular | features/employees/presentation/employees_screen.dart:353 |
| `Icons.fingerprint` | 1 | `fingerprint` | Regular | features/home/presentation/employee_home_screen.dart:541 |
| `Icons.folder_outlined` | 1 | `folder` | Regular | core/resource/resource_screens.dart:183 |
| `Icons.gavel_outlined` | 1 | `gavel` | Regular | core/nav/nav_entries.dart:115 |
| `Icons.group_add_outlined` | 1 | `usersThree + plus (or userPlus)` | Regular | features/payroll/domain/payroll_resources.dart:109 |
| `Icons.history_edu_outlined` | 1 | `scroll` | Regular | core/nav/nav_entries.dart:135 |
| `Icons.home_rounded` | 1 | `house` | Regular | features/shell/app_shell.dart:68 |
| `Icons.hourglass_empty_rounded` | 1 | `hourglass` | Regular | features/payroll/presentation/pay_run_employee_screen.dart:94 |
| `Icons.keyboard_double_arrow_down_rounded` | 1 | `caretDoubleDown` | Regular | features/attendance/presentation/face_enrollment_widgets.dart:346 |
| `Icons.keyboard_double_arrow_left_rounded` | 1 | `caretDoubleLeft` | Regular | features/attendance/presentation/face_enrollment_widgets.dart:340 |
| `Icons.keyboard_double_arrow_right_rounded` | 1 | `caretDoubleRight` | Regular | features/attendance/presentation/face_enrollment_widgets.dart:342 |
| `Icons.keyboard_double_arrow_up_rounded` | 1 | `caretDoubleUp` | Regular | features/attendance/presentation/face_enrollment_widgets.dart:344 |
| `Icons.layers_outlined` | 1 | `stack` | Regular | core/nav/nav_entries.dart:121 |
| `Icons.light_mode_outlined` | 1 | `sun` | Regular | features/attendance/presentation/face_setup_screen.dart:75 |
| `Icons.link_outlined` | 1 | `link` | Regular | core/nav/nav_entries.dart:157 |
| `Icons.link_rounded` | 1 | `link` | Regular | features/auth/presentation/login_screen.dart:207 |
| `Icons.location_off_outlined` | 1 | `mapPin + danger tone (no slash glyph)` | Regular | features/attendance/presentation/geofences_screen.dart:263 |
| `Icons.lock_outline` | 1 | `lock` | Regular | features/attendance/presentation/face_setup_screen.dart:133 |
| `Icons.login` | 1 | `signIn` | Regular | features/home/presentation/employee_home_screen.dart:559 |
| `Icons.manage_accounts_outlined` | 1 | `userGear` | Regular | core/nav/nav_entries.dart:153 |
| `Icons.merge_type_outlined` | 1 | `gitMerge` | Regular | core/nav/nav_entries.dart:144 |
| `Icons.money_off_rounded` | 1 | `money + danger tone (no slash glyph)` | Regular | features/attendance/presentation/employee_attendance_profile_screen.dart:208 |
| `Icons.monitor_heart_outlined` | 1 | `heartbeat` | Regular | features/dashboard/presentation/dashboard_screen.dart:661 |
| `Icons.more_time` | 1 | `clockCountdown` | Regular | features/attendance/presentation/team_attendance_screen.dart:381 |
| `Icons.more_time_outlined` | 1 | `clockCountdown` | Regular | features/approvals/presentation/approvals_screen.dart:122 |
| `Icons.nights_stay_outlined` | 1 | `moon` | Regular | features/attendance/presentation/weekly_schedule_screen.dart:429 |
| `Icons.notifications_active_rounded` | 1 | `bellRinging` | Regular | features/notifications/presentation/notification_popup_host.dart:204 |
| `Icons.open_in_new` | 1 | `arrowSquareOut` | Regular | features/onboarding/presentation/onboarding_case_detail_screen.dart:578 |
| `Icons.pending_actions_outlined` | 1 | `clockClockwise` | Regular | features/dashboard/presentation/dashboard_screen.dart:421 |
| `Icons.people_alt_outlined` | 1 | `users` | Regular | features/dashboard/presentation/dashboard_screen.dart:831 |
| `Icons.percent_rounded` | 1 | `percent` | Regular | features/payroll/presentation/statutory_rates_screen.dart:200 |
| `Icons.person_add_alt` | 1 | `userPlus` | Regular | core/nav/nav_entries.dart:87 |
| `Icons.person_add_alt_outlined` | 1 | `userPlus` | Regular | features/approvals/presentation/approvals_screen.dart:123 |
| `Icons.phone_android` | 1 | `deviceMobile` | Regular | features/attendance/presentation/face_enrollment_screen.dart:856 |
| `Icons.print_outlined` | 1 | `printer` | Regular | features/payroll/presentation/payslip_screen.dart:75 |
| `Icons.radio_button_checked` | 1 | `radioButton` | F | features/attendance/presentation/policy_setup_screen.dart:234 |
| `Icons.radio_button_unchecked` | 1 | `circle` | Regular | features/attendance/presentation/policy_setup_screen.dart:234 |
| `Icons.receipt_long_rounded` | 1 | `receipt` | R; F when selected tab | features/shell/app_shell.dart:71 |
| `Icons.remove_rounded` | 1 | `minus` | Regular | features/leave/presentation/leave_balances_screen.dart:311 |
| `Icons.search_outlined` | 1 | `magnifyingGlass` | Regular | core/nav/nav_entries.dart:158 |
| `Icons.sell_outlined` | 1 | `tag` | Regular | core/nav/nav_entries.dart:141 |
| `Icons.settings_outlined` | 1 | `gear` | Regular | features/attendance/presentation/face_enrollment_screen.dart:1341 |
| `Icons.space_dashboard_outlined` | 1 | `squaresFour` | Regular | features/dashboard/presentation/dashboard_screen.dart:316 |
| `Icons.speed_rounded` | 1 | `gauge` | Regular | features/attendance/presentation/employee_insights.dart:344 |
| `Icons.task_alt_rounded` | 1 | `checkCircle` | Regular | features/approvals/presentation/approvals_screen.dart:83 |
| `Icons.unfold_more_rounded` | 1 | `caretUpDown` | Regular | core/widgets/choice_picker.dart:150 |
| `Icons.view_list_outlined` | 1 | `listBullets` | Regular | core/nav/nav_entries.dart:149 |
| `Icons.visibility` | 1 | `eye` | Regular | features/attendance/presentation/active_liveness_panel.dart:44 |
| `Icons.visibility_off_outlined` | 1 | `eyeSlash` | Regular | features/auth/presentation/widgets/auth_form_field.dart:97 |
| `Icons.wb_sunny_outlined` | 1 | `sun` | Regular | features/attendance/presentation/face_enrollment_screen.dart:855 |
| `Icons.work_outline` | 1 | `briefcase` | Regular | core/nav/nav_entries.dart:120 |
