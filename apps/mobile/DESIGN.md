# Krewoxa Mobile — DESIGN.md

The look the Flutter app has today. Give this file to a design or coding agent so new screens keep the
same colours, type and shapes. Source of truth in code: `lib/core/theme/app_theme.dart`,
`app_colors.dart`, `employee_tokens.dart`, `lib/core/widgets/dashboard_kit.dart`. Web twin:
`apps/web/src/app/globals.css`.

## Rules for the agent

- Keep this palette, font and radii. Do not invent new colours, gradients or shadows.
- Light theme only for the employer screens (dark exists in `AppTheme.dark`; do not design for it).
- Cards are flat: white, 1px border, no shadow. Hierarchy comes from spacing, weight and the grey scale.
- Never show made-up numbers. Every figure comes from the API; a block the viewer can't read is left out.
- Do not change the employee screens or their goldens (`test/theme_isolation_test.dart` guards this).
- Mobile is 360-412 dp wide. Body text is never below 11 sp. Tap targets are at least 48 dp.

## Brand

- Name: Krewoxa. Logo: a "K" mark (blue-to-cyan gradient) plus a wordmark.
- Assets in `assets/brand/`: `krewoxa-mark.png`, `krewoxa-mark-on-dark.png`, `krewoxa-app-icon.png`,
  `krewoxa-wordmark.png`, `krewoxa-wordmark-white.png`, `krewoxa-wordmark-tagline.png`.
  Use these files; never redraw the logo.
- Wordmark on a dark/navy surface: use `krewoxa-wordmark-white.png`.
- Inside the app the company's own logo (or its initials) is shown in `CompanyBadge`, not the Krewoxa mark.

## Colour

### Brand and action

| Token | Hex | Use |
|---|---|---|
| Primary action (`action`) | `#2563EB` | Buttons, links, selected tab, today's bar, focus ring |
| Action pressed | `#1D4ED8` | Pressed state |
| Action subtle | `#EFF6FF` | Selected chip / soft highlight background |
| Material primary | `#004AC6` | `colorScheme.primary` (filled buttons, nav selection) |
| Primary container | `#2563EB` | Same blue as the action colour |
| Brand navy | `#102A43` | Ink on employee screens, auth hero surfaces |
| Dash navy | `#0B1D4D` | Initials on the company badge |
| Brand cyan | `#00C2FF` | Logo gradient end only |

### Surfaces and lines

| Token | Hex | Use |
|---|---|---|
| Canvas (`canvas`) | `#F6F6F8` | Screen background |
| Sheet (`sheet`) | `#FFFFFF` | Cards, panels, bars, sheets |
| Inset | `#F7F8FA` | Wells inside a card |
| Line | `#E4E7EB` | Card borders, dividers |
| Line strong | `#CBD2D9` | Outlined buttons, input borders |
| Dashboard header border | `#E2E8F0` | Bottom edge of the white header |
| Bar track | `#E2E8F0` | Empty part of a progress bar |

### Text

| Token | Hex | Use |
|---|---|---|
| Ink | `#102A43` | Body text on employee theme |
| Ink (dashboard) | `#0F172A` | Titles and big numbers on dashboard panels |
| Ink secondary | `#52606D` | Supporting text |
| Slate | `#64748B` | Labels, captions, hints on dashboard tiles |
| Slate light | `#94A3B8` | Detail lines, icons, non-essential hints |

### Status (fill / text-on-subtle / subtle background)

| Meaning | Fill | Text | Subtle bg |
|---|---|---|---|
| Success / present | `#16A34A` | `#15803D` | `#F0FDF4` |
| Warning / pending | `#F59E0B` | `#B45309` | `#FFFBEB` |
| Danger / absent | `#EF4444` | `#B91C1C` | `#FEE2E2` |
| Info | `#0EA5E9` | `#0369A1` | `#E0F2FE` |
| On leave | `#8B5CF6` | `#6D28D9` | `#F5F3FF` |
| Holiday | `#64748B` | `#475569` | `#F1F5F9` |
| Half day | `#F59E0B` | `#B45309` | `#FFFBEB` |
| Work from home | `#0D9488` | `#0F766E` | `#F0FDFA` |

Use the **text** shade for words on a subtle background; the raw fill fails contrast for text.

### Chart and tile accents (employer dashboard)

- Attendance donut: Present `#16A34A`, Half day `#84CC16`, On leave `#8B5CF6`, Absent `#EF4444`,
  WFH `#0D9488`, On duty `#0EA5E9`, Others `#94A3B8`.
- Leave-type donut, in order: `#1668E3`, `#16A34A`, `#F59E0B`, `#8B5CF6`, `#0EA5E9`, `#64748B`.
- Weekly bars: today `#2563EB`, other days `#BFDBFE`.
- Stat tile accents: Present `#16A34A`, Absent `#DC2626`, On leave `#8B5CF6`, Pending `#D97706`.
- Quick-action icon tiles: Employees `#2563EB`, Onboarding `#0D9488`, Attendance `#16A34A`,
  Balances `#8B5CF6`, Payroll `#F59E0B`, Rosters `#0EA5E9`, Corrections `#EF4444`, Company `#64748B`.
  Each sits on its own colour at 10% opacity.

## Typography

- Font: **Inter** (Google Fonts). Tabular figures on for numbers.
- Employee/employer scale (px / line height / weight):

| Style | Size / line | Weight |
|---|---|---|
| Headline large | 28 / 34 | 600 |
| Headline medium | 22 / 28 | 600 |
| Headline small, title large | 18 / 24 | 600 |
| Title medium | 16 / 22 | 600 |
| Title small, label large | 14 / 20 | 600 |
| Body large | 16 / 22 | 400 |
| Body medium | 14 / 20 | 400 |
| Body small (secondary colour) | 13 / 18 | 400 |
| Label medium | 13 / 18 | 600, +0.4 tracking |
| Label small | 12 / 16 | 500 |

- Dashboard exceptions: section title 18 / 700; tile hint 11; chart axis labels 10.
- App bar title: 20 / 700, -0.3 tracking, colour `#0F172A`.

## Shape and spacing

- Radii: control (buttons, inputs) 8-12, surface (cards) 10-16, sheet top 16-28, dialog 24, pill 999.
  Stat tiles use 8. Quick-action icon tiles use 14.
- Page padding 16. Gap between panels 16. Card padding 16.
- Buttons are 48-50 tall, full width in forms, label weight 600.
- Inputs: white fill, 1px line-strong border, 1.75px primary border on focus, 14 vertical padding.
- Elevation: none on cards and bars. App bar gets a hairline shadow (`#14000000`) only when scrolled.
- Page transitions: fade-forward on Android.

## Components

- **Header (`DashHeader`)**: white bar, 1px bottom border `#E2E8F0`, company badge left (36 dp), title 18/700
  in `#0F172A`, notification bell right. Dark status-bar icons.
- **Stat tile (`StatTile`)**: white, 8 radius, 1px line border. Icon in accent colour, label 13 slate, value
  `headlineSmall` 700 `#0F172A`, optional hint 11 slate (max 2 lines). Tiles sit in a two-column grid.
- **Panel (`DashPanel`)**: white card with a title, an optional caption, an optional "View all" text action
  on the right, then the content.
- **List row (`DashListRow`)**: leading icon, title, caption, chevron when tappable.
- **Charts**: donut with the total in the centre and a legend; weekly bars; thin horizontal progress bars
  (8 high, 4 radius).
- **Segmented switch**: Material `SegmentedButton`, no selected tick.
- **Navigation bar**: 68 high, white, pill indicator in primary at 10%, selected label 11.5 / 700 in primary.
- **Chips**: stadium shape, white, 1px line border, selected = primary at 12%.
- **Bottom sheet**: drag handle, 28 top radius. **Dialog**: 24 radius. **Snackbar**: floating, inverse surface.
- **Empty / error states (`StateMessage`)**: icon, title, one-line message, optional action button.
  Errors say what failed and offer "Try again".

## Material colour scheme (light, as built)

primary `#004AC6` · onPrimary `#FFFFFF` · primaryContainer `#2563EB` · secondary `#505F76` ·
secondaryContainer `#D0E1FB` · tertiary `#0EA5E9` · error `#EF4444` · surface `#FAF8FF` ·
onSurface `#191B23` · onSurfaceVariant `#434655` · outline `#CBD5E1` · outlineVariant `#C3C6D7` ·
surfaceContainerLowest `#FFFFFF` · surfaceContainerLow `#F3F3FE` · surfaceContainer `#EDEDF9` ·
surfaceContainerHigh `#E7E7F3` · surfaceContainerHighest `#E1E2ED`.

The employee/employer surface overrides surface to `#FFFFFF`, canvas to `#F6F6F8`, outline to `#CBD2D9`,
outlineVariant to `#E4E7EB`.

## Screens an agent must cover (employer)

Dashboard, Approvals inbox, Employees (list and detail), Team attendance, Leave requests, Attendance
corrections, Overtime, Leave balances, Onboarding cases, Shift rosters and board, Payroll (pay runs, salary
structures), Company profile, Company setup, Users and access, Departments / Branches / Designations /
Grades / Leave types / Shifts / Holiday calendars (all the shared list-and-form scaffold), Geofences,
Attendance periods, Policy assignments, Notifications, More menu, Sign in.
