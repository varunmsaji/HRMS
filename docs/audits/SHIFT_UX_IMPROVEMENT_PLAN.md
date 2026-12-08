# Shift — Improvement Plan (27 Nov 2026)

Plan only; nothing implemented. Every item below traces to a finding in `SHIFT_REAL_WORLD_USAGE_AUDIT.md`. Items marked *owner decision* need an answer first. Anything not listed (department rules, rotation patterns, import, auto-assignment, monthly grace allowance) is deliberately **not** proposed.

## 1. Problems and workflow changes

### P1 — Make the schedule screens tell the truth (RW-01)  · High
- **Before:** admin assigns shifts on employee pages, opens Shift Rosters → Coverage, sees "No one is rostered for this week"; employees on a default shift cannot be offered as swap candidates.
- **After:** coverage, weekly schedule and swap candidates use the same "roster else assignment" resolution the attendance engine uses; people on a default shift appear on their shift's row.
- **Impact:** backend only (`schedule_service.py` queries; reuse `work_schedule.py`). No schema, no client change beyond the existing screens.
- **Risk:** the weekly query grows (one join on assignments); check at ~1,000 employees. Backward compatible.
- **Acceptance:** a company with default assignments only and no roster rows sees each employee under their shift on every working day; coverage totals equal the count of employees with a shift; a default-shift employee gets swap candidates; an existing roster row still overrides the default; a week-off row removes the person from that day.

### P2 — Show impact where decisions are made (RW-03, SL-08 preview, SL-05 counts) · Medium
- **Before:** list shows name and "Published schedule"; publish and deactivate dialogs show dates or generic text.
- **After:** list shows type and timing (e.g. "Fixed 14:00–22:00") and "N employees"; detail page shows the same plus a link to the employees; publish dialog adds "N employees use this shift; days from <date> will be recalculated"; deactivate dialog adds future roster rows and pending swaps.
- **Impact:** small read-only API addition (counts; the deletion-check already computes assignments and roster counts) and three web components; mobile mirrors the dialogs.
- **Risk:** low; read-only. **Dependency:** none. SL-05's block-or-warn choice needs *owner decision D-L2*.
- **Acceptance:** counts match the database for a seeded company; a publish dialog for a backdated date states that open-period days will be recalculated.

### P3 — Stop silent overwrites of breaks (SL-01) · High, small
- **Before:** two admins saving breaks on one draft both succeed; last wins; publish may freeze unvalidated breaks.
- **After:** any change to a draft, including breaks and duty blocks, checks and bumps `version` (409 with current copy on conflict); publish locks the draft row before reading children.
- **Impact:** backend, `organisation/service.py`; web and mobile already handle the 409. No migration.
- **Acceptance:** the criteria listed under SL-01 in the 17 Nov audit §26.

### P4 — One bulk operation for assignment and temporary cover (RW-04, SL-06) · Medium, conditional
- **Before:** one employee per visit; client loops for copy-day and publish-all can leave a draft that blocks retries.
- **After:** a server endpoint "set shift for selected employees from date D (optionally to date E)" applying the existing per-employee rules in one transaction, returning per-employee failures; a multi-select action on the employee list; the roster "copy day / publish all" use the same endpoint.
- **Impact:** backend endpoint plus two web and mobile entry points; no schema change.
- **Risk:** medium (concurrency tokens per employee; must stay all-or-nothing or report precisely). Do not add department, designation or rotation rules.
- **Dependency:** P1 first, so the result is visible. **Condition:** schedule when a customer above ~50 employees is expected.
- **Acceptance:** 40 employees changed in one action; one failing employee reports the reason without partial writes; no drafts remain after a failure.

### P5 — Tell employees (RW-05, SL-11) · Medium
- **Before:** a roster publish or default-shift change is invisible; no "next shift".
- **After:** the employee gets one notification when a roster row for them is published or changed or their default shift changes, saying the new shift and date (reuse the swap notification pattern, savepoint-isolated so a failure cannot undo the write); optionally a "Next shift" line on the profile card and mobile home from data already loaded.
- **Impact:** backend notification type and call sites (assignment create, roster publish, roster edit); optional small UI.
- **Decision D-L5** (already open) - approve before building.
- **Acceptance:** each change type sends exactly one notice; a notification failure does not roll back the shift change; bulk P4 sends one notice per employee, not per date.

### P6 — Dead or misleading settings (RW-02, RW-06) · Low-Medium
- `min_staff`: *owner decision* — either add a "Minimum staff per day" field to the shift form and schema, or remove the "short-staffed" explanation and indicators until wanted.
- Change the Shifts header from "timings, breaks, and grace periods" to "timings and breaks"; add timings to the assignment dropdown label; one sentence under the "Night shift" checkbox.
- **Impact:** copy and one optional field. **Acceptance:** no screen describes a setting that cannot be set.

### P7 — Integrity hardening already specified (SL-02..SL-14)
Follow the 17 Nov plan §25 unchanged: SL-04 and SL-03 first (each has a migration, so the owner merges), SL-02 and SL-05 after decisions D-L1 and D-L2, SL-09, SL-10, SL-12 opportunistically. Not repeated here.

## 2. Phases

| Phase | Items | Why this order |
|---|---|---|
| 1 | P3, P1, P6 copy | Removes the only High defects and the misleading screens; small |
| 2 | P2, P5 (after D-L5), SL-04, SL-03 | Makes changes visible and safe |
| 3 | P4, SL-02, SL-05 (after D-L1, D-L2) | Efficiency, once customer size justifies |
| Never unless asked | Department rules, rotations, import | No finding supports them |

## 3. Owner decisions needed
D-L1 (employment on roster date), D-L2 (deactivate with future rosters), D-L5 (notify employees), and `min_staff` keep-or-remove. D-L3, D-L4, D-L7 can wait.

## 4. Release gate
All items are code and merge to `test` then via PR. Any migration (SL-03, SL-04) touches `apps/api/alembic/`, which a person must merge. Nothing here deploys; the owner tries the screens before release.
