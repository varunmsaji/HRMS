# Shift Phase 1 — Release Readiness (27 Nov 2026)

Companion to `SHIFT_PHASE_1_FINAL_VERIFICATION.md`. Phase 1 = RW-01, SL-01, RW-06. Nothing is committed.

## Verdict: NOT READY – REMEDIATION REQUIRED

The functional work is sound, but one CI gate will fail as the change set stands, and RW-01 introduced a
per-employee query cost that should be fixed before it ships. Both are small, contained changes.

## Finding status

| Finding | Status | Basis |
|---|---|---|
| RW-01 default shifts in coverage, schedule, swaps | PARTIAL | Correct against the engine for default-shift people; N+1 cost; plain roster rows on off days disagree with the engine |
| SL-01 draft concurrency | PASS | Existing and extra races, including a forced edit-in-flight ordering |
| RW-06 labels, copy, night-shift hint | PARTIAL | Web done and built; mobile not done |

## Blockers (must be fixed before merging to `main`)

1. **Regenerate and commit the mobile contract fixtures.** CI step "Mobile contract fixtures match the API
   schemas" fails today: `organisation.ShiftRead.{full,sparse}.json` and
   `organisation.ShiftSetupRead.{full,sparse}.json` differ.
2. **Remove the per-employee query cost in the weekly schedule and swap candidates** (13 statements at
   HEAD, about 32 + 8 × employees now). Resolve the work calendar once per distinct
   (scope, branch, department, shift) group instead of per employee, then re-measure.

## Should fix, or accept as a documented limitation

3. A plain roster row on a holiday or weekly off is shown as working; the engine treats it as not
   expected unless the row has the holiday-working override or the shift operates on that day. Either
   count such rows as working only with the override or flag them in the UI. Pre-existing at HEAD.
4. Make swap creation and approval use the same calendar rule as swap candidates.
5. Mobile RW-06 (picker label, night-shift hint) and the Flutter checks.

## Evidence summary

- CI-equivalent integration + security run: 2,797 passed after correcting the test database's grants
  (9 initial failures were my provisioning order, not code); 81 skipped; 1 xfailed.
- Runtime-role and tenant-isolation tests: 54 + 32 passed on a database provisioned like CI.
- Ruff, ruff-format, mypy and import-linter clean; web vitest and `next build` pass.
- Weekly-schedule 8.0 → 62.0 assertion is correct (6 × 9 + 8).

## Not verified here

- The CI `migrations` job (sandbox Postgres; no migration was added in this change).
- Mobile `flutter analyze` / `flutter test` (Flutter not installed), and any browser or device click-through.
- The runtime-role privilege state was set by hand on a throwaway clone; confirm in the real pipeline.
- Performance beyond 5 employees (seat limit); the 1,000-employee figures are extrapolated.

## Release gate reminder

Per `AGENTS.md`, merging to `main` does not deploy. After remediation, the user should click through
the shifts page, the assignment and roster dropdowns, and the weekly coverage page before releasing.

**Stopped after verification, as instructed. Phase 2 not started.**
