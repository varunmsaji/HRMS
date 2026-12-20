# Mobile icon system: Phase 2 migration plan

Read-only audit of `apps/mobile`, branch `test`, 2026-12-20. Nothing in the repository was changed except this new file: no code, dependency, lock file or golden image was touched, and nothing was staged, committed or pushed. Paths are relative to `apps/mobile/` unless shown otherwise. It follows `README.md` and `phase1-phosphor-evaluation.md` in this folder, which were not edited.

## 0. Preflight

| Check | Result |
|---|---|
| `AGENTS.md` read | Yes. Work happens on `test`; stage files by name; never touch changes you did not make; `main` only via pull request. |
| Repository / branch / HEAD | `/media/varun/varun31/work/staff-spectrum/HRMS`, `test`, `a02cda9bc073bb5cfe349bcfd4d263ba75d500e7` ("employer screen polish and a render-all-screens dev tool") |
| Staged | Nothing (0 files). |
| Modified, unstaged | 25 tracked files: 14 under `lib/`, 3 tests, 8 golden PNGs (`leave_decision_center_*`, `regularization_decision_center_*`). |
| Untracked | 8 top-level entries: `DESIGN.md`, `lib/core/icons/` (the whole registry, 4 files), `test/icon_registry_*` (3 files), `test/failures/` (312 golden-diff PNGs), `builds/` (an APK), `docs/audits/mobile-icon-system/`. |
| `git pull --ff-only origin test` | **Not run.** It would touch a dirty tree, and this audit is read-only. So "up to date with `origin/test`" is not confirmed. |
| Disk | 164 GB free on `/media/varun/varun31` (64% used). Tests ran in a throwaway copy under the session scratchpad, so `build/`, `.dart_tool/` and `test/failures/` in the real tree were not touched. |

**Ownership and overlap.** Git cannot say who owns the uncommitted edits, so treat all 25 modified files as in flight. Two facts matter most:

1. **The Phase 0 registry itself is uncommitted.** `lib/core/icons/*`, the three `icon_registry_*` files, and the Phase 0 edits to `nav_entries.dart`, `status_map.dart` and `employee/layout.dart` all sit in the working tree. CI on `test` cannot see any of it. Anything built on top is not reviewable or revertable until Phase 0 is committed.
2. **Someone is changing the Decision Center visuals right now.** `decision_center_view.dart`, `leave_decision_center_screen.dart`, `leave_applications_screen.dart` and the eight `leave_/regularization_decision_center_*` goldens are all modified and uncommitted.

`test/failures/` holds 312 golden-diff images dated 17 to 20 December. They are leftovers from earlier failing golden runs. They are untracked, were not deleted, and a careless `git add` could pick them up.

## 1. Current registry architecture (re-audited from the source)

| File | Role |
|---|---|
| `lib/core/icons/app_icon.dart` | `enum AppIcon` (semantic names), `enum AppIconSize` (12, 16, 20, 24, 32, 40), `enum AppIconStyle` (regular, fill, duotone). |
| `lib/core/icons/app_icon_set.dart` | `AppIconSet` interface, `const appIconSet = MaterialIconSet()`, and the `AppIcon.data([style])` extension returning `IconData`. |
| `lib/core/icons/material_set.dart` | The only file that names `Icons.*`. One exhaustive `switch`, const literals, so icon tree-shaking keeps working. |
| `lib/core/icons/app_icon_widget.dart` | `AppIconView`: const widget; decorative (wrapped in `ExcludeSemantics`) unless given a `label`. |
| `test/icon_registry_test.dart`, `icon_registry_guard_test.dart`, `icon_registry_baseline.txt` | Registry tests and the ratcheting guard. |

### Findings

- **The registry has 55 values, not 62.** Counted three ways: enum entries (55), `switch` cases (55), distinct `AppIcon.x =>` lines (55). The brief's "62" does not match the code. The 55 are 5 tabs, 15 quick links, 27 settings destinations, 8 status glyphs and `chevronRight`. They map to 57 distinct Material glyphs.
- **The mapping is exhaustive.** A Dart `switch` expression over an enum without a default is a compile error when a value is missing, so no value can be unmapped. `test/icon_registry_test.dart` additionally resolves every value in every style and asserts it is a `MaterialIcons` glyph.
- **Fill is real for 4 values only** (`home`, `attendance`, `leave`, `payslips`: outlined when idle, rounded when selected). The other 51 ignore `fill` and return the same glyph. That is consistent and documented in the file header, but it means "Fill" is a tab-bar feature today, not a general vocabulary.
- **Duotone is a deliberate no-op.** Material has none, so `duotone` returns the regular glyph for every value; a test (`duotone falls back to the regular glyph`) pins this. No screen uses it.
- **Three glyphs are shared by two values:** `home_outlined` (`home` idle, `statusWfh`), `schedule_rounded` (`attendance` selected, `statusWarning`), `event_busy_outlined` (`statusOnLeave`, `weeklyOffPatterns`). They are in different families (tab, status, settings), so nothing visible collides today, but the "different concepts never share a glyph" test only covers navigation entries.
- **Accessibility is correct for what it does.** No label: decorative, hidden from screen readers (`icon_registry_test.dart` asserts no semantics node). With a label: announced. Icon-only buttons are told to use a `tooltip`. Phase 0's three tooltip fixes are in place.
- **Guard test.** The baseline is exact right now: sum of ceilings 494 across 104 files equals the live count. New direct references, or a new file using `Icons.*`, fail the test. Weaknesses (none blocking): (a) a lowered file leaves slack unless someone lowers the ceiling, because stale ceilings only `print`; (b) the pattern `\bIcons\.[a-z]` would not catch `Icons .x`, an aliased import, `IconData(0xe…)` or `CupertinoIcons`. None of those exist in `lib/` today (searched); (c) it scans `lib/` only.

### Two concrete technical problems with the architecture

These are the only reasons to change the architecture. Neither needs a redesign.

**AC-1. `AppIconView` forces size 24 by default.** `size` defaults to `AppIconSize.lg` and is always passed to `Icon`, so the icon ignores the ambient `IconTheme`. A plain `Icon(Icons.add)` inside `FilledButton.icon`, `ListTile`, `InputDecoration` or a nav destination takes its size from the theme (18 for `FilledButton.icon`). 115 of the current single-line `Icon(Icons.x…)` calls pass no size. Swapping them for `AppIconView(...)` would silently change their size. `AppIconView.size` should be nullable, with null meaning "inherit".

**AC-2. The size scale cannot express what the app uses.** Sizes passed to `Icon(Icons.x, size: …)` on a single line: 12×1, 13×1, 14×2, 15×1, 16×11, **18×42**, 20×16, 22×3, 26×2, 30, 32, 36. `AppIconSize` has no 18, 13, 14, 15, 22, 26, 30 or 36. Preserving appearance means either adding `AppIconSize.dense(18)` and a decision about the odd one-offs, or allowing a raw pixel value.

Neither is needed for Batch 1 (see section 7), which uses `AppIcon.x.data()` and keeps the existing `Icon` widget with its own size and colour.

## 2. Updated reference inventory

Method: `grep -rnoE '\bIcons\.[A-Za-z0-9_]+' lib`, excluding `lib/core/icons/`. Comments, strings, and tests are not in the count (the test files that mention `Icons.` are reported separately in section 3).

| Measure | Value |
|---|---|
| Direct `Icons.*` references in `lib/` | **494** |
| Files | **104** |
| Distinct glyphs | **170** |
| References in comments | 0 |
| References not starting lowercase | 0 |
| Other icon APIs (`CupertinoIcons`, `Symbols`, `ImageIcon`, SVG, `IconData(…)` literals) | 0 |
| Files declaring an `IconData` field, parameter or return type | 18 |
| Files using `CustomPaint` / `CustomPainter` | 6 (none paints an icon glyph; these are charts, rings and the face overlay) |
| References in a `const` context (heuristic: `const` within 3 lines above) | 295 |
| References that look like controls (button, tile, tooltip, input decoration) | 162; the other 332 are decorative |

By module:

| Module | Files | Refs | Held (uncommitted) |
|---|--:|--:|--:|
| attendance | 41 | 199 | 1 file / 9 refs |
| payroll | 12 | 36 | 0 |
| onboarding | 6 | 30 | 1 file / 13 refs |
| dashboard | 1 | 30 | 1 file / 30 refs |
| leave | 5 | 29 | 2 files / 12 refs |
| profile | 5 | 25 | 0 |
| shell | 3 | 24 | 2 files / 23 refs |
| home | 3 | 22 | 0 |
| core/widgets | 7 | 19 | 2 files / 3 refs |
| employees | 2 | 18 | 0 |
| auth | 4 | 11 | 0 |
| organisation | 5 | 11 | 0 |
| core/requests | 2 | 10 | 1 file / 5 refs |
| core/forms | 1 | 8 | 1 file / 8 refs |
| core/resource | 3 | 8 | 0 |
| notifications | 3 | 8 | 0 |
| approvals | 1 | 6 | 0 |

Only **45 of the 494 references** (about 9%) use a glyph that an existing registry value already draws for the same concept. Another 63 use a glyph the registry also uses, but for a different meaning (for example `Icons.event_available_outlined` is the Leave tab, but in a form field or an empty state it means "a date", not "Leave"). Those must not be reused (see Rule 1 below). The remaining 386 need new values.

### Difference from the Phase 0 baseline

| Source | Refs | Files |
|---|--:|--:|
| `phase1-phosphor-evaluation` / `README.md` (pre-Phase 0, working tree at the time) | 553 | 105 |
| Committed code at `HEAD` (`git grep` on `HEAD:lib`, same pattern) | 548 | 107 |
| Phase 0 baseline file `test/icon_registry_baseline.txt` and the brief | 494 | 104 |
| Working tree today | **494** | **104** |

- **HEAD to today: −54 references, −3 files.** That is Phase 0's real migration (nav entries, status glyphs, chevrons, selected shared references). It is all uncommitted.
- **553 versus 548 (5 refs, 2 files) is not reproducible.** The README was written against a working tree that had drifted by then, and `HEAD` is the only fixed point I can recompute. It does not affect the plan; I use 494/104, which match the baseline file exactly.
- **The brief's 494/104 is confirmed.** The count excludes `lib/core/icons/`, which holds 57 `Icons.*` references and is not application usage.

The full per-file and per-glyph tables are in Appendices A and B.

## 3. Files blocked by existing changes

**Do not edit these.** They have uncommitted changes, so a migration edit would be mixed into someone's in-progress work.

| File | Remaining refs | Note |
|---|--:|---|
| `lib/features/dashboard/presentation/dashboard_screen.dart` | 30 | also an `IconData` field, golden-adjacent via `render_all_test` |
| `lib/features/shell/app_shell.dart` | 12 | bottom nav; a nav test is also dirty |
| `lib/features/shell/settings_hub_screen.dart` | 11 | `IconData` fields |
| `lib/features/onboarding/presentation/public_onboarding_screen.dart` | 13 | `IconData` fields |
| `lib/core/forms/spec_form.dart` | 8 | |
| `lib/features/attendance/presentation/attendance_month_card.dart` | 9 | **golden-covered**, `IconData` field, `CustomPaint` |
| `lib/features/leave/presentation/leave_applications_screen.dart` | 7 | |
| `lib/features/leave/presentation/leave_decision_center_screen.dart` | 5 | **golden-covered**; its goldens are modified |
| `lib/core/requests/decision_center_view.dart` | 5 | `IconData` fields; Decision Center goldens modified |
| `lib/core/widgets/ui.dart` | 2 | `IconBadge`/`StateMessage` take `IconData` |
| `lib/core/widgets/dashboard_kit.dart` | 1 | `IconData` fields, `CustomPaint` |

That is 11 files and 103 references. Already-migrated files that are still dirty (`nav_entries.dart`, `employee/layout.dart`, `employee/status_map.dart`) have no remaining references but must not be touched either. So must the dirty tests (`company_dashboard_test.dart`, `shell_navigation_test.dart`, `tool/render_all_test.dart`) and the eight modified golden PNGs.

**Gated, not blocked** (clean, but a golden test imports them directly, so every edit needs a golden comparison with no regeneration): 13 more files and 53 references (15 files and 67 references in total, less the 2 that are also dirty):

`core/requests/request_screens.dart`, `core/widgets/employee/attendance_history.dart`, `core/widgets/employee/check_in_action.dart`, `attendance_calendar_screen.dart`, `attendance_day_detail_screen.dart`, `face_punch_card.dart`, `geofences_screen.dart`, `my_calendar_screen.dart`, `punch_location_flow.dart`, `regularization_decision_center_screen.dart`, `shift_board_screen.dart`, `workforce_roster_screen.dart`, `invitation_composer_screen.dart`.

This is a lower bound: "imported directly" does not include screens a golden test reaches through other widgets (for example anything rendered via `ui.dart`).

**Other risk flags (clean files, so editable, but handle with care):**

- **`IconData` plumbing.** 18 files declare `IconData` fields or parameters (`IconBadge`, `StateMessage`, `EmployeeEmptyState`, `AccentStat`, `SpStat`, `NavEntry`…). They cannot take an `AppIcon` without changing the widget's API. Callers can pass `AppIcon.x.data()` instead, so the API stays as it is. That works for clean callers; the widgets themselves are in dirty files.
- **`const` contexts.** 295 references sit inside `const` widget trees. `AppIcon.x.data()` is not a constant, so `const Icon(Icons.add)` becomes `Icon(AppIcon.add.data())` and every enclosing `const` must be dropped (for example `const InputDecoration(prefixIcon: Icon(...))`). The analyzer will flag any miss. `const AppIconView(AppIcon.x)` stays const, but see AC-1.
- **Existing tests that find icons.** 14 test files besides the registry's own contain `Icons.` (`find.byIcon`, expectations). Both `Icon(Icons.x)` and `AppIconView` render a real `Icon` with the same `IconData`, so `find.byIcon` still matches. A migration that changes a glyph breaks them, which is what we want.
- **Framework integration that must stay Material.** None found. No file uses a direct icon for `ThemeData`, `NavigationDestination` widget wiring or platform integration beyond passing `IconData`.
- **`Icon(..., semanticLabel:)`**: 2 occurrences. `AppIconView(label:)` is the equivalent; keep the label when migrating.

## 4. Rules for the migration

1. **Map by meaning, not by look.** A glyph that already belongs to a registry value is reused only when the concept is the same. Three glyphs serve several meanings today, and each meaning gets its own value, drawing the same glyph:
   - `logout_rounded` (9): punch-out (`check_in_action`, day-detail timeline), early departure, on-notice employees, and real sign-out in settings and profile. That is four concepts.
   - `inbox_outlined` (6): the empty-state glyph (4 refs) and the Approvals menu entry, which already exists as `AppIcon.approvals`. Only the Approvals usage may reuse it.
   - `tune_rounded` (6): list filters (`list_filter.dart`), payroll settings and salary customisation (`pay_runs_screen`, `salary_setup_screen`, `employee_salary_panel`), and the settings hub.
2. **One value per exact glyph, until D1 is decided.** The app uses 32 glyph "twins": two or more glyphs that mean the same thing but differ by dialect or fill (`error_outline` / `error_outline_rounded`, `chevron_right` / `chevron_right_rounded`, the four `check_circle*`, the three `schedule*`, the three `hourglass_*` and so on). Merging them is a visible change, even if small. Until you decide, each twin keeps its own value and the migration changes no pixel.
3. **Preserve size, colour and semantics.** Use `Icon(AppIcon.x.data(), size: …, color: …)` until AC-1/AC-2 land. Carry over every `semanticLabel`, `tooltip` and `ExcludeSemantics`.
4. **A file is migrated when its line in `icon_registry_baseline.txt` is lowered or deleted in the same change.** Partial migration of a file is allowed (leave the rest in the ceiling) when a reference needs a pending decision.

## 5. Migration batches

Batch numbers follow the order you suggested. "Held" counts uncommitted files, which cannot be edited until their owner commits. Appendix A lists every file with its glyphs and state.

| # | Batch | Files | Refs | Held refs | Golden-gated refs | New values (est.) | Depends on |
|--:|---|--:|--:|--:|--:|--:|---|
| 1 | Shared reusable components (`core/`) | 13 | 45 | 16 | 10 | 19 | Phase 0 committed; D1 for `add` |
| 2 | Attendance (self, team, face, punch) | 25 | 139 | 9 | 34 | 61 | 1; AC-1/AC-2; D1 |
| 3 | Leave, holidays, calendars | 10 | 40 | 12 | 0 | 18 | 1; held files committed |
| 4 | Shifts, rosters, policy assignment | 11 | 37 | 0 | 8 | 15 | 1, 2 |
| 5 | Employees, onboarding, profile | 13 | 73 | 13 | 1 | 37 | 1; held file committed |
| 6 | Payroll and approvals | 13 | 42 | 0 | 0 | 23 | 1 |
| 7 | Reports and analytics | 5 | 23 | 0 | 0 | 21 | 1; AC-1 |
| 8 | Shell, home, dashboard, auth, notifications | 14 | 95 | 53 | 0 | 31 | all held files committed; settings and nav last |

"New values" counts distinct proposed values introduced by that batch's clean files, with twins merged; several batches introduce the same generic values (`offline`, `locked`, `errorState`…), so the total is lower than the sum. Overall the 170 glyphs collapse to roughly 129 concepts (118 new, 11 reusing existing values). Keeping every twin exact needs about 160 new values; approving D1's merges needs about 118. Either way the registry grows from 55 to somewhere between 175 and 215 values, which is the real size of this project.

### Batch 1. Shared reusable components

- **Files:** `core/widgets/async_list_screen.dart`, `choice_picker.dart`, `list_filter.dart`, `core/resource/resource_screens.dart` (safe now); `sub_resource_section.dart`, `versions_section.dart` (only `Icons.add`; wait for D1); `core/requests/request_screens.dart`, `employee/attendance_history.dart`, `employee/check_in_action.dart` (golden-gated); `spec_form.dart`, `decision_center_view.dart`, `ui.dart`, `dashboard_kit.dart` (held).
- **Reuse:** none. These screens draw generic states, not nav destinations.
- **New values:** see section 7 for the recommended first slice.
- **Tests:** `list_filter_test`, `resource_screens_test`, `setup_and_bulk_assign_test`, `work_calendar_setup_test`, `face_enrollment_policy_test`, `payroll_config_test`, `versioned_resources_test`, `shift_delete_test`; guard and registry tests.
- **Golden risk:** low for the clean four; high for `check_in_action` (its glyphs `login_rounded`/`logout_rounded` are punch in/out, golden suites).
- **Effort:** small for the safe slice (about 16 references).

### Batch 2. Attendance

- 25 files and 139 references. Splits naturally into: policy and period admin (`attendance_periods_screen`, `policy_*`, `geofences`), face enrolment (`face_enrollment_*`, `face_setup`, `face_liveness_capture`, `active_liveness_panel`; the biggest single concentration with `IconData` returns, painters and 15 + 20 references), employee views (`employee_attendance_profile_screen` 14, `my_attendance_screen`, `attendance_self_screen`), and the golden-gated ones (`attendance_calendar`, `attendance_day_detail`, `my_calendar`, `face_punch_card`, `punch_location_flow`, `geofences`).
- **Reuse:** `geofences` (location_on_outlined in `geofences_screen`), `overtimePolicies` (`timer_outlined`, only in policy contexts), `shiftSwaps` and `corrections` (check the context first).
- **New:** about 61, mostly face, time and event values.
- **Golden risk:** high for the 6 gated files; Decision Center goldens are modified in the working tree.
- **Effort:** large; do it as four sub-batches (2a admin, 2b face, 2c employee, 2d golden-gated), each with its own commit.

### Batch 3. Leave, holidays, calendars

- 10 files. `leave_balances_screen`, `leave_apply_screen`, `leave_application_detail_screen`; `organisation/holiday_year_view`, `work_calendar_month_view`, `work_calendar_setup_screen`, `company_profile_screen`, `day_type_lookup`. `leave_applications_screen` and `leave_decision_center_screen` are held.
- **Reuse:** `holidayCalendars` (`celebration_outlined` in `my_calendar_screen`, a gated file); `leaveBalances`, `leave` only where the glyph is the Leave concept.
- **Tests:** `leave_balances_picker_test`, `calendar_views_test`, `work_calendar_setup_test`, `decision_centers_test`.
- **Effort:** small to medium.

### Batch 4. Shifts, rosters, policy assignment

- 11 clean files and 37 references: `weekly_schedule_screen`, `shift_swaps_screen`, `rosters_screen`, `roster_calendar_screen`, `policy_assignments_screen`, `set_policies_panel`, `policy_resolution_screen`, `policy_followers_section`, `policy_setup_screen`, plus golden-gated `shift_board_screen` and `workforce_roster_screen`.
- **Reuse:** `shiftSwaps` (`swap_horiz_rounded`), `shifts`/`shiftRosters`/`rosterCalendar` only where the screen is that destination.
- **Tests:** `weekly_schedule_test`, `shift_choices_test`, `shift_delete_test`, plus the shift board and workforce roster goldens.
- **Effort:** small.

### Batch 5. Employees, onboarding, profile

- `employees_screen` (16, a large screen), `employee_picker_sheet`, `onboarding_case_detail_screen`, `onboarding_case_route_screen`, `setup_screen`, `invitation_history`, `invitation_composer_screen` (golden), `profile_screen`, `my_profile_view`, `employee_overview` (14), `employee_documents_panel`, `employee_record_sections`; `public_onboarding_screen` is held.
- **Reuse:** `employees` (`people_outline` in the picker only), `onboarding` (`person_add_alt`).
- **New:** about 37, mostly document, person and status values; `logout_rounded` (rule 1) shows up here as "on notice" and "sign out".
- **Effort:** medium.

### Batch 6. Payroll and approvals

- 13 clean files and 42 references (no golden coverage, none held): `pay_runs_screen`, `payslip_screen`, `my_payslips_screen`, `salary_setup_screen`, `employee_salary_panel`, `structure_lines_editor`, `statutory_rates_screen`, `pay_run_detail_screen`, `pay_run_employee_screen`, `bulk_assign_salary_dialog`, `salary_structure_versions_section`, `payroll_resources.dart`, `approvals_screen`.
- **Reuse:** `payroll` (`payments_outlined`), `approvals` (`inbox_outlined`, Approvals row only), `corrections`.
- **Tests:** `payroll_test`, `payroll_config_test`, `pay_effect_test`.
- **Effort:** small to medium. This is a good early batch for volume because it is entirely clean.

### Batch 7. Reports and analytics

- `attendance_insights_screen`, `attendance_reports_screen`, `employee_insights`, `attendance_drill_screen`, `attendance_mismatches_screen` (23 refs). `employee_insights` has a painter and size-sensitive icons, so wait for AC-1.
- **Reuse:** `attendanceInsights`.
- **Effort:** small.

### Batch 8. Shell, home, dashboard, auth, notifications

- 14 files and 95 references, 53 of them held (`app_shell`, `settings_hub_screen`, `dashboard_screen`). Clean: `employee_home_screen` (15), `home_sections` (5), `login_screen`, `auth_form_field`, `auth_scaffold`, `profile_unavailable_screen`, `notification_bell`, `notification_popup_host`, `notifications_screen`, `more_action`.
- **Reuse:** `home`, `attendance`, `leave`, `payslips`, `more` in `app_shell.dart` (held), `payroll`/`attendance` quick links on Home.
- **Do last**, once the held files are committed. `app_shell.dart` and `settings_hub_screen.dart` also carry the selected-state and `IconData` logic.
- **Effort:** medium.

## 6. Proposed new semantic values

Appendix B maps all 170 glyphs. Summary by family (name = proposed enum value; the exact set is finalised per batch):

| Family | Values |
|---|---|
| Navigation and affordances | `chevronLeft`, `expandMore`, `expandLess`, `selectorUnfold`, `dropdownArrow`, `arrowBack`, `arrowForward`, `arrowUp`, `arrowDown`, `moreMenu` |
| Actions | `add`, `close`, `search`, `noResults`, `filters`, `filterList`, `refresh`, `edit`, `delete`, `copy`, `download`, `upload`, `attach`, `print`, `openExternal`, `show`, `hide`, `link`, `decrease` |
| States and feedback | `errorState`, `warning`, `info`, `help`, `tip`, `offline`, `locked`, `unlocked`, `emptyInbox`, `blocked`, `approved`, `rejected`, `pending`, `selectedTick`, `radioOn`, `radioOff`, `checkboxOn`, `checkboxOff`, `dot` |
| Time and calendar | `time`, `timer`, `addTime`, `history`, `date`, `monthView`, `event`, `editDate`, `leaveAvailable`, `dayOff`, `holiday`, `vacation`, `travel`, `nightShift`, `breakTime`, `punchIn`, `punchOut`, `signOut`, `onNotice` |
| People | `person`, `personOff`, `personSearch`, `addPerson`, `addGroup`, `workforce`, `badge`, `adminAccess` |
| Face and verification | `face`, `faceOff`, `frontCamera`, `faceFrame`, `fingerprint`, `phone`, `lighting`, `verified`, `headTurnUp/Down/Left/Right` |
| Documents and money | `document`, `folder`, `form`, `audit`, `policyFolder`, `pendingActions`, `payslip`, `noPay`, `percent` |
| Places and misc. | `company`, `addCompany`, `home`, `locationOff`, `notification`, `notificationActive`, `mail`, `phoneCall`, `emergency`, `speed`, `trendUp`, `target`, `health`, `dashboard`, `settings`, `settingsAdjust`, `swapVertical`, `work` |

Existing values reused as-is where the concept matches: `chevronRight`, `myCalendar`, `employees`, `teamAttendance`, `departments`, `corrections`, `payroll`, `geofences`, `attendanceInsights`, `shiftSwaps`, `approvals`.

### Decisions for you (do not apply silently)

- **D1. Glyph twins (32 groups).** Merge dialect pairs into one value (smaller registry, minor visible change, golden review) or keep each exact (no visible change, about 40 extra values). Recommended: keep exact for now; decide merges in one dedicated, reviewed visual pass after the migration, when twins can be seen side by side.
- **D2. Shared glyphs across concepts.** Rule 1 keeps `logout_rounded`, `inbox_outlined` and `tune_rounded` as separate values that draw the same glyph. Whether the sign-out, punch-out and "on notice" meanings should look different is a design question, not a migration one.
- **D3. Existing cross-family duplicates** (`home_outlined`, `schedule_rounded`, `event_busy_outlined`): leave.
- **D4. Odd icon sizes** (13, 14, 15, 22, 26, 30, 36) and 18: see AC-2. Recommended: add `dense(18)` only; leave one-offs on raw `size`.

## 7. Recommended first implementation batch

**Batch 1a: shared states and controls.** Four clean files, 16 references, no held files, no golden coverage, no `IconData` plumbing, and no architecture change: use `Icon(AppIcon.x.data(), …)` exactly where `Icon(Icons.x, …)` is today.

| File | Migrate | Leave |
|---|---|---|
| `lib/core/widgets/async_list_screen.dart` | all 5: `lock_outline_rounded`, `cloud_off_rounded`, `inbox_outlined`, `search_off_rounded`, `add_rounded` | none |
| `lib/core/widgets/choice_picker.dart` | all 3: `check_rounded`, `search_rounded`, `unfold_more_rounded` | none |
| `lib/core/widgets/list_filter.dart` | all 3: `tune_rounded` ×2, `date_range_rounded` | none |
| `lib/core/resource/resource_screens.dart` | 5: `lock_outline_rounded`, `cloud_off_rounded`, `inbox_outlined`, `folder_outlined`, `edit_outlined` | 1 `Icons.add` (plain) at line 132, pending D1 |

New values (all single-glyph, no twin conflicts): `offline` (`cloud_off_rounded`), `locked` (`lock_outline_rounded`), `emptyInbox` (`inbox_outlined`), `noResults` (`search_off_rounded`), `add` (`add_rounded`), `selectedTick` (`check_rounded`), `search` (`search_rounded`), `selectorUnfold` (`unfold_more_rounded`), `filters` (`tune_rounded`), `dateRange` (`date_range_rounded`), `folder` (`folder_outlined`), `edit` (`edit_outlined`). That is 12 values (55 to 67).

Expected baseline change: `async_list_screen.dart` 5 to 0, `choice_picker.dart` 3 to 0, `list_filter.dart` 3 to 0, `resource_screens.dart` 6 to 1. Total 494 to 478, files 104 to 101. Delete three lines and change one line in `test/icon_registry_baseline.txt`.

Also needed: add the 12 cases to `material_set.dart` and the 12 values to `app_icon.dart`, and add a registry test that pins the new glyphs to the glyphs they replace.

**Why this one.** All four files are clean, none is golden-covered, they cover the generic vocabulary (offline, locked, empty, no results, add, filters, edit) that later batches reuse, and each migrated glyph keeps its exact identity. Choose `emptyInbox` and `selectedTick` carefully; their names are the first impression the later batches inherit.

**Prerequisite (user's call, not mine):** commit Phase 0 first. Without it, Batch 1 is built on untracked files and CI on `test` cannot compile it.

### Files safe to modify in Batch 1a

- `lib/core/icons/app_icon.dart`
- `lib/core/icons/material_set.dart`
- `lib/core/widgets/async_list_screen.dart`
- `lib/core/widgets/choice_picker.dart`
- `lib/core/widgets/list_filter.dart`
- `lib/core/resource/resource_screens.dart`
- `test/icon_registry_baseline.txt`
- `test/icon_registry_test.dart`

Both `lib/core/icons/` files and the two registry tests are untracked Phase 0 files, so editing them is only safe once they are committed (or you confirm nobody else is changing them).

### Files that must not be touched in Batch 1a

All 11 held files (section 3), the dirty tests, the eight modified goldens, `lib/core/nav/nav_entries.dart`, `lib/core/widgets/employee/layout.dart`, `lib/core/widgets/employee/status_map.dart`, `test/failures/`, `builds/`, `DESIGN.md`, and every golden-gated file. No `pubspec.yaml`, `pubspec.lock` or golden PNG changes.

## 8. Testing strategy

Run from `apps/mobile/` with Flutter 3.29.2 (the version pinned in `.github/workflows/ci.yml`).

| Check | Command | When |
|---|---|---|
| Static analysis | `flutter analyze` | every batch; must stay at "No issues found" |
| Registry coverage | `flutter test test/icon_registry_test.dart` | every batch (exhaustiveness, all styles, duotone fallback, semantics) |
| Direct-reference guard | `flutter test test/icon_registry_guard_test.dart` | every batch; the ceilings must match exactly (no slack) |
| Tests that touch the migrated files | `flutter test <files named in the batch>` | every batch |
| Navigation | `flutter test test/shell_navigation_test.dart` | any batch touching nav, shell or settings (batch 8) |
| Golden tests | `flutter test test/screens_golden_test.dart test/employee_components_golden_test.dart` | any batch with a golden-gated file; must pass **without** `--update-goldens` |
| Full suite | `flutter test` | before each PR |

A Batch 1a result is only valid if it also reports: the guard shows the new ceilings, and a before/after count of `Icons\.` references equals 494 to 478.

To make sure no pixel changes, add one assertion per migrated reference: `AppIcon.x.data()` equals the `IconData` it replaces (the existing nav test does this for navigation).

### Results of this audit

All results below were produced on 2026-12-20 against the current working tree (uncommitted changes included), with Flutter 3.29.2.

| Check | How it ran | Result |
|---|---|---|
| `flutter analyze` | In a copy of `apps/mobile` under the session scratchpad (the real tree's `build/` and `test/failures/` untouched) | **No issues found** |
| Full `flutter test` | Same copy | **1,783 passed, 50 skipped, 4 failed.** All 4 failures are fixture-path artifacts of the copy: `attendance_drilldown_test`, `day_display_test` (2 tests) and `metrics_parity_test` (fails to load) read `../api/tests/fixtures/*.json`, which the copy does not contain. `metrics_parity_test`'s tests are therefore missing from the 1,783, which is why it is below Phase 0's 1,790. |
| Those 3 files, plus `icon_registry_test`, `icon_registry_guard_test` and `shell_navigation_test` | In the real tree | **52 passed, 0 failed.** |
| Golden suites (`screens_golden_test`, `employee_components_golden_test`) | Part of the full run in the copy, against the current (partly modified) golden PNGs, without `--update-goldens` | No golden failures. |
| Guard baseline | Static count | 494 references in 104 files match the baseline file exactly. |

Not run: `git pull --ff-only` (see section 0), any build, device or release check.

## 9. Risks and dependencies

| Risk | Impact | Mitigation |
|---|---|---|
| Phase 0 uncommitted | Batches cannot be reviewed, reverted or built by CI | Commit Phase 0 first (your call) |
| Dirty files overlap | A migration edit lands inside someone's WIP | Blocked list in section 3; re-run `git status` before each batch |
| `AppIconView` default size (AC-1) | Silent size change in buttons and tiles | Use `.data()` until AC-1 is merged |
| Registry growth (55 to about 175-215) | A large enum becomes hard to scan | Keep the section comments in `app_icon.dart`; consider splitting the file only if it gets unwieldy |
| Same-glyph, different-meaning values | A future "tidy" reintroduces the original conflation | Rule 1; extend the "different concepts never share a glyph" test beyond nav entries when D2 is decided |
| `const` loss (295 refs) | Marginal rebuild cost; analyzer lint noise | Use `const AppIconView` once AC-1 lands; otherwise accept |
| Golden coverage is incomplete | A glyph change can slip through screens with no golden | Per-glyph equality assertions in the registry test, not just goldens |
| `test/failures/` clutter | Stray PNGs could be committed | Leave alone; consider an ignore rule separately |
| Baseline slack | A migrated file can regress up to its old ceiling | Lower the ceiling in the same change; optional AC-3 makes stale ceilings fail |

Dependencies between batches: 1 first (it supplies the shared vocabulary); 2, 3, 4, 6 and 7 are otherwise independent of one another and can follow in any order; 5 and 8 wait for their held files.

## 10. Architectural changes genuinely required

- **None for Batch 1a.**
- **AC-1** (nullable `size`, null means inherit) before any batch uses `AppIconView` inside a button, tile or input decoration.
- **AC-2** (an 18-pixel size, `AppIconSize.dense`) before batches that use `AppIconView` for the 42 size-18 references.
- **AC-3, optional** (a stale ceiling in the baseline fails instead of printing) to stop the guard going slack.
- Not required: no change to the provider interface, the Fill/Duotone model or the baseline mechanism.

---

## Appendix A. Per-batch file lists

State: DIRTY = uncommitted edits in the working tree; GOLDEN = imported directly by a golden test; IconData = the file declares an `IconData` field, parameter or return type. Const-ctx refs is a heuristic (a `const` within 3 lines above the reference). Control refs is a heuristic (a button, tile, tooltip or input decoration within 4 lines above); everything else is decorative.

### Batch 1: Shared reusable components (core/)

13 files, 45 references; 4 files / 16 references held (uncommitted work).

| File | Refs | Glyphs | Const-ctx | Control | State | Glyphs used |
|---|--:|--:|--:|--:|---|---|
| `core/forms/spec_form.dart` | 8 | 8 | 6 | 5 | DIRTY | delete_outline, add, clear, calendar_today_outlined, event_available_outlined, schedule, expand_less_rounded, expand_more_rounded |
| `core/requests/decision_center_view.dart` | 5 | 5 | 3 | 0 | DIRTY,IconData | cloud_off_rounded, expand_less_rounded, expand_more_rounded, check_circle_outline_rounded, cancel_outlined |
| `core/requests/request_screens.dart` | 5 | 4 | 2 | 1 | GOLDEN | error_outline_rounded×2, add, inbox_outlined, search_off_rounded |
| `core/resource/resource_screens.dart` | 6 | 6 | 2 | 2 | - | add, lock_outline_rounded, cloud_off_rounded, inbox_outlined, folder_outlined, edit_outlined |
| `core/resource/sub_resource_section.dart` | 1 | 1 | 1 | 1 | - | add |
| `core/resource/versions_section.dart` | 1 | 1 | 1 | 1 | - | add |
| `core/widgets/async_list_screen.dart` | 5 | 5 | 1 | 1 | - | lock_outline_rounded, cloud_off_rounded, inbox_outlined, search_off_rounded, add_rounded |
| `core/widgets/choice_picker.dart` | 3 | 3 | 2 | 3 | - | check_rounded, search_rounded, unfold_more_rounded |
| `core/widgets/dashboard_kit.dart` | 1 | 1 | 0 | 1 | DIRTY,IconData | chevron_right |
| `core/widgets/employee/attendance_history.dart` | 1 | 1 | 0 | 0 | GOLDEN | event_outlined |
| `core/widgets/employee/check_in_action.dart` | 4 | 2 | 4 | 4 | GOLDEN | login_rounded×2, logout_rounded×2 |
| `core/widgets/list_filter.dart` | 3 | 2 | 3 | 3 | - | tune_rounded×2, date_range_rounded |
| `core/widgets/ui.dart` | 2 | 2 | 2 | 2 | DIRTY,IconData | search_rounded, chevron_right_rounded |

### Batch 2: Attendance (self, team, face, punch)

25 files, 139 references; 1 files / 9 references held (uncommitted work).

| File | Refs | Glyphs | Const-ctx | Control | State | Glyphs used |
|---|--:|--:|--:|--:|---|---|
| `features/attendance/presentation/active_liveness_panel.dart` | 6 | 6 | 2 | 0 | IconData | visibility, arrow_back, arrow_forward, face, check_circle, circle_outlined |
| `features/attendance/presentation/attendance_calendar_screen.dart` | 6 | 5 | 5 | 2 | GOLDEN | chevron_right×2, lock_outline_rounded, chevron_left, error_outline_rounded, people_outline |
| `features/attendance/presentation/attendance_day_detail_screen.dart` | 9 | 7 | 5 | 3 | GOLDEN,IconData | chevron_right_rounded×2, warning_amber_rounded×2, chevron_left_rounded, login_rounded, logout_rounded, coffee_outlined, error_outline_rounded |
| `features/attendance/presentation/attendance_month_card.dart` | 9 | 9 | 3 | 3 | DIRTY,GOLDEN,IconData | chevron_left, chevron_right, download_outlined, check_circle_outline, cancel_outlined, beach_access_outlined, schedule_rounded, track_changes_rounded, timer_outlined |
| `features/attendance/presentation/attendance_period_detail_screen.dart` | 1 | 1 | 1 | 0 | IconData | error_outline_rounded |
| `features/attendance/presentation/attendance_periods_screen.dart` | 7 | 5 | 7 | 1 | - | lock_open_rounded×2, lock_outline_rounded×2, add, error_outline_rounded, event_busy_outlined |
| `features/attendance/presentation/attendance_self_screen.dart` | 3 | 3 | 3 | 0 | - | cloud_off_rounded, event_busy_outlined, person_off_outlined |
| `features/attendance/presentation/attendance_widgets.dart` | 1 | 1 | 1 | 0 | - | event_outlined |
| `features/attendance/presentation/employee_attendance_profile_screen.dart` | 14 | 12 | 3 | 1 | - | hourglass_bottom_rounded×2, flight_takeoff_rounded×2, event_available_rounded, person_off_rounded, event_busy_rounded, schedule_rounded, logout_rounded, timer_outlined, trending_up_rounded, payments_outlined, money_off_rounded, history |
| `features/attendance/presentation/face_enrollment_admin_card.dart` | 1 | 1 | 1 | 0 | - | face_retouching_natural |
| `features/attendance/presentation/face_enrollment_policy_card.dart` | 1 | 1 | 0 | 0 | - | face_retouching_natural_outlined |
| `features/attendance/presentation/face_enrollment_screen.dart` | 20 | 19 | 6 | 4 | IconData | info_outline×2, lightbulb_outline_rounded, wb_sunny_outlined, phone_android, face_retouching_off, check_circle_outline, camera_front, check_circle, timer_outlined, face_retouching_natural, center_focus_strong_outlined, close, check_circle_rounded, help_outline_rounded, warning_amber_rounded, schedule_rounded, event_available_outlined, error_outline, settings_outlined |
| `features/attendance/presentation/face_enrollment_widgets.dart` | 15 | 13 | 4 | 0 | IconData | face_rounded×2, swap_horiz_rounded×2, arrow_upward_rounded, arrow_downward_rounded, error_outline, refresh_rounded, check, keyboard_double_arrow_left_rounded, keyboard_double_arrow_right_rounded, keyboard_double_arrow_up_rounded, keyboard_double_arrow_down_rounded, swap_vert_rounded, lightbulb_outline_rounded |
| `features/attendance/presentation/face_liveness_capture_screen.dart` | 3 | 3 | 3 | 1 | - | close, schedule_rounded, verified_user_outlined |
| `features/attendance/presentation/face_punch_card.dart` | 3 | 3 | 3 | 3 | GOLDEN | camera_front, camera_front_outlined, face |
| `features/attendance/presentation/face_setup_screen.dart` | 5 | 5 | 4 | 0 | - | light_mode_outlined, visibility_outlined, center_focus_strong_outlined, face_retouching_natural, lock_outline |
| `features/attendance/presentation/geofences_screen.dart` | 6 | 4 | 6 | 0 | GOLDEN | error_outline_rounded×2, location_on_outlined×2, location_off_outlined, person_search_outlined |
| `features/attendance/presentation/mark_attendance_screen.dart` | 5 | 4 | 5 | 2 | - | check_circle_rounded×2, search, block_rounded, calendar_today_outlined |
| `features/attendance/presentation/mismatch_fixes.dart` | 2 | 1 | 1 | 0 | - | warning_amber_rounded×2 |
| `features/attendance/presentation/my_attendance_screen.dart` | 4 | 4 | 4 | 2 | - | person_off_outlined, cloud_off_rounded, chevron_left_rounded, chevron_right_rounded |
| `features/attendance/presentation/my_calendar_screen.dart` | 8 | 7 | 6 | 2 | GOLDEN,IconData | calendar_month_outlined×2, chevron_left, chevron_right, error_outline_rounded, schedule, beach_access_outlined, celebration_outlined |
| `features/attendance/presentation/punch_location_flow.dart` | 1 | 1 | 0 | 0 | GOLDEN | warning_amber_rounded |
| `features/attendance/presentation/punch_warning_card.dart` | 1 | 1 | 1 | 0 | - | warning_amber_rounded |
| `features/attendance/presentation/regularization_decision_center_screen.dart` | 1 | 1 | 0 | 0 | GOLDEN | edit_note |
| `features/attendance/presentation/team_attendance_screen.dart` | 7 | 7 | 6 | 5 | - | calendar_view_month_outlined, insights_outlined, fact_check_outlined, more_time, calendar_today_outlined, error_outline_rounded, groups_outlined |

### Batch 3: Leave, holidays and calendars

10 files, 40 references; 2 files / 12 references held (uncommitted work).

| File | Refs | Glyphs | Const-ctx | Control | State | Glyphs used |
|---|--:|--:|--:|--:|---|---|
| `features/leave/presentation/leave_application_detail_screen.dart` | 3 | 3 | 1 | 0 | - | search_off_rounded, error_outline_rounded, event_rounded |
| `features/leave/presentation/leave_applications_screen.dart` | 7 | 7 | 5 | 3 | DIRTY | event_rounded, chevron_right_rounded, filter_list_rounded, add_rounded, cloud_off_rounded, event_available_outlined, refresh_rounded |
| `features/leave/presentation/leave_apply_screen.dart` | 5 | 5 | 4 | 3 | - | cloud_off_rounded, event_busy_outlined, date_range_outlined, event_outlined, attach_file_rounded |
| `features/leave/presentation/leave_balances_screen.dart` | 9 | 7 | 6 | 1 | - | person_search_outlined×2, beach_access_outlined×2, person_off_outlined, error_outline_rounded, event_available, remove_rounded, add_rounded |
| `features/leave/presentation/leave_decision_center_screen.dart` | 5 | 5 | 4 | 0 | DIRTY,GOLDEN | event_busy_outlined, check_box_rounded, check_box_outline_blank_rounded, warning_amber_rounded, check_circle_outline_rounded |
| `features/organisation/presentation/company_profile_screen.dart` | 3 | 3 | 3 | 2 | - | edit_outlined, error_outline_rounded, copy_rounded |
| `features/organisation/presentation/day_type_lookup.dart` | 1 | 1 | 1 | 1 | - | search |
| `features/organisation/presentation/holiday_year_view.dart` | 2 | 2 | 2 | 2 | - | chevron_left_rounded, chevron_right_rounded |
| `features/organisation/presentation/work_calendar_month_view.dart` | 2 | 2 | 2 | 2 | - | chevron_left_rounded, chevron_right_rounded |
| `features/organisation/presentation/work_calendar_setup_screen.dart` | 3 | 3 | 1 | 1 | - | calendar_today_outlined, lock_outline_rounded, cloud_off_rounded |

### Batch 4: Shifts, rosters and policy assignment

11 files, 37 references; 0 files / 0 references held (uncommitted work).

| File | Refs | Glyphs | Const-ctx | Control | State | Glyphs used |
|---|--:|--:|--:|--:|---|---|
| `features/attendance/presentation/policy_assignments_screen.dart` | 4 | 3 | 4 | 1 | - | rule_folder_outlined×2, add, error_outline_rounded |
| `features/attendance/presentation/policy_followers_section.dart` | 2 | 2 | 1 | 1 | - | add, error_outline_rounded |
| `features/attendance/presentation/policy_resolution_screen.dart` | 1 | 1 | 1 | 1 | - | calendar_today_outlined |
| `features/attendance/presentation/policy_setup_screen.dart` | 2 | 2 | 0 | 2 | - | radio_button_checked, radio_button_unchecked |
| `features/attendance/presentation/roster_calendar_screen.dart` | 2 | 2 | 2 | 2 | - | chevron_left, chevron_right |
| `features/attendance/presentation/rosters_screen.dart` | 3 | 3 | 3 | 1 | - | add, error_outline_rounded, calendar_month_outlined |
| `features/attendance/presentation/set_policies_panel.dart` | 3 | 3 | 2 | 2 | - | person_search_outlined, error_outline_rounded, calendar_today_outlined |
| `features/attendance/presentation/shift_board_screen.dart` | 4 | 4 | 4 | 2 | GOLDEN | lock_outline_rounded, chevron_left, chevron_right, error_outline_rounded |
| `features/attendance/presentation/shift_swaps_screen.dart` | 5 | 4 | 5 | 2 | - | swap_horiz_rounded×2, error_outline_rounded, swap_vert_rounded, event_outlined |
| `features/attendance/presentation/weekly_schedule_screen.dart` | 7 | 7 | 6 | 3 | - | swap_horiz_rounded, error_outline_rounded, groups_outlined, event_busy_outlined, chevron_left_rounded, chevron_right_rounded, nights_stay_outlined |
| `features/attendance/presentation/workforce_roster_screen.dart` | 4 | 4 | 3 | 2 | GOLDEN | chevron_left, chevron_right, error_outline_rounded, people_outline |

### Batch 5: Employees, onboarding and profile

13 files, 73 references; 1 files / 13 references held (uncommitted work).

| File | Refs | Glyphs | Const-ctx | Control | State | Glyphs used |
|---|--:|--:|--:|--:|---|---|
| `features/employees/presentation/employee_picker_sheet.dart` | 2 | 2 | 2 | 0 | - | error_outline_rounded, people_outline |
| `features/employees/presentation/employees_screen.dart` | 16 | 16 | 8 | 6 | - | groups_outlined, schedule_outlined, logout_rounded, account_tree_outlined, close_rounded, lock_outline_rounded, cloud_off_rounded, search_off_rounded, inbox_outlined, chevron_right, file_download_outlined, add_rounded, arrow_drop_down_rounded, call_outlined, mail_outline_rounded, edit_outlined |
| `features/onboarding/presentation/invitation_composer_screen.dart` | 1 | 1 | 0 | 0 | GOLDEN | error_outline_rounded |
| `features/onboarding/presentation/invitation_history.dart` | 1 | 1 | 0 | 0 | - | mail_outline_rounded |
| `features/onboarding/presentation/onboarding_case_detail_screen.dart` | 8 | 8 | 5 | 3 | - | copy, face_retouching_natural, lock_outline_rounded, error_outline_rounded, person_outline_rounded, verified_outlined, description_outlined, open_in_new |
| `features/onboarding/presentation/onboarding_case_route_screen.dart` | 2 | 2 | 2 | 0 | - | search_off_rounded, cloud_off_rounded |
| `features/onboarding/presentation/public_onboarding_screen.dart` | 13 | 11 | 8 | 4 | DIRTY,IconData | warning_amber_rounded×2, delete_outline×2, check_circle_outline, info_outline, verified_outlined, error_outline, add, assignment_outlined, folder_open_outlined, upload_file, description_outlined |
| `features/onboarding/presentation/setup_screen.dart` | 5 | 3 | 1 | 0 | - | check_rounded×2, radio_button_unchecked_rounded×2, error_outline_rounded |
| `features/profile/presentation/employee_documents_panel.dart` | 4 | 3 | 4 | 1 | - | description_outlined×2, error_outline_rounded, upload_file |
| `features/profile/presentation/employee_overview.dart` | 14 | 12 | 8 | 4 | IconData | edit_outlined×2, description_outlined×2, home_outlined, emergency_outlined, arrow_forward_rounded, person_outline_rounded, work_outline_rounded, event_available_outlined, folder_open_outlined, check_circle_rounded, cancel_rounded, hourglass_bottom_rounded |
| `features/profile/presentation/employee_record_sections.dart` | 2 | 2 | 1 | 0 | - | error_outline_rounded, folder_open_outlined |
| `features/profile/presentation/my_profile_view.dart` | 2 | 2 | 2 | 0 | IconData | folder_open_outlined, logout_rounded |
| `features/profile/presentation/profile_screen.dart` | 3 | 3 | 3 | 1 | - | person_off_outlined, cloud_off_rounded, help_outline_rounded |

### Batch 6: Payroll and approvals

13 files, 42 references; 0 files / 0 references held (uncommitted work).

| File | Refs | Glyphs | Const-ctx | Control | State | Glyphs used |
|---|--:|--:|--:|--:|---|---|
| `features/approvals/presentation/approvals_screen.dart` | 6 | 6 | 2 | 0 | IconData | lock_outline_rounded, task_alt_rounded, event_busy_outlined, edit_note_rounded, more_time_outlined, person_add_alt_outlined |
| `features/payroll/domain/payroll_resources.dart` | 1 | 1 | 1 | 1 | - | group_add_outlined |
| `features/payroll/presentation/bulk_assign_salary_dialog.dart` | 1 | 1 | 1 | 1 | - | calendar_today_outlined |
| `features/payroll/presentation/employee_salary_panel.dart` | 4 | 4 | 4 | 2 | - | error_outline_rounded, calendar_today_outlined, tune_rounded, payments_outlined |
| `features/payroll/presentation/my_payslips_screen.dart` | 3 | 3 | 2 | 0 | - | cloud_off_rounded, inbox_outlined, download_outlined |
| `features/payroll/presentation/pay_run_detail_screen.dart` | 3 | 3 | 0 | 0 | - | lock_outline_rounded, error_outline_rounded, warning_amber_rounded |
| `features/payroll/presentation/pay_run_employee_screen.dart` | 2 | 2 | 2 | 0 | - | error_outline_rounded, hourglass_empty_rounded |
| `features/payroll/presentation/pay_runs_screen.dart` | 6 | 5 | 4 | 2 | - | payments_outlined×2, tune_rounded, add_rounded, lock_outline_rounded, cloud_off_rounded |
| `features/payroll/presentation/payslip_screen.dart` | 5 | 5 | 3 | 3 | - | download_outlined, print_outlined, download, error_outline_rounded, info_outline_rounded |
| `features/payroll/presentation/salary_setup_screen.dart` | 3 | 3 | 1 | 0 | - | tune_rounded, check_circle_outline_rounded, calendar_today_outlined |
| `features/payroll/presentation/salary_structure_versions_section.dart` | 1 | 1 | 1 | 1 | - | calendar_today_outlined |
| `features/payroll/presentation/statutory_rates_screen.dart` | 3 | 3 | 3 | 2 | - | add, error_outline_rounded, percent_rounded |
| `features/payroll/presentation/structure_lines_editor.dart` | 4 | 4 | 4 | 1 | - | expand_less_rounded, expand_more_rounded, delete_outline_rounded, add_rounded |

### Batch 7: Reports and analytics

5 files, 23 references; 0 files / 0 references held (uncommitted work).

| File | Refs | Glyphs | Const-ctx | Control | State | Glyphs used |
|---|--:|--:|--:|--:|---|---|
| `features/attendance/presentation/attendance_drill_screen.dart` | 1 | 1 | 1 | 0 | - | chevron_right_rounded |
| `features/attendance/presentation/attendance_insights_screen.dart` | 7 | 7 | 6 | 5 | - | circle, download_outlined, expand_less_rounded, expand_more_rounded, chevron_right_rounded, error_outline_rounded, filter_list_rounded |
| `features/attendance/presentation/attendance_mismatches_screen.dart` | 2 | 2 | 2 | 0 | - | error_outline_rounded, check_circle_outline_rounded |
| `features/attendance/presentation/attendance_reports_screen.dart` | 3 | 3 | 1 | 3 | - | download_outlined, arrow_upward_rounded, arrow_downward_rounded |
| `features/attendance/presentation/employee_insights.dart` | 10 | 10 | 2 | 2 | - | chevron_left, chevron_right, event_available_rounded, person_off_rounded, schedule_rounded, track_changes_rounded, timer_outlined, speed_rounded, trending_up_rounded, logout_rounded |

### Batch 8: Shell, home, dashboard, auth, notifications

14 files, 95 references; 3 files / 53 references held (uncommitted work).

| File | Refs | Glyphs | Const-ctx | Control | State | Glyphs used |
|---|--:|--:|--:|--:|---|---|
| `features/auth/presentation/login_screen.dart` | 6 | 6 | 5 | 5 | - | domain_add_outlined, link_rounded, person_outline_rounded, business_outlined, lock_outline_rounded, info_outline_rounded |
| `features/auth/presentation/profile_unavailable_screen.dart` | 1 | 1 | 1 | 0 | - | cloud_off_rounded |
| `features/auth/presentation/widgets/auth_form_field.dart` | 3 | 3 | 0 | 2 | - | visibility_outlined, visibility_off_outlined, error_outline |
| `features/auth/presentation/widgets/auth_scaffold.dart` | 1 | 1 | 0 | 0 | - | verified_user_outlined |
| `features/dashboard/presentation/dashboard_screen.dart` | 30 | 24 | 16 | 1 | DIRTY,IconData | event_busy_outlined×2, person_add_alt_1_outlined×2, payments_outlined×2, event_available_outlined×2, lock_outline_rounded×2, cloud_off_rounded×2, edit_calendar_outlined, schedule_outlined, calendar_month_outlined, history, space_dashboard_outlined, expand_more_rounded, check_circle_outline, cancel_outlined, pending_actions_outlined, groups_outlined, monitor_heart_outlined, check_rounded, arrow_forward_rounded, people_alt_outlined, fact_check_outlined, beach_access_outlined, edit_note_rounded, apartment_outlined |
| `features/home/presentation/dashboard_design.dart` | 2 | 2 | 2 | 1 | IconData | chevron_right_rounded, chevron_right |
| `features/home/presentation/employee_home_screen.dart` | 15 | 15 | 10 | 7 | - | event_available_outlined, receipt_long_outlined, calendar_month_outlined, edit_calendar_outlined, refresh_rounded, fingerprint, logout_rounded, login, timer_outlined, hourglass_top_rounded, face_retouching_natural, lightbulb_outline_rounded, schedule_rounded, inbox_outlined, chevron_right_rounded |
| `features/home/presentation/home_sections.dart` | 5 | 5 | 2 | 2 | IconData | info_outline, close, calendar_month_outlined, schedule, apartment_outlined |
| `features/notifications/presentation/notification_bell.dart` | 1 | 1 | 0 | 1 | - | notifications_none_rounded |
| `features/notifications/presentation/notification_popup_host.dart` | 2 | 2 | 1 | 1 | - | notifications_active_rounded, close_rounded |
| `features/notifications/presentation/notifications_screen.dart` | 5 | 4 | 2 | 1 | - | notifications_none_rounded×2, cloud_off_rounded, refresh_rounded, face_retouching_natural |
| `features/shell/app_shell.dart` | 12 | 11 | 4 | 10 | DIRTY | more_horiz_rounded×2, home_outlined, home_rounded, schedule_outlined, schedule_rounded, event_available_outlined, event_available_rounded, receipt_long_outlined, receipt_long_rounded, hourglass_top_rounded, lock_outline_rounded |
| `features/shell/more_action.dart` | 1 | 1 | 1 | 0 | - | apps_rounded |
| `features/shell/settings_hub_screen.dart` | 11 | 10 | 0 | 2 | DIRTY,IconData | chevron_right_rounded×2, search_off_rounded, person_outline_rounded, notifications_none_rounded, tune_rounded, expand_less_rounded, expand_more_rounded, badge_outlined, admin_panel_settings_outlined, logout_rounded |


---

## Appendix B. Every remaining glyph and its proposed semantic value

Status "Reuse" means an existing `AppIcon` value already draws exactly this glyph for exactly this concept. "New" needs a new enum value. A glyph that serves several meanings lists each value and the note says which usage maps where.

| Glyph | Refs | Files | Proposed `AppIcon` | Status | Note |
|---|--:|--:|---|---|---|
| `error_outline_rounded` | 34 | 32 | `errorState` | New |  |
| `cloud_off_rounded` | 17 | 16 | `offline` | New |  |
| `lock_outline_rounded` | 16 | 14 | `locked` | New |  |
| `chevron_right_rounded` | 14 | 12 | `chevronRight` | Reuse |  |
| `add` | 11 | 11 | `add` | New |  |
| `chevron_right` | 11 | 10 | `chevronRightPlain*` | New |  |
| `warning_amber_rounded` | 11 | 8 | `warning` | New |  |
| `calendar_today_outlined` | 10 | 10 | `date` | New |  |
| `logout_rounded` | 9 | 8 | `onNotice / punchOut / signOut` | New | punchOut: punch / early departure; signOut: sign out; onNotice: employee on notice |
| `event_available_outlined` | 8 | 7 | `leaveAvailable` | New |  |
| `event_busy_outlined` | 8 | 7 | `dayOff` | New |  |
| `chevron_left` | 7 | 7 | `chevronLeftPlain*` | New |  |
| `schedule_rounded` | 7 | 7 | `time` | New |  |
| `add_rounded` | 6 | 6 | `add` | New |  |
| `calendar_month_outlined` | 6 | 5 | `myCalendar` | Reuse |  |
| `description_outlined` | 6 | 4 | `document` | New |  |
| `expand_more_rounded` | 6 | 6 | `expandMore` | New |  |
| `face_retouching_natural` | 6 | 6 | `face` | New |  |
| `inbox_outlined` | 6 | 6 | `approvals / emptyInbox` | New | emptyInbox: empty state; approvals: Approvals row |
| `payments_outlined` | 6 | 4 | `payroll` | Reuse |  |
| `search_off_rounded` | 6 | 6 | `noResults` | New |  |
| `tune_rounded` | 6 | 5 | `filters / settingsAdjust` | New | filters: list/filter; settingsAdjust: settings/payroll |
| `beach_access_outlined` | 5 | 4 | `vacation` | New |  |
| `chevron_left_rounded` | 5 | 5 | `chevronLeft` | New |  |
| `download_outlined` | 5 | 5 | `download` | New |  |
| `edit_outlined` | 5 | 4 | `edit` | New |  |
| `expand_less_rounded` | 5 | 5 | `expandLess` | New |  |
| `swap_horiz_rounded` | 5 | 3 | `shiftSwaps` | Reuse |  |
| `timer_outlined` | 5 | 5 | `timer` | New |  |
| `check_circle_outline` | 4 | 4 | `approved` | New |  |
| `check_circle_outline_rounded` | 4 | 4 | `approved` | New |  |
| `check_circle_rounded` | 4 | 3 | `approved` | New |  |
| `check_rounded` | 4 | 3 | `selectedTick` | New |  |
| `error_outline` | 4 | 4 | `errorState` | New |  |
| `event_outlined` | 4 | 4 | `event` | New |  |
| `folder_open_outlined` | 4 | 4 | `folder` | New |  |
| `groups_outlined` | 4 | 4 | `teamAttendance` | Reuse |  |
| `info_outline` | 4 | 3 | `info` | New |  |
| `notifications_none_rounded` | 4 | 3 | `notification` | New |  |
| `person_off_outlined` | 4 | 4 | `personOff` | New |  |
| `person_outline_rounded` | 4 | 4 | `person` | New |  |
| `person_search_outlined` | 4 | 3 | `personSearch` | New |  |
| `refresh_rounded` | 4 | 4 | `refresh` | New |  |
| `cancel_outlined` | 3 | 3 | `rejected` | New |  |
| `close` | 3 | 3 | `close` | New |  |
| `delete_outline` | 3 | 2 | `delete` | New |  |
| `event_available_rounded` | 3 | 3 | `leaveAvailable` | New |  |
| `hourglass_bottom_rounded` | 3 | 2 | `pending` | New |  |
| `lightbulb_outline_rounded` | 3 | 3 | `tip` | New |  |
| `login_rounded` | 3 | 2 | `punchIn` | New |  |
| `people_outline` | 3 | 3 | `employees` | Reuse |  |
| `schedule` | 3 | 3 | `time` | New |  |
| `schedule_outlined` | 3 | 3 | `time` | New |  |
| `apartment_outlined` | 2 | 2 | `company` | New |  |
| `arrow_downward_rounded` | 2 | 2 | `arrowDown` | New |  |
| `arrow_forward_rounded` | 2 | 2 | `arrowForward` | New |  |
| `arrow_upward_rounded` | 2 | 2 | `arrowUp` | New |  |
| `camera_front` | 2 | 2 | `frontCamera` | New |  |
| `center_focus_strong_outlined` | 2 | 2 | `faceFrame` | New |  |
| `check_circle` | 2 | 2 | `approved` | New |  |
| `close_rounded` | 2 | 2 | `close` | New |  |
| `edit_calendar_outlined` | 2 | 2 | `editDate` | New |  |
| `edit_note_rounded` | 2 | 2 | `corrections` | Reuse |  |
| `event_rounded` | 2 | 2 | `event` | New |  |
| `face` | 2 | 2 | `face` | New |  |
| `face_rounded` | 2 | 1 | `face` | New |  |
| `fact_check_outlined` | 2 | 2 | `audit` | New |  |
| `filter_list_rounded` | 2 | 2 | `filterList` | New |  |
| `flight_takeoff_rounded` | 2 | 1 | `travel` | New |  |
| `help_outline_rounded` | 2 | 2 | `help` | New |  |
| `history` | 2 | 2 | `history` | New |  |
| `home_outlined` | 2 | 2 | `home` | New |  |
| `hourglass_top_rounded` | 2 | 2 | `pending` | New |  |
| `info_outline_rounded` | 2 | 2 | `info` | New |  |
| `location_on_outlined` | 2 | 1 | `geofences` | Reuse |  |
| `lock_open_rounded` | 2 | 1 | `unlocked` | New |  |
| `mail_outline_rounded` | 2 | 2 | `mail` | New |  |
| `more_horiz_rounded` | 2 | 1 | `more` | New |  |
| `person_add_alt_1_outlined` | 2 | 1 | `addPerson` | New |  |
| `person_off_rounded` | 2 | 2 | `personOff` | New |  |
| `radio_button_unchecked_rounded` | 2 | 1 | `radioOff` | New |  |
| `receipt_long_outlined` | 2 | 2 | `payslip` | New |  |
| `rule_folder_outlined` | 2 | 1 | `policyFolder` | New |  |
| `search` | 2 | 2 | `search` | New |  |
| `search_rounded` | 2 | 2 | `search` | New |  |
| `swap_vert_rounded` | 2 | 2 | `swapVertical` | New |  |
| `track_changes_rounded` | 2 | 2 | `target` | New |  |
| `trending_up_rounded` | 2 | 2 | `trendUp` | New |  |
| `upload_file` | 2 | 2 | `upload` | New |  |
| `verified_outlined` | 2 | 2 | `verified` | New |  |
| `verified_user_outlined` | 2 | 2 | `verified` | New |  |
| `visibility_outlined` | 2 | 2 | `show` | New |  |
| `account_tree_outlined` | 1 | 1 | `departments` | Reuse |  |
| `admin_panel_settings_outlined` | 1 | 1 | `adminAccess` | New |  |
| `apps_rounded` | 1 | 1 | `moreMenu` | New |  |
| `arrow_back` | 1 | 1 | `arrowBack` | New |  |
| `arrow_drop_down_rounded` | 1 | 1 | `dropdownArrow` | New |  |
| `arrow_forward` | 1 | 1 | `arrowForward` | New |  |
| `assignment_outlined` | 1 | 1 | `form` | New |  |
| `attach_file_rounded` | 1 | 1 | `attach` | New |  |
| `badge_outlined` | 1 | 1 | `badge` | New |  |
| `block_rounded` | 1 | 1 | `blocked` | New |  |
| `business_outlined` | 1 | 1 | `company` | New |  |
| `calendar_view_month_outlined` | 1 | 1 | `monthView` | New |  |
| `call_outlined` | 1 | 1 | `phoneCall` | New |  |
| `camera_front_outlined` | 1 | 1 | `frontCamera` | New |  |
| `cancel_rounded` | 1 | 1 | `rejected` | New |  |
| `celebration_outlined` | 1 | 1 | `holiday` | New |  |
| `check` | 1 | 1 | `checkPlain` | New |  |
| `check_box_outline_blank_rounded` | 1 | 1 | `checkboxOff` | New |  |
| `check_box_rounded` | 1 | 1 | `checkboxOn` | New |  |
| `circle` | 1 | 1 | `dot` | New |  |
| `circle_outlined` | 1 | 1 | `radioOff` | New |  |
| `clear` | 1 | 1 | `close` | New |  |
| `coffee_outlined` | 1 | 1 | `breakTime` | New |  |
| `copy` | 1 | 1 | `copy` | New |  |
| `copy_rounded` | 1 | 1 | `copy` | New |  |
| `date_range_outlined` | 1 | 1 | `date` | New |  |
| `date_range_rounded` | 1 | 1 | `date` | New |  |
| `delete_outline_rounded` | 1 | 1 | `delete` | New |  |
| `domain_add_outlined` | 1 | 1 | `addCompany` | New |  |
| `download` | 1 | 1 | `download` | New |  |
| `edit_note` | 1 | 1 | `corrections` | Reuse |  |
| `emergency_outlined` | 1 | 1 | `emergency` | New |  |
| `event_available` | 1 | 1 | `leaveAvailable` | New |  |
| `event_busy_rounded` | 1 | 1 | `dayOff` | New |  |
| `face_retouching_natural_outlined` | 1 | 1 | `face` | New |  |
| `face_retouching_off` | 1 | 1 | `faceOff` | New |  |
| `file_download_outlined` | 1 | 1 | `download` | New |  |
| `fingerprint` | 1 | 1 | `fingerprint` | New |  |
| `folder_outlined` | 1 | 1 | `folder` | New |  |
| `group_add_outlined` | 1 | 1 | `addGroup` | New |  |
| `home_rounded` | 1 | 1 | `home` | New |  |
| `hourglass_empty_rounded` | 1 | 1 | `pending` | New |  |
| `insights_outlined` | 1 | 1 | `attendanceInsights` | Reuse |  |
| `keyboard_double_arrow_down_rounded` | 1 | 1 | `headTurnDown` | New |  |
| `keyboard_double_arrow_left_rounded` | 1 | 1 | `headTurnLeft` | New |  |
| `keyboard_double_arrow_right_rounded` | 1 | 1 | `headTurnRight` | New |  |
| `keyboard_double_arrow_up_rounded` | 1 | 1 | `headTurnUp` | New |  |
| `light_mode_outlined` | 1 | 1 | `lighting` | New |  |
| `link_rounded` | 1 | 1 | `link` | New |  |
| `location_off_outlined` | 1 | 1 | `locationOff` | New |  |
| `lock_outline` | 1 | 1 | `locked` | New |  |
| `login` | 1 | 1 | `punchIn` | New |  |
| `money_off_rounded` | 1 | 1 | `noPay` | New |  |
| `monitor_heart_outlined` | 1 | 1 | `health` | New |  |
| `more_time` | 1 | 1 | `addTime` | New |  |
| `more_time_outlined` | 1 | 1 | `addTime` | New |  |
| `nights_stay_outlined` | 1 | 1 | `nightShift` | New |  |
| `notifications_active_rounded` | 1 | 1 | `notificationActive` | New |  |
| `open_in_new` | 1 | 1 | `openExternal` | New |  |
| `pending_actions_outlined` | 1 | 1 | `pendingActions` | New |  |
| `people_alt_outlined` | 1 | 1 | `workforce` | New |  |
| `percent_rounded` | 1 | 1 | `percent` | New |  |
| `person_add_alt_outlined` | 1 | 1 | `addPerson` | New |  |
| `phone_android` | 1 | 1 | `phone` | New |  |
| `print_outlined` | 1 | 1 | `print` | New |  |
| `radio_button_checked` | 1 | 1 | `radioOn` | New |  |
| `radio_button_unchecked` | 1 | 1 | `radioOff` | New |  |
| `receipt_long_rounded` | 1 | 1 | `payslip` | New |  |
| `remove_rounded` | 1 | 1 | `decrease` | New |  |
| `settings_outlined` | 1 | 1 | `settings` | New |  |
| `space_dashboard_outlined` | 1 | 1 | `dashboard` | New |  |
| `speed_rounded` | 1 | 1 | `speed` | New |  |
| `task_alt_rounded` | 1 | 1 | `selectedMark` | New |  |
| `unfold_more_rounded` | 1 | 1 | `selectorUnfold` | New |  |
| `visibility` | 1 | 1 | `show` | New |  |
| `visibility_off_outlined` | 1 | 1 | `hide` | New |  |
| `wb_sunny_outlined` | 1 | 1 | `lighting` | New |  |
| `work_outline_rounded` | 1 | 1 | `work` | New |  |
