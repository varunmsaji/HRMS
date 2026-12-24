# Phase 1: Phosphor icon evaluation (read-only for production code)

Date 2026-12-20. Repository `HRMS`, branch `test`, HEAD `a02cda9`. Toolchain: Flutter 3.29.2 / Dart 3.7 (the version CI pins, `.github/workflows/ci.yml:508`).
Nothing under `apps/mobile` was touched by this phase, no dependency or lock file changed, nothing was staged or committed.
All builds ran in throwaway projects under the session scratchpad; the sources, logs and screenshots are copied to `phase1-evidence/` (see the end).

**Legend.** *Measured* = produced by a command whose output is in `phase1-evidence/`. *Documented* = from pub.dev, GitHub or Flutter docs, not reproduced locally. *Estimate* = my extrapolation.

## Recommendation: **DEFER** `phosphor_flutter` (do not adopt 2.1.0)

1. **It cannot survive the next Flutter upgrade.** Flutter made `IconData` a `final` class (breaking change in 3.43/3.44, [docs](https://docs.flutter.dev/release/breaking-changes/icondata-class-marked-final)) and `phosphor_flutter` 2.1.0 defines `class PhosphorIconData extends IconData` (`lib/src/phosphor_icon_data.dart:5`, read from the downloaded package). pub.dev's own analysis of 2.1.0 reports exactly that error (*documented*; score 55/160, "Pass static analysis 0/50"). Upstream has no release since 2024-05-10 and its default branch's last commit is 2026-01-06 documentation; the fixes are open issues/pull requests, not merged (*documented*, GitHub API). It works today only because CI is pinned to 3.29.2. I could not install a newer Flutter here, so the compile failure on 3.43+ is *documented, not reproduced*.
2. **Size is acceptable only with a workaround.** Out of the box the package costs +637 KB (measured), 4x the 150 KB target, because three unused weights ship whole. With one const reference per unused font the cost drops to +7.6 KB (measured).
3. **The benefits do not justify the risk now.** Phosphor adds Fill and Duotone, but Fill is only meaningful for 20 of the 28 icons, Duotone needs a widget instead of `IconData` and doubles screen-reader nodes (measured), and Regular is visibly lighter than the current Material set at 16 dp.

**What would change this:** an official `phosphor_flutter` release that supports `final IconData`, or a deliberate decision to depend on a third-party fork (`phosphor_icons` 3.0.1, funccloud.com, 140 points, ~22k downloads/30 days, *documented*, not evaluated here).
**If the goal is one look across web and mobile**, Lucide is the better next spike (section 9): it compiled and built cleanly, has 160/160 on pub.dev, and matches the web app. Its gaps are no Fill style and a single-maintainer, non-official package.
Phase 0's registry stays on Material; nothing in Phase 0 needs to change.

---

## 1. Package health and compatibility

| | `phosphor_flutter` 2.1.0 | `lucide_icons_flutter` 4.0.5 |
|---|---|---|
| Latest release (documented, pub.dev API) | 2024-05-10 | 2026-11-27 (5 releases since 2026-10-21) |
| Publisher | phosphoricons.com (the Phosphor project) | vqhapp.name.vn, repo `vqh2602/lucide-flutter-main`: **third-party**, not the Lucide team |
| Licence | MIT | MIT |
| SDK constraints | Dart `>=2.12 <4`, Flutter `>=1.17` | Dart `^3.0` |
| pub.dev points | **55/160**, tag `has:error` | **160/160** |
| Popularity (30 days) | 88,276 downloads, 168 likes | 509,008 downloads, 219 likes |
| Compiles + builds on Flutter 3.29.2 | **Yes (measured)**: analyze clean, release APK built | **Yes (measured)** |
| Compiles on Flutter 3.43+ | **No, per pub.dev analysis (documented)**: `IconData` is final | Not tested; it uses plain `IconData` constants, so the final-class change does not apply to it (read from source, `lib/lucide_icons_400.dart`) |
| Styles | Thin, Light, Regular, Bold, Fill, Duotone (6 fonts) | Stroke weights 100-600 (7 fonts incl. the legacy `Lucide`); **no Fill, no Duotone** |
| Maintenance | Stale (19+ months, open final-`IconData` issues) | Active; pushed 2026-11-27 |

Other pub.dev findings for Phosphor (documented): only 14% of the public API has doc comments, and platform support is scored 0/20 because the package declares none.

## 2. Representative icon set (28 icons)

Chosen from the Phase 0 `AppIcon` names and covering home/nav, attendance, leave, shifts, employees, payroll, approvals, notifications, analytics, organisation, settings, the four states (success, warning, danger/error, neutral, holiday) and add/edit/delete/search/chevron. The table is section 3.

## 3. Verified icon mappings

Every name below was compiled (`flutter analyze` in the isolated `cmp` project with Phosphor Regular, Fill and Duotone, and Lucide 400 and 600, all 28 icons: **no errors**, *measured*). Material names are the Phase 0 `MaterialIconSet` glyphs, with the selected/filled form after `/` where it differs. A few icons (`edit`, `delete`, `statusError`, `notifications`, `setup`, `add`, `search`) are not yet `AppIcon` values; they are the registry candidates for Phase 2.

| AppIcon (Phase 0) | Material (current) | Phosphor `PhosphorIcons{Regular,Fill,Duotone}.*` | Lucide `LucideIcons400/600.*` | Fill meaningful? |
|---|---|---|---|---|
| `home` | `home_outlined / home_rounded` | `house` | `house` | yes |
| `attendance` | `schedule_outlined / schedule_rounded` | `clock` | `clock` | yes |
| `leave` | `event_available_outlined / event_available_rounded` | `calendarCheck` | `calendarCheck` | yes |
| `payslips` | `receipt_long_outlined / receipt_long_rounded` | `receipt` | `receipt` | yes |
| `more` | `more_horiz_rounded` | `dotsThree` | `ellipsis` | no |
| `approvals` | `inbox_outlined` | `tray` | `inbox` | no |
| `employees` | `people_outline` | `users` | `users` | yes |
| `teamAttendance` | `groups_outlined` | `usersThree` | `usersRound` | yes |
| `shiftRosters` | `calendar_view_week_outlined` | `calendarDots` | `calendarRange` | yes |
| `shiftSwaps` | `swap_horiz_rounded` | `arrowsLeftRight` | `arrowLeftRight` | no |
| `payroll` | `payments_outlined` | `money` | `banknote` | yes |
| `attendanceInsights` | `insights_outlined` | `chartLineUp` | `chartLine` | no |
| `companyProfile` | `apartment_outlined` | `buildingApartment` | `building2` | yes |
| `users` | `manage_accounts_outlined` | `userGear` | `userCog` | yes |
| `setup` | `settings_outlined` | `gear` | `settings` | yes |
| `geofences` | `location_on_outlined` | `mapPin` | `mapPin` | yes |
| `notifications` | `notifications_none_rounded / notifications_rounded` | `bell` | `bell` | yes |
| `statusSuccess` | `check_circle_outline_rounded / check_circle_rounded` | `checkCircle` | `circleCheck` | yes |
| `statusWarning` | `warning_amber_rounded / warning_rounded` | `warning` | `triangleAlert` | yes |
| `statusDanger` | `cancel_outlined / cancel_rounded` | `xCircle` | `circleX` | yes |
| `statusError` | `error_outline_rounded / error_rounded` | `warningCircle` | `circleAlert` | yes |
| `statusNeutral` | `remove_rounded` | `minus` | `minus` | no |
| `statusHoliday` | `circle_outlined / circle` | `circle` | `circle` | yes |
| `add` | `add_rounded` | `plus` | `plus` | no |
| `edit` | `edit_outlined / edit_rounded` | `pencilSimple` | `pencil` | yes |
| `delete` | `delete_outline_rounded / delete_rounded` | `trash` | `trash2` | yes |
| `search` | `search_rounded` | `magnifyingGlass` | `search` | no |
| `chevronRight` | `chevron_right_rounded` | `caretRight` | `chevronRight` | no |

Name differences worth knowing: Phosphor has no slashed or "off" variants (also true of Lucide's set I used), so `search_off`, `location_off` and `money_off` from the audit still need a tone or composed widget.

## 4. Visual findings

Method: one golden test (`phase1-evidence/sources/compare_test.dart.txt`) renders all 28 icons in five columns (Material, Phosphor Regular, Fill, Duotone, Lucide 400) with identical size, colour (`#102A43`), row height and white background, at 320, 360 and 390 dp wide (device pixel ratio 2), at 20 dp and at 16 dp; plus a mock bottom bar for each provider. Screenshots are in `phase1-evidence/images/` (`sheet20_*`, `sheet16_*`, `nav_*`). Fonts were loaded from the packages' own files. Text labels render as boxes because the test font is not the app font; this does not affect the icons.

**Measured optical metrics** (`results/optical-metrics.json`): each glyph rendered black on white at 4x, mean over the 28 icons. Ink = area of dark pixels in dp²; bbox = glyph bounding box in dp; the centroid figures are the mean absolute offset of the ink centre from the cell centre.

| Size | Style | Ink dp² | Bbox w x h | Centroid dx / dy |
|---|---|---:|---|---|
| 16 dp | Material (current mix) | 51.3 | 12.2 x 11.1 | 0.18 / 0.42 |
| | Phosphor Regular | **42.4** | 12.6 x 11.4 | 0.18 / 0.38 |
| | Phosphor Fill | 102.9 | 12.8 x 11.9 | 0.20 / 0.29 |
| | Phosphor Duotone | 55.0 | 12.8 x 11.9 | 0.19 / 0.37 |
| | Lucide 400 | 58.8 | 13.5 x 12.9 | 0.21 / 0.35 |
| 20 dp | Material | 81.1 | 15.3 x 13.8 | 0.20 / 0.51 |
| | Phosphor Regular | **66.1** | 15.9 x 14.4 | 0.21 / 0.44 |
| | Phosphor Fill | 160.5 | 16.1 x 15.0 | 0.24 / 0.38 |
| | Phosphor Duotone | 85.8 | 16.1 x 15.0 | 0.24 / 0.42 |
| | Lucide 400 | 92.9 | 16.8 x 16.1 | 0.22 / 0.41 |
| 24 dp | Material | 117.8 | 18.2 x 16.4 | 0.22 / 0.61 |
| | Phosphor Regular | 96.5 | 19.0 x 17.1 | 0.23 / 0.65 |
| | Phosphor Fill | 232.2 | 19.2 x 17.9 | 0.25 / 0.61 |
| | Phosphor Duotone | 124.9 | 19.2 x 17.8 | 0.24 / 0.57 |
| | Lucide 400 | 135.4 | 19.9 x 19.0 | 0.26 / 0.48 |

What this says (measured numbers, my reading of them):
- **Visual weight.** Phosphor Regular carries about 17-19% less ink than the current Material icons at 16-20 dp, so a straight swap makes the UI look lighter. Lucide 400 carries about 15-16% *more* ink than Material, so it is the closer match in stroke feel with a heavier tail. Phosphor Fill is 2.4x the ink of Regular: it reads as a clear "selected" state, but also makes some icons blobby.
- **Alignment and baseline.** Centring is equivalent across all sets (offsets under 0.7 dp, no provider is systematically off-centre). The Material mix has the largest vertical offset at 20 dp (0.51 dp); that is the existing mix of outlined and rounded glyphs.
- **Size consistency.** Phosphor and Lucide glyphs fill about 4-8% more of the cell than Material, so at the same `size` they look slightly larger. Plan for sizes about one step smaller if swapped.
- **Legibility at 16 dp** (looking at `sheet16_*`): Phosphor Regular is legible but thin; `dotsThree` ("More") and `minus` are the weakest and look faint next to neighbours. Duotone's secondary layer (20% opacity) turns to a pale grey tint that is barely visible at 16 dp. Lucide 400 holds up best.
- **Selected vs unselected navigation** (`nav_320/360/390.png`): Phosphor Regular to Fill gives the clearest state change (outline to solid, plus colour). Material's outlined to rounded is subtler. Lucide has no Fill, so the selected state would be a heavier weight (600) plus colour, which is a weak difference (and it loads a second font).
- **Fill for non-state icons is not useful.** `plus`, `minus`, `search` and `caretRight` in Fill become boxed or triangular glyphs; Fill is only worth using for the 20 icons marked "yes" in section 3.
- **Same behaviour at 320, 360 and 390 dp**: no clipping or wrapping in any of the three widths; the five-tab bar fits in all.

## 5. APK size comparison (measured)

Method (`phase1-evidence/sources/measure.sh.txt`, `measure_extra.sh.txt`): per variant, `flutter clean`, `flutter pub get`, then `flutter build apk --release --target-platform android-arm64 --analyze-size -t <entry>`. Each app is a minimal Material app that draws the 28 icons (and their selected forms) as `const` `IconData`, so differences are attributable to icons. Baseline: the same app with only Material icons. All APK sizes are bytes of the built `app-release.apk`.

| Variant | APK bytes | Delta vs Material | Build time (clean, warm Gradle) |
|---|---:|---:|---:|
| Material baseline (55 glyphs) | 6,558,195 | n/a | 14.8 s |
| Phosphor, Regular + Fill + Duotone for all 28 | 7,195,686 | **+637,491** | 16.0 s |
| Phosphor "lean" (Regular all; Fill for 9; Duotone for 4) | 7,189,402 | **+631,207** | 14.1 s |
| Phosphor lean + unused weights force-subset | 6,565,835 | **+7,640** | 13.1 s |
| Lucide, 400 and 600 for all 28 | 8,048,859 | +1,490,664 | 15.1 s |
| Lucide lean, 400 only | 8,304,669 | +1,746,474 | 13.9 s |
| Lucide lean + `LucideIcons.forceCompileTimeTreeShaking()` | 6,565,343 | **+7,148** | 13.2 s |

Build durations are a single run each on one machine and differ by about a second, so there is **no meaningful build-time difference**; do not read more into them.

**The 150 KB target:** missed out of the box (+631 to +637 KB for Phosphor, +1.5 to +1.7 MB for Lucide) and met with the workaround (+7.6 KB and +7.1 KB). The workaround is part of the adoption cost, see below.
**Not measured:** the real app. These are 28-icon test apps, not `apps/mobile` (which uses 190 glyphs). *Estimate:* the used-glyph subsets cost roughly 0.3 KB per glyph per style uncompressed (Regular 8.7 KB for 28 icons), so 190 glyphs would add on the order of 60 KB for Regular plus a smaller Fill and Duotone share, before compression. That is an extrapolation, not a measurement; re-measure on the real app in any adoption spike. The existing app APK in `builds/` (50,021,163 bytes, fat build) is not comparable to these arm64-only builds.

## 6. Tree-shaking results (measured)

Icon font bytes inside the APK (`results/*.fonts.txt`, `results/*.treeshake.txt`):

| Font | Source size | Phosphor "full" | Phosphor lean | Phosphor lean + force |
|---|---:|---:|---:|---:|
| Regular | 488,636 | 8,724 | 8,724 | 8,724 |
| Fill | 449,252 | 6,980 | 2,420 | 2,420 |
| Duotone | 567,808 | 11,236 | 2,048 | 2,048 |
| Bold | 495,308 | **495,308 (whole)** | **495,308 (whole)** | 860 |
| Light | 536,628 | **536,628 (whole)** | **536,628 (whole)** | 904 |
| Thin | 535,152 | **535,152 (whole)** | **535,152 (whole)** | 904 |

- Flutter's icon tree-shaker **does** subset Phosphor fonts that are referenced by a `const` glyph, including Duotone (98% reductions), so the `PhosphorDuotoneIconData` subclass and its `secondary` glyph are handled correctly on 3.29.2.
- It **does not touch fonts that no glyph references**: Bold, Light and Thin (about 1.57 MB raw, about 625 KB compressed) ship whole. Phosphor declares all six fonts unconditionally (`pubspec.yaml` of the package) and there is no consumer-side switch to drop them.
- **Workaround (measured, works):** keep one `const` glyph of each unused weight reachable, for example `const [PhosphorIconsBold.house, PhosphorIconsLight.house, PhosphorIconsThin.house]` used from `main()` (`sources/phos_main_lean_forced.dart.txt`). This reduces those fonts to under 1 KB each. It is a fragile, easy-to-forget line; a test that inspects the built APK (or fails CI if fonts above a size appear) would be needed.
- Lucide has the same issue across its seven fonts and ships its own helper, `LucideIcons.forceCompileTimeTreeShaking()`, which worked (measured: all seven fonts under 7 KB). Its README documents the problem.
- The existing Material font stays tree-shaken in all variants (1,096 to 6,868 bytes). `--no-tree-shake-icons` was never used.

## 7. Accessibility findings (measured with `flutter test`, `phase1-evidence/sources/semantics_test.dart.txt`)

Semantics nodes carrying the label "Absent" when an icon is given `semanticLabel: 'Absent'`:

| Widget | Nodes |
|---|---:|
| Material `Icon` | 1 |
| `PhosphorIcon` Regular | 1 |
| `PhosphorIcon` Fill | 1 |
| **`PhosphorIcon` Duotone** | **2** |
| Duotone inside `ExcludeSemantics`, no label | 0 |
| Lucide `Icon` | 1 |

- Duotone announces the label **twice** (the widget builds two `Icon`s and passes the label to both, per `phosphor_icon.dart` in the package). Phase 0's `AppIconView` already hides decorative icons, and for labelled icons it should wrap in `ExcludeSemantics` plus one `Semantics(label:)` for any Duotone provider. That also keeps behaviour identical across providers.
- Regular, Fill and Lucide need no special handling; `matchTextDirection: true` on Phosphor glyphs mirrors arrows in RTL, which is a bonus if Arabic is ever supported.
- Colour contrast: Duotone's 20% secondary layer carries no information and must not be relied on for meaning; at 16 dp it is almost invisible (section 4). Status glyphs should stay Regular/Fill.
- Tap targets and `IconButton` tooltips are unaffected by the provider.

## 8. Architecture compatibility

Target: `AppIcon` → `AppIconSet` → `MaterialIconSet` | `PhosphorIconSet`.

- **Can it fit behind the registry?** Yes for Regular and Fill: `PhosphorIconsRegular.x` and `PhosphorIconsFill.x` are `const` `IconData` subclasses (measured: they build in `const` lists and tree-shake), so `PhosphorIconSet.resolve` can be the same exhaustive `switch` as `MaterialIconSet.resolve`. Phase 0's `NavEntry`, `const` tables and `appIcon.data()` keep working. App code never imports Phosphor.
- **Duotone does not fit `IconData -> Icon`.** A duotone glyph draws correctly only through `PhosphorIcon`, which stacks two layers. A plain `Icon(PhosphorIconsDuotone.x)` draws just the primary layer. So `AppIconSet` would need a second method, e.g. `Widget build(AppIcon, style, size, color, label)`, and `AppIconView` must use it. APIs that take only `IconData` (`IconBadge`, `StateMessage`, `NavigationDestination` as built today) would silently lose the second tone. This is a small but real change to the Phase 0 interface; the semantic API (`AppIcon`, sizes, styles) is unchanged.
- **Style selection.** `AppIconStyle.fill` maps to Phosphor Fill, but only 20 of 28 icons have a useful Fill (section 3). The set must define the fallback explicitly (Regular), as `MaterialIconSet` already does. `duotone` is for 32 dp and above only.
- **Missing glyphs.** The exhaustive `switch` already makes an unmapped `AppIcon` a compile error. Three concepts have no slashed form; they need a design decision, not a registry feature.
- **Testing.** The existing tests (enum coverage, no shared glyphs per concept, guard against new raw `Icons.*`) transfer. Add: every `AppIcon` x style resolves in the new set; a build-size check that no icon font is bundled whole (otherwise the +630 KB regression returns silently); the semantics-node count test above. Existing widget tests that use `find.byIcon(Icons.x)` and the 76 golden PNGs would need regenerating per migrated screen.
- **Provider replacement.** Because Phase 0 keeps all glyph choices in `material_set.dart`, swapping to Phosphor or Lucide is one new file plus the `appIconSet` constant, provided `AppIconView` gains the widget-builder method first. Moving between Phosphor, Lucide and a future fork is then equally cheap, which also limits the cost of a wrong choice.

## 9. Material vs Phosphor vs Lucide

| | Material (today) | Phosphor 2.1.0 | Lucide 4.0.5 |
|---|---|---|---|
| Extra dependency | none | yes | yes |
| Official upstream package | yes (Flutter) | yes, but stale | no, third party |
| Works with newer Flutter | yes | **no (documented)** | likely (plain `IconData`) |
| Selected-state style | outlined to rounded variants (inconsistent) | **Regular to Fill, clear** | weight only (weak) |
| Hero/empty-state style | none | Duotone (needs widget) | none |
| Weight vs today (16-20 dp) | baseline | about 18% lighter | about 15% heavier |
| Matches web (`lucide-react`) | no | no | **yes** |
| Size out of the box | n/a | +631 KB | +1.5 to +1.7 MB |
| Size with workaround (28-icon app, measured) | n/a | +7.6 KB | +7.1 KB |
| Workaround provided by package | n/a | no | **yes** |
| Semantics | 1 node | 1 node; **Duotone 2** | 1 node |
| Coverage of the 190 audit glyphs | complete | high, but no "off" variants | high, no "off" variants |

## 10. Risks and unresolved questions

1. **Flutter upgrade blocker (high).** `phosphor_flutter` 2.1.0 will not compile on Flutter 3.43+ (documented, not reproduced). The app is pinned to 3.29.2 today; adopting Phosphor would make a Flutter upgrade impossible until an upstream or fork fix lands.
2. **Silent size regression (high, mitigable).** +630 KB if the unused-weight workaround is dropped or forgotten.
3. **Single-maintainer third-party package (Lucide, medium).** Fast-moving (5 releases in 2 months), not the Lucide team.
4. **Visual weight change (medium).** Phosphor Regular is lighter; icons at 16 dp may need Bold or a size bump, which is a design review item.
5. **Glyph size.** Both libraries fill more of the cell than Material.
6. **Duotone semantics and API shape (medium).** Needs the widget-based interface and the double-announcement guard.
7. **Untested here:** compile on Flutter 3.43+ for either package; the real app's size; iOS builds (Android arm64 only); behaviour in Flutter web/RTL; the third-party Phosphor forks. `lucide_icons_flutter`'s correctness on 3.43+ is inferred from its source.
8. **Open decision:** whether visual parity with the web app (Lucide) matters more than Phosphor's Fill and Duotone styles. That is a product/design choice, not a technical one.

## 11. Evidence

All in `docs/audits/mobile-icon-system/phase1-evidence/`:
- `results/*.meta` (APK bytes and build seconds), `*.fonts.txt` (every font in each APK), `*.treeshake.txt` (Flutter's tree-shake lines), `optical-metrics.json`.
- `images/sheet20_*`, `sheet16_*`, `nav_*` at 320/360/390 dp.
- `sources/`: the generator and measurement scripts and test sources, stored as `.txt` so nothing in the repo analyses or runs them. To reproduce: create four Flutter projects (`base`, `phos`, `lucide`, `cmp`), add `phosphor_flutter: 2.1.0` / `lucide_icons_flutter: 4.0.5` as dependencies, run `gen.py`, then `measure.sh`, `measure_extra.sh` and the tests. APKs were not copied.
- Package facts: `https://pub.dev/api/packages/phosphor_flutter` and `/score`, `https://pub.dev/api/packages/lucide_icons_flutter` and `/score`, [Flutter breaking change](https://docs.flutter.dev/release/breaking-changes/icondata-class-marked-final), the GitHub API for `phosphor-icons/phosphor-flutter` (checked 2026-12-20).
