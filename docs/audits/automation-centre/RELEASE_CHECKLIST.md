# Automation Centre Phase 1: release checklist

Covers PR #81 (`test` → `main`, head `ec340fd`). Companion to the audit in `EXECUTION_SEQUENCE.md`. Tick boxes as they are done; nothing here has been deployed.

**Verdict: ready after specific fixes.** No merge blocker was found. Release blockers for staging and production are listed separately below.

**Update after remediation (2026-11-30):** D1 to D4 and D6 are fixed and committed to the PR branch with the owner's approval, and D5 is documented (section G). CI must be green at the new PR head before anyone merges.

## A. Merge prerequisites (PR #81)

- [x] CI green at head `ec340fd` (six jobs, run 46347302614).
- [x] One Alembic head `20261126090000`; chain `20261124090000` → `…25090000` → `…26090000`.
- [x] `organisation/service.py` change in the PR is Automation-only; shift edits are uncommitted and not in the PR.
- [x] No existing RLS policy, grant or permission altered.
- [x] PR #81 retitled `feat(hrms): introduce configurable Automation Centre` (D6). The body still describes push and parity work; add the Automation Centre and the three migrations if wanted.
- [x] D1-D4 remediation committed to the PR branch, shift work kept out. CI on `d01a9ef`: all six checks passed (details in `EXECUTION_SEQUENCE.md`, "Result of the remediation commit"); the PR is 453 files, including earlier committed shift and roster work that is not part of this change. The auto-merge guard already stops this PR (migrations), so a person merges.
- [ ] A person merges it manually: the auto-merge workflow refuses PRs that touch `apps/api/alembic/`.
- [ ] Optional before merge: add a migration test for the downgrade and backfill of `20261126090000` (still a gap).

## B. Migration approval

- [ ] Reviewer reads `20261126090000_automation_centre.py`: three tables, FORCE RLS, composite FKs, narrowed grants (no DELETE on rules), two permissions, additive backfill.
- [ ] Reviewer accepts the downgrade: drops the three tables and **deletes both permissions and every role grant of them, including grants to custom roles**; rule configuration and run history are lost. Notifications already sent are normal rows and stay.
- [ ] Take a database backup before the production `alembic upgrade head` (additive, but it also carries two other revisions).
- [ ] `lock_timeout = 5s` is set; run in a low-traffic window.

## C. Staging tests (none of these have run)

- [ ] Fresh upgrade and `downgrade -1` / upgrade on a staging clone (done once locally on a scratch DB; repeat on a copy of real data).
- [ ] Two Celery Beat/worker processes against the same Redis and Postgres: exactly one notification per subject; second Beat is a no-op.
- [ ] Kill a worker mid-sweep; confirm recovery after the 20-minute lease.
- [ ] Real `PUSH_PROVIDER=fcm` with test credentials: an automation notification reaches a test phone; with `disabled`, nothing is queued.
- [ ] Mobile: tap each of the four notification types (in-app and push). **`PROBATION_ENDING` is expected to fail until D1 is fixed.**
- [ ] Playwright (or manual scripted) walkthrough: admin sets up, previews, enables, disables, retries; HR sees view-only with no buttons; branch-limited HR sees counts only. Add an automation spec to `apps/web/e2e`.
- [ ] Partial failure: force one subject to fail, confirm retry notifies only that person and the "needs attention" banner clears.
- [ ] Dry run: confirm no `notification` or `automation_*` row is written.
- [ ] Company timezone: a company in a non-IST zone runs at its local time; an invalid timezone shows "Needs attention" with the reason on the rule card, one History row per day, and sends nothing (D4).
- [ ] HR logins in a browser: company-wide HR sees status badges only; branch-limited HR and a branch manager see settings only; none sees History, Preview or totals; direct API calls to history, preview and retry return 403.
- [ ] Android: tap the probation-ending notification and its push; the employee list opens.
- [ ] Existing Beat jobs (attendance, leave, digests, email outbox, job-health heartbeat) still fire on schedule.
- [ ] Retention: age a row past 180 days in staging, run `automation.run_retention`, confirm only that company's old rows are removed.

## D. Production deployment dependencies

- [ ] Migrations `20261124090000`, `20261125090000`, `20261126090000` applied together, before the new API and worker code starts.
- [ ] Worker **and** Beat both restarted on the new image, so `automation.run_due` (every 15 min) and `automation.run_retention` (03:45) are registered. A running Beat will not pick up the new schedule until restarted.
- [ ] Web release includes `/app/automation`; mobile release is independent (no Automation screen on mobile).
- [ ] Push (`PUSH_PROVIDER`, Firebase credentials) stays `disabled` unless separately approved; it is not required for Automation.
- [x] D3 implemented and approved: three visibility tiers (see `EXECUTION_SEQUENCE.md`). Company-wide HR (no branch assignment) see last-run status only; branch-limited HR and branch managers see rule settings only; nobody below the company administrator sees history, previews, counts or people. Check which tier each real HR user falls into before go-live.
- [x] D1 fixed and committed (probation reminders open the employee list on mobile); confirm on a real Android device in staging before enabling "Probation ending".
- [ ] Confirm each company's `timezone` is correct before enabling a rule.

## E. Rollback

| Layer | Action | Effect |
|---|---|---|
| One rule | Disable it in the UI/API (`/rules/{code}/disable`) | Stops that rule at the next tick; history kept. Preferred first response. |
| Whole feature | Remove the `automation-run-due` Beat entry (or stop Beat) and redeploy | No new runs; data stays; web page still works read-only. There is no global kill switch by decision. |
| Code | Redeploy the previous image | Safe: the new tables are unused by older code. |
| Schema | `alembic downgrade 20261125090000` | Drops the tables and both permissions with all grants; irreversible loss of rule config and history. Last resort. |
| Notifications already sent | Cannot be recalled; users may mark them read | They are normal in-app rows. |

## F. Known limitations

- In-app notification only; no email, no employment-impacting action; four fixed templates; no custom rules (Phase 2 not started).
- Run time can be up to 15 minutes late; once per rule per business date.
- Three crashed attempts lose that day's sweep for that rule (it runs again the next day).
- A rule matching many people is delivered over several scheduler ticks (no cap that fails the check); its history shows "In progress" until done. The time budget (600 s), page size (500) and single-pass limit (10,000, repeated absence only) are provisional and have not been measured outside a development machine.
- Push is best-effort and at-most-once; the in-app notification is the record.
- Run visibility is tiered: company administrator full; company-wide HR (no branch assignment) last-run status only; branch-limited HR and branch managers rule settings only. No branch-scoped figures exist (runs are not attributed to a branch). "Company-wide HR" means no `user_branch_access` rows.
- An invalid timezone is shown as a `SKIPPED` marker dated with the UTC day it was noticed (approved). The API flags it (`date_is_utc_detection`) and the screen labels it "Noticed ... (UTC)"; it is never shown as a business date.
- Suspended companies are not purged by retention.
- Automation notifications deep-link to web paths; mobile maps employee paths to the employee list (no detail screen exists) and other unknown paths to the notifications list.
- No automated test for the migration's downgrade or backfill (D5); no automation Playwright coverage.

## G. Audit findings and their status

| ID | Status | Detail |
|---|---|---|
| D1 mobile route | Fixed and committed | Employee paths open `/app/employees`; unit and router tests pass; not run on a device |
| D2 dev seed | Fixed and committed | Admin gets VIEW and MANAGE; no other role; idempotent; tested |
| D3 visibility | Fixed and approved | Three tiers (full / status / none); 403 identical for every probe on history, preview and retry; zero is never disclosed |
| D4 silent timezone skip | Fixed and approved | One `SKIPPED` marker per rule per UTC day, labelled as UTC detection time; never a success; no UTC fallback |
| D5 granularity | Documented | Once per rule per business date, unchanged; independence verified by new tests |
| D6 PR title | Done | Retitled |
| Migration downgrade/backfill test, Playwright, real Beat and FCM | Still open | Staging section C |
