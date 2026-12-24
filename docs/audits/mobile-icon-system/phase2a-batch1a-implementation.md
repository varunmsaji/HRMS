# Mobile icon system — Phase 2A and Batch 1a implementation report

Status: implemented in the working tree, **not staged, not committed**. Waiting for approval.

## Repository state at start
- Path `/media/varun/varun31/work/staff-spectrum/HRMS`, branch `test`, HEAD `49ed029`.
- Phase 0 commit `49ed029` exists and contains exactly the 14 approved files.
- Phase 1 report, Phase 2 plan, README and `phase1-evidence/` were present and are untouched.
- Pre-existing uncommitted work (not mine, left alone): 7 `lib/` files (decision_center_view, dashboard_kit, ui, dashboard_screen, leave_applications_screen, leave_decision_center_screen, app_shell), 4 test files, 8 golden PNGs, plus untracked `apps/mobile/DESIGN.md`, `apps/mobile/test/failures/`, `builds/`.
- None of the four Batch 1a files had prior uncommitted changes.

## Stage 1 — AC-1 inherited sizing
Cause: `AppIconView.size` defaulted to `AppIconSize.lg`, so it always passed `size: 24` to `Icon` and overrode any `IconTheme`.
Change (`lib/core/icons/app_icon_widget.dart`): `size` is now `AppIconSize?` with no default; `Icon(size: size?.px)`. Null inherits the ambient `IconTheme`, exactly like a bare `Icon`. The constructor is still `const`. Semantics logic is unchanged (no label → `ExcludeSemantics`; label → `semanticLabel`).
Existing callers: the only two callers without a size are the `chevronRight` icons in `employee/layout.dart`. No `IconTheme` in the app overrides the default there, so they still resolve to 24 (covered by a test).

## Stage 2 — AC-2 18 dp
`AppIconSize.smPlus(18)` added between `sm` and `md`. The enum is t-shirt named, so no existing name fits 18; `smPlus` is the only name I chose and can be renamed. Existing sizes unchanged. The 42 existing 18 dp references were **not** changed.

## Stage 3 — Batch 1a migration
Semantic values added (12): `selected`, `search`, `pickerExpand`, `filter`, `dateRange`, `add`, `edit`, `accessDenied`, `loadError`, `emptyList`, `noResults`, `folder`. Each maps to the exact glyph it replaced. `selected` (check_rounded) and `emptyList` (inbox_outlined) have the same glyph as `statusSuccess` / `approvals` but are separate values because the meaning differs.

| File | Was | Now |
|---|---|---|
| choice_picker.dart:54 | `Icon(Icons.check_rounded, color: primary)` | `AppIconView(AppIcon.selected, color: primary)` |
| choice_picker.dart:75 | `Icon(Icons.search_rounded)` | `AppIconView(AppIcon.search)` |
| choice_picker.dart:150 | `Icon(Icons.unfold_more_rounded)` | `AppIconView(AppIcon.pickerExpand)` |
| async_list_screen.dart:89 (x2) | `lock_outline_rounded` / `cloud_off_rounded` | `AppIcon.accessDenied.data()` / `AppIcon.loadError.data()` |
| async_list_screen.dart:98 (x2) | `inbox_outlined` / `search_off_rounded` | `AppIcon.emptyList.data()` / `AppIcon.noResults.data()` |
| async_list_screen.dart:131 | `Icon(Icons.add_rounded)` | `AppIconView(AppIcon.add)` |
| list_filter.dart:108, 109 | `Icon(Icons.tune_rounded, size: 18)` | `AppIconView(AppIcon.filter, size: AppIconSize.smPlus)` |
| list_filter.dart:213 | `Icon(Icons.date_range_rounded, size: 18)` | `AppIconView(AppIcon.dateRange, size: AppIconSize.smPlus)` |
| resource_screens.dart:137 (x2) | `lock_outline_rounded` / `cloud_off_rounded` | `.accessDenied.data()` / `.loadError.data()` |
| resource_screens.dart:152 | `Icons.inbox_outlined` | `AppIcon.emptyList.data()` |
| resource_screens.dart:183 | `Icons.folder_outlined` | `AppIcon.folder.data()` |
| resource_screens.dart:370 | `Icon(Icons.edit_outlined)` | `AppIconView(AppIcon.edit)` |

Total 16. `Icons.add` at resource_screens.dart:132 left unchanged as instructed.
Layout note: `StateMessage` and `IconBadge` take `IconData`, so those sites use `.data()`; their sizes are unchanged. Unsized `AppIconView` sites are inside a list tile trailing, an `InputDecoration` prefix/suffix, a FAB-less `IconButton`/button icon slot, and a `FilledButton.icon` — all of which supply the same `IconTheme` they supplied to the bare `Icon`.

## Files modified by this work
`lib/core/icons/app_icon.dart`, `app_icon_widget.dart`, `material_set.dart`; the four Batch 1a files; `test/icon_registry_test.dart` (new tests); `test/icon_registry_baseline.txt` (ceilings lowered: three files removed, `resource_screens.dart` 6→1).
No dependencies, lockfiles, goldens or blocked files touched.

## Tests
- `flutter analyze`: no issues.
- Targeted 10 files: 101 passed, 0 failed.
- Full suite (`flutter test` from `apps/mobile`): 1800 passed, 50 skipped (pre-existing skips), 0 failed. API fixtures were available; no fixture errors.
- Goldens: not regenerated. Golden tests ran and passed. The 8 modified golden PNGs in the tree are the pre-existing ones from before this work (same 8 files as at session start).
- New tests: size inheritance, `IconTheme` override, explicit size for every enum value, button integration (18 dp button icon), list tile integration, decorative vs labelled semantics, 18 dp enum order, Batch 1a glyph-identity checks.
- Caveat: the full run included other developers' uncommitted changes in the working tree, so it validates the combined tree rather than this change in isolation.

## Inventory
| | Before | After | Expected |
|---|---|---|---|
| Direct `Icons.*` outside `lib/core/icons` | 494 | 478 | 478 |
| Files | 104 | 101 | 101 |

Matches expectations. The baseline file totals 478 across 101 files, matching the live count. Registry now has 55 + 12 = 67 `AppIcon` values.

## Open items
- Name `smPlus` is a judgement call.
- Plain `Icons.add` in resource_screens.dart still awaits a decision.
- Next batch not started.

## Git state
Nothing staged or committed. Modified files listed above plus the pre-existing unrelated changes.
