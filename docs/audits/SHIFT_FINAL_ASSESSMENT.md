# Shift Module — Final Assessment (27 Nov 2026)

Read-only audit; evidence in `SHIFT_REAL_WORLD_USAGE_AUDIT.md`, `SHIFT_REAL_WORLD_SCENARIO_MATRIX.md`, plan in `SHIFT_UX_IMPROVEMENT_PLAN.md`. I did not click through the web app or run mobile. Web shift tests pass (91); API results rely on the 17 Nov executed audit, with no relevant code change since.

**Conclusion: the module is fundamentally sound and needs a few specific fixes, not a rework.**

1. **Ready for real organisational use?** Yes for a company with one or two administrators that assigns shifts through employee assignments. Not yet for several administrators editing at once (SL-01), or for heavy self-service swapping (SL-04).
2. **Can HR configure and manage shifts efficiently?** Configuring: yes (templates, one-step create and publish, automatic overnight). Managing: partly. The list shows no timings or headcount, there is no "who is on this shift", and changing many employees means one visit each.
3. **Can employees understand their schedule?** They can see their current shift and today's times. They cannot see an upcoming shift or change, and are not notified of one.
4. **Are changes and reassignments handled safely?** Mostly yes. Effective dates, future dating, splitting around a scheduled future row, closed-period refusal, overlap prevention and stale-write detection work. Gaps: breaks-only draft saves bypass the concurrency check; deactivation ignores future rosters; no impact preview.
5. **Are historical records protected?** Yes. Published versions are immutable, each day stores its version, closed periods refuse changes. The remaining exposure is an *open* past month, which recalculates silently if a version is backdated into it.
6. **Are integrations reliable?** Attendance, overtime and payroll: yes (payroll has no shift link and is protected by locked periods). Leave: one-directional by a pending policy decision, not a defect. Notifications: swaps only.
7. **Genuine blockers:** none that corrupt pay. The two High items are SL-01 (silent overwrite of breaks, permanent once published) and RW-01 (Coverage and swap candidates ignore default-assignment shifts, so the main Shift Rosters screen looks empty for a typical company).
8. **Worth implementing:** P3 (SL-01), P1 (RW-01), impact counts on list, publish and deactivate (RW-03), notify employees (RW-05, needs decision), the `min_staff` keep-or-remove decision (RW-02), SL-04 and SL-03. A bulk endpoint (RW-04) only when a larger customer is expected.
9. **Leave unchanged:** the version/assignment/roster model; immutable published versions; shift identity separate from schedule; roster-over-default precedence; owner-start-date attribution for overnight; grace on the attendance policy; the one-step create dialog and its templates; the audit trail; tenant isolation. Do not add department rules, rotation patterns or import without a customer need.

**Counts:** 6 new findings (1 High, 4 Medium, 1 Low) and 14 earlier findings re-checked as still open; 25 scenarios traced: 12 pass, 6 partial, 6 fail, 1 policy gap.
