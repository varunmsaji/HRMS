# Face attendance: findings and next steps (handover, 2026-12-27)

For the next person or AI agent working on face enrolment and face check-in. Read `AGENTS.md` at the
repository root first: work on `test`, never push to `main`, stage files by name.

## 1. Summary

- Face++ `search` does not work on our live key. Check-in now uses `compare` instead. This is on
  `test` (commit `c3affcc3`), **not on `main` and not live**.
- A check-in on `test` normally makes 3 Face++ calls. Live makes about 12.
- **Open bug:** enrolment takes 5 photos and records 5, but Face++ holds only 1 per person. The four
  side-angle photos are lost without an error. Live and `test` both have this bug.
- **Recommended fix:** for Face++, save only the front photo, and keep using the side photos to check
  that all five show the same person. The owner asked whether one photo is enough and was given this
  recommendation. **They have not yet confirmed it: get a yes before building it.**

## 2. State of the code

| Place | State |
|---|---|
| Live | Release `e09a5e07`: old flow (`detect` + `search`, then `getdetail` + `compare`) |
| `main` | `4e1d35a8`: old flow |
| `test` | `c3affcc3`: new `compare` flow, pushed. No pull request opened |

Checks run on the code in `c3affcc3`: ruff, mypy, lint-imports, 1,944 attendance unit tests and 262
face integration tests, all passing. **They use a simulated Face++**, so they could not catch the bug
in section 4. Nobody has tried a real enrolment or check-in with this version.

## 3. What the live Face++ key really does

Measured on 2026-12-27 from the live API container with a public-domain portrait. The temporary
Face++ records were deleted afterwards.

| Call | Result |
|---|---|
| `detect` | Works |
| `faceset/create` with one face | Works (`face_added: 1`) |
| `search`, by token or by photo | HTTP 200 with `results: []`, even for the very same face; `faces` is left out |
| `compare`, photo against a stored token | Works: 97.4 for the same photo; `faces1` lists the faces |
| `compare`, photo with two faces | `faces1` has 2 entries, but a confidence is still returned |
| `compare`, blank photo | `faces1` is `[]`, no confidence |
| `faceset/addface`, with a token from `compare` | **HTTP 200, no error message, `face_added: 0`, one `failure_detail` entry** |

The reason inside `failure_detail` was **not** captured. The Face++ documentation does not match this
key's behaviour, so do not rely on the documentation or on simulated tests alone.

Live settings seen: provider `facepp`, 3 photos per check-in, one Face++ call at a time per process.

## 4. The open bug: side-angle photos are not saved

**Evidence.** A read-only count on live of every Face++ profile that is not revoked (2 people):

| Status | `reference_photo_count` in our database | Faces held by Face++ |
|---|---|---|
| ENROLLED | 5 | 1 |
| PENDING_APPROVAL | 5 | 1 |

**In our code** (`apps/api/src/hrms/modules/attendance/`):

- `face_verification.py`, `add_reference_photo`: raises only when the answer has an `error_message`.
  It ignores `face_added` and `failure_detail`, so a refused photo looks like a success.
- `face_service.py`, `_write_submission`: always writes
  `reference_photo_count = len(FACE_ENROLLMENT_ANGLES)`, which is 5, whatever was saved.

**Not known:** why Face++ refuses the photos. The app adds tokens from `detect` and the test used one
from `compare`; both ended with nothing added, so the type of token is probably not the cause.

**Effect.** Each person is compared with their front photo only. A turned head or poor light may be
refused more often; this has not been measured. It does not make it easier for the wrong person to
pass, because the pass mark is unchanged (`face_match_min_similarity`, 0.90 by default).

## 5. Face++ calls

| | Live today | `test` now | After the recommended fix |
|---|---|---|---|
| Check-in, 3 photos, 1 saved photo | about 12 | 3 | 3 |
| Enrolment, 5 photos | 26 | 14 | 6 |

- The first check-in for a person after a server process starts adds one `getdetail`.
- With 5 saved photos, a check-in that is refused could take about 15 calls. With 1 it takes 3.
- Of the 14 enrolment calls, 8 (`detect` + `addface` for four photos) currently achieve nothing.
- The 6 calls would be `detect`, `faceset/create` and four `compare`.

## 6. Recommended fix (needs the owner's yes)

1. In `FaceEnrollmentService._verify_and_add_angles` (`face_service.py`), keep the first loop: every
   side photo must match the front one, or the enrolment is refused. **Do not weaken this check.**
2. For Face++ only, skip the second loop that calls `add_reference_photo`. CompreFace, Azure and the
   in-house engine share this code and should keep all their photos. Prefer an explicit property on
   the provider to a check on its name.
3. Make `reference_photo_count` record what was really saved: 1 for Face++.
4. In `add_reference_photo`, treat `face_added` other than 1, or a non-empty `failure_detail`, as an
   error, so this can never be silent again. **Do this together with step 2.** On its own it would
   make every Face++ enrolment fail on the live key. `face_shadow_enrollment.py` also calls it: check
   what happens when Face++ is the comparison engine.
5. Check the wording that shows the count, which would read "1 reference angles":
   `apps/web/src/components/attendance/face-enrollment-card.tsx` (about line 184) and
   `apps/mobile/lib/features/attendance/presentation/face_enrollment_admin_card.dart` (about line 229).
6. Update the "14 calls" figures in `face_service.py` (`submit_self`), `core/config/settings.py` and
   `docs/operations/FACE_ATTENDANCE_BASE_RELEASE_RUNBOOK.md`.
7. Tests:
   - Face++ enrolment makes exactly 6 calls and records 1.
   - A side photo of a different person is still refused.
   - `add_reference_photo` raises on `face_added: 0`.
   - The other engines still save all five.

   Files: `tests/unit/modules/attendance/test_face_verification.py`,
   `tests/integration/modules/attendance/test_face_enrollment.py` and
   `tests/integration/modules/attendance/test_face_shadow_comparison.py`.

The phone still takes five photos and HR still reviews all five, so the capture flow does not change.

**Alternative, if the owner wants five saved photos:** first capture the reason in `failure_detail`
with one small test on the live key. Sending all five tokens to `faceset/create` at once is documented
as allowed but untested on this key. People already enrolled would have to enrol again.

## 7. After the fix

1. Run the checks in `.github/workflows/ci.yml` for the apps you changed.
2. Try a real enrolment and a real check-in before any release.
3. When it is released, correct `reference_photo_count` from 5 to 1 for the two existing profiles, with
   the owner's approval. With the one-photo approach they do not need to enrol again.
4. Try it with 5 to 10 people in normal office light, and count how often genuine staff are refused.
   If that is often, reconsider saving more photos.

## 8. Rules that still apply

- Anything run on the live server, including a read-only check, needs the owner's approval each time.
- Never print the Face++ key or secret, names, employee ids or Face++ ids.
- Do not read `.env` files.
- Keep refusing photos with no face or with several faces. Face++ returns a confidence even when there
  are two people in the photo, so `faces1` must be checked before the confidence is used.
- Do not switch on `face_punch_adaptive_enabled` as part of this work. It is a separate decision
  (`docs/operations/FACE_PUNCH_ADAPTIVE_RULES.md`).
- For tests, use throwaway containers and a separate worktree. The containers `hrms-postgres`,
  `hrms-redis`, `hrms-minio` and `nilam-postgres` belong to the owner: do not use or stop them.
- Leave the other uncommitted and untracked files in the working tree alone.
