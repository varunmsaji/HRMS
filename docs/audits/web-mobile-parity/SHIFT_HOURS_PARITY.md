# Shift hours in pick-lists

Audit date: 29 Nov 2026. No code was changed. The working tree was not staged, committed, or reset.

## Status

> **Updated 7 Dec 2026.** The work below is now committed: API fields in `074cf1f`, web label and pick-list changes in `620d1e6`, mobile contract fixtures in `1e26ec7`. It is on `origin/test`, not on `main`. Mobile has the fixtures but no label code. Whether the running API the phone uses returns the fields is unverified. The text that follows is the 29 Nov description.

**Not released.** Branch `test` at `2cc4790` does not contain this behaviour. It is uncommitted local work.

Tracked modifications (not committed):

- `apps/api/src/hrms/modules/organisation/schemas.py` — `ShiftRead` gains `current_shift_type`, `current_start_time`, `current_end_time`, `current_window_start`, `current_window_end`. `shift_to_read` fills them from the open published `ShiftVersion`.
- `apps/api/src/hrms/modules/organisation/service.py` — list and get shift pass that version into the mapper. The same diff also changes draft save and publish locking (`for_update`, stale `version` check). That locking is a separate fix. Mobile labels do not depend on it, but it will ship in the same files if the working tree is committed as one change.
- `apps/web/src/lib/shift/types.ts` — matching optional fields.
- `apps/web/src/components/employee/assignment-form.tsx` and `apps/web/src/components/shift-roster/roster-entry-dialog.tsx` — options use `shiftOptionLabel`.
- `apps/web/src/app/app/shifts/page.tsx` and `apps/web/src/components/shift/shift-version-form.tsx` — small edits in the same working tree. Read them before any commit so a label change is not mixed with an unrelated form change by accident.

Untracked, part of the same work:

- `apps/web/src/lib/shift/label.ts`
- `apps/web/src/lib/shift/label.test.ts`
- `apps/web/src/components/employee/assignment-form.test.tsx`
- `apps/api/tests/integration/modules/organisation/test_shift_draft_concurrency.py`

`label.ts` formats:

- Fixed shift with both times: `Name (CODE) · 14:00–22:00` (first five characters of the time string).
- Flexible with both window ends: `Name · starts 08:00–11:00`.
- `current_version_id === null`: `Name · no published schedule`.
- Otherwise the name (and code) only. The comment says the "no published schedule" sentence is used only when the API actually sent version information.

Times are the shift definition's clock times (`_format_time` on the version), not "now" in a timezone. An overnight fixed shift is still `22:00–06:00`. The helper does not swap the ends and does not append "next day". `is_cross_midnight` is not on these pick-list fields.

Mobile today shows the shift name (and sometimes the code) from its own label helpers, for example `roster_form.dart` and the assignment choice field `shift_id`. It has no `current_start_time` model field. **UNVERIFIED:** every shift dropdown in `apps/mobile/lib` was not opened one by one. Implementation must grep for shift choice labels (`shiftNames`, `FieldKind.choice` with `choiceKey: 'shifts'`) and use one formatter.

## Do not start the phone change yet

The released `GET /v1/shifts` response does not include these fields. A phone build that expects them will show names only, which is today's behaviour, until the API is deployed. Building the formatter early is safe only if missing fields fall back to the name. Wiring it before the API is deployed does not close the gap.

The draft-concurrency changes in `service.py` must not be reverted or rewritten while this audit sits in the tree. Leave that diff untouched.

## Plan, after the API is on `test` and deployed to the environment the phone uses

1. Confirm `ShiftRead` in the running API includes the five fields for a published fixed shift, a published flexible shift, and a shift with only a draft (`current_version_id` null, times null).
2. Port `shiftOptionLabel` and `shiftHoursLabel` into Dart with the same tests as `label.test.ts`. Do not parse times into `DateTime`. Do not apply the company timezone. Do not infer overnight by comparing start and end.
3. Use that string everywhere a shift is chosen or shown as an option: employee assignment, roster entry, and any other `shifts` choice source.
4. Leave create and update payloads unchanged. The new fields are read-only. Sending them back would be a client bug.

## Files, when approved and unblocked

- New `apps/mobile/lib/features/organisation/domain/shift_label.dart` (or next to the existing shift resource)
- Shift JSON model used by assignment and roster pickers
- Widget or unit tests copied from `label.test.ts`
- No second time calculation

## Effort

About 1 engineer-day after the API is released. Blocked until then. Effort does not include finishing or reviewing the uncommitted API concurrency work. That is a separate change already in the tree.

## Regression risks

- A shift with a published version but null times (unexpected) must fall through to the name, not "no published schedule". The web helper does that only when `current_version_id === null`.
- Choice values must stay the shift id. Only the label changes.
- Draft-only shifts remain selectable or not exactly as they are today. This label work must not add a new "cannot assign" rule unless the web select does. Today the web still lists them, with the extra sentence.
